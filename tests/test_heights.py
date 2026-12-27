"""Browser test of the heights: land colours and legend, the 3D view of hills and buildings, tapping a building
(setup: tests/test_app.py).  run: python tests/test_heights.py, or only some parts: … button buildings settings camera hands flat screens"""
import asyncio, re, subprocess, sys, time
from playwright.async_api import async_playwright
import test_app as A
from make_osm_sample import HEIGHTS, behind, spot
from test_app import ROOT, OUT, check, pixels, routes

PORT = A.PORT = 8799
CAPTURE = """Object.defineProperty(window, 'maplibregl', { configurable: true, get() {}, set(v) {   // the test asks the map where things are
  const M = v.Map; v.Map = class extends M { constructor(o) { super(o); window.__map = this; } };
  Object.defineProperty(window, 'maplibregl', { value: v, writable: true }); } })"""
LAND_HIGH, LAND_MID, TOWER = (117, 81, 72), (211, 172, 109), (43, 24, 110)   # as they look on the map: the scale at 78% over the street map's ground


async def main():
    OUT.mkdir(exist_ok=True)
    srv = subprocess.Popen([sys.executable, str(ROOT / "pipeline/serve.py"), str(PORT)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(1.5)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
            ctx = await b.new_context(viewport={"width": 400, "height": 860}, has_touch=True)
            await ctx.add_init_script(CAPTURE)
            pg = await ctx.new_page(); errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            await routes(pg)
            url = lambda tag, h: f"http://localhost:{PORT}/?r={tag}#{h}"
            text = lambda sel="#sheetBody": pg.inner_text(sel)
            cam = lambda: pg.evaluate("[__map.getZoom(), __map.getPitch(), __map.getBearing(), __map.terrain?.exaggeration ?? 0]")

            async def tap(x, y):   # and wait for the new card's height of the land (a closed card stays in the page)
                await pg.evaluate("document.querySelector('#elevRow')?.remove()"); await pg.mouse.click(x, y)
                await pg.wait_for_function("/sea level/.test(document.querySelector('#elevRow')?.textContent)", timeout=15000)

            async def rest(on=True):   # until the heights are drawn (software graphics are slow) and nothing moves any more
                await pg.evaluate("""on => new Promise(done => { const t0 = Date.now(); let calm = 0; const look = () => {
                    const ok = __map.isStyleLoaded() && !!__map.getLayer('land') === on && __map.areTilesLoaded() && !__map.isMoving() && !/Loading/.test(document.querySelector('#legend').textContent);
                    calm = ok ? calm + 1 : 0; calm > 5 || Date.now() - t0 > 30000 ? done() : setTimeout(look, 250); }; look(); })""", on)

            async def shot(name):   # the map without the legend, whose colours would count too
                await pg.screenshot(path=OUT / f"{name}.png"); im = A.Image.open(OUT / f"{name}.png"); im.crop((0, 100, im.width, 600)).save(OUT / f"{name}_map.png"); return OUT / f"{name}_map.png"

            async def button():
                # the 3D button: tilts, colours the land, explains itself; a second press goes back to the flat map as it was
                await pg.goto(url("a", "map=12.3/13.37/77.68")); await pg.wait_for_function("window.__map?.loaded()", timeout=40000)
                check(await pg.is_hidden("#legend") and await pg.get_attribute("#tiltBtn", "aria-pressed") == "false", "the map starts flat, without a legend")
                await pg.click("#tiltBtn"); await rest(); z, pitch, _, ex = await cam(); im = await shot("h_hill")
                t = await text("#legend"); check(pitch > 55 and "900 m" in t and "1,500 m" in t, f"3D tilts the map and the legend gives the land on screen: {pitch:.0f}°, {t!r}")
                check(ex == 2 and "stretched 2×" in t, f"hills are stretched while zoomed out, and the legend says so: {ex}")
                check(pixels(im, LAND_HIGH, 40) > 3000 and pixels(im, LAND_MID, 40) > 3000, f"the land runs through the colours up to the top of the hill: {pixels(im, LAND_HIGH, 40)}, {pixels(im, LAND_MID, 40)}")
                names = await pg.evaluate("__map.queryRenderedFeatures({ layers: ['v_peak_name'] }).map(f => f.properties.ele)"); check(names == [1478], f"where the names of two peaks overlap, the higher one keeps its name: {names}")
                check("1,500 m" in await text("#hint"), f"the chip gives the height of the middle of the map: {await text('#hint')!r}")
                await pg.click("#tiltBtn"); await rest(False); await pg.wait_for_timeout(800); z, pitch, _, ex = await cam()
                check(pitch == 0 and ex == 0 and await pg.is_hidden("#legend") and await pg.evaluate("!__map.getLayer('land')"), f"pressed again: flat, no terrain, no legend: {pitch}")
                await pg.reload(); await pg.wait_for_timeout(3000); check((await cam())[1] == 0 and not await pg.evaluate("__map.getLayer('v_hillshade')"), "3D is not kept for the next visit")


            async def buildings():
                # buildings: colours, tags on the roofs, a tap on each says how tall it is; on the plain and on a slope
                for town, bearing in (("plain", 20), ("slope", -35)):
                    lng, lat = spot(town, 2, 2)
                    await pg.goto(url(town, f"map=15.6/{lat + 0.0006:.5f}/{lng:.5f}/{bearing}/60")); await pg.wait_for_function("window.__map?.loaded()", timeout=40000); await rest()
                    z, pitch, brg, ex = await cam()
                    check(abs(z - 15.6) < 0.15 and abs(pitch - 60) < 3 and abs(brg - bearing) < 1 and ex == 1, f"{town}: a link to a tilted map opens in 3D, true to scale: zoom {z:.2f}, tilt {pitch:.0f}°, facing {brg:.0f}°, ×{ex}")
                    check(pixels(await shot(f"h_{town}"), TOWER, 45) > 400, f"{town}: the towers are drawn in the colour of their height")
                    tags = [(await e.inner_text(), await e.bounding_box()) for e in await pg.query_selector_all("#roofs span:not([hidden])")]
                    check(len(tags) >= 5 and len({t for t, _ in tags}) == len(tags), f"{town}: the tallest carry their height: {[t for t, _ in tags]}")
                    for name, _ in tags:
                        await pg.evaluate(f"__map.jumpTo({{center: [{lng}, {lat + 0.0006}], zoom: 15.6, bearing: {bearing}, pitch: 60}})"); await rest()
                        tag = pg.locator("#roofs span:not([hidden])", has_text=re.compile(f"^{name}$"))
                        box = await tag.bounding_box() if await tag.count() else None
                        if not box or box["y"] > 480:   # out of view, or where the card opens
                            print("     (not tapped:", name, box, ")"); continue
                        await tap(box["x"] + box["width"] / 2, box["y"] + box["height"] + 5); await pg.wait_for_timeout(300)
                        got = await text("#sheet .sh-title"); check(got == f"Building, about {name} tall", f"{town}: a tap on the roof tagged {name}: {got!r}")
                        await pg.click("#sheetClose"); await pg.wait_for_timeout(300)
                    # the foot of a wall belongs to the building; open ground beside it does not
                    lo, la = spot(town, 1, 1); f = await pg.evaluate(f"(() => {{ const p = __map.project([{lo}, {la}]); return [p.x, p.y]; }})()")
                    await tap(*f); t = await text()
                    check(t.startswith("Building, about 45 m tall") and "As tall as about 12 floors" in t and "above sea level" in t, f"{town}: the 45 m building's card: {t[:150]!r}")
                    await pg.click("#sheetClose"); lo, la = spot(town, 0.5, 0.5); f = await pg.evaluate(f"(() => {{ const p = __map.project([{lo}, {la}]); return [p.x, p.y]; }})()")
                    await pg.wait_for_timeout(300); await tap(*f); t = await text()
                    check("Building" not in t.split("Copy")[0][:400], f"{town}: open ground is not a building: {t[:60]!r}")
                    await pg.click("#sheetClose"); lo, la = spot(town, 0, 1); f = await pg.evaluate(f"(() => {{ const p = __map.project([{lo}, {la}]); return [p.x, p.y]; }})()")
                    await pg.wait_for_timeout(300); await tap(*f); t = await text()
                    check("Height not known yet" in t and not t.startswith("Building"), f"{town}: a building without a height says so, under the place's name: {t[:60]!r}")
                    await pg.click("#sheetClose")

                # a landmark mapped in parts (a 60 m block, a thin tower on it up to 100 m) is one building: one tag, and one height wherever it is tapped
                lng, lat = spot("plain", 1, 6); await pg.goto(url("parts", f"map=16/{lat + 0.0004:.5f}/{lng:.5f}/20/60")); await pg.wait_for_function("window.__map?.loaded()", timeout=40000); await rest()
                near = await pg.evaluate(f"(() => {{ const p = __map.project([{lng}, {lat}]); return [...document.querySelectorAll('#roofs span:not([hidden])')].map(e => [e.textContent, e.getBoundingClientRect()]).filter(([, r]) => Math.abs(r.x + r.width / 2 - p.x) < 45 && r.y < p.y && r.y > p.y - 160).map(([t]) => t); }})()")
                check(near == ["100 m"], f"a building mapped in parts has one tag, with its full height: {near}")
                at = lambda lo, la: pg.evaluate(f"(() => {{ const p = __map.project([{lo}, {la}]); return [p.x, p.y]; }})()")
                await tap(*await at(lng, lat)); t = await text(); check(t.startswith("Building, 60 m here, 100 m at its highest") and "60 m here, 100 m at its highest" in t[60:], f"a tap on its lower part: {t[:60]!r}")
                await pg.click("#sheetClose"); await pg.wait_for_timeout(300); await tap(*await at(lng - 57 / 108450, lat - 20 / 110600)); t = await text(); check(t.startswith("Building, about 25 m tall"), f"a neighbour that wraps around it is a building of its own: {t[:40]!r}")
                await pg.goto(url("parts2", f"map=16/{lat}/{lng}&at={lat + 0.00018:.5f},{lng:.5f}")); await pg.wait_for_function("/Building/.test(document.querySelector('#elevRow')?.textContent)", timeout=30000); t = await text()
                check("60 m here, 100 m at its highest" in t, "the same on the flat map")
                # two towers on one podium: a tag for each, and a tap gives the tower and the highest
                lng, lat = spot("plain", 4, 7); await pg.goto(url("twin", f"map=16.4/{lat + 0.0003:.5f}/{lng:.5f}/0/60")); await pg.wait_for_function("window.__map?.loaded()", timeout=40000); await rest()
                tags = [await e.inner_text() for e in await pg.query_selector_all("#roofs span:not([hidden])")]; check(tags.count("90 m") == 1 and tags.count("70 m") == 1 and "12 m" not in tags, f"both towers of a pair have their tag, the podium has none: {tags}")
                f = await at(lng + 50 / 108450, lat); await tap(f[0], f[1] - 40); t = await text(); check(t.startswith("Building, 70 m here, 90 m at its highest"), f"a tap on the lower tower, 45 m up: {t[:60]!r}")
                await pg.click("#sheetClose"); await rest(); await tap(*await at(lng + 50 / 108450, lat)); t = await text(); check(t.startswith("Building, 12 m here, 90 m at its highest"), f"and on the podium below it: {t[:60]!r}"); await pg.click("#sheetClose")
                # icons the towers hide are not meant by a tap; icons on open ground are
                async def withpoi(r): await r.fulfill(json={**A.STREETS, "layers": A.STREETS["layers"] + [{"id": "poi_r1", "type": "symbol", "source": "openmaptiles", "source-layer": "poi", "layout": {"text-field": ["get", "name"], "text-font": ["Noto Sans Regular"], "text-allow-overlap": True}}]})
                await pg.route("https://tiles.openfreemap.org/styles/**", withpoi); lng, lat = spot("plain", 3, 3)
                await pg.goto("about:blank"); await pg.goto(url("icons", f"map=15.6/{lat - 0.0005:.5f}/{lng:.5f}/20/60")); await pg.wait_for_function("window.__map?.loaded()", timeout=40000); await rest()
                for (lo, la), up, what, title in ((behind(spot("plain", 3, 3), 150), 0, "a car park behind the 330 m tower", "Building, about 330 m tall"), (spot("plain", -1.5, 1.5), 0, "a cafe on open ground", "Open Ground Cafe"), (behind(spot("plain", 3, 3), -45), 12, "the wall, 12 px over the cafe in front of it", "Corner Cafe")):
                    f = await pg.evaluate(f"(() => {{ const p = __map.project([{lo}, {la}]); return [p.x, p.y, __map.queryRenderedFeatures([p.x, p.y], {{ layers: ['poi_r1'] }}).length]; }})()")
                    await tap(f[0], f[1] - up); got = await text("#sheet .sh-title"); check(f[2] > 0 and got == title, f"a tap on {what}: {got!r}"); await pg.click("#sheetClose"); await pg.wait_for_timeout(300)
                await pg.unroute("https://tiles.openfreemap.org/styles/**", withpoi)

            async def settings():
                # the settings: stretch, colours, places to see; what they show is where the map goes
                await pg.goto(url("s", "map=12.3/13.37/77.68")); await pg.wait_for_function("window.__map?.loaded()", timeout=40000)
                await pg.click("#layersBtn"); await pg.click("[data-tool=heights]"); check("Heights" == await text("#panel h2") and await pg.locator("[data-stretch]").count() == 0, "Layers opens the height settings; the stretch belongs to 3D")
                await pg.check('#panel [data-view="3d"]'); await pg.wait_for_selector("[data-stretch]", timeout=20000); check("Heights" == await text("#panel h2"), "3D can be switched on there, and the settings stay open"); await rest()
                await pg.evaluate("window.__t = __map.terrain"); await pg.click('[data-stretch="3"]'); check((await cam())[3] == 3 and await pg.evaluate("window.__t === __map.terrain") and "stretched 3×" in await text("#legend"), "hills at 3 times their height")
                await pg.click('[data-stretch="1"]'); check((await cam())[3] == 1 and "stretched" not in await text("#legend"), "and at their true height")
                check("a difference of 600 m" in await text("#panel"), f"lowest, highest and the difference in words: {(await text('#panel'))[8:120]!r}")
                await pg.uncheck("[data-tint]"); await pg.click("#panel [data-close]"); await rest(); im = await shot("h_plaincolours"); t = await text("#legend")
                check(pixels(im, LAND_HIGH, 25) < 500 and "900 m to 1,500 m" in t, f"without the colours the numbers stay: {t!r}")
                await pg.click("#legend"); await pg.check("[data-tint]")
                for i, (name, la, lo, zoom) in enumerate((("Nandi Hills", 13.3702, 77.6835, 13.2), ("Mount Everest", 27.9881, 86.925, 11.6))):
                    if await pg.is_hidden("#panel"): await pg.click("#legend")
                    await pg.click(f"[data-see='{i}']"); await pg.wait_for_timeout(3500); await rest(); await pg.wait_for_timeout(1200)
                    z, pitch, _, ex = await cam(); c = await pg.evaluate("__map.getCenter().toArray()")
                    check(abs(c[1] - la) < 0.01 and abs(c[0] - lo) < 0.01 and abs(z - zoom) < 0.2 and pitch > 62 and ex == 2, f"{name}: {c[1]:.3f}, {c[0]:.3f}, zoom {z:.2f}, {pitch:.0f}°, ×{ex}")

            async def camera():
                # heights that arrive after the map has tilted: the camera still stands on the ground, and no tile is asked for again and again
                asked = {}
                async def late(r):
                    asked[r.request.url] = asked.get(r.request.url, 0) + 1; await asyncio.sleep(3); await r.fallback()
                view = "(() => { const t = __map.transform; return [t.zoom, t.pitch, t.bearing, t.elevation, __map.terrain ? __map.terrain.getElevationForLngLatZoom(t.center, t.tileZoom) : -1]; })()"
                async def exact(what, want, ground):
                    got = await pg.evaluate(view); check(all(abs(a - b) < 0.02 for a, b in zip(got, want)) and abs(got[3] - got[4]) < 1 and abs(got[4] - ground) < 40, f"{what}: zoom, tilt and direction as asked, the camera above the ground: {[round(x, 2) for x in got]}")
                await pg.route("https://tiles.mapterhorn.com/**", late); lo, la = spot("plain", 3, 3)
                await pg.goto(url("late", f"map=16/{la}/{lo}")); await pg.wait_for_function("window.__map?.loaded()", timeout=40000); await pg.click("#tiltBtn"); await pg.wait_for_timeout(1500); await rest()
                await exact("heights 3 s late", [16, 60, 0], 900); most = max(asked.values()); check(most <= 5, f"no height tile is asked for more than a few times (land colours, shading, hills, contours each need it): {most}")
                await pg.evaluate("location.hash = 'map=13.4/13.37/77.68/-60/64'"); await pg.wait_for_timeout(2500); await rest(); await exact("a tilted link opened in the same tab", [13.4, 64, -60], 3000)
                await pg.click("#legend"); await pg.click("[data-see='1']"); await pg.wait_for_timeout(3500); await rest(); await exact("Mount Everest from there", [11.6, 68, 25], 1800)
                await pg.unroute("https://tiles.mapterhorn.com/**", late)
                # a place picked right after an example is where the map stays
                await pg.click("#legend"); await pg.click("[data-see='0']"); await pg.wait_for_timeout(2700); await pg.fill("#q", "kolar"); await pg.wait_for_selector("#results li[data-i='0']", timeout=40000); await pg.click("#results li[data-i='0']")
                await pg.wait_for_timeout(2000); await rest(); await pg.wait_for_timeout(1500); c = await pg.evaluate("(() => { const p = __map.project([78.1, 13.1]); return [p.x, p.y]; })()"); check(60 < c[0] < 340 and 100 < c[1] < 540, f"a search result after an example stays on screen: {c}")
                # 3D while the live location keeps coming in, and with the contour library slow: the button answers at once, the tilt arrives, and flat means flat and north up
                async def later(r):
                    await asyncio.sleep(6); await r.fulfill(path=A.SCRIPTS["index.min.js"], headers={"Access-Control-Allow-Origin": "*"})
                await pg.goto("about:blank"); await pg.route("**/maplibre-contour@*/**", later); await ctx.grant_permissions(["geolocation"]); await ctx.set_geolocation({"latitude": 13.30, "longitude": 77.50, "accuracy": 20})
                await pg.goto(url("me", "map=13/13.30/77.50")); await pg.wait_for_function("window.__map?.loaded()", timeout=40000); await pg.click("#locateBtn"); await pg.wait_for_selector(".me", timeout=8000); await pg.wait_for_timeout(2500); await pg.click("#sheetClose")
                moving = True
                async def walk():
                    i = 0
                    while moving:
                        i += 1; await ctx.set_geolocation({"latitude": 13.30 + i * 0.00002, "longitude": 77.50, "accuracy": 20}); await asyncio.sleep(0.4)
                w = asyncio.create_task(walk())
                await pg.click("#tiltBtn"); await pg.wait_for_timeout(300); check(await pg.get_attribute("#tiltBtn", "aria-pressed") == "true" and await pg.is_visible("#legend"), "the button answers at once, contour lines or not")
                await pg.wait_for_function("__map.getPitch() > 55", timeout=20000); check(not await pg.evaluate("!!__map.getSource('contours')"), "and the map tilts before the contour lines are there, while you are being followed")
                await pg.wait_for_function("!!__map.getSource('contours')", timeout=20000); await rest()
                states = await pg.evaluate("Object.values(__map.style.sourceCaches.dem3d._tiles).map(t => t.state)"); check(states and set(states) == {"loaded"}, f"the height tiles count as loaded after the style has changed (else the map is never ready): {states}")
                await pg.evaluate("__map.jumpTo({bearing: 80})"); await pg.click("#tiltBtn"); await pg.wait_for_timeout(6000); f = await pg.evaluate("[__map.getPitch(), __map.getBearing(), __map.getMaxPitch()]")
                check(f == [0, 0, 0], f"3D off while moving: flat and north up: {f}")
                await pg.click("#tiltBtn"); await pg.wait_for_timeout(500); await pg.click("#tiltBtn"); await pg.wait_for_timeout(300); await pg.click("#tiltBtn"); await pg.wait_for_timeout(7000); z, pitch, _, ex = await cam(); check(pitch > 55 and ex >= 1, f"on, off, on again quickly: tilted: {pitch:.0f}°")
                moving = False; await w; await pg.unroute("**/maplibre-contour@*/**", later); await ctx.clear_permissions()

            async def hands():   # fingers on the raised map; the ground 3,500 m up shows every mistake in the camera's height
                cdp = await ctx.new_cdp_session(pg); touch = lambda kind, *at: cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": i} for i, (x, y) in enumerate(at)]})
                async def drag(a, b, n=12, dt=0.03, rest=0.3):
                    await touch("touchStart", a)
                    for i in range(1, n + 1): await touch("touchMove", (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)); await asyncio.sleep(dt)
                    await asyncio.sleep(rest); await touch("touchEnd")
                where = lambda: pg.evaluate("(() => { const t = __map.transform, w = 512 * 2 ** t.zoom, c = maplibregl.MercatorCoordinate.fromLngLat(t.center); return [t.zoom, t.pitch, t.bearing, c.x * w, c.y * w, t.elevation]; })()")
                late = {"s": 0}
                async def slow(r):
                    await asyncio.sleep(late["s"]); await r.fallback()
                await pg.route("https://tiles.mapterhorn.com/**", slow)
                # the finger is on the map when the heights arrive: same zoom, same tilt, and the map still follows the next drag
                await pg.goto(url("leh", "map=13/34.16/77.58")); await pg.wait_for_function("window.__map?.loaded()", timeout=40000); late["s"] = 3
                await pg.click("#tiltBtn"); await pg.wait_for_function("__map.getPitch() > 55", timeout=20000); await pg.wait_for_timeout(300); flat0 = (await where())[5]
                await drag((180, 300), (180, 360), 60, 0.07); late["s"] = 0; await pg.wait_for_timeout(1500); await rest(); a = await where()
                check(flat0 == 0 and abs(a[0] - 13) < 0.1 and abs(a[1] - 60) < 1 and abs(a[5] - 7000) < 1, f"heights that arrive during a drag at 3,500 m leave zoom and tilt alone: {[round(x, 2) for x in a]}")
                await drag((180, 300), (90, 300)); await pg.wait_for_timeout(1000); b_ = await where(); check(60 < b_[3] - a[3] < 140, f"and the map follows the next drag: {b_[3] - a[3]:.0f} px")
                # ground above the camera (the library alone would fail here): the zoom stays, the camera goes up
                a = await pg.evaluate("(() => { const t = __map.transform.clone(); t.elevation = 0; t.recalculateZoom(__map.terrain); return [t.zoom, t.elevation]; })()"); check(abs(a[0] - (await where())[0]) < 0.01 and abs(a[1] - 7000) < 1, f"ground higher than the camera: zoom {a[0]:.2f}, the camera above {a[1]:.0f} m")
                # a pinch over the zoom where the stretch changes ends where the fingers ask, for hills at 1× and 2×
                for z0, d0, d1, ex in ((13.7, 220, 176, 2), (13.35, 176, 220, 1)):
                    await pg.goto("about:blank"); await pg.goto(url(f"p{ex}", f"map={z0}/34.16/77.58/0/60")); await pg.wait_for_function("window.__map?.loaded()", timeout=40000); await rest(); a = await where()
                    await touch("touchStart", (200 - d0 / 2, 420), (200 + d0 / 2, 420))
                    for i in range(1, 13): d = d0 + (d1 - d0) * i / 12; await touch("touchMove", (200 - d / 2, 420), (200 + d / 2, 420)); await asyncio.sleep(0.03)
                    await asyncio.sleep(0.3); await touch("touchEnd"); await pg.wait_for_timeout(1200); await rest(); c = await where(); want = z0 + A.np.log2(d1 / d0); t = await text("#legend")
                    check(abs(c[0] - want) < 0.15 and (await cam())[3] == ex and ("stretched 2×" in t) == (ex == 2), f"pinch from {z0}: zoom {c[0]:.2f}, the fingers asked for {want:.2f}; hills {ex}×, and the legend says so")
                # a drag right after 3D is switched off moves the map, which then goes flat and north up
                await pg.goto("about:blank"); await pg.goto(url("off", "map=12.3/13.0/77.66/40/60")); await pg.wait_for_function("window.__map?.loaded()", timeout=40000); await rest()
                await pg.evaluate("document.querySelector('#tiltBtn').click()"); await pg.wait_for_function("__map.isMoving()", timeout=15000); a = await where()
                await touch("touchStart", (300, 420))
                for i in range(1, 21): await touch("touchMove", (300 - 10 * i, 420)); await asyncio.sleep(0.05)
                await asyncio.sleep(0.3); b_ = await where(); await touch("touchEnd"); await pg.wait_for_timeout(3000); c = await where()
                check(150 < A.np.hypot(b_[3] - a[3], b_[4] - a[4]) < 260 and c[1] == 0 and c[2] == 0 and await pg.evaluate("__map.getMaxPitch()") == 0, f"3D off, then a drag of 200 px: the map moves {A.np.hypot(b_[3] - a[3], b_[4] - a[4]):.0f} px and ends flat, north up: {c[1:3]}")
                # moves that end beside the place they were given (a card over half the map, a double tap) already stand on the ground there: no hop afterwards
                await pg.goto("about:blank"); await pg.goto(url("hop", "map=12.4/13.33/77.68/0/60")); await pg.wait_for_function("window.__map?.loaded()", timeout=40000); await rest()
                for what, js in (("a pan", "__map.panBy([0, -230], { duration: 700 })"), ("following your position", "__map.easeTo({ center: [77.68, 13.345], duration: 700, offset: [-25, -215] })"), ("a double tap", "__map.easeTo({ duration: 500, zoom: __map.getZoom() + 0.9, around: __map.unproject([200, 300]) })")):
                    hop = await pg.evaluate(f"new Promise(done => {{ const a = __map.transform.elevation; __map.once('moveend', () => {{ const e = __map.transform.elevation; setTimeout(() => done([a, e, __map.transform.elevation]), 1200); }}); {js}; }})")
                    check(abs(hop[0] - hop[2]) > 40 and abs(hop[1] - hop[2]) < 0.15 * abs(hop[0] - hop[2]), f"{what} ends at the height of the ground there: from {hop[0]:.0f} to {hop[1]:.0f}, at rest {hop[2]:.0f}"); await rest()
                # a search result picked while the 3D style is still on its way: the flight arrives, and is tilted there
                async def slowstyle(r):
                    await asyncio.sleep(1.2); await r.fallback()
                await pg.goto("about:blank"); await pg.goto(url("pick", "map=12/12.98/77.66")); await pg.wait_for_function("window.__map?.loaded()", timeout=40000); await pg.fill("#q", "kolar"); await pg.wait_for_selector("#results li[data-i='0']", timeout=40000)
                await pg.route("https://tiles.openfreemap.org/styles/**", slowstyle); await pg.evaluate("document.querySelector('#tiltBtn').click()"); await pg.wait_for_timeout(700); await pg.click("#results li[data-i='0']")
                await pg.wait_for_timeout(5000); await rest(); z, pitch, _, _ = await cam(); check(abs(z - 7.96) < 0.1 and pitch > 55, f"a place picked while 3D is loading: arrived at zoom {z:.2f}, tilt {pitch:.0f}°")
                await pg.unroute("https://tiles.openfreemap.org/styles/**", slowstyle); await pg.unroute("https://tiles.mapterhorn.com/**", slow)

            async def flat():
                # terrain by itself: colours and numbers on the flat map; 3D on top of it leaves it on afterwards
                await pg.goto(url("t", "map=12.3/13.37/77.68")); await pg.wait_for_function("window.__map?.loaded()", timeout=40000)
                await pg.click("#layersBtn"); await pg.check('[data-view="terrain"]'); await pg.click("#layersBtn"); await rest(); im = await shot("h_flat"); z, pitch, _, ex = await cam()
                check(pitch == 0 and ex == 0 and pixels(im, LAND_HIGH, 40) > 3000 and "stretched" not in await text("#legend"), "the land heights work on the flat map too")
                await pg.click("#tiltBtn"); await rest(); await pg.click("#tiltBtn"); await pg.wait_for_timeout(1500); await rest(); check((await cam())[1] == 0 and await pg.is_visible("#legend"), "leaving 3D keeps the land heights that were on before")
                await pg.click("#layersBtn"); await pg.check("input[name=base][value=satellite]"); await pg.click("#layersBtn"); await rest(); check("to 1,500 m" in await text("#legend"), f"over satellite pictures: numbers instead of colours: {await text('#legend')!r}")
                await pg.click("#layersBtn"); await pg.check("input[name=base][value=streets]"); await pg.uncheck('[data-view="terrain"]'); await pg.click("#layersBtn"); await rest(False); check(await pg.is_hidden("#legend"), "the legend goes with the last height view")
                # names in Arabic, Urdu, Hebrew …: the add-on that shapes them loads when the first one comes (a version the library can't load hides them, and other names with them)
                await pg.evaluate("() => { __map.addSource('ar', { type: 'geojson', data: { type: 'Point', coordinates: __map.getCenter().toArray() } }); __map.addLayer({ id: 'ar', type: 'symbol', source: 'ar', layout: { 'text-field': 'دبي', 'text-font': ['Noto Sans Regular'], 'text-allow-overlap': true } }); }")
                try: await pg.wait_for_function("maplibregl.getRTLTextPluginStatus() === 'loaded' && __map.queryRenderedFeatures({ layers: ['ar'] }).length === 1", timeout=15000)
                except Exception: pass
                rtl = await pg.evaluate("[maplibregl.getRTLTextPluginStatus(), __map.queryRenderedFeatures({ layers: ['ar'] }).length]"); check(rtl == ["loaded", 1], f"a name in Arabic is drawn: {rtl}")
                # flat map: a tap on a tall building says how tall; at sea there is no land to colour
                lo, la = spot("plain", 3, 3); await pg.goto(url("d", f"map=16/{la}/{lo}&at={la:.5f},{lo:.5f}")); await pg.wait_for_function("/Building/.test(document.querySelector('#elevRow')?.textContent) && /sea level/.test(document.querySelector('#elevRow').textContent)", timeout=30000)
                t = await text(); check("About 330 m tall" in t and "floors" not in t and not t.startswith("Building"), f"flat map: the building's height below the place's rows: {t[t.find('Height'):][:140]!r}")
                check(t.find("Village") < t.find("Height"), "on the flat map the borders come first")

            async def screens():
                # every screen: the 3D button is in view, and nothing covers it, the other buttons or a card's close button
                for name, w, h, touch in (("phone", 360, 640, True), ("phone on its side", 800, 360, True), ("desktop", 1366, 680, False), ("desktop at 250%", 546, 272, False), ("desktop site on a phone", 980, 2000, True)):
                    cx = await b.new_context(viewport={"width": w, "height": h}, has_touch=touch, is_mobile=touch, **({"screen": {"width": 412, "height": 860}} if h == 2000 else {}))
                    pz = await cx.new_page(); await routes(pz); await pz.goto(f"http://localhost:{PORT}/#map=15.6/12.9874/77.6618/20/60"); await pz.wait_for_selector("#legend .lg-bar", timeout=60000)
                    free = """ids => ids.filter(q => { const e = document.querySelector(q), r = e.getBoundingClientRect(), x = r.x + r.width / 2, y = r.y + r.height / 2; return r.left < 0 || r.top < 0 || r.right > innerWidth + 1 || r.bottom > innerHeight + 1 || !e.contains(document.elementFromPoint(x, y)); })"""
                    bad = await pz.evaluate(free, ["#tiltBtn", "#helpBtn", "#locateBtn", "#legend", "#exploreBtn", "#savedBtn"]); await pz.screenshot(path=OUT / f"h_ui_{w}x{h}.png")
                    await pz.click("#legend"); await pz.wait_for_timeout(400); bad += [f"panel: {x}" for x in await pz.evaluate(free, ["#panel [data-close]", "#helpBtn", "#locateBtn", "#exploreBtn", "#savedBtn"])]
                    await pz.click("#panel [data-close]"); await pz.click("#exploreBtn")
                    # a message is on the screen and beside the legend and the buttons
                    bad += await pz.evaluate("""() => { const t = document.querySelector('#toast'), b = q => document.querySelector(q).getBoundingClientRect(); t.textContent = 'Only a rough position so far (within about 3 km). Better outdoors, or with GPS on.'; t.hidden = false;
                        const r = b('#toast'), out = r.left < 0 || r.top < 0 || r.right > innerWidth || r.bottom > innerHeight ? ['message off the screen'] : [];
                        return out.concat(['#helpBtn', '#locateBtn', '#tiltBtn', '#searchbox', '#legend', '#tabs'].filter(q => { const o = b(q); return r.left < o.right && r.right > o.left && r.top < o.bottom && r.bottom > o.top; }).map(q => 'message over ' + q)); }""")
                    check(not bad, f"{name}: nothing covers the 3D button, the legend, the tabs or a close button {bad}")
                    await cx.close()

            for part in (button, buildings, settings, camera, hands, flat, screens):
                if not sys.argv[1:] or part.__name__ in sys.argv[1:]: await part()
            check(not errors, f"no page errors {errors[:3]}")
            await b.close()
    finally:
        srv.kill()
    print(f"\n{len(A.FAIL)} failed" if A.FAIL else "\nall passed"); sys.exit(1 if A.FAIL else 0)


if __name__ == "__main__":
    asyncio.run(main())
