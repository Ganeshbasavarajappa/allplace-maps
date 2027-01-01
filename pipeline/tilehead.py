"""Where each tile file reaches, read from its header (PMTiles v3, no libraries needed).

build.json's `bounds` = {file key: [west, south, east, north, first zoom, last zoom]}: with it the app opens only the files that
cover the place on screen, instead of the headers of all of them.
"""
import json
import struct
from pathlib import Path


def header(path: Path) -> list | None:
    with open(path, "rb") as f:
        b = f.read(127)
    if b[:7] != b"PMTiles" or b[7] != 3:
        return None
    w, s, e, n = (x / 1e7 for x in struct.unpack_from("<iiii", b, 102))
    return [round(w, 4), round(s, 4), round(e, 4), round(n, 4), b[100], b[101]]


def write_bounds(web: Path):
    """Puts the bounds of every file in web/tiles into web/build.json."""
    bj = web / "build.json"
    b = json.loads(bj.read_text())
    found = {p.stem: header(p) for p in sorted((web / "tiles").glob("*.pmtiles"))}
    b["bounds"] = {k: v for k, v in found.items() if v}
    bj.write_text(json.dumps(b))
