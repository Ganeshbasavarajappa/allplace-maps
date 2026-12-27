"""Pictures of real places on the published site, with the real map data: the other tests only know synthetic tiles.
It judges nothing; look at the pictures and the notes (after each deploy they are on the live-check branch).

setup: pip install playwright && python -m playwright install chromium
usage: python tests/live_check.py https://ganeshbasavarajappa.github.io/allplace-maps/ shots"""
import asyncio, json, sys, time, urllib.request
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


async def main(site, out):
    out.mkdir(parents=True, exist_ok=True); notes = [published(site)]
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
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
