#!/usr/bin/env python3
"""Country facts for the "Countries of the world" panel: web/countries.json (kept in git, about 100 KB).

Usage: python pipeline/countries.py countries.json ne_countries_ind.geojson, then pipeline/country_facts.py (it puts in newer population figures)
  countries.json          https://github.com/mledoze/countries (ODbL): capital, currency, languages, neighbours, calling code
  ne_countries_ind.geojson  Natural Earth, as used by pipeline/build.py (public domain): population estimate, name on the map, extent
"""
import json
import sys
from pathlib import Path

facts, ne = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:3])


def bbox(g):
    parts = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    big = max(parts, key=lambda p: abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p[0], p[0][1:]))))   # the mainland: overseas parts and 180° would spoil the view
    xs, ys = [c[0] for c in big[0]], [c[1] for c in big[0]]
    return [round(v, 2) for v in (min(xs), min(ys), max(xs), max(ys))]


shapes = {}
for f in ne["features"]:
    p = f["properties"]
    shapes.setdefault(p.get("ADM0_A3"), (p, bbox(f["geometry"])))
    shapes.setdefault(p.get("ISO_A3_EH"), (p, bbox(f["geometry"])))
out = []
for c in sorted(facts, key=lambda c: c["name"]["common"]):
    if c["cca3"] == "ATA" or (c["cca2"].startswith("X") and c["cca2"] != "XK"):   # what ISO lists, and Kosovo
        continue
    p, box = shapes.get(c["cca3"]) or shapes.get({"UNK": "KOS", "XKX": "KOS"}.get(c["cca3"])) or ({}, None)
    idd = c.get("idd") or {}
    first = {"PS": "ILS", "EH": "MAD", "CK": "NZD"}.get(c["cca2"])   # the one in people's pockets
    if first in (c.get("currencies") or {}):
        c["currencies"] = {first: c["currencies"][first], **c["currencies"]}
    if c["cca2"] == "ZW":   # nine are allowed there: its own and the one most used
        c["currencies"] = {k: v for k, v in sorted(c["currencies"].items(), reverse=True) if k in ("ZWG", "USD")}
    suf = idd.get("suffixes") or []
    row = {"c": c["cca2"], "a": c["cca3"], "n": c["name"]["common"], "o": c["name"]["official"], "m": c["name"]["common"] if p else "",
           "cap": ", ".join(c.get("capital") or []), "r": c.get("region") or "", "s": c.get("subregion") or "",
           "cur": [f"{v['name']} ({v['symbol']})" if v.get("symbol") else v["name"] for v in (c.get("currencies") or {}).values()][:3],
           "cu": list(c.get("currencies") or {})[:3], "lang": list((c.get("languages") or {}).values())[:12], "area": round(c["area"], 2) if 0 < (c.get("area") or 0) < 10 else max(0, round(c.get("area") or 0)), "nb": c.get("borders") or [],
           "tel": (idd.get("root") or "") + (suf[0] if len(suf) == 1 else f" {', '.join(suf)}" if idd.get("root") == "+1" and 1 < len(suf) < 5 else ""), "un": bool(c.get("unMember") or c.get("unRegionalGroup")), "ind": bool(c.get("independent")), "sea": not c.get("landlocked"),
           "dm": ((c.get("demonyms") or {}).get("eng") or {}).get("m") or "",   # what its citizens are called, for the link to visa rules
           "alt": sorted({x for x in [*(c.get("altSpellings") or []), *(v["common"] for v in (c["name"].get("native") or {}).values()), p.get("NAME_HI") or "", *(x for x in (p.get("NAME"), p.get("NAME_EN"), p.get("ADMIN")) if x and "." not in x)]
                          if len(x) > 2 and x != c["name"]["common"]})[:14]}
    if p.get("POP_EST"):
        row["pop"], row["py"] = round(p["POP_EST"]), p.get("POP_YEAR")
    if c["cca3"] == "IND":
        box = [68.1, 6.7, 97.4, 37.1]   # the Survey of India outline
        row["lang"] = ["Hindi and English (Union government)", "22 scheduled languages, such as Bengali, Kannada, Tamil and Urdu"]
    if box:
        row["b"] = box
    if c.get("latlng"):
        row["ll"] = [c["latlng"][1], c["latlng"][0]]
    out.append(row)
dst = Path(__file__).resolve().parents[1] / "web" / "countries.json"
dst.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(len(out), "countries and territories,", dst.stat().st_size // 1024, "KB;", sum("pop" in r for r in out), "with population")
