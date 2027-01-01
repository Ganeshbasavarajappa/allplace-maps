"""Browser test of everything outside India and of the "About" part of the card: towns, constituencies, postcode areas, landmarks,
articles and facts (Wikipedia, Wikidata), weather and local time (Open-Meteo), country cards. Those services are replaced by answers in
their real formats.

setup: tests/test_app.py's, then
  python tests/make_places_sample.py build/raw && python tests/make_world_sample.py build/raw
  WORLD_SAMPLE=1 OVERTURE_RELEASE=2026-12-16.0 python pipeline/spots.py build
  WORLD_SAMPLE=1 OVERTURE_RELEASE=2026-12-16.0 python pipeline/world.py build
run: python tests/test_world.py"""
import asyncio, gzip, io, json, re, subprocess, sys, time
from datetime import date, timedelta
from urllib.parse import parse_qs, urlparse
from PIL import Image
from playwright.async_api import async_playwright
import test_app as A
from test_app import ROOT, OUT, check, routes

PORT = A.PORT = 8799
CALLS = []   # what the app asked outside services


def time_claim(y, rank="normal", **q):
    return {"mainsnak": {"snaktype": "value", "datavalue": {"value": {"time": f"+{y:04d}-01-01T00:00:00Z", "precision": 9}, "type": "time"}}, "rank": rank, **q}


def item(q, rank="normal", end=None):
    return {"mainsnak": {"snaktype": "value", "datavalue": {"value": {"entity-type": "item", "id": q}, "type": "wikibase-entityid"}}, "rank": rank,
            **({"qualifiers": {"P582": [{"datavalue": {"value": {"time": end}}}]}} if end else {})}


def amount(n, unit="1", year=None, rank="normal"):
    return {"mainsnak": {"snaktype": "value", "datavalue": {"value": {"amount": f"+{n}", "unit": unit if unit == "1" else f"http://www.wikidata.org/entity/{unit}"}, "type": "quantity"}}, "rank": rank,
            **({"qualifiers": {"P585": [{"datavalue": {"value": {"time": f"+{year}-10-01T00:00:00Z", "precision": 9}}}]}} if year else {})}


def text(t):
    return {"mainsnak": {"snaktype": "value", "datavalue": {"value": t, "type": "string"}}, "rank": "normal"}


def entity(q, labels, about, links, claims):
    return {"type": "item", "id": q, "labels": {k: {"language": k, "value": v} for k, v in labels.items()}, "descriptions": {"en": {"language": "en", "value": about}}, "sitelinks": {f"{k}wiki": {"site": f"{k}wiki", "title": v} for k, v in links.items()}, "claims": claims}


E = {
    "Q34600": entity("Q34600", {"en": "Kyoto", "kn": "ಕ್ಯೋಟೋ"}, "capital city of Kyoto Prefecture, Japan", {"en": "Kyoto", "kn": "ಕ್ಯೋಟೋ", "ja": "京都市"}, {
        "P1082": [amount(1474015, year=2015), amount(1463723, year=2020)], "P2046": [amount("827.83", "Q712226")], "P6": [item("Q901", end="+2024-02-24T00:00:00Z"), item("Q902")], "P571": [time_claim(794)],
        "P856": [text("https://www.city.kyoto.lg.jp/")], "P473": [text("075")]}),
    "Q243": entity("Q243", {"en": "Eiffel Tower"}, "tower located on the Champ de Mars in Paris, France", {"en": "Eiffel Tower", "hi": "एफ़िल टॉवर"}, {
        "P2048": [amount(312, "Q11573"), amount(330, "Q11573", rank="preferred")], "P84": [item("Q903")], "P571": [time_claim(1889)], "P1435": [item("Q904")], "P1174": [amount(5900000, year=2022)]}),
    "Q17": entity("Q17", {"en": "Japan"}, "country in East Asia", {"en": "Japan", "ja": "日本"}, {"P1082": [amount(1, year=2001)]}),
    "Q1490": entity("Q1490", {"en": "Tokyo"}, "capital of Japan", {"en": "Tokyo"}, {}),
    "Q365": entity("Q365", {"en": "Cologne"}, "city in North Rhine-Westphalia, Germany", {"de": "Köln"}, {}),
    "Q1364354": entity("Q1364354", {"en": "Kolar district"}, "district of Karnataka, India", {"en": "Kolar district"}, {"P36": [item("Q905")]}),
    "Q901": entity("Q901", {"en": "Daisaku Kadokawa"}, "", {}, {}), "Q902": entity("Q902", {"mul": "Koji Matsui"}, "", {}, {}), "Q903": entity("Q903", {"en": "Stephen Sauvestre"}, "", {}, {}),
    "Q904": entity("Q904", {"en": "listed historical monument"}, "", {}, {}), "Q905": entity("Q905", {"en": "Kolar"}, "", {}, {}),
    "Q906": entity("Q906", {"en": "Naruhito"}, "", {}, {}), "Q907": entity("Q907", {"en": "A. Minister"}, "", {}, {}),
}
PAGES = {
    ("en", "Kyoto"): ("Kyoto (Japanese: 京都, Kyōto [kʲoꜜːto] ), officially Kyoto City (京都市, Kyōto-shi), is the capital city of Kyoto Prefecture in the Kansai region of Japan's largest and most populous island of Honshu. As of 2020, the city had a population of 1.46 million. The city is the cultural anchor of the substantially larger Greater Kyoto, a metropolitan statistical area. Kyoto is one of the oldest municipalities in Japan, having been chosen in 794 as the new seat of Japan's imperial court by Emperor Kanmu...", "Q34600", True),
    ("kn", "ಕ್ಯೋಟೋ"): ("ಕ್ಯೋಟೋ ಜಪಾನ್ ದೇಶದ ಒಂದು ನಗರ. ಇದು ಹಿಂದೆ ಜಪಾನಿನ ರಾಜಧಾನಿಯಾಗಿತ್ತು.", "Q34600", False),
    ("en", "Eiffel Tower"): ("The Eiffel Tower is a wrought-iron lattice tower on the Champ de Mars in Paris, France. It is named after the engineer Gustave Eiffel, whose company designed and built the tower from 1887 to 1889.", "Q243", True),
    ("en", "Japan"): ("Japan is an island country in East Asia. It is located in the Pacific Ocean off the northeast coast of the Asian mainland.", "Q17", False),
    ("en", "Tokyo"): ("Tokyo is the capital and most populous city of Japan. ( ) Its islands reach far into the Pacific Ocean.", "Q1490", False),
    ("de", "Köln"): ("Köln ist mit über einer Million Einwohnern die bevölkerungsreichste Stadt des Landes Nordrhein-Westfalen.", "Q365", False),
    ("en", "Kolar district"): ("Kolar district is a district in the state of Karnataka, India.", "Q1364354", False),
    ("en", "Holborn and St Pancras (UK Parliament constituency)"): ("Holborn and St Pancras is a parliamentary constituency in Greater London.", "Q1067", False),
}
NEAR = [  # title, description, lat, lng
    ("Kinkaku-ji", "Zen Buddhist temple in Kyoto, Japan", 35.0394, 135.7292), ("Nijō Castle", "castle in Kyoto", 35.0142, 135.7481), ("<b>Odd & title</b>", "a \"test\" of escaping", 35.06, 135.75),
    ("Holborn and St Pancras (UK Parliament constituency)", "Parliamentary constituency in the United Kingdom", 51.541, -0.141)]
WEATHER = {"timezone": "Asia/Tokyo", "utc_offset_seconds": 32400, "current": {"temperature_2m": 4.6, "weather_code": 61, "wind_speed_10m": 31.2, "wind_gusts_10m": 55.4, "wind_direction_10m": 230},
           "daily": {"time": [f"2027-01-0{i}" for i in range(1, 8)], "weather_code": [61, 0, 2, 3, 45, 73, 95], "temperature_2m_max": [9.2, 10.4, 11, 12, 13, -3.6, 15], "temperature_2m_min": [1.1, 2, 3, 4, 5, -9.9, 7],
                     "precipitation_probability_max": [70, 0, 10, 20, 30, 40, 50], "uv_index_max": [8.6, 1, 1, 1, 1, 1, 1], "sunrise": ["2027-01-01T07:05"] * 7, "sunset": ["2027-01-01T16:56"] * 7}}


async def outside(pg, broken=False):
    async def answer(r):
        u = urlparse(r.request.url); q = {k: v[0] for k, v in parse_qs(u.query).items()}
        if r.request.method == "OPTIONS":
            return await r.fulfill(status=204, headers={"access-control-allow-origin": "*", "access-control-allow-headers": "api-user-agent", "access-control-max-age": "86400"})
        CALLS.append((u.netloc, q))
        if broken:
            return await r.fulfill(status=429, headers={"retry-after": "60", "access-control-allow-origin": "*", "access-control-expose-headers": "retry-after"}, body="slow down")
        give = lambda d: r.fulfill(status=200, headers={"access-control-allow-origin": "*", "content-type": "application/json"}, body=json.dumps(d, ensure_ascii=False))
        if u.netloc == "api.open-meteo.com":
            return await give(WEATHER)
        if u.netloc == "earthquake.usgs.gov":
            quake = lambda m, at, where: {"type": "Feature", "properties": {"mag": m, "place": where, "time": at, "type": "earthquake", "url": "https://earthquake.usgs.gov/earthquakes/eventpage/us7000shs2"}, "geometry": {"type": "Point", "coordinates": [135.6, 34.1, 64]}}
            return await give({"type": "FeatureCollection", "features": [quake(5.7, 1777714121537, "12 km SSW of <b>Kōya</b>, Japan"), quake(4.5, 1786952179360, "7 km NW of Takatsuki, Japan")] if q["latitude"] == "35.0" or q["latitude"] == "35.1" else []})
        if u.netloc == "marine-api.open-meteo.com":
            return await give({"current": {"wave_height": 1.24, "wave_period": 6.4, "sea_surface_temperature": 27.6}})
        if u.netloc == "air-quality-api.open-meteo.com":
            return await give({"current": {"us_aqi": 62}})
        if u.netloc == "www.wikidata.org" and q["action"] == "wbgetclaims":
            return await give({"claims": {q["property"]: [text("https://www.japan.go.jp/") if q["property"] == "P856" else item({"P35": "Q906", "P6": "Q907"}[q["property"]])]}})
        if u.netloc == "www.wikidata.org":
            return await give({"entities": {i: E.get(i, {"id": i, "missing": ""}) for i in q["ids"].split("|")}})
        lang = u.netloc.split(".")[0]
        if "ggscoord" in q:
            lat, lng = map(float, q["ggscoord"].split("|"))
            return await give({"query": {"pages": [{"pageid": i, "title": t, "description": d, "coordinates": [{"lat": a, "lon": o}], "pageprops": {"wikibase_item": f"Q{7000 + i}"}, **({"thumbnail": {"source": "https://upload.wikimedia.org/t.jpg", "width": 120, "height": 90}} if i == 0 else {})}
                                                           for i, (t, d, a, o) in enumerate(NEAR) if abs(a - lat) < 0.1 and abs(o - lng) < 0.12]}} if lang == "en" else {"batchcomplete": True})
        t = q.get("titles")
        got = PAGES.get((lang, t))
        if not got:
            return await give({"query": {"pages": [{"title": t, "missing": True}]}})
        return await give({"query": {"pages": [{"pageid": 1, "title": t, "extract": got[0], "fullurl": f"https://{lang}.wikipedia.org/wiki/{t}", "pageprops": {"wikibase_item": got[1]},
                                                **({"thumbnail": {"source": "https://upload.wikimedia.org/p.jpg", "width": 480, "height": 640}, "pageimage": "Some_picture.jpg"} if got[2] else {})}]}})
    await pg.route(re.compile(r"https://([a-z]+\.wikipedia|www\.wikidata)\.org/|https://((air-quality|marine)-)?api\.open-meteo\.com/|https://earthquake\.usgs\.gov/"), answer)
    im = io.BytesIO(); Image.linear_gradient("L").resize((120, 160)).convert("RGB").save(im, "JPEG")
    await pg.route("https://upload.wikimedia.org/**", lambda r: r.fulfill(status=200, content_type="image/jpeg", body=im.getvalue()))


async def main():
    OUT.mkdir(exist_ok=True)
    day = lambda n: (date.today() + timedelta(days=n)).isoformat()   # what pipeline/today.py makes
    (ROOT / "web/holidays.json").write_text(json.dumps({"JP": [[day(-40), "Long Past Day"], [day(3), "Coming of Age Day"], [day(30), "Foundation <b>Day</b>"], [day(60), "Third"], [day(90), "Fourth"], [day(120), "Fifth"]]}))
    (ROOT / "web/rates.json").write_text(json.dumps({"date": "2027-01-01", "usd": {"USD": 1, "INR": 93.668, "JPY": 162.98, "EUR": 0.94864}}))
    (ROOT / "web/advice.json").write_text(json.dumps({"JP": ["japan", "2026-12-12"]}))
    for cmd in (["spots.py", "merge"], ["world.py", "merge"], ["search_index.py", "web/search"], ["pack.py", "web"]):
        subprocess.run([sys.executable, f"pipeline/{cmd[0]}", *cmd[1:]], check=True, cwd=ROOT)
    srv = subprocess.Popen([sys.executable, str(ROOT / "pipeline/serve.py"), str(PORT)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
            ctx = await b.new_context(viewport={"width": 400, "height": 860}, timezone_id="Asia/Kolkata", locale="en-IN")
            pg = await ctx.new_page(); errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await routes(pg); await outside(pg)
            files = []
            pg.on("request", lambda r: files.append(r.url) if ".pmtiles" in r.url else None)
            url = lambda tag, h: f"http://localhost:{PORT}/?r={tag}#{h}"
            sheet = lambda sel="#sheetBody": pg.inner_text(sel)

            async def spot(tag, at, zoom=11, wait="#aboutBox .wiki"):
                await pg.goto(url(tag, f"map={zoom}/{at.replace(',', '/')}&at={at}"))
                await pg.wait_for_selector("#sheet .rows .row", timeout=20000)
                if wait:
                    await pg.evaluate("document.querySelector('#aboutBox')?.scrollIntoView({block: 'nearest'})")
                    await pg.wait_for_selector(wait, timeout=15000)
                await pg.wait_for_timeout(500)
                return await sheet()

            async def find(q):
                await pg.fill("#q", ""); await pg.fill("#q", q); await pg.wait_for_selector("#results li[data-i='0']", timeout=10000); await pg.wait_for_timeout(900)
                return [x.replace("\n", " ") for x in (await pg.locator("#results li").all_inner_texts())]

            # ---- a city abroad
            t = await spot("kyoto", "35.05,135.75")
            await pg.evaluate("document.querySelector('#sheetBody').scrollTop = 0"); await pg.screenshot(path=OUT / "world_kyoto.png")
            check(t.startswith("Kyoto 京都市") and "City in" in t, f"a tap in Kyoto names the town, also in its own language: {t[:90]!r}")
            check("About 14,63,723 people" in t, "with its population")
            check("House of Representatives district\nKyoto 1st district 京都1区" in t, "and its constituency")
            check(re.search(r"Now\s+\w{3}, \d\d:\d\d · 5 °C, light rain", t) and "3 h 30 min ahead of you" in t and "air quality 62, moderate" in t and "sun 07:05 to 16:56" in t, f"local time, weather and air: {t[t.find('Now'):][:230]!r}")
            check("strong sun: UV index 9, very high" in t, "strong sun is mentioned")
            await pg.wait_for_selector("#quakeRow .row", timeout=8000); q = await sheet("#quakeRow")
            check("Magnitude 5.7 on 2 May 2026" in q and "12 km SSW of <b>Kōya</b>, Japan · the strongest of 2 of magnitude 4 and above within 100 km" in q, f"earthquakes near the place: {q!r}")
            a = await sheet("#aboutBox")
            check("capital city of Kyoto Prefecture" in a and "imperial court" not in a and "population of 1.46 million" in a, f"the beginning of the article, whole sentences: {a[:420]!r}")
            check("14,63,723" in a and "In 2020" in a and "828 km²" in a and "Koji Matsui" in a and "Kadokawa" not in a and "794" in a and "075" in a, "facts: newest population, area, the mayor of today, founded, area code")
            check(await pg.locator('#aboutBox a[href="https://www.city.kyoto.lg.jp/"]').count() == 1 and await pg.locator("#aboutBox .pic img").count() == 1, "the official website and a picture")
            check("CC BY-SA" in a and await pg.locator('#aboutBox a[href="https://commons.wikimedia.org/wiki/File:Some_picture.jpg"]').count() >= 1, "credit for the text and the picture")
            await pg.evaluate("document.querySelector('#grip').click()"); await pg.wait_for_timeout(400)
            await pg.evaluate("document.querySelector('#aboutBox').scrollIntoView()"); await pg.wait_for_timeout(300); await pg.screenshot(path=OUT / "world_about.png")
            await pg.select_option("#aboutBox [data-lang]", "kn"); await pg.wait_for_function("document.querySelector('#aboutBox')?.textContent.includes('ಜಪಾನ್')", timeout=8000)
            check(True, "the article in Kannada")
            await pg.click("#aboutBox [data-about='1']"); await pg.wait_for_timeout(1500); a = await sheet("#aboutBox")
            check(("No article found" in a or "About" in a) and await pg.is_hidden("#panel"), f"another area around the spot can be picked, and nothing else opens: {a[:120]!r}")
            await pg.select_option("#aboutBox [data-lang]", "en") if await pg.locator("#aboutBox [data-lang]").count() else await pg.evaluate("localStorage.setItem('bm.lang', '\"en\"')")
            check(not any("village--" in f or "taluk" in f or "panchayat--" in f for f in files), f"none of India's detailed border files is opened for a place in Japan: {sorted({f.split('/')[-1].split('?')[0] for f in files})}")
            check("Wind 31 km/h from the south-west, gusts 55 km/h" in t and "aves" not in t, "a strong wind is mentioned")
            s = await spot("sea", "9.95,76.10", 9, None); await pg.wait_for_timeout(1500); s = await sheet()
            check("Waves about 1.2 m, one every 6 s · wind 31 km/h" in s and "water 28 °C · not for navigation" in s and "sea" in s.split("\n")[0].lower(), f"at sea: waves, wind and water: {s[:420]!r}")
            # ---- near this spot: places with an article
            await pg.evaluate("localStorage.setItem('bm.lang', '\"en\"')"); await spot("near", "35.05,135.75")
            await pg.click("[data-act=near]"); n = await sheet("#panel"); check("around Kyoto" in n, f"Nearby around the tapped spot: {n[:120]!r}")
            await pg.click("[data-cat=famous]"); await pg.wait_for_selector("[data-near]", timeout=8000); await pg.wait_for_timeout(1200); r = await pg.locator("[data-near]").all_inner_texts(); await pg.screenshot(path=OUT / "world_famous.png")
            check(len(r) == 3 and any("Kinkaku-ji" in x and "Zen Buddhist temple" in x for x in r) and any("<b>Odd & title</b>" in x for x in r), f"famous places, nearest first, text shown as text: {r}")
            await pg.click("[data-near]:has-text('Nijō')"); await pg.wait_for_timeout(1500); t = await sheet(); check(t.startswith("Nijō Castle") and "Castle in Kyoto" in t, f"one of them opens: {t[:100]!r}")
            # ---- landmarks from the search
            await pg.goto(url("find", "map=4/30/60")); await pg.wait_for_timeout(2500)
            r = await find("eiffel"); check(r[0].startswith("Eiffel Tower") and "Tower" in r[0] and "France" in r[0], f"search eiffel: {r[:2]}")
            r = await find("एफ़िल"); check("Eiffel Tower" in r[0], f"and in Hindi: {r[:1]}")
            await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("#aboutBox .wiki", timeout=20000); await pg.wait_for_timeout(1800); t = await sheet(); await pg.screenshot(path=OUT / "world_eiffel.png")
            check(t.startswith("Eiffel Tower") and "UNESCO World Heritage Site" in t and "330 m" in t and "Stephen Sauvestre" in t and "59,00,000" in t and "1889" in t, f"a landmark's card: {t[:500]!r}")
            check(0 < t.find("wrought-iron") < t.find("Tap for its capital"), "the article comes before the borders for a landmark")
            r = await find("himalaya"); check("Himalaya" in r[0] and "Natural region" in r[0], f"seas, deserts and mountain ranges: {r[:2]}")
            r = await find("mount everest"); check("China / Nepal" in r[0], f"a mountain in two countries: {r[:1]}")
            # ---- one result for one place
            r = await find("berlin"); check(sum(x.startswith("Berlin") and "Germany" in x and "Airport" not in x and "Haupt" not in x for x in r) == 1, f"Berlin once, not as state, district and town: {r[:5]}")
            r = await find("springfield"); check(len([x for x in r if x.startswith("SpringfieldCity")]) == 2 and any("Illinois" in x for x in r), f"two Springfields with their states: {r[:4]}")
            r = await find("kolar"); check("Karnataka" in r[0], f"India's places keep their rank: {r[:2]}")
            r = await find("спрингфилд"); check(len(r) == 1 and "Спрингфилд (Springfield)City" in r[0] and "Illinois" in r[0], f"the other names of a city whose dot became a town: {r[:3]}")
            shards = "".join(gzip.decompress(p.read_bytes()).decode() for p in (ROOT / "web/search").glob("si*.json")); check("si pu lin" not in shards, "no Chinese syllables among the names")
            for q in ("WC1E 6BT", "wc1e", "wc1"):
                r = await find(q); check(len(r) == 1 and r[0].startswith("WC1Postcode area") and "London West Central" in r[0], f"a postcode in the search: {q} → {r[:2]}")
            r = await find("1012 ab"); check(len(r) == 1 and "Netherlands" in r[0], f"a Dutch postcode: {r[:2]}")
            r = await find("京都1区"); check("Kyoto 1st district" in r[0], f"a constituency by its own name: {r[:1]}")
            # ---- an area opened from the search has its article too
            await find("kyoto, japan"); await pg.click("#results li:has(.tag:text('City')):has-text('Japan')"); await pg.wait_for_selector("#aboutBox .wiki", timeout=20000); await pg.wait_for_timeout(800); t = await sheet(); await pg.screenshot(path=OUT / "world_town.png")
            check(t.startswith("Kyoto") and "City in Kyōto Prefecture, Kinki, Japan" in t and "capital city" in t and "light rain" in t, f"a town from the search: {t[:220]!r}")
            check((await pg.evaluate("location.hash")).count("sel=town--asia-e") == 1, "with a link")
            # ---- constituencies, wards, postcode areas
            t = await spot("london", "51.533,-0.123", 12, None); await pg.screenshot(path=OUT / "world_london.png")
            check("UK Parliament constituency" in t and "Holborn and St Pancras" in t and "Council ward" in t and "King's Cross" in t and "Camden" in t, f"London: {t[:420]!r}")
            check("Local authority\nCamden\nIn Greater London" in t and "Nation\nEngland" in t and t.split("\n")[1] == "Local authority in Greater London, England, United Kingdom", f"the larger region, what each is called there, and today's states: {t[:300]!r}")
            check("Police force area\nMetropolitan Police" in t, "the police force")
            check("Postcode district\nWC1" in t and "London West Central: Bloomsbury" in t and "border approximate" in t, "the first part of its postcode")
            check(await pg.locator("#sheet .row:has-text('UK Parliament constituency') .dl").count() == 0, "no download button where there is no file")
            t = await spot("cape", "-33.935,18.415", 12, None); check("Municipal ward\nCity of Cape Town Ward 77" in t, f"a ward in South Africa: {t[:200]!r}")
            t = await spot("syd", "-33.865,151.21", 12, None); check("State electoral division\nSydney" in t and "Federal electoral division\nSydney" in t and "2000" in t, f"Sydney: {t[:300]!r}")
            t = await spot("il", "39.80,-89.65", 11, None)
            check("Illinois 13th District" in t and "Congressional district" in t and "State House District 95" in t and "State Senate District 48" in t and "62701" in t and "Springfield" in t.split("\n")[0], f"Springfield, Illinois: {t[:520]!r}")
            check("School district\nSpringfield School District 186" in t, "the school district")
            t = await spot("chatham", "39.65,-89.80", 11, None); check("School district\nChatham Elementary District\n" in t and "Chatham High School District" in t and "Elementary schools" in t, f"a district for the elementary and one for the high schools: {t[:420]!r}")
            t = await spot("il2", "39.80,-89.65", 11, None)
            check("°F" in t and "Locality\nCapital Township" in t, "degrees Fahrenheit in the USA; the city of today before an old township")
            t = await spot("koeln", "50.935,6.97", 12); check("Deutz" in t.split("\n")[0] and "Cologne Köln" in t and "Rural district\nRheinkreis" in t, f"a municipality, the city and the county around it, a row each: {t[:260]!r}")
            check(await pg.locator('#sheet a[href="https://e-justice.europa.eu/topics/registers-business-insolvency-land/land-registers-eu-countries/de_en"]').count() == 1, "a link to the land register in the EU")
            check("Köln I" in t and "50679" in t and "Postcode area (PLZ)" in t and "Köln ist mit" in t, "constituency, postcode area, and the German article when there is no English one")
            await pg.goto(url("pc", "map=6/51/0")); await pg.wait_for_timeout(2500); await find("holborn and"); await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("#aboutBox .wiki", timeout=20000); t = await sheet()
            check("Parliament constituency in United Kingdom" in t and "is a parliamentary constituency" in t, f"a constituency from the search, its article found by name: {t[:260]!r}")
            # ---- one row for one area; the country of a coast that the coarse outlines miss; territories; today's names
            t = await spot("kl", "3.15,101.70", 11, None); check("Federal Territory\nKuala Lumpur" in t and "District\nKuala Lumpur" not in t and "Country\nMalaysia" in t, f"Kuala Lumpur is a state and its only district: {t[:260]!r}")
            t = await spot("paris", "48.86,2.31", 11, None); check("Commune\nParis" in t and "Metropolitan department\nParis\nIn Île-de-France" in t and "Commune in Île-de-France, France" in t and "Department\nParis" not in t, f"Paris: {t[:330]!r}")
            t = await spot("lagos", "6.4541,3.3947", 11, None); check("\nLagos\n" in t and "Country\nNigeria" in t and "Local government area\nLagos Island" in t, f"the nearest country and state on an island that their outlines miss: {t[:300]!r}")
            t = await spot("noumea", "-22.27,166.45", 11, None); check("Territory\nNew Caledonia\nOf France" in t, f"a territory: {t[:260]!r}")
            t = await spot("nepal", "27.70,85.32", 11, None); check("Province\nBagmati Province बागमती प्रदेश" in t and "As drawn for 2006" in t, f"Nepal's provinces of today: {t[:330]!r}")
            await pg.goto(url("names", "map=4/30/60")); await pg.wait_for_timeout(2500)
            r = await find("turkey"); check("Türkiye" in r[0] and "Country" in r[0], f"a country by its older name: {r[:2]}")
            paris = [r for r in json.loads(gzip.decompress((ROOT / "build/world/rows.json.gz").read_bytes())) if r["l"] == "town" and r["n"] == "Paris"]; check([r["p"] for r in paris] == ["France"], f"towns of France, not of Clipperton Island: {paris}")
            r = await find("brazil"); check(not any("Brazilian Island" in x for x in r), f"no disputed islets among the countries: {r[:3]}")
            await find("tokyo"); await pg.click("#results li:has(.tag:text('State'))"); await pg.wait_for_selector("#aboutBox .wiki", timeout=20000); await pg.wait_for_timeout(1500); t = await sheet(); c = [float(x) for x in re.search(r"map=([\d.]+)/([\d.-]+)/([\d.-]+)", await pg.evaluate("location.hash")).groups()]
            check("most populous city of Japan. Its islands" in t and c[0] > 7 and abs(c[2] - 139.4) < 0.7 and abs(c[1] - 35.6) < 0.7, f"Tokyo from the search, without its islands 1,000 km away: {c} {t[:200]!r}")
            # ---- a country's card
            await pg.goto(url("jp", "map=4/36/138")); await pg.wait_for_timeout(2500); await find("japan"); await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("#factBox .row", timeout=20000); await pg.evaluate("document.querySelector('#aboutBox').scrollIntoView()"); await pg.wait_for_selector("#aboutBox .wiki", timeout=15000); await pg.wait_for_timeout(1500); t = await sheet()
            await pg.evaluate("document.querySelector('#grip').click()"); await pg.evaluate("document.querySelector('#factBox').scrollIntoView()"); await pg.wait_for_timeout(400); await pg.screenshot(path=OUT / "world_country.png")
            for want in ("In Tokyo now", "Drives on the left", "Naruhito", "National Diet", "Mount Fuji 3,776 m", "Life expectancy", "$46,100", ".jp", "26 sites", "Kimigayo", "January 2026", "3 h 30 min ahead of you", "100 volts", "Plug types A (two flat pins), B (", "Japan is an island country", "Coming of Age Day", "Foundation <b>Day</b>",
                         "Rules for Indian citizens", "Safety, papers and local laws", "last changed on 12 Dec 2026", "JP, JPN", "123 million", "Estimate for 2024", "10 JPY = 5.75 INR", "1 INR = 1.74 JPY · mid-market rate of 1 Jan", "japan.go.jp"):
                check(want in t, f"Japan's card: {want}")
            check("Long Past Day" not in t and "Fifth" not in t, "only the next four holidays")
            w = await pg.locator("#factBox .week li").all_inner_texts(); check(len(w) == 6 and w[0].split() == ["Sat", "☀️", "10°", "2°", "0%"] and "-4°" in w[4], f"the next six days in Tokyo: {w}")
            check("In 2001" not in t and await pg.locator("#aboutBox [data-about]").count() == 0 and await pg.locator("#aboutBox [data-lang]").count() == 1, "the article of a country: text and languages, its facts are in the card already")
            # ---- famous places: of a country, a state, a district of India
            await pg.goto(url("fr", "map=5/47/2")); await pg.wait_for_timeout(2500); await find("france"); await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("#sightBox button", timeout=20000); t = await sheet("#sightBox")
            check("Famous places in France" in t and t.find("Eiffel Tower") < t.find("Louvre Museum"), f"the best-known places of a country: {t!r}")
            await pg.screenshot(path=OUT / "world_sights.png"); await pg.click("#sightBox button:has-text('Louvre')"); await pg.wait_for_function("document.querySelector('#sheet .sh-title')?.textContent.includes('Louvre')", timeout=10000); check("poi=spot:" in await pg.evaluate("location.hash"), "one of them opens")
            for q, pick, want in (("karnataka", "State", "Kolaramma Temple"), ("kolar", "District", "Kolaramma Temple"), ("paris", "State", "Eiffel Tower")):
                await pg.goto(url("s" + q, "map=6/14/77")); await pg.wait_for_timeout(2500); await find(q); await pg.click(f"#results li:has(.tag:text('{pick}'))"); await pg.wait_for_selector("#sightBox button", timeout=20000)
                t = await sheet("#sightBox"); check(want in t and ("Jog Falls" in t) == (q == "karnataka"), f"famous places of {q}: {t[:200]!r}")
            await pg.goto(url("ind", "map=4/22/79")); await pg.wait_for_timeout(2500); await find("india"); await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("#factBox .row", timeout=20000); t = await sheet()
            check("Lok Sabha: 543 seats" in t and "112 all emergencies" in t and "230 or 240 volts" in t and "C (two thin round pins), D (three round pins), M (" in t and "28 states and 8 union territories" in t, "India's card")
            # ---- the chip: taluks and villages are India's, towns are the others'
            for at, want in (("5.6/13.2/77.6", "zoom in for taluk / tehsil borders"), ("7.5/13.2/77.6", "zoom in for gram panchayat borders"), ("6/36/138", "zoom in for town borders")):
                await pg.goto(url("chip" + at[:3], "map=" + at)); await pg.wait_for_timeout(4000); h = await pg.inner_text("#hint"); check(want in h, f"the chip at {at}: {h!r}")
            # ---- India's places have articles too
            t = await spot("kolar", "13.137,78.13"); check("Kolar" in t.split("\n")[0], f"Kolar: {t[:60]!r}")
            # ---- the Layers panel groups overlays by country
            await pg.click("#sheetClose"); await pg.click("#layersBtn"); t = await sheet("#panel"); await pg.screenshot(path=OUT / "world_layers.png")
            check("Overlays: Worldwide" in t and "Overlays: India and other countries" in t and "Town or municipality (outside India)" in t, "overlays by country")
            # ---- switched off: nobody outside is asked
            await pg.click("#menuBtn"); await pg.screenshot(path=OUT / "world_menu.png"); await pg.uncheck("[data-look]"); CALLS.clear()
            await spot("off", "35.05,135.75", 11, None); await pg.wait_for_timeout(1500)
            check(not CALLS and await pg.locator("#aboutBox").count() == 0 and "Local time" not in await sheet(), f"switched off in the menu: no article, no weather, no requests: {CALLS}")
            await pg.evaluate("localStorage.setItem('bm.about', 'true')")
            check(not errors, f"no page errors: {errors[:3]}")
            # ---- services that ask for a pause, and no connection
            pg2 = await ctx.new_page(); pg2.on("pageerror", lambda e: errors.append(str(e))); await routes(pg2); await outside(pg2, broken=True); CALLS.clear(); pg = pg2
            await pg.goto(url("busy", "map=11/35.05/135.75&at=35.05,135.75")); await pg.wait_for_selector("#sheet .rows .row", timeout=20000); await pg.evaluate("document.querySelector('#aboutBox').scrollIntoView()"); await pg.wait_for_function("document.querySelector('#aboutBox')?.textContent.includes('No article found')", timeout=15000)
            wm = [c for c in CALLS if "wiki" in c[0]]
            check(len(wm) <= 3 and "Local time" not in await sheet(), f"when Wikipedia asks for a pause, the app stops asking ({len(wm)} requests) and the card stays usable")
            check(not errors, f"no page errors: {errors[:3]}")
            # ---- a wide screen
            wide = await b.new_context(viewport={"width": 1280, "height": 800}, color_scheme="dark"); pg = await wide.new_page(); pg.on("pageerror", lambda e: errors.append(str(e))); await routes(pg); await outside(pg)
            await spot("wide", "35.05,135.75", 11); await pg.screenshot(path=OUT / "world_wide.png"); check(not errors, f"no page errors on a wide screen: {errors[:3]}")
            await b.close()
    finally:
        srv.terminate()
    print(f"\n{len(A.FAIL)} failed" if A.FAIL else "\nall passed"); sys.exit(bool(A.FAIL))

if __name__ == "__main__":
    asyncio.run(main())
