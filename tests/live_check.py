"""Pictures of real places on the published site, with the real map data: the other tests only know synthetic tiles.
It judges nothing; look at the pictures and the notes (after each deploy they are on the live-check branch).

setup: pip install playwright && python -m playwright install chromium
usage: python tests/live_check.py https://ganeshbasavarajappa.github.io/allplace-maps/ shots"""
import asyncio, json, re, sys, time, urllib.request
from pathlib import Path
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
CAPTURE = """Object.defineProperty(window, 'maplibregl', { configurable: true, get() {}, set(v) {
  const M = v.Map; v.Map = class extends M { constructor(o) { super(o); window.__map = this; } };
  Object.defineProperty(window, 'maplibregl', { value: v, writable: true }); } })"""
# name, zoom/lat/lng/bearing/tilt, map views switched on, roads
PLACES = [
    ("nandi-hills", "13.2/13.3702/77.6835/20/66", [], "plain"), ("everest", "11.6/27.9881/86.925/25/68", [], "plain"), ("grand-canyon", "12.2/36.13/-112.11/-20/55", [], "plain"),
    ("burj-khalifa", "14.8/25.2017/55.2773/30/62", [], "plain"), ("manhattan", "15/40.7525/-73.9815/30/62", [], "plain"), ("lower-parel-mumbai", "15.3/18.9995/72.826/20/62", [], "plain"),
    ("bengaluru-ub-city", "16/12.9719/77.5962/20/60", [], "plain"), ("india-3d", "4.2/22.5/79.5/0/50", [], "plain"), ("nandi-hills-flat", "12/13.3702/77.6835", ["terrain"], "plain"),
    ("jog-falls-rivers", "11.5/14.2294/74.8125", ["water"], "plain"), ("mullayanagiri-trails", "12.5/13.3912/75.7214", ["hike"], "plain"), ("hampi-sights", "13/15.335/76.46", ["sights"], "plain"),
    ("bengaluru-roads-hidden", "13/12.9716/77.5946", [], "none"), ("dubai-names", "12.5/25.21/55.29", [], "plain"), ("srinagar-names", "11/34.08/74.8", [], "plain"),   # names in Arabic script
]
# what a tap says: borders, constituencies and postal codes come from other sources in every country; the article and the weather are live
TAPS = {"kyoto": "35.0116,135.7681", "london": "51.5308,-0.1238", "new-york": "40.7589,-73.9851", "chicago": "41.8827,-87.6233", "paris": "48.8584,2.2945", "cologne": "50.9413,6.9583", "toronto": "43.6426,-79.3871",
        "sydney": "-33.8568,151.2153", "auckland": "-36.8485,174.7633", "dublin": "53.3498,-6.2603", "kuala-lumpur": "3.1579,101.7116", "seoul": "37.5665,126.978", "singapore": "1.2834,103.8607", "warsaw": "52.2297,21.0122",
        "nairobi": "-1.2864,36.8172", "lagos": "6.4541,3.3947", "cairo": "30.0444,31.2357", "sao-paulo": "-23.5505,-46.6333", "mexico-city": "19.4326,-99.1332", "istanbul": "41.0054,28.9768", "jakarta": "-6.1754,106.8272",
        "dhaka": "23.8103,90.4125", "kathmandu": "27.7172,85.324", "colombo": "6.9271,79.8612", "dubai": "25.1972,55.2744", "beijing": "39.9163,116.3972", "a-village-in-france": "43.9119,5.2", "kolar": "13.137,78.13", "bengaluru": "12.9716,77.5946", "cape-town": "-33.9249,18.4241", "amsterdam": "52.3731,4.8926", "arabian-sea": "15.2,71.5", "north-sea": "56,3",
        "male": "4.1755,73.5093", "suva": "-18.1416,178.4419", "honolulu": "21.3069,-157.8583", "reykjavik": "64.1466,-21.9426", "moscow": "55.7558,37.6173", "hanoi": "21.0285,105.8542", "manila": "14.5995,120.9842", "lima": "-12.0464,-77.0428",
        "addis-ababa": "9.03,38.74", "edinburgh": "55.9533,-3.1883", "milan": "45.4642,9.19", "madrid": "40.4168,-3.7038", "noumea": "-22.2735,166.4481",
        "zurich": "47.3721,8.5422", "oslo": "59.9127,10.7461", "helsinki": "60.1699,24.9384", "stockholm": "59.3293,18.0686", "vatican": "41.9022,12.4539", "gibraltar": "36.1400,-5.3520", "goa-beach": "15.5440,73.7550", "copenhagen": "55.6761,12.5683", "port-moresby": "-9.4438,147.1803", "bangkok": "13.7563,100.5018", "pattaya": "12.9236,100.8825", "bandung": "-6.9175,107.6191", "mombasa": "-4.0435,39.6682"}
SEARCHES = ["eiffel tower", "machu picchu", "taj mahal", "kilimanjaro", "statue of liberty", "louvre", "serengeti", "sahara", "10115", "90210", "SW1A 1AA", "holborn and st pancras", "springfield", "cologne", "turkey", "tokyo", "münchen", "東京", "नेपाल", "nairobi",
            "sabarimala", "kolar", "japan", "germany", "kenya", "brazil", "karnataka", "bavaria"]
# spots close to a border, with the country that the card must name: the finer outline decides (whose() in app.js); India's is the Survey of India's
BORDERS = """Vatican City=41.9022,12.4539 41.9065,12.4536; Italy=41.9010,12.4600 43.9560,12.5100; Monaco=43.7392,7.4283 43.7460,7.4370 43.7314,7.4206; France=43.7440,7.4150 48.5734,7.7521 47.5890,7.5600; San Marino=43.9351,12.4498 43.9700,12.4800;
Gibraltar=36.1512,-5.3497 36.1150,-5.3450; Spain=36.1660,-5.3480 42.4636,1.9806; Liechtenstein=47.1395,9.5244; Andorra=42.5063,1.5218; Macau=22.1975,113.5408 22.1496,113.5916; Hong Kong=22.3080,113.9185 22.5010,114.1275; China=22.5450,114.1177;
Germany=47.6603,9.1752 48.5729,7.8150 47.5930,7.6110; Switzerland=47.6450,9.1780 46.2330,6.0557 47.5476,7.5896 46.2381,6.1090; United States=43.0845,-79.0610 31.7619,-106.4850 32.5521,-117.0382; Canada=43.0896,-79.0849; Mexico=31.7300,-106.4850 32.5250,-117.0210;
Ghana=6.1170,1.1900; Togo=6.1319,1.2255; Congo=-4.2634,15.2832; DR Congo=-4.3317,15.3136; Laos=17.9757,102.6331; Thailand=17.8783,102.7413; Singapore=1.4370,103.7865; Malaysia=1.4655,103.7414; Brazil=-25.5469,-54.5854; Paraguay=-25.5097,-54.6111; Argentina=-25.5991,-54.5734;
Jordan=29.5320,35.0063; Israel=29.5577,34.9519; India=31.6045,74.5790 35.9208,74.3144 35.0,79.5 27.5861,91.8594 26.7271,88.3953 24.8333,92.7789; Nepal=26.6450,87.9890; Bangladesh=25.1320,92.0170; Pakistan=31.5820,74.3290; Bhutan=26.8580,89.3880"""
# the postcode of well-known spots, in the countries whose areas are on the map
POSTCODES = """75001=48.8606,2.3376; 69002=45.7578,4.8320; 97400=-20.8789,55.4481; 00184=41.8902,12.4922; 20121|20122|20123=45.4642,9.1900; 00120=41.9022,12.4539; 47890=43.9356,12.4473; 28013=40.4168,-3.7038; 08002=41.3870,2.1700; 41003|41004|41001=37.3891,-5.9845;
06000|06060=19.4326,-99.1332; 44100=20.6767,-103.3475; 8001=47.3721,8.5422; 1201|1204=46.2044,6.1432; 9490=47.1410,9.5209; 0150|0151|0152|0154|0155=59.9127,10.7461; 9008=69.6492,18.9553; 00100=60.1719,24.9414; 10117=52.5163,13.3777; 1012=52.3731,4.8926; SW1|SW1A=51.5010,-0.1416; 10001=40.7484,-73.9857"""
# and the constituency
SEATS = """Surulere I and II=6.4969,3.3530; Abuja Municipal/Bwari=9.0579,7.4951; Dagoretti North=-1.2921,36.7856; Mvita=-4.0547,39.6636; Jakarta II=-6.1754,106.8272; Jakarta III=-6.1352,106.8133; West Java I=-6.9147,107.6098; Bali=-8.6705,115.2126; Central Java V=-7.5755,110.8243; South Sulawesi I=-5.1477,119.4327; Papua=-2.5337,140.7181;
Chiang Mai constituency 1=18.7883,98.9853; Phuket constituency 1=7.8804,98.3923; Kyoto 1st district=35.0116,135.7681; New York 12th District=40.7580,-73.9855; Holborn and St Pancras=51.5308,-0.1238; Köln I=50.9413,6.9583; Dublin Central=53.3498,-6.2603; Okręg do Sejmu RP nr 19=52.2297,21.0122"""
# sights that people everywhere look for, with the country that the first result must name
FAMOUS = """machu picchu=Peru; nazca lines=Peru; petra=Jordan; masada=Israel; dome of the rock=Israel|Palestine; baalbek=Lebanon; palmyra=Syria; babylon=Iraq; persepolis=Iran; burj khalifa=United Arab; sheikh zayed mosque=United Arab;
kaaba=Saudi; hegra=Saudi; hagia sophia=Türkiye; pamukkale=Türkiye; ephesus=Türkiye; registan=Uzbekistan; issyk kul=Kyrgyz; mohenjo daro=Pakistan; badshahi mosque=Pakistan; mount everest=Nepal; lumbini=Nepal; swayambhunath=Nepal; paro taktsang=Bhutan;
cox's bazar=Bangladesh; sigiriya=Sri Lanka; temple of the tooth=Sri Lanka; shwedagon pagoda=Myanmar; bagan=Myanmar; angkor wat=Cambodia; wat arun=Thailand; grand palace=Thailand; ha long bay=Vietnam; petronas towers=Malaysia; batu caves=Malaysia;
marina bay sands=Singapore; borobudur=Indonesia; mayon=Philippines; chocolate hills=Philippines; forbidden city=China; great wall of china=China; terracotta army=China; potala palace=China; gyeongbokgung=Korea; mount fuji=Japan; fushimi inari=Japan;
himeji castle=Japan; taipei 101=Taiwan; taj mahal=Uttar Pradesh; hampi=Karnataka; gateway of india=Maharashtra; golden temple=Punjab; eiffel tower=France; mont saint michel=France; palace of versailles=France; louvre=France; colosseum=Italy; pompeii=Italy;
leaning tower of pisa=Italy; trevi fountain=Italy; sagrada familia=Spain; alhambra=Spain; big ben=United Kingdom; tower of london=United Kingdom; stonehenge=United Kingdom; edinburgh castle=United Kingdom; cliffs of moher=Ireland; brandenburg gate=Germany;
neuschwanstein=Germany; cologne cathedral=Germany; berlin wall=Germany; matterhorn=Switzerland|Italy; schonbrunn palace=Austria; charles bridge=Czech; prague castle=Czech; auschwitz=Poland; parthenon=Greece; acropolis of athens=Greece; meteora=Greece;
plitvice lakes=Croatia; lake bled=Slovenia; bran castle=Romania; rila monastery=Bulgaria; red square=Russia; saint basil's cathedral=Russia; hermitage museum=Russia; lake baikal=Russia; atomium=Belgium; anne frank house=Netherlands; the little mermaid=Denmark;
geirangerfjord=Norway; preikestolen=Norway; vasa museum=Sweden; suomenlinna=Finland; gullfoss=Iceland; belem tower=Portugal; st. peter's basilica=Vatican; pyramids of giza=Egypt; abu simbel=Egypt; valley of the kings=Egypt; victoria falls=Zimbabwe|Zambia;
table mountain=South Africa; robben island=South Africa; kruger national park=South Africa; serengeti=Tanzania; ngorongoro=Tanzania; mount kilimanjaro=Tanzania; mount kenya=Kenya; maasai mara=Kenya; lalibela=Ethiopia; okavango delta=Botswana;
hassan ii mosque=Morocco; volubilis=Morocco; carthage=Tunisia; leptis magna=Libya; timbuktu=Mali; elmina castle=Ghana; zuma rock=Nigeria; great zimbabwe=Zimbabwe; statue of liberty=United States; grand canyon=United States; golden gate bridge=United States;
yellowstone=United States; niagara falls=Canada|United States; mount rushmore=United States; times square=United States; white house=United States; cn tower=Canada; banff=Canada; chichen itza=Mexico; teotihuacan=Mexico; tikal=Guatemala; panama canal=Panama;
christ the redeemer=Brazil; iguazu falls=Argentina|Brazil; sugarloaf mountain=Brazil; salar de uyuni=Bolivia; lake titicaca=Bolivia|Peru; galapagos islands=Ecuador; angel falls=Venezuela; perito moreno=Argentina; easter island=Chile; torres del paine=Chile;
sydney opera house=Australia; uluru=Australia; great barrier reef=Australia; milford sound=New Zealand;
amalfi coast=Italy; cern=Switzerland|France; montmartre=France; museum island=Germany; hoi an=Vietnam; lake district=United Kingdom; stone town=Tanzania; shirakawa=Japan; monticello=United States; karakoram highway=Ladakh|Pakistan|China;
mt everest=Nepal; the hague=Netherlands; saint peter's square=Vatican; venus de milo=France; jantar mantar=India|Delhi|Rajasthan; rani ki vav=Gujarat; sanchi=Madhya Pradesh; kandy=Sri Lanka; bodh gaya=Bihar; sistine chapel=Vatican"""
CALM = """tilted => new Promise(done => { const t0 = Date.now(); let calm = 0; const look = () => {
    const m = window.__map, ok = m && m.isStyleLoaded() && m.areTilesLoaded() && !m.isMoving() && (!tilted || (m.getLayer('land') && !/Loading/.test(document.querySelector('#legend').textContent)));
    calm = ok ? calm + 1 : 0; calm > 8 ? done(Date.now() - t0) : Date.now() - t0 > 100000 ? done(-1) : setTimeout(look, 500); }; look(); })"""
STATS = """() => { const h = __map.querySourceFeatures('openmaptiles', { sourceLayer: 'building' }).map(f => f.properties.render_height).filter(Number.isFinite);
  return { buildings: h.length, with_height: h.filter(x => x !== 5).length, tallest: h.length ? Math.max(...h) : 0, camera: [__map.getZoom(), __map.getPitch(), __map.getBearing()].map(x => +x.toFixed(2)), stretch: __map.terrain?.exaggeration ?? 0,
    legend: document.querySelector('#legend').hidden ? '' : document.querySelector('#legend').innerText.replace(/\\s+/g, ' '), chip: document.querySelector('#hint').textContent,
    roofs: [...document.querySelectorAll('#roofs span:not([hidden])')].map(e => e.textContent) }; }"""


def published(site):   # the site is copied to servers around the world: wait until this version is the one served
    want = (ROOT / "web/app.js").read_bytes()
    for i in range(20):
        try:
            if urllib.request.urlopen(f"{site}app.js?live={int(time.time())}", timeout=30).read() == want:
                return f"this version is live (after {i * 30} s)"
        except Exception as e:
            print(e)
        time.sleep(30)
    return "an OLDER version is still being served"


async def cards(b, site, out, notes):
    ctx = await b.new_context(viewport={"width": 400, "height": 860}, has_touch=True, is_mobile=True, device_scale_factor=1)
    pg = await ctx.new_page(); errors, bad = [], []
    pg.on("pageerror", lambda e: errors.append(((e.stack or "") or str(e))[:400])); pg.on("response", lambda r: bad.append(f"{r.status} {r.url[:160]}") if r.status >= 400 else None)
    text = lambda n=1700: pg.evaluate("n => document.querySelector('#sheetBody').innerText.replace(/\\s*\\n\\s*/g, ' | ').slice(0, n)", n)

    async def about():   # the article and the weather are asked for when they come into view
        t0 = time.time(); ok = True
        try:
            await pg.evaluate("document.querySelector('#aboutBox')?.scrollIntoView({ block: 'nearest' })")
            await pg.wait_for_selector("#aboutBox .wiki", timeout=15000)
        except Exception: ok = False
        await pg.wait_for_timeout(1500); return f"article {'after %.0f s' % (time.time() - t0) if ok else 'MISSING'}"

    async def note(name, what):
        notes.append(f"\n{name}: {what}" + (f"\npage errors: {errors[:3]}" if errors else "") + (f"\nrefused: {sorted(set(bad))[:6]}" if bad else "")); errors.clear(); bad.clear()
        print(notes[-1]); (out / "report.txt").write_text("\n".join(notes) + "\n")

    for name, at in TAPS.items():
        try:
            await pg.goto(f"{site}?live={int(time.time())}#map=12/{at.replace(',', '/')}&at={at}", timeout=60000)
            await pg.wait_for_selector("#sheet .rows .row", timeout=40000); await pg.wait_for_timeout(2500); await pg.screenshot(path=out / f"tap-{name}.jpg", type="jpeg", quality=75)
            a = await about(); await note(f"tap {name}", f"{a}\n{await text()}")
            await pg.evaluate("document.querySelector('#grip').click()"); await pg.wait_for_timeout(500); await pg.evaluate("document.querySelector('#aboutBox')?.scrollIntoView()"); await pg.wait_for_timeout(700)
            await pg.screenshot(path=out / f"tap-{name}-about.jpg", type="jpeg", quality=75)
        except Exception as e:
            await note(f"tap {name}", f"FAILED {type(e).__name__}: {str(e)[:300]}")
    await pg.goto(f"{site}?live={int(time.time())}#map=3/25/40", timeout=60000); await pg.wait_for_timeout(6000)
    odd, spots = [], [(nation.strip(), at) for x in BORDERS.split(";") for nation, ats in [x.split("=")] for at in ats.split()]
    for nation, at in spots:
        try:
            await pg.goto(f"{site}?live={int(time.time())}#map=13/{at.replace(',', '/')}&at={at}", timeout=60000); await pg.wait_for_selector("#sheet .rows .row", timeout=40000); await pg.wait_for_timeout(600)
            t = await text(1500); head = t.split(" | Directions")[0]
            if f"| {nation} |" not in t.split("Height")[0] or (nation != "India" and nation not in head): odd.append(f"{nation} {at}: {head} … {(re.search(r'(?:Country|Territory)[^|]* [|] [^|]*', t) or ['no country'])[0]}")
        except Exception as e: odd.append(f"{nation} {at}: {type(e).__name__}")
    await note("borders", f"{len(spots) - len(odd)} of {len(spots)} spots close to a border are in the right country; not these:\n  " + "\n  ".join(odd))
    async def spots(name, known, pattern):   # does the card have the right area for each?
        odd, known = [], [x.strip().split("=") for x in known.split(";")]
        for want, at in known:
            try:
                await pg.goto(f"{site}?live={int(time.time())}#map=13/{at.replace(',', '/')}&at={at}", timeout=60000); await pg.wait_for_selector("#sheet .rows .row", timeout=40000); await pg.wait_for_timeout(800)
                t = await text(2500); m = re.search(pattern, t)
                if not m or not any(m[1].strip() == w or m[1].startswith(f"{w} ") for w in want.split("|")) or "Nearest" in m[2]: odd.append(f"{want} at {at}: {m[0] if m else t[:160]}")
            except Exception as e: odd.append(f"{want} at {at}: {type(e).__name__}")
        await note(name, f"{len(known) - len(odd)} of {len(known)} spots have the right one; not these:\n  " + "\n  ".join(odd))
    await spots("postcode areas", POSTCODES, r"(?:Postcode|ZIP code|Postal code)[^|]*[|] ([^|]+) [|] ([^|]*)")
    await spots("constituencies", SEATS, r"(?:[Cc]onstituency|[Cc]ongressional district|House of Representatives district)[^|]*[|] ([^|]+) [|] ([^|]*)")
    odd, names = [], [x.strip().split("=") for x in FAMOUS.split(";")]
    for q, where in names:
        try:
            await pg.fill("#q", ""); await pg.fill("#q", q); await pg.wait_for_timeout(700)
            await pg.wait_for_function("(x => x.querySelector('li[data-i]') && !/Searching/.test(x.innerText))(document.querySelector('#results'))", timeout=20000); await pg.wait_for_timeout(300)   # not the rows of the last one
            rows = [x.replace("\n", " · ") for x in (await pg.locator("#results li:not(.more)").all_inner_texts())[:3]]
            if not rows or not re.search(where, rows[0]): odd.append(f"{q} (wanted: {where}): {' / '.join(rows) or 'nothing'}")
        except Exception as e: odd.append(f"{q}: {type(e).__name__}")
    await note("famous sights", f"{len(names) - len(odd)} of {len(names)} come first in the search; not these:\n  " + "\n  ".join(odd))
    for q in SEARCHES:
        try:
            await pg.evaluate("document.querySelector('#sheetClose')?.click()"); await pg.fill("#q", ""); await pg.fill("#q", q); await pg.wait_for_selector("#results li[data-i='0']", timeout=20000); await pg.wait_for_timeout(2500)
            rows = [x.replace("\n", " · ") for x in (await pg.locator("#results li").all_inner_texts())[:6]]
            await pg.click("#results li[data-i='0']"); await pg.wait_for_timeout(4000); a = await about(); await pg.screenshot(path=out / f"search-{re.sub('[^a-z0-9]+', '-', q.lower()).strip('-') or SEARCHES.index(q)}.jpg", type="jpeg", quality=75)
            await note(f"search {q}", "\n  ".join(rows) + f"\n{a}\n{await text(1200 if q not in ('japan', 'germany', 'kenya', 'brazil') else 3500)}")
        except Exception as e:
            await note(f"search {q}", f"FAILED {type(e).__name__}: {str(e)[:300]}")
    await ctx.close()


async def extras(b, site, out, notes):
    """What is asked for only on a press or further down the card: climate, photos, what an area is divided into, downloads, addresses."""
    ctx = await b.new_context(viewport={"width": 400, "height": 860}, has_touch=True, is_mobile=True, device_scale_factor=1, accept_downloads=True)
    pg = await ctx.new_page(); errors, bad = [], []; pg.on("pageerror", lambda e: errors.append(((e.stack or "") or str(e))[:400])); pg.on("requestfailed", lambda r: bad.append(f"{r.failure} {r.url[:160]}") if "ABORTED" not in str(r.failure) else None)
    flat = lambda sel, n=900: pg.evaluate("([s, n]) => (document.querySelector(s)?.innerText || '(nothing)').replace(/\\s*\\n\\s*/g, ' | ').slice(0, n)", [sel, n])

    async def step(name, do):
        try: notes.append(f"\n{name}: {await do()}")
        except Exception as e: notes.append(f"\n{name}: FAILED {type(e).__name__}: {str(e)[:300]}")
        if errors: notes.append(f"page errors: {errors[:3]}")
        if bad: notes.append(f"failed requests: {sorted(set(bad))[:5]}")
        errors.clear(); bad.clear(); print(notes[-1]); (out / "report.txt").write_text("\n".join(notes) + "\n")

    async def place(name, at):
        await pg.goto(f"{site}?live={int(time.time())}#map=12/{at.replace(',', '/')}&at={at}", timeout=60000); await pg.wait_for_selector("#climBox [data-act=climate]", timeout=60000); await pg.evaluate("document.querySelector('#grip').click()")
        await pg.click("[data-act=climate]"); await pg.wait_for_selector("#climBox .clim, #climBox .note", timeout=40000); await pg.evaluate("document.querySelector('#climBox').scrollIntoView()"); await pg.wait_for_timeout(500); await pg.screenshot(path=out / f"climate-{name}.jpg", type="jpeg", quality=80)
        climate = await flat("#climBox"); await pg.evaluate("document.querySelector('#aboutBox').scrollIntoView()"); await pg.wait_for_timeout(5000); await pg.evaluate("document.querySelector('#shotBox').scrollIntoView()")
        try: await pg.wait_for_selector("#shotBox li", timeout=25000)
        except Exception: pass
        await pg.wait_for_timeout(3000); await pg.evaluate("document.querySelector('#shotBox').scrollIntoView()"); await pg.screenshot(path=out / f"photos-{name}.jpg", type="jpeg", quality=80)
        return f"{climate[climate.find('Hottest') if 'Hottest' in climate else -400:]}\nphotos: {await flat('#shotBox')}\nlinks: {await pg.evaluate('[...document.querySelectorAll("#aboutBox .read a")].map(a => a.href).join(" ")')}"

    async def divided(q):
        await pg.goto(f"{site}?live={int(time.time())}#map=4/25/40", timeout=60000); await pg.wait_for_timeout(5000); await pg.fill("#q", q); await pg.wait_for_selector("#results li[data-i='0']", timeout=20000); await pg.wait_for_timeout(2000)
        await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("#inBox button", timeout=30000); return await flat("#inBox", 500)

    async def save(q):
        await divided(q); t0 = time.time()
        async with pg.expect_download(timeout=120000) as d: await pg.click("[data-dl$=':geojson']")
        f = json.loads(Path(await (await d.value).path()).read_text(encoding="utf-8"))["features"][0]; parts = f["geometry"]["coordinates"]; xs, ys = [c[0] for p in parts for c in p[0]], [c[1] for p in parts for c in p[0]]
        return f"{len(parts)} parts, {sum(len(r) for p in parts for r in p)} points, {min(xs)} {min(ys)} to {max(xs)} {max(ys)}, {time.time() - t0:.0f} s; {f['properties']}"

    async def address(q):
        await pg.goto(f"{site}?live={int(time.time())}#map=4/25/40", timeout=60000); await pg.wait_for_timeout(5000); await pg.fill("#q", q); await pg.wait_for_selector("#results li.more", timeout=20000); await pg.click("#results li.more")
        await pg.wait_for_function("!/Searching streets/.test(document.querySelector('#results').textContent)", timeout=40000); await pg.screenshot(path=out / "addresses.jpg", type="jpeg", quality=80); return await flat("#results")

    for name, at in (("kyoto", "35.0116,135.7681"), ("agra", "27.1751,78.0421"), ("nairobi", "-1.2864,36.8172"), ("ooty", "11.4102,76.695"), ("a-village-in-france", "43.9119,5.2")): await step(f"climate and photos {name}", lambda: place(name, at))
    for q in ("california", "france", "kolar", "japan", "karnataka", "nigeria"): await step(f"divided {q}", lambda: divided(q))
    for q in ("france", "california", "indonesia"): await step(f"download {q}", lambda: save(q))

    async def offices(q, home):   # embassies, both ways
        await pg.evaluate("h => localStorage.setItem('bm.home', JSON.stringify(h))", home); await divided(q); await pg.wait_for_selector(".missions", timeout=20000); await pg.evaluate("document.querySelector('.missions').closest('.row').scrollIntoView()"); await pg.wait_for_timeout(600)
        await pg.screenshot(path=out / f"embassies-{q}.jpg", type="jpeg", quality=80); return " || ".join(x.replace("\n", " | ") for x in await pg.locator(".row:has(.missions)").all_inner_texts())[:1500]
    for q, home in (("japan", "IN"), ("germany", "IN"), ("kenya", "IN"), ("india", "US")): await step(f"embassies {q}, for {home}", lambda: offices(q, home))
    for q in ("221b baker street london", "mg road bengaluru"): await step(f"address {q}", lambda: address(q))

    async def more(q, streets):   # opening hours, phone, website
        if streets: await address(q)
        else: await pg.goto(f"{site}?live={int(time.time())}#map=4/25/40", timeout=60000); await pg.wait_for_timeout(5000); await pg.fill("#q", q); await pg.wait_for_selector("#results li[data-i='0']", timeout=20000); await pg.wait_for_timeout(2500)
        await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("[data-act=more]", timeout=40000); await pg.wait_for_timeout(3000); await pg.click("[data-act=more]"); await pg.wait_for_selector("#moreBox .row, #moreBox .note", timeout=40000)
        await pg.screenshot(path=out / f"more-{re.sub('[^a-z0-9]+', '-', q)}.jpg", type="jpeg", quality=80); return f"{await pg.inner_text('#sheet .sh-title')} | {await flat('#moreBox')}"
    for q, streets in (("mavalli tiffin rooms bengaluru", True), ("louvre", False), ("taj mahal palace hotel mumbai", True), ("british museum", False)): await step(f"more {q}", lambda: more(q, streets))
    await ctx.close()


async def links(b, site, notes):
    """Do the official pages that the app links to (and those waiting in config/links.json) still answer, and under which title?"""
    js = (ROOT / "web/app.js").read_text(encoding="utf-8"); land = js[js.index("const LAND = {"):js.index("function landRecords")]
    eu = re.search(r"const EU = new Set\('([A-Z ]+)'", js)[1].split()
    want = [x["u"] for part in json.loads((ROOT / "config/links.json").read_text(encoding="utf-8")).values() for x in part] + [f"https://{u}" for u in re.findall(r"\['[^']+', '([a-z0-9./-]+)'\]", land)] \
        + [f"https://e-justice.europa.eu/topics/registers-business-insolvency-land/land-registers-eu-countries/{'el' if c == 'GR' else c.lower()}_en" for c in eu] + re.findall(r"https://[^'\"`\s)]+", (ROOT / "web/guides.js").read_text(encoding="utf-8"))
    ctx = await b.new_context(); gate = asyncio.Semaphore(8)

    async def ask(u):
        async with gate:
            try:
                r = await ctx.request.get(u, timeout=40000); t = re.search(r"<title[^>]*>(.*?)</title>", (await r.body())[:300000].decode("utf-8", "replace"), re.S | re.I)
                return f"{r.status} {u}{' -> ' + r.url if r.url.rstrip('/') != u.rstrip('/') else ''} | {' '.join(t[1].split())[:110] if t else '(no title)'}"
            except Exception as e:
                return f"FAILED {u} | {str(e).splitlines()[0][:140]}"
    notes.append("\nlinks to official pages\n" + "\n".join(await asyncio.gather(*(ask(u) for u in dict.fromkeys(want)))))
    # address search: may a web page ask these, and what do they answer? One question each
    for u in ("https://photon.komoot.io/api/?q=221b+baker+street&limit=2&lang=en&lat=51.5&lon=-0.1", "https://nominatim.openstreetmap.org/search?q=221b+baker+street+london&format=jsonv2&addressdetails=1&limit=2&accept-language=en"):
        try:
            r = await ctx.request.get(u, timeout=40000, headers={"Origin": site.rstrip("/").rsplit("/", 1)[0], "Referer": site})
            notes.append(f"address search {u}: {r.status}, allowed for {r.headers.get('access-control-allow-origin')!r}: {(await r.text())[:900]}")
        except Exception as e:
            notes.append(f"address search {u}: FAILED {str(e).splitlines()[0][:200]}")
    await ctx.close()


async def main(site, out):
    out.mkdir(parents=True, exist_ok=True); notes = [published(site)]
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        await cards(b, site, out, notes)
        await extras(b, site, out, notes)
        try: await links(b, site, notes)
        except Exception as e: notes.append(f"links: FAILED {type(e).__name__}: {e}")
        for name, at, views, roads in PLACES:
            ctx = await b.new_context(viewport={"width": 400, "height": 860}, has_touch=True, is_mobile=True, device_scale_factor=1)
            await ctx.add_init_script(CAPTURE); await ctx.add_init_script(f"localStorage.setItem('bm.views', {json.dumps(json.dumps(views))}); localStorage.setItem('bm.roads', {json.dumps(json.dumps(roads))})")
            pg = await ctx.new_page(); errors = []; pg.on("pageerror", lambda e: errors.append(((e.stack or "") or str(e))[:400]))
            try:
                await pg.goto(f"{site}?live={int(time.time())}#map={at}", timeout=60000)
                await pg.wait_for_function("window.__map", timeout=60000)
                tilted = at.count("/") > 2 or "terrain" in views
                ms = await pg.evaluate(CALM, tilted); await pg.wait_for_timeout(4000)
                await pg.screenshot(path=out / f"{name}.jpg", type="jpeg", quality=80)
                notes.append(f"\n{name}: ready after {ms / 1000:.0f} s\n{json.dumps(await pg.evaluate(STATS), ensure_ascii=False)}")
                roof = pg.locator("#roofs span:not([hidden])").first
                if await roof.count():   # what a tap on the tallest building says
                    r = await roof.bounding_box(); await pg.mouse.click(r["x"] + r["width"] / 2, r["y"] + r["height"] + 6)
                    await pg.wait_for_function("/sea level/.test(document.querySelector('#elevRow')?.textContent)", timeout=60000); await pg.wait_for_timeout(1500)
                    notes.append("tap on the roof: " + (await pg.inner_text("#sheetBody")).replace("\n", " | ")[:420]); await pg.screenshot(path=out / f"{name}-tapped.jpg", type="jpeg", quality=80)
            except Exception as e:
                notes.append(f"\n{name}: FAILED {type(e).__name__}: {str(e)[:300]}")
                try: await pg.screenshot(path=out / f"{name}-failed.jpg", type="jpeg", quality=80)
                except Exception: pass
            if errors: notes.append(f"page errors: {errors[:3]}")
            print(notes[-1]); await ctx.close(); (out / "report.txt").write_text("\n".join(notes) + "\n")   # also when time runs out on the way
        await b.close()


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], Path(sys.argv[2])))
