"""Browser test of search, places, nearby, live location, countries, roads and the road check (setup: tests/test_app.py,
then `python pipeline/spots.py build` with the samples of tests/make_places_sample.py).  run: python tests/test_places.py"""
import asyncio, subprocess, sys, time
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
            check(len(r) <= 12, f"Serbia isn't buried under sound-alikes: {len(r)} rows")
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
            check(not errors, f"no page errors {errors[:3]}")
            await b.close()
    finally:
        srv.kill()
    print(f"\n{len(A.FAIL)} failed" if A.FAIL else "\nall passed"); sys.exit(1 if A.FAIL else 0)


if __name__ == "__main__":
    asyncio.run(main())
