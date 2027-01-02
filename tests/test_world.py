"""Browser test of everything outside India and of the "About" part of the card: towns, constituencies, postcode areas, landmarks,
articles and facts (Wikipedia, Wikidata), weather and local time (Open-Meteo), country cards. Those services are replaced by answers in
their real formats.

setup: tests/test_app.py's, then
  python tests/make_places_sample.py build/raw && python tests/make_world_sample.py build/raw
  WORLD_SAMPLE=1 OVERTURE_RELEASE=2026-12-16.0 python pipeline/spots.py build
  WORLD_SAMPLE=1 OVERTURE_RELEASE=2026-12-16.0 python pipeline/world.py build
run: python tests/test_world.py"""
import asyncio, gzip, io, json, math, re, subprocess, sys, time
from datetime import date, datetime, timedelta, timezone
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
        "P2048": [amount(312, "Q11573"), amount(330, "Q11573", rank="preferred")], "P84": [item("Q903")], "P571": [time_claim(1889)], "P1435": [item("Q904")], "P1174": [amount(5900000, year=2022)], "P1329": [text("+33 892 70 12 39")], "P968": [text("mailto:info@example.org")],
        "P6375": [{"mainsnak": {"snaktype": "value", "datavalue": {"value": {"text": "5 avenue Anatole-France, 75007 Paris", "language": "fr"}, "type": "monolingualtext"}}, "rank": "normal"}]}),
    "Q237": entity("Q237", {"en": "Vatican City"}, "sovereign city-state", {"en": "Vatican City"}, {"P1082": [amount(764, year=2023)]}),
    "Q17": entity("Q17", {"en": "Japan"}, "country in East Asia", {"en": "Japan", "ja": "日本"}, {"P1082": [amount(1, year=2001)]}),
    "Q1490": entity("Q1490", {"en": "Tokyo"}, "capital of Japan", {"en": "Tokyo"}, {}),
    "Q365": entity("Q365", {"en": "Cologne"}, "city in North Rhine-Westphalia, Germany", {"de": "Köln"}, {}),
    "Q1364354": entity("Q1364354", {"en": "Kolar district"}, "district of Karnataka, India", {"en": "Kolar district"}, {"P36": [item("Q905")]}),
    "Q901": entity("Q901", {"en": "Daisaku Kadokawa"}, "", {}, {}), "Q902": entity("Q902", {"mul": "Koji Matsui"}, "", {}, {}), "Q903": entity("Q903", {"en": "Stephen Sauvestre"}, "", {}, {}),
    "Q904": entity("Q904", {"en": "listed historical monument"}, "", {}, {}), "Q905": entity("Q905", {"en": "Kolar"}, "", {}, {}),
    "Q906": entity("Q906", {"en": "Naruhito"}, "", {}, {}), "Q907": entity("Q907", {"en": "A. Minister"}, "", {}, {}),
}
E["Q34600"]["sitelinks"]["enwikivoyage"] = {"site": "enwikivoyage", "title": "Kyoto"}; E["Q34600"]["claims"]["P373"] = [text('Kyoto "old" town')]
PAGES = {
    ("en", "Kyoto"): ("Kyoto (Japanese: 京都, Kyōto [kʲoꜜːto] ), officially Kyoto City (京都市, Kyōto-shi), is the capital city of Kyoto Prefecture in the Kansai region of Japan's largest and most populous island of Honshu. As of 2020, the city had a population of 1.46 million. The city is the cultural anchor of the substantially larger Greater Kyoto, a metropolitan statistical area. Kyoto is one of the oldest municipalities in Japan, having been chosen in 794 as the new seat of Japan's imperial court by Emperor Kanmu...", "Q34600", True),
    ("kn", "ಕ್ಯೋಟೋ"): ("ಕ್ಯೋಟೋ ಜಪಾನ್ ದೇಶದ ಒಂದು ನಗರ. ಇದು ಹಿಂದೆ ಜಪಾನಿನ ರಾಜಧಾನಿಯಾಗಿತ್ತು.", "Q34600", False),
    ("en", "Eiffel Tower"): ("The Eiffel Tower is a wrought-iron lattice tower on the Champ de Mars in Paris, France. It is named after the engineer Gustave Eiffel, whose company designed and built the tower from 1887 to 1889.", "Q243", True),
    ("en", "Vatican City"): ("Vatican City is a landlocked city-state, an enclave within Rome, Italy.", "Q237", False),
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
        if u.netloc == "nominatim.openstreetmap.org":
            one = lambda i, name, tags, kind="man_made/tower", at=(48.8583, 2.2945), **more: {"osm_type": "way", "osm_id": i, "lat": str(at[0]), "lon": str(at[1]), "category": kind.split("/")[0], "type": kind.split("/")[1], "boundingbox": [str(at[0] - 0.0005), str(at[0] + 0.0005), str(at[1] - 0.0005), str(at[1] + 0.0005)],
                "name": name, "namedetails": {"name": name, **more}, "address": {"road": "Avenue Gustave Eiffel", "house_number": "5", "city": "Paris", "postcode": "75007", "country_code": "fr"}, "extratags": tags}
            return await give([one(1, "Hotel Eiffel Tower", {"opening_hours": "24/7", "stars": "4"}, "tourism/hotel"), one(2, "Eiffel Tower", {"opening_hours": "24/7", "stars": "3"}, "tourism/hotel"), one(3, "Eiffel Tower", {"wikidata": "Q999", "rooms": "5", "stars": "2"}), one(4, "Eiffel Tower", {"opening_hours": "24/7", "rooms": "7", "stars": "1"}, at=(48.870, 2.2945)),
                               one(5013364, "Tour Eiffel", {"opening_hours": "24/7", "wikidata": "Q243", "contact:website": "https://www.toureiffel.paris/", "charge": "36.70 EUR", "fee": "yes", "contact:phone": "+33 892 70 12 39"}, **{"name:fr": "Tour Eiffel"})])
        if u.netloc == "power.larc.nasa.gov":   # Tokyo, as it answers
            year = lambda v: dict(zip("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC ANN".split(), v))
            return await give({"type": "Feature", "geometry": {"type": "Point", "coordinates": [139.75, 35.68, 38.67]}, "header": {"range": "25-year Meteorological and Solar Monthly & Annual Climatologies (January 2001 - December 2025)"}, "properties": {"parameter": {
                "ALLSKY_SFC_SW_DWN": year([2.8078, 3.3456, 4.1117, 4.8336, 5.1353, 4.5614, 4.777, 4.9999, 3.8798, 3.0718, 2.6189, 2.465, 3.8873]), "PRECTOTCORR_SUM": year([80.43, 74.54, 123.99, 135.34, 147.63, 185.04, 152.41, 134.31, 210.63, 246.25, 119.66, 83.42, 1693.66]),
                "T2M": year([4.66, 5.58, 8.8, 13.48, 18.22, 21.77, 25.54, 26.86, 23.61, 18.13, 12.72, 7.31, 15.61]), "T2M_RANGE": year([8.12, 8.65, 9.26, 9.37, 8.75, 7.5, 7.16, 7.37, 7.06, 7.33, 7.97, 8.08, 8.05])}}})
        if u.netloc == "commons.wikimedia.org":
            lat, lng = map(float, q["ggscoord"].split("|"))
            shot = lambda i, name, a, o, about="", by="<a href='//x.org/u'>Ann <b>Other</b></a>", licence="CC BY-SA 4.0", mime="image/jpeg": {"pageid": i, "ns": 6, "title": f"File:{name}", "coordinates": [{"lat": lat + a, "lon": lng + o}], "imageinfo": [{"mime": mime, "thumburl": f"https://thumb.wikimedia.org/wikipedia/commons/thumb/{i}.jpg?utm_source=commons.wikimedia.org",
                "thumbwidth": 320, "thumbheight": 213 if i % 2 else 480, "descriptionurl": f"https://commons.wikimedia.org/wiki/File:{i}", "extmetadata": {k: {"value": v} for k, v in (("Artist", by), ("LicenseShortName", licence), ("ImageDescription", about)) if v}}]}
            far = [] if q["ggsradius"] == "1000" else [shot(9, "Hill far away.jpg", 0.05, 0.05)]
            return await give({"query": {"pages": [shot(3, "Third <i>gate</i>.jpg", 0.004, 0), shot(1, "Gate.jpg", 0.001, 0, "<p>The <b>gate</b> in \"spring\"</p>"), shot(2, "Gate again.jpg", 0.001, 0), shot(4, "Map.png", 0.002, 0, mime="image/png"), shot(5, "No licence.jpg", 0.003, 0, licence=""), shot(6, "Nude model.jpg", 0.003, 0.001),
                                                   shot(7, "Bridge.jpg", 0, 0.005, by="", licence="Public domain"), *far]}})
        if u.netloc == "marine-api.open-meteo.com":
            day = datetime.now(timezone.utc).replace(hour=0, minute=0) - timedelta(days=1)   # high water at 3 and 15 o'clock in GMT: at noon and midnight in Tokyo
            return await give({"utc_offset_seconds": 0, "current": {"wave_height": 1.24, "wave_period": 6.4, "sea_surface_temperature": 27.6},
                               "hourly": {"time": [f"{day + timedelta(hours=i):%Y-%m-%dT%H:%M}" for i in range(96)], "sea_level_height_msl": [round((0.1 if float(q["latitude"]) < 9 else 1) * math.cos((i - 3) * math.pi / 6), 2) for i in range(96)]}})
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
                                                **({"thumbnail": {"source": "https://thumb.wikimedia.org/wikipedia/commons/thumb/p.jpg?utm_source=en.wikipedia.org", "width": 480, "height": 640}, "pageimage": "Some_picture.jpg"} if got[2] else {})}]}})
    await pg.route(re.compile(r"https://([a-z]+\.wikipedia|www\.wikidata|commons\.wikimedia)\.org/|https://power\.larc\.nasa\.gov/|https://nominatim\.openstreetmap\.org/|https://((air-quality|marine)-)?api\.open-meteo\.com/|https://earthquake\.usgs\.gov/"), answer)
    im = io.BytesIO(); Image.linear_gradient("L").resize((120, 160)).convert("RGB").save(im, "JPEG")
    await pg.route(re.compile(r"https://(upload|thumb)\.wikimedia\.org/"), lambda r: r.fulfill(status=200, content_type="image/jpeg", body=im.getvalue()))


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
            pg.on("pageerror", lambda e: errors.append((e.stack or str(e))[:400]))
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
                return [x.replace("\n", " ") for x in (await pg.locator("#results li:not(.more)").all_inner_texts())]   # .more: the row that searches addresses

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
            check(await pg.locator('#aboutBox a[href="https://en.wikivoyage.org/wiki/Kyoto"]').count() == 1 and await pg.locator('#aboutBox a[href="https://commons.wikimedia.org/wiki/Category:Kyoto_%22old%22_town"]').count() == 1, "links to the travel guide and to more photos")
            await pg.evaluate("document.querySelector('#shotBox').scrollIntoView()"); await pg.wait_for_selector("#shotBox .shots li", timeout=10000); await pg.wait_for_timeout(500); await pg.screenshot(path=OUT / "world_photos.png")
            s = await pg.evaluate("[...document.querySelectorAll('#shotBox .shots li')].map(l => [l.querySelector('img').alt, l.querySelector('small').textContent, l.querySelector('a').href])")
            check([x[0] for x in s] == ['The gate in "spring"', "Third <i>gate</i>", "Bridge", "Hill far away"] and s[0][1] == "Ann Other, CC BY-SA 4.0 · 111 m" and s[2][1] == "Public domain · 455 m" and s[3][2] == "https://commons.wikimedia.org/wiki/File:9", f"photos around the spot with author and licence, one for each place, no drawings: {s}")
            check([c[1]["ggsradius"] for c in CALLS if c[0] == "commons.wikimedia.org"] == ["1000", "10000"], "photos from further off only where there are few")
            check(not any("nasa" in c[0] for c in CALLS), "the climate is asked for only on a press")
            await pg.click("[data-act=climate]"); await pg.wait_for_selector(".clim svg", timeout=10000); c = await sheet("#climBox"); await pg.evaluate("document.querySelector('#climBox').scrollIntoView()"); await pg.screenshot(path=OUT / "world_climate.png")
            check("Hottest in August: 8 °C by day, 1 °C at night. Coldest in January: -14 °C by day, -22 °C at night." in c and "About 1694 mm of rain and snow a year, most in October, least in February" in c and "3.9 kWh per m² a day on average, most in May" in c and "2001 to 2025" in c and "corrected for the height" in c, f"the climate, corrected for the height (3,500 m in the synthetic terrain): {c[-460:]!r}")
            check((await pg.get_attribute(".clim svg", "aria-label")).startswith("Day and night in °C: January -14 and -22, February"), "the chart can be read aloud")
            await pg.evaluate("document.querySelector('#aboutBox').scrollIntoView()")
            await pg.select_option("#aboutBox [data-lang]", "kn"); await pg.wait_for_function("document.querySelector('#aboutBox')?.textContent.includes('ಜಪಾನ್')", timeout=8000)
            check(True, "the article in Kannada")
            await pg.click("#aboutBox [data-about='1']"); await pg.wait_for_timeout(1500); a = await sheet("#aboutBox")
            check(("No article found" in a or "About" in a) and await pg.is_hidden("#panel"), f"another area around the spot can be picked, and nothing else opens: {a[:120]!r}")
            await pg.select_option("#aboutBox [data-lang]", "en") if await pg.locator("#aboutBox [data-lang]").count() else await pg.evaluate("localStorage.setItem('bm.lang', '\"en\"')")
            check(not any("village--" in f or "taluk" in f or "panchayat--" in f for f in files), f"none of India's detailed border files is opened for a place in Japan: {sorted({f.split('/')[-1].split('?')[0] for f in files})}")
            check("Wind 31 km/h from the south-west, gusts 55 km/h" in t and "aves" not in t, "a strong wind is mentioned")
            s = await spot("sea", "9.95,76.10", 9, None); await pg.wait_for_timeout(1500); s = await sheet()
            check("Waves about 1.2 m, one every 6 s · wind 31 km/h" in s and "water 28 °C · not for navigation" in s and "sea" in s.split("\n")[0].lower(), f"at sea: waves, wind and water: {s[:420]!r}")
            tide = r"Tide\n((High water (\w{3} )?(00|12):00, \+1\.0 m|Low water (\w{3} )?(06|18):00, −1\.0 m)\n){4}"
            check(re.search(tide + "Heights from the average", s) and s.count("Waves about") == 1, f"and the tides: {s[s.find('Tide'):][:300]!r}")
            await spot("shallow", "8.0,75.5", 9, None); await pg.wait_for_timeout(1500); s = await sheet(); check("Tide\nHardly any\n" in s, f"a sea with hardly any tide: {s[s.find('Tide'):][:200]!r}")
            await spot("beach", "12.87,74.825", 12, None); await pg.wait_for_function("document.querySelector('#nowRow')?.innerText.includes('Tide')", timeout=15000); s = await sheet()
            check(re.search(tide + r"Waves about 1\.2 m, water 28 °C · Heights", s) and "Mangaluru" in s, f"tides on land beside the sea: {s[s.find('Tide'):][:300]!r}")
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
            check("5 avenue Anatole-France" in t and await pg.locator("#aboutBox a[href='tel:+33892701239']").count() == 1 and await pg.locator("#aboutBox a[href='mailto:info@example.org']").count() == 1, f"its address, phone number and e-mail address from Wikidata: {t[t.find('Visitors a year'):][:300]!r}")
            check("75007\nParis 07, Île-de-France" in t and "75016" not in t, f"the postal code of its arrondissement, not the nearest one: {t[t.find('Postal code'):][:120]!r}")
            check("Paris, Banks of the Seine" in t and "special rules may apply here" in t and "permit" not in t and "carry ID" not in t, f"a protected quarter of a town asks nobody for a permit: {t[t.find('Protected area'):][:200]!r}")
            about = await pg.locator("#aboutBox [data-about]").all_inner_texts(); check(sum(x.split("\n")[0] == "Paris" for x in about) == 1, f"Paris is offered once, not as a city and an arrondissement: {about}")
            await pg.wait_for_selector("#nowRow .row", timeout=10000); await pg.click("[data-act=more]"); await pg.wait_for_selector("#moreBox .row", timeout=15000); m = await sheet("#moreBox")
            check("Opening hours\nOpen now\nDay and night, every day" in m and "Entry\n36.70 EUR" in m and "Address\nAvenue Gustave Eiffel 5" not in m and "5 Avenue Gustave Eiffel, Paris 75007" in m and "stars" not in m and "Written down as “Tour Eiffel”" in m, f"opening hours and tickets of the very landmark, not of a hotel or a copy of its name: {m!r}")
            r = await find("machu picchu"); check(r[0].startswith("Machu Picchu") and "Ruins or historic site" in r[0] and "Peru" in r[0], f"a town that its people left in 1572 is still a sight: {r[:2]}")
            r = await find("hagia sophia"); check("Place of worship" in r[0], f"a church whose forerunners burnt down stands: {r[:2]}")
            r = await find("temple of artemis"); check("Ruins or historic site" in r[0], f"a temple lost long ago is a historic site: {r[:2]}")
            r = await find("parthenon"); check("Ruins or historic site" in r[0], f"ruins come before places of worship: {r[:2]}")
            r = await find("colosseum"); check("Ruins or historic site" in r[0], f"and before museums: {r[:2]}")
            r = await find("marina bay sands"); check(r[0].startswith("Marina Bay Sands") and "Notable place" in r[0] and "Singapore" in r[0], f"a famous hotel: {r[:2]}")
            r = await find("cape of good hope"); check("Natural sight" in r[0] and "South Africa" in r[0], f"a cape: {r[:2]}"); r = await find("great old station"); check(not any(x.startswith("Great Old") for x in r), f"stations have their own layer: {r[:2]}")
            r = await find("japan"); check(not any("Island" in x for x in r), f"Japan is a country, not a landmark in Japan: {r[:3]}")
            r = await find("closed museum"); check(not any(x.startswith("Closed Museum") for x in r), f"a museum that is closed for good is left out: {r[:2]}")
            r = await find("himalaya"); check("Himalaya" in r[0] and "Natural region" in r[0], f"seas, deserts and mountain ranges: {r[:2]}")
            r = await find("mount everest"); check("China / Nepal" in r[0], f"a mountain in two countries: {r[:1]}")
            await pg.click("#results li[data-i='0']"); await pg.wait_for_function("document.querySelector('#planBox')?.textContent.includes('Permission')", timeout=20000); t = await sheet("#planBox")
            check("Sagarmatha National Park" in t and "Nepal Tourism Board" in t and "Parks and reserves may need" not in t, f"permits for a place abroad: {t[:300]!r}")
            await pg.goto(url("wild", "map=11/47.1/4.05&at=47.10,4.05")); await pg.wait_for_selector("#planBox .tips", timeout=20000); t = await sheet()
            check("inside a protected area (Morvan). Some ask for a ticket or a permit" in t and "carry ID" in t and "bad weather" in t and "forest office" not in t, f"protected hills abroad: {t[t.find('Permission'):][:400]!r}")
            await pg.goto(url("forest", "map=11/12.6255/77.2275&at=12.6255,77.2275")); await pg.wait_for_selector("#planBox .tips", timeout=20000); t = await sheet()
            check("Muthathi Forest" in t and "entry may need a permit: check with the park or forest authority" in t and "Permission and safety" in t and "the monsoon" in t, f"a forest in India, beside houses, still asks for a permit: {t[t.find('Protected area'):][:500]!r}")
            await pg.goto(url("find2", "map=4/30/60")); await pg.wait_for_timeout(2500)
            # ---- one result for one place
            r = await find("berlin"); check(sum(x.startswith("Berlin") and "Germany" in x and "Airport" not in x and "Haupt" not in x for x in r) == 1, f"Berlin once, not as state, district and town: {r[:5]}")
            r = await find("springfield"); check(len([x for x in r if x.startswith("SpringfieldCity")]) == 2 and any("Illinois" in x for x in r), f"two Springfields with their states: {r[:4]}")
            r = await find("kolar"); check("Karnataka" in r[0], f"India's places keep their rank: {r[:2]}")
            r = await find("спрингфилд"); check(len(r) == 1 and "Спрингфилд (Springfield)City" in r[0] and "Illinois" in r[0], f"the other names of a city whose dot became a town: {r[:3]}")
            shards = "".join(gzip.decompress(p.read_bytes()).decode() for p in (ROOT / "web/search").glob("si*.json")); check("si pu lin" not in shards, "no Chinese syllables among the names")
            for q in ("WC1E 6BT", "wc1e", "wc1"):
                r = await find(q); check(len(r) == 1 and r[0].startswith("WC1Postcode area") and "London West Central" in r[0], f"a postcode in the search: {q} → {r[:2]}")
            r = await find("1012 ab"); check(len(r) == 1 and "Netherlands" in r[0], f"a Dutch postcode: {r[:2]}")
            for q, want in (("28013", "28013Postcode area Madrid, Spain"), ("06060", "06060Postcode area Cuauhtémoc, Mexico"), ("9490", "9490Postcode area Vaduz, Liechtenstein"), ("00120", "00120Postcode area Città del Vaticano, Vatican City"), ("84220", "84220Postcode area Gordes, France")):
                r = await find(q); check(r and r[0] == want, f"a postcode of a country that has areas now: {r[:2]}")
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
            check(await pg.locator("#sheet .row:has-text('UK Parliament constituency') .dl").count() == 1, "a download button for a constituency")
            check(await pg.locator('#sheet a:has-text("Land register: HM Land Registry")').count() == 1, "the land register of England")
            await spot("edin", "55.95,-3.19", 12, None); check(await pg.locator('#sheet a:has-text("Land register: ScotLIS")').count() == 1 and await pg.locator('#sheet a:has-text("HM Land Registry")').count() == 0, "Scotland has its own")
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
            for tag, at, want in (("gordes", "43.9119,5.2", "Postcode area (code postal)\n84220\nGordes · About 9,120 people\n"), ("milano", "45.47,9.19", "Postcode area (CAP)\n20121\nMilano - Brera · About 13,250 people\n"), ("madrid", "40.42,-3.705", "Postcode area (código postal)\n28013\nMadrid · Area as of 2015\n"),
                                  ("zocalo", "19.43,-99.133", "Postcode area (código postal)\n06060\nCuauhtémoc\n"), ("zurich", "47.37,8.555", "Postcode area (PLZ, NPA)\n8001\nZürich\n"), ("oslo", "59.91,10.745", "Postcode area (postnummer)\n0150\nOslo\n"), ("helsinki", "60.17,24.92", "Postcode area (postinumero)\n00100\nHelsinki keskusta"),
                                  ("stockholm", "59.33,18.07", "Also a constituency for the Riksdag (Stockholm, Skåne and Västra Götaland are split)"), ("amsterdam", "52.3731,4.8926", "All of it is one constituency for the House of Representatives")):
                t = await spot(tag, at, 12, None); check(want in t, f"{tag}: {want!r}: {t[:700]!r}" if want not in t else f"{tag}: {want!r}")
            t = await spot("longyear", "78.22,15.63", 9, None); check("Storting" not in t and "Norway" in t, f"nobody votes for the Storting in Svalbard: {t[:160]!r}")
            await pg.goto(url("th", "map=6/13/101")); await pg.wait_for_timeout(2500); r = await find("bangkok"); n = sum("constituency" in x for x in r); check(n == 3, f"three of Bangkok's constituencies, not all of them: {r}")
            r = await find("bangkok constituency 5"); check(r[0].startswith("Bangkok constituency 5"), f"and each by its number: {r[:3]}")
            await pg.goto(url("pc", "map=6/51/0")); await pg.wait_for_timeout(2500); await find("holborn and"); await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("#aboutBox .wiki", timeout=20000); t = await sheet()
            check("Parliament constituency in United Kingdom" in t and "is a parliamentary constituency" in t, f"a constituency from the search, its article found by name: {t[:260]!r}")
            for q, want in (("62701", ("Springfield", "County\nSangamon", "State\nIllinois", "Country\nUnited States")), ("560001", ("Taluk / Tehsil\n", "District\nBengaluru", "Country\nIndia"))):   # a code alone says nothing
                await find(q); await pg.click("#results li[data-i='0']"); await pg.wait_for_function("q => document.querySelector('#sheet .sh-title')?.textContent === q && document.querySelector('#midBox .row')", arg=q, timeout=15000); t = await sheet("#midBox"); await pg.wait_for_selector("#climBox", timeout=10000)
                check(all(w in t for w in want) and q not in t, f"the card of {q} says where it is: {t[:240]!r}")
            # ---- the border of any area as a file, joined from the map's tiles
            async def save(sel):
                async with pg.expect_download(timeout=20000) as d: await pg.click(sel)
                x = await d.value; return x.suggested_filename, open(await x.path(), encoding="utf-8").read()
            t = await spot("kml", "39.80,-89.65", 11, None); n, k = await save('#sheet .dl[data-dl^="district--world:"]')
            check(n == "Sangamon_County.kml" and "<Polygon>" in k and "geoBoundaries" in k and "<name>Sangamon" in k, f"a county as KML: {n} {k[:200]!r}")
            await ctx.route("**/shapes/**", lambda r: r.fulfill(status=404, body="")); t = await spot("kml-in", "13.137,78.129", 11, None); n, k = await save('#sheet .dl[data-dl^="district--in:"]'); await ctx.unroute("**/shapes/**")
            check(n == "Kolar_District.kml" and "<Polygon>" in k and "<name>Kolar" in k, f"a district of India whose file was left out: {n} {k[:200]!r}")
            await pg.goto(url("geo", "map=5/40/-95")); await pg.wait_for_timeout(2500); await find("illinois"); await pg.click("#results li:has(.tag:text('State'))"); await pg.wait_for_selector("[data-dl$=':geojson']", timeout=15000)
            n, k = await save("[data-dl$=':geojson']"); g = json.loads(k)["features"][0]; ring = max((r[0] for r in g["geometry"]["coordinates"]), key=len); xs, ys = [c[0] for c in ring], [c[1] for c in ring]
            size = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:]))) / 2
            check(g["properties"]["name"] == "Illinois" and -91.6 < min(xs) < -91.4 and -87.6 < max(xs) < -86.9 and 36.9 < min(ys) < 37.1 and 42.4 < max(ys) < 42.6 and 15.2 < size < 16.6, f"a whole state as GeoJSON: {n} {min(xs)} {max(xs)} {min(ys)} {max(ys)} {size:.2f} square degrees, {len(ring)} points")
            # ---- what an area is divided into
            t = await sheet("#inBox"); check(t.startswith("102 districts or counties in Illinois") and "Show all 102" in t and await pg.locator("#inBox [data-in]").count() == 12, f"the counties of a state: {t[:120]!r}")
            await pg.click("[data-act=inside-all]"); await pg.screenshot(path=OUT / "world_inside.png"); await pg.click("#inBox [data-in]:text-is('Sangamon')"); await pg.wait_for_function("document.querySelector('#sheet .sh-title')?.textContent === 'Sangamon'", timeout=10000)
            check("sel=district--world:" in await pg.evaluate("location.hash"), "a press opens one of them")
            await find("iowa"); await pg.click("#results li:has(.tag:text('State'))"); await pg.wait_for_selector("#inBox [data-in]", timeout=15000); await pg.click("[data-act=inside-all]"); check(await pg.locator("#inBox [data-in]:text-is('Iowa')").count() == 1, "Iowa County is in Iowa")
            await find("kolar"); await pg.click("#results li:has(.tag:text('District'))"); await pg.wait_for_function("document.querySelector('#sheet .sh-title')?.textContent === 'Kolar' && document.querySelector('#inBox [data-in]')", timeout=15000); t = await sheet("#inBox"); check(re.match(r"\d taluks in Kolar\n", t) and "Mulbagal" in t and "Show all" not in t, f"the taluks of a district: {t!r}")
            await pg.goto(url("fr", "map=5/47/3")); await pg.wait_for_timeout(2500); await find("france"); await pg.click("#results li:has(.tag:text('Country'))"); await pg.wait_for_selector("[data-dl$=':geojson']", timeout=15000)
            n, k = await save("[data-dl$=':geojson']"); rings = [r[0] for r in json.loads(k)["features"][0]["geometry"]["coordinates"]]
            lost = [w for w, x, y in (("Paris", 2.35, 48.85), ("Corsica", 9.1, 42.1), ("Guiana", -53.1, 4), ("Réunion", 55.5, -21.1), ("Mayotte", 45.15, -12.8), ("Guadeloupe", -61.6, 16.2)) if not any(min(c[0] for c in r) < x < max(c[0] for c in r) and min(c[1] for c in r) < y < max(c[1] for c in r) for r in rings)]
            check(n.startswith("France") and not lost, f"a country with its parts far away: {n}, {len(rings)} parts, missing {lost}")
            await pg.evaluate("localStorage.setItem('bm.about', 'false')"); await pg.goto(url("vil", "map=5/47/3")); await pg.wait_for_timeout(2500); await find("arenur"); await pg.click("#results li:has-text('Anekal')"); await pg.wait_for_selector("[data-dl$=':geojson']", timeout=15000)
            n, k = await save("[data-dl$=':geojson']"); f = json.loads(k)["features"][0]; check(f["properties"]["name"] == "Arenur" and f["properties"]["fid"] == 613288 and len(f["geometry"]["coordinates"][0][0]) > 8, f"a village from the search, far from the map, with articles switched off: {n}")
            await pg.evaluate("localStorage.setItem('bm.about', 'true')")
            # ---- one row for one area; the country of a coast that the coarse outlines miss; territories; today's names
            t = await spot("kl", "3.15,101.70", 11, None); check("Federal Territory\nKuala Lumpur" in t and "District\nKuala Lumpur" not in t and "Country\nMalaysia" in t, f"Kuala Lumpur is a state and its only district: {t[:260]!r}")
            t = await spot("paris", "48.86,2.31", 11, None); check("Commune\nParis" in t and "Metropolitan department\nParis\nIn Île-de-France" in t and "Commune in Île-de-France, France" in t and "Department\nParis" not in t, f"Paris: {t[:330]!r}")
            t = await spot("lagos", "6.4541,3.3947", 11, None); check("\nLagos\n" in t and "Country\nNigeria" in t and "Local government area\nLagos Island" in t, f"the nearest country and state on an island that their outlines miss: {t[:300]!r}")
            t = await spot("noumea", "-22.27,166.45", 11, None); check("Territory\nNew Caledonia\nOf France" in t, f"a territory: {t[:260]!r}")
            t = await spot("nepal", "27.70,85.32", 11, None); check("Province\nBagmati Province बागमती प्रदेश" in t and "As drawn for 2006" in t, f"Nepal's provinces of today: {t[:330]!r}")
            t = await spot("seoul", "37.5665,126.978", 12, None); check(t.startswith("Myeong-dong 명동\nLocality in Jung-gu, Seoul, South Korea") and "District\nJung-gu 중구" in t and "Jongno" not in t, f"where the district layer puts the neighbour, the town's own outline decides: {t[:260]!r}")
            t = await spot("moscow", "55.7558,37.6173", 11, None); check(t.startswith("Moscow Москва\nCity in Russia") and "Federal City\nMoscow" in t and "raion" not in t.lower(), f"a city that is a state, under an old district drawn over most of it: {t[:260]!r}")
            t = await spot("bogor", "-6.595,106.7941", 11, None); check("Kota Bogor" in t and "Regency or city\nBogor" not in t, f"Kota Bogor is the city of Bogor, not the regency around it: {t[:260]!r}")
            t = await spot("kigali", "-1.93,30.12", 11, None); check("Gasabo" in t and "Kigali" in t, f"a large district of a city that is a state keeps its row: {t[:260]!r}")
            t = await spot("river", "39.2,-90.745", 12, None); check("State\nIllinois" in t and "Missouri" not in t and "Illinois 13th District" in t, f"two constituencies know the state better than its coarse outline: {t[:300]!r}")
            t = await spot("brick", "3.08,101.68", 12, None); check(t.startswith("Brickfields\nLocality in Seputeh, Kuala Lumpur, Malaysia") and "County or district\nSeputeh" in t and "Federal Territory\nKuala Lumpur" in t, f"where the district is the whole state, the next area up is named: {t[:200]!r}")
            t = await spot("ny", "40.7589,-73.9851", 12, None); check("Borough\nManhattan" in t and "City\nNew York\nAbout 88,04,190 people" in t and "County\nNew York" in t and "State\nNew York" in t, f"a city, a county and a state of one name are three places: {t[:330]!r}")
            t = await spot("lacch", "45.3331,9.2001", 12, None); check("Town\nLacchiarella\nAbout 9,178 people" in t and "Town or municipality\nLacchiarella" in t, f"a town, and the larger area of the same name around it: {t[:260]!r}")
            r = await find("jammu and kashmir"); await pg.click("#results li:has(.tag:text('State'))"); await pg.wait_for_function("document.querySelector('#inBox')?.textContent.includes('Anantnag')", timeout=15000); check(re.match(r"2\d districts in Jammu", await sheet("#inBox")), "Jammu & Kashmir lists its districts, however it is written")
            await pg.goto(url("names", "map=4/30/60")); await pg.wait_for_timeout(2500)
            r = await find("turkey"); check("Türkiye" in r[0] and "Country" in r[0], f"a country by its older name: {r[:2]}")
            paris = [r for r in json.loads(gzip.decompress((ROOT / "build/world/rows.json.gz").read_bytes())) if r["l"] == "town" and r["n"] == "Paris"]; check([r["p"] for r in paris] == ["France"], f"towns of France, not of Clipperton Island: {paris}")
            r = await find("brazil"); check(not any("Brazilian Island" in x for x in r), f"no disputed islets among the countries: {r[:3]}")
            await find("tokyo"); await pg.click("#results li:has(.tag:text('State'))"); await pg.wait_for_selector("#aboutBox .wiki", timeout=20000); await pg.wait_for_timeout(1500); t = await sheet(); c = [float(x) for x in re.search(r"map=([\d.]+)/([\d.-]+)/([\d.-]+)", await pg.evaluate("location.hash")).groups()]
            check("most populous city of Japan. Its islands" in t and c[0] > 7 and abs(c[2] - 139.4) < 0.7 and abs(c[1] - 35.6) < 0.7, f"Tokyo from the search, without its islands 1,000 km away: {c} {t[:200]!r}")
            r = await find("sangamon"); check(any(x.startswith("SangamonDistrict") and "Illinois, United States" in x for x in r), f"a county with its state: {r[:3]}")
            # the districts and the states come from different sources: at these spots on a border they disagree, and the card never mixes them
            for at, nation, district in (("55.4254,-2.2654", "Scotland", "Scottish Borders"), ("55.5419,-2.2410", "England", "Northumberland"), ("55.0416,-3.0275", "England", "Cumbria")):
                t = await spot("bord" + at[:5], at, 11, None); check(f"Local authority\n{district}" in t and f"Nation\n{nation}" in t and t.split("\n")[1].endswith(f"{nation}, United Kingdom"), f"on the border, in {nation}: {t[:160]!r}")
            # the finer outline says which country: the countries' own are coarse beside a border, and the smallest had no shape at all
            for name, at, nation, never in (("St. Peter's Square", "41.9022,12.4539", "Vatican City", "Rome"), ("Rome", "41.8950,12.4822", "Italy", "Vatican"), ("Aflao", "6.1170,1.1940", "Ghana", "Togo"), ("a beach of Monaco", "43.7460,7.4370", "Monaco", "France"), ("Beausoleil", "43.7500,7.4100", "France", "Monaco"), ("Konstanz", "47.6603,9.1752", "Germany", "Switzerland"), ("Kreuzlingen", "47.6510,9.1750", "Switzerland", "Germany")):
                t = await spot("nation" + at[:5], at, 11, None); check(f"Country\n{nation}" in t and never not in t.split("Height")[0], f"{name} is in {nation}: {t[:160]!r}")
            t = await spot("holy", "41.9022,12.4539"); check("About Vatican City" in t and "an enclave within Rome" in t and "Population" not in t and await pg.locator("#aboutBox [data-about]").count() == 0, f"an article also where the country is all there is: {t[-700:-300]!r}")
            # constituencies that are sub-counties (Kenya) or sets of regencies (Indonesia), and where a region or two of them vote together
            t = await spot("nairobi-west", "-1.2870,36.7900", wait="#sheet .rows .row"); check("Dagoretti North" in t.split("County")[0] and "National Assembly constituency\nDagoretti North" in t and "Kilimani" not in t, f"a constituency of Kenya under its name of today: {t[:200]!r}")
            t = await spot("jakarta", "-6.1800,106.8300", wait="#sheet .rows .row"); check("House of Representatives constituency (dapil)\nJakarta II DKI Jakarta II" in t, f"a constituency of Indonesia: {t[:300]!r}")
            t = await spot("gamla-stan", "59.3251,18.0711", wait="#sheet .rows .row"); check("Municipality\nStockholm" in t, f"an old town on an island that the outlines miss is in its district: {t[:240]!r}")
            t = await spot("pattaya", "12.9236,100.8825", wait="#sheet .rows .row"); await pg.wait_for_timeout(600); t = await sheet(); check("\n20150\n" in t and "76130" not in t, f"not a postal code of the other side of the gulf: {t[:420]!r}")
            t = await spot("surulere", "6.5000,3.3500", wait="#sheet .rows .row"); check("Federal constituency\nSurulere I and II\n2 seats" in t, f"a constituency of Nigeria: {t[:300]!r}")
            for name, at, says in (("Espoo", "60.2055,24.6559", "Two constituencies for the Parliament: Helsinki"), ("Odense", "55.4038,10.4024", "Folketing: Funen and South Jutland"), ("Tartu", "58.3780,26.7290", "Two constituencies for the Riigikogu"),
                                   ("Akureyri", "65.6826,-18.0907", "Votes for the Althing with the constituency Northeast"), ("Mendi", "-6.1478,143.6573", "Also a constituency for the National Parliament (some were split in 2022)"), ("Port Moresby", "-9.4438,147.1803", "Three open electorates for the National Parliament"), ("Durban", "-29.8587,31.0218", "Also a constituency for the National Assembly (for half of its seats)")):
                t = await spot(name.lower(), at, wait="#sheet .rows .row"); check(says in t, f"{name}: {says}" + ("" if says in t else f" - {t[:400]!r}"))
            t = await spot("gib", "36.1345,-5.3500", wait="#sheet .rows .row"); check(t.startswith("Gibraltar\nCountry\n") and "State" not in t[:300], f"a state that is the whole country has no row of its own: {t[:120]!r}")
            t = await spot("lux", "49.6117,6.1300", wait="#sheet .rows .row"); check("ISO code LU-L" in t, "the canton of Luxembourg keeps its row")
            t = await spot("hk", "22.5010,114.1275", wait="#sheet .rows .row"); check(t.startswith("North District\nState in Hong Kong\n") and "Xianggang" not in t, f"Hong Kong is not a district of China here: {t[:120]!r}")
            t = await spot("pr", "18.235,-66.035", wait="#sheet .rows .row"); check(t.startswith("Caguas\nCounty in Puerto Rico\n") and "\nPuerto Rico\n" in t, f"Puerto Rico keeps its municipalities, which are listed with the United States: {t[:160]!r}")
            own = json.loads((ROOT / "web/missions/IN.json").read_text(encoding="utf-8")); check([x[0] for x in own["JP"]] == ["Embassy of India", "Consulate General of India"] and [x[:2] for x in own["CH"] + own["AT"]] == [["Embassy of India", "e"], ["Permanent Mission of India to the United Nations", "m"], ["Embassy and Permanent Mission of India", "e"], ["Permanent Mission of India", "m"]] and own["GB"][0][:2] == ["High Commission of India", "e"], f"an embassy that is mapped twice is listed once, the mission to the United Nations last, in any language: {own.get('JP')}, {own.get('CH')}, {own.get('AT')}")
            there = {r["n"] for r in json.loads(gzip.decompress((ROOT / "build/spots/rows.json.gz").read_bytes()))}; check("RMS Titanic" in there and not any("Asashio" in n for n in there), "no wrecks of warships, but the Titanic")
            lk = json.loads((ROOT / "web/sights/LK.json").read_text(encoding="utf-8"))[""]; check(["Kandy", "city"] in [x[:2] for x in lk], f"a town on the heritage list is called a town: {lk}")
            jp = json.loads((ROOT / "web/sights/JP.json").read_text(encoding="utf-8"))[""]; kinds = {(r["n"], r["k"]) for r in json.loads(gzip.decompress((ROOT / "build/spots/rows.json.gz").read_bytes()))}
            check(["Kumamoto", "city"] in [x[:2] for x in jp] and ("Kumamoto", "fort") not in kinds and ("Carthage", "ruins") in kinds, f"a castle town of 738,000 is a town, the ruins of Carthage are ruins: {jp[:4]}")
            de = json.loads((ROOT / "web/sights/DE.json").read_text(encoding="utf-8"))[""]; r = await find("cologne"); check(["Cologne", "city"] in [x[:2] for x in de] and not any("Ruins" in x for x in r) and any("Köln" in x or "Cologne" in x for x in r), f"Cologne is a town, also under its name in English: {de[:3]} {r[:4]}")
            # ---- landmarks that were hard to find
            for q, want, near in (("sigiriya", "Sigiriya", "Sri Lanka"), ("saint basil's cathedral", "St. Basil's Cathedral", "Russia"), ("pokrovsky", "Pokrovsky Cathedral (St. Basil's Cathedral)", "Russia"), ("st basils cath", "St. Basil's Cathedral", "Russia"), ("atomium", "Atomium", "Belgium"), ("the little mermaid", "The Little Mermaid", "Denmark"), ("little mermaid", "The Little Mermaid", "Denmark"),
                                  ("mont saint michel", "Mont Saint-Michel (Mount Saint-Michel)", "France"), ("mt everest", "Mount Everest", "Nepal"), ("ha long bay", "Hạ Long Bay", "Vietnam"), ("sahara", "Sahara", "6 countries"), ("st. peter's basilica", "St. Peter's Basilica", "Vatican City"), ("the netherlands", "Netherlands", "Country")):
                r = await find(q); check(r and r[0].startswith(want) and near in r[0], f"“{q}” finds {want} first: {r[:3]}")
            r = await find("saint basil"); check(sum("Basil" in x for x in r) == 1, f"a place is listed once, whatever its names: {r[:3]}")
            r = await find("kandy"); check(sum(x.startswith("Kandy") and "Notable place" in x for x in r) == 0 and any(x.startswith("KandyCity") for x in r), f"a town on the World Heritage list is there once: {r[:3]}")
            for q, far in (("sahara", 3), ("mont saint michel", 11.9), ("atomium", 14)):
                await find(q); await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("#sheet .rows .row", timeout=20000); await pg.wait_for_timeout(2500); z = float(re.search(r"map=([\d.]+)/", await pg.evaluate("location.hash"))[1]); check(abs(z - far) < 0.3, f"{q}: shown from zoom {far}, {z}")
            await find("sigiriya"); await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("#sheet .rows .row", timeout=20000); await pg.wait_for_timeout(1500); check("UNESCO World Heritage Site" in await sheet(), "a World Heritage site says so")
            # ---- a country's card
            await pg.goto(url("jp", "map=4/36/138")); await pg.wait_for_timeout(2500); await find("japan"); await pg.click("#results li[data-i='0']"); await pg.wait_for_selector("#factBox .row", timeout=20000); await pg.evaluate("document.querySelector('#aboutBox').scrollIntoView()"); await pg.wait_for_selector("#aboutBox .wiki", timeout=15000); await pg.wait_for_timeout(1500); t = await sheet()
            await pg.click("#factBox [data-act=climate]"); await pg.wait_for_selector("#factBox .clim svg", timeout=10000); check("Hottest in August: 25 °C by day, 18 °C at night" in await sheet("#climBox"), "the climate of the capital")
            d = await sheet("#inBox"); check(d.startswith("47 states, provinces or regions in Japan") and "Aichi" in d, f"the prefectures of Japan: {d[:100]!r}")
            await pg.evaluate("document.querySelector('#grip').click()"); await pg.evaluate("document.querySelector('#factBox').scrollIntoView()"); await pg.wait_for_timeout(400); await pg.screenshot(path=OUT / "world_country.png")
            for want in ("In Tokyo now", "Drives on the left", "Naruhito", "National Diet", "Mount Fuji 3,776 m", "Life expectancy", "$46,100", ".jp", "26 sites", "Kimigayo", "January 2026", "3 h 30 min ahead of you", "100 volts", "Plug types A (two flat pins), B (", "Japan is an island country", "Coming of Age Day", "Foundation <b>Day</b>",
                         "Indian embassy | Embassy of India | +81 3 3262 2391 | Website | Consulate General of India | Osaka | In Japan", "Japanese embassy | Embassy of Japan | New Delhi | +91 11 2687 6564 | Website | Consulate of Japan in Bengaluru", "In India, for visas",
                         "Rules for Indian citizens", "Safety, papers and local laws", "last changed on 12 Dec 2026", "JP, JPN", "123 million", "Estimate for 2024", "10 JPY = 5.75 INR", "1 INR = 1.74 JPY · mid-market rate of 1 Jan", "japan.go.jp"):
                check(want in t or want in t.replace("\n", " | "), f"Japan's card: {want}")
            s = await pg.evaluate("['Europe/Paris', 'America/New_York', 'Australia/Sydney', 'Australia/Lord_Howe', 'Asia/Kolkata', 'Nowhere/Land'].map(z => { const s = ABOUT.shift(z); return s && Math.abs(s.by) + (s.by > 0 ? ' forward ' : ' back ') + s.day.split(' ').slice(1).join(' '); })")
            months = lambda x, a, b: x and any(m in x for m in (a, b)); check(months(s[0], "Mar", "Oct") and months(s[1], "Mar", "Nov") and months(s[2], "Apr", "Oct") and s[3].startswith("30 ") and s[4] is None and s[5] is None, f"the next change of the clocks: {s}")
            check("Long Past Day" not in t and "Fifth" not in t, "only the next four holidays")
            w = await pg.locator("#factBox .week li").all_inner_texts(); check(len(w) == 6 and w[0].split() == ["Sat", "☀️", "10°", "2°", "0%"] and "-4°" in w[4], f"the next six days in Tokyo: {w}")
            check("In 2001" not in t and await pg.locator("#aboutBox [data-about]").count() == 0 and await pg.locator("#aboutBox [data-lang]").count() == 1, "the article of a country: text and languages, its facts are in the card already")
            # ---- embassies, both ways; SOS abroad
            await pg.click(".missions button"); await pg.wait_for_function("document.querySelector('#sheet .sh-title')?.textContent === 'Embassy of India'", timeout=15000); t = await sheet(); check("Embassy or consulate · " in t and "+81 3 3262 2391" in t and "indembassy-tokyo.gov.in" in t and "Opening hours, phone and website" in t, f"an embassy's card: {t[:260]!r}")
            r = await find("indian embassy"); check(any("Embassy of India" in x and "Embassy or consulate" in x and "Japan" in x for x in r), f"embassies are in the search: {r[:3]}")
            r = await find("dutch embassy"); check("Embassy of the Netherlands" in r[0] and not any("javascript" in x for x in r), f"by the name of the people too: {r[:2]}")
            far = await b.new_context(viewport={"width": 400, "height": 860}, timezone_id="Asia/Tokyo", locale="en-IN", geolocation={"latitude": 35.0116, "longitude": 135.7681, "accuracy": 9}, permissions=["geolocation"]); ps = await far.new_page(); await routes(ps); await outside(ps)
            await ps.add_init_script("localStorage.getItem('bm.home') || localStorage.setItem('bm.zone', '\"Asia/Kolkata\"')"); await ps.goto(url("sos", "map=6/35/135")); await ps.click("#helpBtn"); await ps.wait_for_selector(".sos-home", timeout=30000); t = await ps.inner_text("#sheetBody")
            check("Call 110" in t and "Indian embassy or consulate nearest to you" in t and "Embassy of India" in t and await ps.locator(".sos-home a[href='tel:+81332622391']").count() == 1, f"SOS abroad gives the embassy's number, also when the phone is on local time: {t[:300]!r}")
            await ps.click("#menuBtn"); await ps.wait_for_selector("#homePick select", timeout=15000); check(await ps.input_value("#homePick select") == "IN", "the menu shows the home country"); await ps.select_option("#homePick select", "JP"); check(await ps.evaluate("localStorage.getItem('bm.home')") == '"JP"', "and can change it"); await far.close()
            for zone, lang, arrives, shown, kept in (("Asia/Makassar", "en-GB", True, "ID", '"ID"'), ("America/Los_Angeles", "en-GB", True, "US", '"US"'), ("Asia/Kolkata", "en-GB", False, "GB", None), ("Europe/Belgrade", "sq-XK", True, "XK", '"XK"'), ("Europe/Belgrade", "en-GB", True, "RS", None)):   # the time zone tells the country; the language only makes a guess, which is not kept
                c2 = await b.new_context(viewport={"width": 400, "height": 860}, timezone_id=zone, locale=lang); p2 = await c2.new_page(); await routes(p2); await outside(p2)
                if not arrives: await p2.route("**/country_facts.json*", lambda r: r.abort())
                await p2.goto(url("home", "map=6/35/135")); await p2.wait_for_timeout(1500); await p2.click("#menuBtn"); await p2.wait_for_selector("#homePick select", timeout=15000)
                got = [await p2.input_value("#homePick select"), await p2.evaluate("localStorage.getItem('bm.home')")]; check(got == [shown, kept], f"the home country of a phone in {zone}, {lang}{'' if arrives else ' without the facts'}: {got}"); await c2.close()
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
            await pg.goto(url("town", "map=5/36/138")); await pg.wait_for_timeout(2500); await find("uji"); await pg.click("#results li:has(.tag:text('City'))"); await pg.wait_for_selector("#climBox [data-act=climate]", timeout=15000)
            await pg.click("#menuBtn"); await pg.screenshot(path=OUT / "world_menu.png"); await pg.uncheck("[data-look]"); CALLS.clear()
            check(await pg.evaluate("document.querySelectorAll('#climBox, #aboutBox > *, #shotBox > *').length") == 0, "the switch also empties the card of a town from the search")
            await spot("off", "35.05,135.75", 11, None); await pg.wait_for_timeout(1500)
            check(not CALLS and await pg.locator("#aboutBox").count() == 0 and "Local time" not in await sheet(), f"switched off in the menu: no article, no weather, no requests: {CALLS}")
            await pg.evaluate("localStorage.setItem('bm.about', 'true')")
            check(not errors, f"no page errors: {errors[:3]}")
            # ---- services that ask for a pause, and no connection
            pg2 = await ctx.new_page(); pg2.on("pageerror", lambda e: errors.append((e.stack or str(e))[:400])); await routes(pg2); await outside(pg2, broken=True); CALLS.clear(); pg = pg2
            await pg.goto(url("busy", "map=11/35.05/135.75&at=35.05,135.75")); await pg.wait_for_selector("#sheet .rows .row", timeout=20000); await pg.evaluate("document.querySelector('#aboutBox').scrollIntoView()"); await pg.wait_for_function("document.querySelector('#aboutBox')?.textContent.includes('No article found')", timeout=15000)
            wm = [c for c in CALLS if "wiki" in c[0]]
            check(len(wm) <= 3 and "Local time" not in await sheet(), f"when Wikipedia asks for a pause, the app stops asking ({len(wm)} requests) and the card stays usable")
            check(not errors, f"no page errors: {errors[:3]}")
            # ---- a wide screen
            wide = await b.new_context(viewport={"width": 1280, "height": 800}, color_scheme="dark"); pg = await wide.new_page(); pg.on("pageerror", lambda e: errors.append((e.stack or str(e))[:400])); await routes(pg); await outside(pg)
            await spot("wide", "35.05,135.75", 11); await pg.screenshot(path=OUT / "world_wide.png"); check(not errors, f"no page errors on a wide screen: {errors[:3]}")
            await b.close()
    finally:
        srv.terminate()
    print(f"\n{len(A.FAIL)} failed" if A.FAIL else "\nall passed"); sys.exit(bool(A.FAIL))

if __name__ == "__main__":
    asyncio.run(main())
