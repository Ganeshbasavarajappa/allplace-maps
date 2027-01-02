"""Gzip the search and shape files in place, at deploy time, so the site stays under GitHub Pages' 1 GB limit.
The names stay *.json; the app recognises gzip by its first bytes (readJSON in web/app.js). Safe to run twice.

If the site is close to the limit all the same, the files for downloads (web/shapes) go, a layer at a time: without one the
app joins the border from the map's tiles (shapeOf() in web/app.js), as it does for every other country.

usage: python pipeline/pack.py [web]"""
import gzip
import shutil
import sys
from pathlib import Path

ROOM, LIMIT = 985e6, 1e9   # leave out files for downloads above the first, stop the deploy above the second
SPARE = ("police", "ac", "ward", "pc", "taluk", "district")   # the least asked for first


def size(folder: Path) -> int:
    return sum(f.stat().st_size for f in folder.rglob("*") if f.is_file())


def main(web: str = "web"):
    before = after = n = 0
    for d in ("search", "shapes"):
        for p in (Path(web) / d).rglob("*.json"):
            b = p.read_bytes()
            if b[:2] != b"\x1f\x8b":
                z = gzip.compress(b, 9, mtime=0)
                p.write_bytes(z)
                before, after, n = before + len(b), after + len(z), n + 1
    print(f"packed {n} files: {before / 1e6:.0f} MB -> {after / 1e6:.0f} MB")
    total = size(Path(web))
    shapes = {lid: size(Path(web) / "shapes" / lid) for lid in SPARE}
    print(f"whole site: {total / 1e6:.0f} MB, files for downloads: " + ", ".join(f"{lid} {s / 1e6:.1f}" for lid, s in shapes.items()))
    for lid in SPARE:
        if total > ROOM and shapes[lid]:
            shutil.rmtree(Path(web) / "shapes" / lid)
            total -= shapes[lid]
            print(f"::warning::Close to GitHub Pages' 1 GB limit: the files for downloads of the layer {lid} are left out ({shapes[lid] / 1e6:.0f} MB), {total / 1e6:.0f} MB now. The app takes those borders from the map's tiles")
    if total > LIMIT:
        sys.exit("::error::The site is over GitHub Pages' 1 GB limit: drop or shrink a layer")


if __name__ == "__main__":
    main(*sys.argv[1:])
