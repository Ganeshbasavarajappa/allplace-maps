"""Browser test of search, places, nearby, live location, countries, roads and the road check (setup: tests/test_app.py,
then `python pipeline/spots.py build` with the samples of tests/make_places_sample.py).  run: python tests/test_places.py"""
import asyncio, json, re, subprocess, sys, time
from urllib.parse import parse_qs, urlparse
from playwright.async_api import async_playwright
import test_app as A
from test_app import ROOT, OUT, check, pixels, routes

PORT = A.PORT = 8798


async def main():
    OUT.mkdir(exist_ok=True)
    for cmd in (["spots.py", "merge"], ["search_index.py", "web/search"], ["pack.py", "web"]):
        subprocess.run([sys.executable, f"pipeline/{cmd[0]}", *cmd[1:]], check=True, cwd=ROOT)
    srv = subprocess.Popen([sys.executable, str(ROOT / "pipeline/serve.py"), str(PORT)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
            ctx = await b.new_context(viewport={"width": 400, "height": 860}, geolocation={"latitude": 13.30, "longitude": 77.50, "accuracy": 40}, permissions=["geolocation"])
            pg = await ctx.new_page(); errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await routes(pg)
            url = lambda tag, h: f"http://localhost:{PORT}/?r={tag}#{h}"
            text = lambda sel="#sheetBody": pg.inner_text(sel)

            async def find(q):
                await pg.fill("#q", ""); await pg.fill("#q", q); await pg.wait_for_selector("#results li[data-i='0']", timeout=10000); await pg.wait_for_timeout(900)
                return [x.replace("\n", " ") for x in (await pg.locator("#results li").all_inner_texts())]

            # search
            await pg.goto(url("s", "map=5/20/78")); await pg.wait_for_timeout(3000)
            for q, want in (("sabarimala", "Sabarimala"), ("shabarimala", "Shabarimala"), ("ശബരിമല", "ശബരിമല"), ("serbia", "Serbia"), ("srbija", "Srbija"), ("usa", "USA"), ("belgrade", "Belgrade"), ("everest", "Everest"), ("jog falls", "Jog Falls")):
                r = await find(q)
                check(r[0].startswith(want) or want.lower() in r[0].lower(), f"search {q}: first is {r[0]!r}")
            r = await find("serbia")
            check(len(r) <= 13, f"Serbia isn't buried under sound-alikes: {len(r)} rows")
            # streets and addresses: asked only when the person wants it, one service after the other
            asked, state, when = [], {"photon": 200, "slow": 0}, []
            async def address(r):
                u = urlparse(r.request.url); q = {k: v[0] for k, v in parse_qs(u.query).items()}; asked.append((u.netloc, q)); when.append(time.monotonic())
                photon = lambda props, lng, lat: {"type": "Feature", "properties": props, "geometry": {"type": "Point", "coordinates": [lng, lat]}}
                body = {"features": [photon({"osm_key": "building", "osm_value": "yes", "housenumber": "221b", "street": "Baker Street", "city": "London", "state": "England", "country": "United Kingdom", "countrycode": "GB"}, -0.1586, 51.5238),
                                     photon({"osm_key": "highway", "osm_value": "secondary", "name": "Baker <b>Street</b>", "city": "London", "state": "England", "country": "United Kingdom", "countrycode": "GB"}, -0.157, 51.522),
                                     photon({"osm_key": "highway", "osm_value": "secondary", "name": "Baker <b>Street</b>", "city": "London", "state": "England", "country": "United Kingdom", "countrycode": "GB"}, -0.156, 51.520),
                                     photon({"osm_key": "building", "osm_value": "yes", "housenumber": "5", "street": "Hauptstraße", "city": "Köln", "country": "Germany", "countrycode": "DE"}, 6.95, 50.93),
                                     photon({"osm_key": "highway", "osm_value": "primary", "name": "Skardu Road", "city": "Skardu", "state": "Gilgit-Baltistan", "country": "Pakistan", "countrycode": "PK"}, 75.55, 35.30)]} if u.netloc.startswith("photon") else \
                    [{"lat": "51.5033", "lon": "-0.1276", "name": "", "category": "place", "type": "house", "display_name": "10, Downing Street, London", "address": {"house_number": "10", "road": "Downing Street", "city": "London", "state": "England", "country": "United Kingdom", "country_code": "gb"}}]
                if q.get("q", "").startswith("mavalli"): body = {"features": [photon({"osm_key": "amenity", "osm_value": "restaurant", "name": "Mavalli Tiffin Rooms", "housenumber": "14", "street": "Lalbagh Road", "city": "Bengaluru", "country": "India", "countrycode": "IN"}, 77.5855225, 12.9551683)]}
                if q.get("q", "").startswith("state bank"): body = {"features": [photon({"osm_key": "amenity", "osm_value": "bank", "name": "State Bank of India", "city": "Bengaluru", "country": "India", "countrycode": "IN"}, 77.60, 12.97)]} if u.netloc.startswith("photon") else \
                    [{"osm_type": "node", "osm_id": i, "lat": str(la), "lon": "77.60", "category": "amenity", "type": kind, "name": "State Bank of India", "namedetails": {}, "address": {"country_code": "in"}, "extratags": {"opening_hours": "24/7", "phone": "1800 11 2211"}} for i, la, kind in ((1, 12.97, "atm"), (2, 12.972, "bank"))]
                if u.path == "/reverse" and q["lat"].startswith("12.97"): body = {"osm_type": "node", "osm_id": 1, "lat": "12.97", "lon": "77.60", "category": "amenity", "type": "atm", "name": "State Bank of India", "extratags": {"opening_hours": "24/7"}}
                elif u.path == "/reverse":   # as the service answers, January 2027
                    body = {"osm_type": "node", "osm_id": 429833271, "lat": "12.9551683", "lon": "77.5855225", "category": "amenity", "type": "restaurant", "name": "Mavalli Tiffin Rooms", "namedetails": {"name": "Mavalli Tiffin Rooms"},
                            "address": {"amenity": "Mavalli Tiffin Rooms", "house_number": "14", "road": "Lalbagh Road", "suburb": "Shanti Nagar", "city": "Bengaluru", "postcode": "560027", "country": "India", "country_code": "in"},
                            "extratags": {"level": "0;1", "phone": "+918022220022", "website": "https://www.mavallitiffinrooms.com/", "wheelchair": "no", "opening_hours": "Tu-Su 06:30-11:00, 12:30-21:00", "cuisine": "south_indian", "email": "x@y.z\"><img src=x onerror=alert(1)>"}}
                code = state["photon"] if u.netloc.startswith("photon") else 200
                await asyncio.sleep(state["slow"])
                await r.fulfill(status=code, headers={"access-control-allow-origin": "*", "content-type": "application/json"}, body=json.dumps(body))
            await pg.route(re.compile(r"https://(photon\.komoot\.io|nominatim\.openstreetmap\.org)/"), address)
            r = await find("221b baker street"); check(not asked and "No matches" in r[0] and r[-1].startswith("Search streets and addresses"), f"no address service is asked while typing: {asked} {r}")
            r = await find("kolar"); check(r[-1].startswith("Search streets and addresses") and not asked, "the row for addresses comes after the places")
            await find("221b baker street"); await pg.click("#results li.more"); await pg.wait_for_selector("#results .tag", timeout=10000); r = [x.replace("\n", " ") for x in await pg.locator("#results li").all_inner_texts()]; await pg.screenshot(path=OUT / "address.png")
            check(len(asked) == 1 and asked[0][1]["q"] == "221b baker street" and r[0] == "221b Baker StreetAddress London, England, United Kingdom" and r[1] == "Baker <b>Street</b>Street London, England, United Kingdom" and r[2].startswith("Hauptstraße 5Address"), f"addresses as they are written there, each street once: {asked} {r}")
            check(r[3] == "Skardu RoadStreet Skardu, India" and "OpenStreetMap" in r[4], f"inside India's outline a street is in India: {r[3:]}")
            await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("#sheet .rows .row", timeout=20000); t = await text(); check(t.startswith("221b Baker Street") and "Address" in t and "United Kingdom" in t, f"an address opens with the borders around it: {t[:200]!r}")
            await pg.evaluate("document.querySelector('#sheetClose').click()"); state["photon"] = 503
            await pg.fill("#q", "10 downing street"); await pg.wait_for_timeout(900); await pg.press("#q", "Enter"); await pg.wait_for_selector("#results .tag", timeout=15000); r = [x.replace("\n", " ") for x in await pg.locator("#results li").all_inner_texts()]
            check([a[0] for a in asked[1:]] == ["photon.komoot.io", "nominatim.openstreetmap.org"] and r[0] == "10 Downing StreetAddress London, England, United Kingdom", f"Enter asks when there is no place of that name, and the second service steps in: {asked[1:]} {r}")
            await pg.click("#clearQ"); state["photon"], n = 200, len(asked)
            await pg.fill("#q", "10 downing street sw1"); await pg.wait_for_timeout(900)
            for _ in range(3): await pg.press("#q", "Enter")
            await pg.wait_for_selector("#results .tag", timeout=15000); await pg.fill("#q", "12 downing street sw1"); await pg.wait_for_timeout(600); await pg.press("#q", "Enter"); await pg.wait_for_selector("#results .tag", timeout=15000)
            check([a[1]["q"][:2] for a in asked[n:]] == ["10", "12"], f"the same question is asked once: {asked[n:]}")
            check(min(b - a for a, b in zip(when, when[1:])) > 1, f"requests are a second apart: {[round(b - a, 1) for a, b in zip(when, when[1:])]}")
            await pg.press("#q", "ArrowDown"); check("OpenStreetMap" in await pg.locator("#results li").last.inner_text(), "the source stays below the list")
            state["slow"] = 2; await pg.fill("#q", "14 downing street sw1"); await pg.wait_for_timeout(600); await pg.click("#results li.more"); await pg.wait_for_timeout(300); await pg.press("#q", "ArrowDown"); check("Searching streets" in await pg.inner_text("#results"), "the old list does not come back while it searches")
            await pg.mouse.click(200, 400); await pg.wait_for_timeout(3600); check(await pg.locator("#results").is_hidden() and asked[-1][1]["q"].startswith("14"), "whoever goes on with the map is left alone when the answer comes")
            await pg.evaluate("document.querySelector('#sheetClose').click()"); await pg.fill("#q", "16 downing street sw1"); await pg.wait_for_timeout(600); await pg.click("#results li.more"); await pg.wait_for_timeout(300); await pg.press("#q", "Escape"); await pg.wait_for_timeout(3600)
            check(await pg.locator("#results").is_hidden() and asked[-1][1]["q"].startswith("16"), "Escape stops waiting for an address"); state["slow"] = 0   # Escape also empties the box
            # opening hours, phone and website of a restaurant: from OpenStreetMap, on a press
            await find("mavalli tiffin rooms"); await pg.click("#results li.more"); await pg.wait_for_selector("#results .tag", timeout=10000); await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("#moreBox [data-act=more]", timeout=20000); n = len(asked)
            await pg.wait_for_timeout(800); check(len(asked) == n, "nothing is asked before the press"); await pg.click("[data-act=more]"); await pg.wait_for_selector("#moreBox .row", timeout=15000); m = await pg.inner_text("#moreBox"); await pg.screenshot(path=OUT / "more.png")
            check("Opening hours\nTue–Sun 06:30–11:00, 12:30–21:00" in m and "Phone\n+918022220022" in m and "mavallitiffinrooms.com" in m and "14 Lalbagh Road, Shanti Nagar, Bengaluru 560027\nFloor 0, 1" in m and "South Indian" in m and "Not step-free" in m and "onerror" not in m, f"what OpenStreetMap knows about a restaurant: {m!r}")
            check(await pg.locator('#moreBox a[href="tel:+918022220022"]').count() == 1 and await pg.locator('#moreBox a[href="https://www.openstreetmap.org/node/429833271"]').count() == 1 and len(asked) == n + 1 and asked[-1][1].get("layer") == "poi", "the phone number can be called, the entry corrected, and it took one request")
            when_ = "(v, z, t) => TAGS.open(v, z, new Date(t))"; opens = lambda v, t: pg.evaluate(f"([v, t]) => ({when_})(v, 'Asia/Kolkata', t)", [v, t])   # 5 January 2027 is a Tuesday
            await find("state bank of india mg road"); await pg.click("#results li.more"); await pg.wait_for_selector("#results .tag", timeout=10000); await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("#moreBox [data-act=more]", timeout=20000); await pg.click("[data-act=more]"); await pg.wait_for_selector("#moreBox .note", timeout=15000); m = await pg.inner_text("#moreBox")
            check("no opening hours or phone number of this place yet" in m and "24" not in m, f"never the hours of the cash machine beside it or of another branch: {m!r}")
            got = [await opens(*x) for x in (("Mo-Su 10:00-18:00; Nov 1-Mar 31 off", "2027-01-05T06:00:00Z"), ("Mo-Su 10:00-18:00; Dec 25, Jan 26 off", "2027-01-05T06:00:00Z"), ("Mo-Su 10:00-18:00; SH off", "2027-01-05T06:00:00Z"), ("Mo-Su 00:00-24:00", "2027-01-05T06:00:00Z"), ("Mo-Fr 00:00-24:00", "2027-01-08T06:00:00Z"), ("Apr-Oct Mo-Su 10:00-18:00", "2027-01-05T06:00:00Z"))]
            check(got == [{"open": False, "from": ""}, {"open": True, "till": "18:00"}, None, {"open": True}, {"open": True, "till": "00:00"}, None], f"closed in winter, on a date, all day; no answer where it is not clear: {got}")
            got = await pg.evaluate("""[['+44 (0)20 7323 8299'], ['080 2222 0022 / 23'], ['+1 212 555 0100 ext. 14'], ['*100#'], ['1-800-FLOWERS']].map(([p]) => TAGS.rows({ phone: p })[0].url)""")
            check(got == ["tel:+442073238299", "tel:08022220022", "tel:+12125550100", "", ""], f"only numbers that can be dialled become links: {got}")
            got = await pg.evaluate("""['Republic Day', '', undefined].map(h => { const r = TAGS.rows({ opening_hours: 'Mo-Su 00:00-24:00; PH off' }, '', 'Asia/Kolkata', h)[0]; return [r.v, r.small]; })""")
            check(got[0][0].startswith("Mon–Sun") and "today is a public holiday (Republic Day), hours may differ" in got[0][0] and got[1][0] == "Open now" and got[2][0].startswith("Mon–Sun"), f"no promise on a public holiday, nor where the holidays are not known: {got}")
            got = [await opens(*x) for x in (("Tu-Su 06:30-11:00, 12:30-21:00", "2027-01-05T03:00:00Z"), ("Tu-Su 06:30-11:00, 12:30-21:00", "2027-01-05T06:00:00Z"), ("Tu-Su 06:30-11:00", "2027-01-04T03:00:00Z"), ("Mo-Su 18:00-02:00; PH off", "2027-01-04T20:00:00Z"), ("24/7", "2027-01-04T20:00:00Z"), ("Mo-Fr 08:00-17:00, Sa 08:00-12:00", "2027-01-04T03:00:00Z"))]
            check(got == [{"open": True, "till": "11:00"}, {"open": False, "from": "12:30"}, {"open": False, "from": ""}, {"open": True, "till": "02:00"}, {"open": True}, None], f"open or closed at a given time: {got}")
            await find("sabarimala"); await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("#planBox .tips", timeout=20000)
            await pg.wait_for_timeout(2500); t = await text()
            check(t.startswith("Sabarimala") and "Temple" in t and "Virtual-Q" in t and "How to get there" in t, f"Sabarimala's card: {t[:260]!r}")
            check(await pg.locator('#planBox a[href="https://sabarimalaonline.org/"]').count() == 1, "with a link to the official booking site")
            check("poi=spot:" in await pg.evaluate("location.hash"), "a place has a link")
            await pg.screenshot(path=OUT / "sabarimala.png")
            # country facts, neighbours
            await find("serbia"); await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("#ctryBox .row", timeout=20000); await pg.wait_for_timeout(1500)
            t = await text()
            check("Belgrade" in t and "Serbian" in t and "Neighbours" in t and "Hungary" in t and "&amp;" not in t, f"Serbia's facts: {t[:300]!r}")
            await pg.screenshot(path=OUT / "serbia.png")
            await pg.click(".nbs button:has-text('Hungary')"); await pg.wait_for_function("document.querySelector('#sheet .sh-title')?.textContent.includes('Hungary') && document.querySelector('#ctryBox')?.textContent.includes('Budapest')", timeout=15000)
            check(True, "a neighbour opens its own facts")
            await pg.click("[data-act=countries]"); await pg.wait_for_selector("#cList li"); await pg.screenshot(path=OUT / "countries.png")
            check(await pg.locator("#cList li").count() == 249, "the list has every country and territory")
            await pg.fill("#cFind", "paris"); check(await pg.locator("#cList li").count() == 1 and "France" in await text("#cList"), "found by capital")
            for kind in ("capital", "flag", "region"):
                await pg.evaluate("document.querySelector('#sheetClose').click()")
                await pg.click("#menuBtn") if await pg.is_hidden("#panel") or "Everyplace" not in await text("#panel") else None
                await pg.click("[data-tool=countries]"); await pg.click(f"[data-quiz={kind}]")
                for i in range(10):
                    check(await pg.locator("[data-ans]").count() == 4, f"{kind} question {i + 1} has four different answers") if i == 0 else None
                    await pg.locator("[data-ans]").first.click()
                    if i == 0 and kind == "capital": await pg.screenshot(path=OUT / "quiz.png")
                    await pg.click("#qNote .primary")
                check("out of 10" in await text("#panel"), f"the {kind} quiz ends with a score")
                await pg.click("#panel [data-quiz=list]"); await pg.click("#panel [data-close]")
            # places of an area: the map views
            await pg.goto(url("v", "map=12.5/13.14/78.108")); await pg.wait_for_timeout(2500)
            await pg.click("#layersBtn"); 
            for v in ("water", "hike", "sights"): await pg.check(f'[data-view="{v}"]')
            await pg.click("#layersBtn"); await pg.wait_for_timeout(3000); await pg.screenshot(path=OUT / "spots.png")
            check(pixels(OUT / "spots.png", (3, 105, 161)) > 60 and pixels(OUT / "spots.png", (146, 64, 14)) > 60, "waterfalls and hills are drawn")
            await pg.mouse.click(200, 442); await pg.wait_for_selector("#planBox h3", timeout=15000); t = await text()
            check("Antaragange Falls" in t and "Permission and safety" in t and "Aranya Vihaara" in t, f"a tapped waterfall: {t[:200]!r}")
            await pg.wait_for_timeout(2500); t = await text(); await pg.screenshot(path=OUT / "falls.png")
            check("Nearest station" in t and "Nearest airport" in t and "Also near here" in t, f"how to get there: {t[t.find('How to'):][:260]!r}")
            await pg.click("#planBox .near button"); await pg.wait_for_timeout(2500)
            check("Antaragange Falls" != (await text("#sheet .sh-title")), f"a nearby place opens: {await text('#sheet .sh-title')!r}")
            await pg.click("#sheetClose"); await pg.goto(url("r", "map=12.5/13.14/78.108")); await pg.wait_for_timeout(4000)
            await pg.mouse.click(260, 463); await pg.wait_for_selector("#planBox h3", timeout=15000); t = await text(); await pg.screenshot(path=OUT / "river.png")
            check(t.startswith("Palar") and "River" in t and "On this river" in t and "Antaragange Falls" in t, f"a tapped river lists its waterfalls: {t[:220]!r}")
            await pg.click("#sheetClose")
            # roads: hidden, shown, bold
            await pg.goto(url("roads", "map=11/12.9720/77.594")); await pg.wait_for_timeout(3000); shots = {}
            for v in ("plain", "none", "big"):
                await pg.click("#layersBtn"); await pg.check(f"input[name=roads][value={v}]"); await pg.click("#layersBtn"); await pg.wait_for_timeout(2500)
                await pg.screenshot(path=OUT / f"roads_{v}.png"); shots[v] = await pg.evaluate("1") and (pixels(OUT / f"roads_{v}.png", (255, 255, 255), 6), pixels(OUT / f"roads_{v}.png", (234, 88, 12)))
            check(shots["none"][0] < shots["plain"][0] - 300 and shots["big"][1] > shots["none"][1] + 500, f"roads can be hidden, shown and bold: {shots}")
            await pg.click("#layersBtn"); await pg.check("input[name=roads][value=none]"); await pg.click("#layersBtn"); await pg.reload(); await pg.wait_for_timeout(3500)
            await pg.screenshot(path=OUT / "roads_kept.png"); check(abs(pixels(OUT / "roads_kept.png", (255, 255, 255), 6) - shots["none"][0]) < 200, "hidden roads stay hidden after a reload")
            # live location: dot, following, dragging, off
            await pg.goto(url("me", "map=9/13.0/77.9")); await pg.wait_for_timeout(2500)
            await pg.click("#locateBtn"); await pg.wait_for_selector(".me", timeout=8000); await pg.wait_for_timeout(2500)
            at = lambda: pg.evaluate("location.hash.match(/map=([^&]*)/)[1].split('/').map(Number)")
            m = await at(); y = (await pg.locator(".me").bounding_box())["y"]; await pg.screenshot(path=OUT / "me.png")
            check(abs(m[1] - 13.30) < 0.02 and abs(m[2] - 77.50) < 0.01 and m[0] >= 13.9 and 110 < y < 400, f"live location: the map goes there, with the dot above the card: {m} {y}")
            await ctx.set_geolocation({"latitude": 13.305, "longitude": 77.505, "accuracy": 20}); await pg.wait_for_timeout(2500)
            m = await at(); check(abs((await pg.locator(".me").bounding_box())["y"] - y) < 4 and m[2] > 77.504, f"and follows you as you move: {m}")
            await pg.click("#sheetClose"); await pg.mouse.move(200, 400); await pg.mouse.down(); await pg.mouse.move(80, 300, steps=6); await pg.mouse.up(); await pg.wait_for_timeout(1200)
            check(not await pg.evaluate("document.querySelector('#locateBtn').classList.contains('follow')"), "dragging the map stops the following")
            await ctx.set_geolocation({"latitude": 13.306, "longitude": 77.506, "accuracy": 20}); await pg.wait_for_timeout(1500); m2 = await at()
            check(m2 != m and abs(m2[2] - 77.506) > 0.001, "and the map stays where you put it")
            # nearby, from the live position
            await pg.click("#nearBtn"); await pg.click("[data-cat=hotel]"); await pg.wait_for_selector("[data-near]", timeout=20000); await pg.wait_for_timeout(1200); await pg.screenshot(path=OUT / "nearby.png")
            r = await pg.locator("[data-near]").all_inner_texts(); check(len(r) == 2 and any("Hotel Mayura" in x for x in r) and " m" in r[0], f"nearby hotels, nearest first: {r}")
            await pg.click("[data-cat=bus]"); await pg.wait_for_function("document.querySelector('#nearList')?.textContent.includes('Temple Road')"); check(True, "nearby bus stops")
            await pg.click("[data-near='0']"); await pg.wait_for_timeout(2000); t = await text(); check(t.startswith("Temple Road") and "Bus stop" in t and "Directions" in t, f"a bus stop's card: {t[:120]!r}")
            await pg.click("#nearBtn"); await pg.click("[data-cat=police]"); await pg.wait_for_function("document.querySelector('#nearList')?.textContent.includes('No police mapped')", timeout=20000); check(True, "nothing mapped: says so")
            await pg.click("#panel [data-close]"); r = await find("udupi"); check(any("Udupi Grand" in x and "Restaurant" in x for x in r), f"a restaurant by name: {r[:3]}")
            await pg.fill("#q", ""); await pg.keyboard.press("Escape")
            await pg.click("#locateBtn"); await pg.wait_for_timeout(900); check(await pg.evaluate("document.querySelector('#locateBtn').classList.contains('follow')"), "a press follows again")
            await find("belgrade"); await pg.click("#results li:has-text('City or town')"); await pg.wait_for_timeout(2500); await ctx.set_geolocation({"latitude": 13.307, "longitude": 77.507, "accuracy": 20}); await pg.wait_for_timeout(1500)
            m = await at(); check(abs(m[1] - 44.8) < 0.3 and (await text()).startswith("Belgrade"), f"a place you pick isn't dragged away by the live location: {m}")
            await pg.click("#locateBtn"); await pg.wait_for_timeout(900)
            await pg.click("#locateBtn"); await pg.wait_for_timeout(300); check(await pg.locator(".me").count() == 0, "and another switches it off")
            await pg.evaluate("navigator.geolocation.watchPosition = (ok, no) => { setTimeout(() => no({code: 1}), 100); return 1; }; navigator.geolocation.getCurrentPosition = () => {}")
            await pg.click("#locateBtn"); await pg.wait_for_timeout(500); check("blocked" in await text("#notice"), "blocked location: says how to allow it")
            await pg.click("#notice")
            # the road check on a route
            await pg.goto(url("dir", "map=10/13.07/78.03&from=13.1339,78.1287&to=13.001,77.9395")); await pg.wait_for_selector("#riskBox .warn", timeout=30000); t = await text("#riskBox")
            check("Unfinished bridge" in t and "from the start" in t, f"the route warns about an unfinished bridge: {t[:160]!r}"); await pg.screenshot(path=OUT / "risk.png")
            async def down(r): await r.abort()
            await pg.route("**/t/14/**", down); await pg.goto(url("dir2", "map=10/13.07/78.03&from=13.1339,78.1287&to=13.001,77.9395")); await pg.wait_for_selector("#riskBox .warn", timeout=30000)
            t = await text("#riskBox"); check("not checked" in t and "✓" not in t, f"no map data: says the road was not checked: {t[:60]!r}")
            await pg.unroute("**/t/14/**", down); await pg.click("[data-act=dir-check]"); await pg.wait_for_function("document.querySelector('#riskBox')?.textContent.includes('Unfinished bridge')", timeout=20000); check(True, "and can be tried again")
            await pg.click("#dClose"); await pg.click("#dirBtn"); await pg.fill("#dTo", "sabarimala"); await pg.wait_for_selector("#dList .tag"); await pg.press("#dTo", "Enter"); await pg.wait_for_function("location.hash.includes('to=')")
            check("to=9.43" in await pg.evaluate("location.hash"), "directions to Sabarimala")
            n = len(asked); await pg.fill("#dTo", "221b baker street"); await pg.wait_for_selector("#dList li.more", timeout=10000); check(len(asked) == n, "directions don't ask while typing either")
            await pg.click("#dList li.more"); await pg.wait_for_selector("#dList .tag", timeout=10000); await pg.screenshot(path=OUT / "address_to.png"); await pg.click("#dList li[data-i='0']"); await pg.wait_for_function("location.hash.includes('to=51.52')", timeout=10000)
            check((await pg.input_value("#dTo")).startswith("221b Baker Street"), f"directions to an address: {await pg.input_value('#dTo')!r}")
            state["slow"] = 2; await pg.click("#dTo"); await pg.fill("#dTo", "18 downing street"); await pg.click("#dList li.more"); await pg.wait_for_timeout(300); await pg.click("#dSwap"); await pg.wait_for_timeout(3600)
            check(await pg.locator("#dList").is_hidden() and asked[-1][1]["q"].startswith("18"), "after a swap an older address list doesn't come back"); state["slow"] = 0
            check(not errors, f"no page errors {errors[:3]}")
            await b.close()
    finally:
        srv.kill()
    print(f"\n{len(A.FAIL)} failed" if A.FAIL else "\nall passed"); sys.exit(1 if A.FAIL else 0)


if __name__ == "__main__":
    asyncio.run(main())
