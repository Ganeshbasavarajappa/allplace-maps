#!/usr/bin/env python3
"""Named places people look for that are not borders: cities worldwide, temples, peaks, waterfalls, dams, forts, beaches, camps…

Runs after build.py, on its own cache key, so changing it doesn't rebuild the borders (50 minutes):
  python pipeline/spots.py build     downloads GeoNames and Overture and writes build/spots/{spot.pmtiles, rows.json.gz, info.json}
  python pipeline/spots.py merge     (every deploy) puts them into web/: tiles, search files, build.json. Safe to repeat.

Sources: GeoNames (CC BY 4.0); waterfalls, dams, peaks, viewpoints and camp sites © OpenStreetMap contributors (ODbL) and sights
in India (CDLA-Permissive 2.0 and Apache 2.0), both via Overture Maps.
"""
import gzip
import json
import os
import shutil
import subprocess
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
OUT, WEB = ROOT / "build" / "spots", ROOT / "web"

# kind -> group: the map view that draws it (city: not drawn, the base map labels cities)
GROUP = {"city": "city", **dict.fromkeys(("falls", "dam", "lake", "beach", "spring", "boat", "river"), "water"),
         **dict.fromkeys(("peak", "volcano", "pass", "cave", "view", "camp", "glacier"), "hike"),
         **dict.fromkeys(("temple", "worship", "fort", "palace", "monument", "ruins", "museum", "park", "zoo", "garden", "fun", "island"), "sights")}
# GeoNames feature code -> kind
GN = {"FLLS": "falls", "DAM": "dam", "LK": "lake", "LKS": "lake", "RSV": "lake", "BCH": "beach", "SPNT": "spring", "GYSR": "spring", "STM": "river", "STMS": "river",
      "MT": "peak", "PK": "peak", "MTS": "peak", "HLL": "peak", "VLC": "volcano", "PASS": "pass", "CAVE": "cave", "GLCR": "glacier",
      "TMPL": "temple", "SHRN": "worship", "MSTY": "worship", "MSQE": "worship", "CH": "worship", "FT": "fort", "CSTL": "fort", "PAL": "palace", "MNMT": "monument",
      "RUIN": "ruins", "ANS": "ruins", "ARCH": "monument", "PYR": "monument", "MUS": "museum", "PRK": "park", "RESW": "park", "RESN": "park", "ZOO": "zoo", "GDN": "garden", "AMUS": "fun", "ISL": "island"}
# how many other names a feature needs outside India: a rough sign that it is known beyond its own village
NEED = {"falls": 1, "dam": 2, "lake": 4, "beach": 2, "spring": 2, "river": 5, "peak": 4, "volcano": 0, "pass": 2, "cave": 1, "glacier": 4, "temple": 1, "worship": 4,
        "fort": 2, "palace": 2, "monument": 2, "ruins": 2, "museum": 2, "park": 2, "zoo": 0, "garden": 1, "fun": 1, "island": 4}
# Overture's place categories (India only), in the old names and those of its 2026 taxonomy -> kind
CATS = [(f"^(?:{w})$", k) for w, k in (
    ("temple|(hindu|buddhist|jain)_(temple|place_of_worship)", "temple"), ("sikh_temple|mosque|church_cathedral|.*_church|synagogue|shinto_shrines?|convents_and_monasteries|.*place_of_worship|shrine|religious_landmark", "worship"),
    ("fort|castle", "fort"), ("palace", "palace"), ("monument|memorial_site", "monument"), ("landmark_and_historical_building|historic_site|sculpture_statue", "?"), ("museum|.*_museum", "museum"),
    ("national_park|state_park|nature_reserve|wildlife_sanctuary", "park"), ("zoo|aquarium", "zoo"), ("botanical_garden", "garden"), ("amusement_park|water_park", "fun"), ("beach", "beach"),
    ("boat_tours?|boat_rental_and_training|boating_places?|rafting_kayaking_area|canoe_and_kayak_hire_service|jet_skis_rental|parasailing_ride_service|sailing_area|snorkeling|surfing|windsurfing_center|.*diving_center", "boat"),
    ("campground", "camp"), ("lookout|observatory", "view"), ("waterfall", "falls"), ("cave", "cave"), ("lake", "lake"), ("dam", "dam"), ("mountain", "peak"), ("island", "island"))]
# "historic site" is a catch-all that also holds housing projects and shops: such a place is kept only when its name says what it is
BY_NAME = [("temple", r"temple|mandir|devasthan|devalaya|kovil|gudi$|ashram"), ("worship", r"masjid|mosque|church|dargah|gurudwara|gurdwara|vihar[ae]?$|basadi|monastery"), ("falls", r"falls$|waterfall"), ("dam", r"\bdam$"),
           ("cave", r"\bcaves?$"), ("fort", r"\b(fort|qila|quila|killa|durg)\b"), ("palace", r"\b(palace|mahal)$"), ("museum", r"museum"), ("beach", r"beach$"), ("view", r"view ?point"),
           ("ruins", r"\bruins\b|archaeolog"), ("monument", r"\b(monument|memorial|samadhi|smarak|statue|minar|tomb|maqbara|stupa|gopuram|stambha?|cenotaph|step ?well|baoli)\b")]
# places people have asked for: added only if no source has them
MUST = [{"name": "Sabarimala", "alt": "Shabarimala;Sabarimalai;Sabarimala Ayyappa Temple;ശബരിമല;ಶಬರಿಮಲೆ;சபரிமலை;శబరిమల;सबरीमाला", "k": "temple", "lat": 9.4346, "lon": 77.0814, "n": 20}]
INDIA_BOX = (67.5, 6.0, 98.0, 37.6)


def geonames(pd, build):
    f = build.fetch("geonames_all.zip", "https://download.geonames.org/export/dump/allCountries.zip")
    cols = ["id", "name", "ascii", "alt", "lat", "lon", "cls", "code", "cc", "cc2", "a1", "a2", "a3", "a4", "pop", "ele", "dem", "tz", "mod"]
    keep = []
    with zipfile.ZipFile(f).open("allCountries.txt") as fh:
        for d in pd.read_csv(fh, sep="\t", names=cols, quoting=3, dtype=str, keep_default_na=False, chunksize=400_000, usecols=["name", "ascii", "alt", "lat", "lon", "cls", "code", "cc", "pop", "ele"]):
            d["pop"] = pd.to_numeric(d["pop"], errors="coerce").fillna(0).astype(int)
            d["n"] = d["alt"].str.count(",") + (d["alt"] != "")
            ind = d["cc"] == "IN"
            city = (d["cls"] == "P") & ~d["code"].isin(["PPLX", "PPLH", "PPLQ", "PPLW"]) & (d["code"].isin(["PPLC", "PPLA"]) | (d["pop"] >= 1000) & ~ind | (d["pop"] >= 50_000))   # India's smaller ones are in the village layer
            d["k"] = d["code"].map(GN).where(d["cls"].isin(["H", "T", "S", "L"]), "").fillna("")
            d.loc[(d["cls"] == "S") & (d["code"] == "PRK"), "k"] = "park"
            d.loc[city, "k"] = "city"
            need = d["k"].map(NEED).fillna(0)
            d.loc[ind, "need"] = need[ind].clip(upper=0)
            d.loc[~ind, "need"] = need[~ind]
            river = ind & (d["k"] == "river") & (d["n"] < 2)
            tank = ind & (d["k"] == "lake") & (d["n"] < 1)
            d = d[(d["k"] != "") & (d["n"] >= d["need"]) & ~river & ~tank].copy()
            d["cap"] = d["code"] == "PPLC"
            d["alt"] = d["alt"].str.replace(",", ";")
            keep.append(d[["name", "ascii", "alt", "lat", "lon", "k", "pop", "ele", "n", "cap"]])
    g = pd.concat(keep, ignore_index=True)
    g["src"] = 0
    return g


def overture_base(pd, build):
    """Waterfalls and dams worldwide; peaks, viewpoints and camp sites in India, elsewhere only those with a Wikidata entry."""
    x0, y0, x1, y1 = INDIA_BOX
    inside = f"(bbox.xmin BETWEEN {x0} AND {x1} AND bbox.ymin BETWEEN {y0} AND {y1})"
    part = lambda t, kinds, where: f"""
        SELECT CASE class {' '.join(f"WHEN '{c}' THEN '{k}'" for c, k in kinds.items())} END AS k, names.primary AS name, names.common['en'] AS en, wikidata AS wd,
               (bbox.xmin + bbox.xmax) / 2 AS lon, (bbox.ymin + bbox.ymax) / 2 AS lat
        FROM read_parquet('{{rel}}/theme=base/type={t}/*', hive_partitioning=1)
        WHERE class IN ({', '.join(f"'{c}'" for c in kinds)}) AND names.primary IS NOT NULL AND ({where})"""
    b = build.overture("spots_base", " UNION ALL ".join([
        part("water", {"waterfall": "falls", "hot_spring": "spring", "geyser": "spring"}, "true"),
        part("infrastructure", {"dam": "dam", "viewpoint": "view", "camp_site": "camp"}, f"class = 'dam' OR wikidata IS NOT NULL OR {inside}"),
        part("land", {"peak": "peak", "volcano": "volcano", "cave_entrance": "cave", "beach": "beach"}, f"wikidata IS NOT NULL OR {inside}")]))
    b["alt"] = b["en"].fillna("")
    b["n"] = b["wd"].notna() * 3
    b["src"] = 1
    return b


SIGHTS = """
        SELECT names.primary AS name, names.common['en'] AS en, {cat} AS cat, confidence AS conf, (bbox.xmin + bbox.xmax) / 2 AS lon, (bbox.ymin + bbox.ymax) / 2 AS lat
        FROM read_parquet('{rel}/theme=places/type=place/*', hive_partitioning=1)
        WHERE bbox.xmin BETWEEN {x0} AND {x1} AND bbox.ymin BETWEEN {y0} AND {y1} AND names.primary IS NOT NULL AND confidence >= 0.75
          AND regexp_matches({cat}, '{words}')"""


def category_column():
    import duckdb
    rel = json.loads((OUT / "rel.json").read_text())["rel"]
    con = duckdb.connect()
    con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
    cols = {c for c, in con.execute(f"SELECT column_name FROM (DESCRIBE SELECT * FROM read_parquet('s3://overturemaps-us-west-2/release/{rel}/theme=places/type=place/*', hive_partitioning=1))").fetchall()}
    use = [c for c, col in (("categories.primary", "categories"), ("taxonomy.primary", "taxonomy"), ("basic_category", "basic_category")) if col in cols]
    print("place categories from:", use)
    return f"coalesce({', '.join([*use, chr(39) * 2])})"


def overture_sights(pd, build):
    """Sights in India from Overture's places theme. Its category column has changed name between releases: take what is there."""
    x0, y0, x1, y1 = INDIA_BOX
    words = "|".join(w for w, _ in CATS)
    cat = category_column() if not os.environ.get("OVERTURE_RELEASE") else "categories.primary"
    p = build.overture("spots_sights", SIGHTS.format(cat=cat, x0=x0, x1=x1, y0=y0, y1=y1, words=words, rel="{rel}"))
    p["k"] = ""
    for w, k in reversed(CATS):
        p.loc[p["cat"].str.contains(w, regex=True, na=False), "k"] = k
    vague = p["k"] == "?"
    p.loc[vague, "k"] = ""
    for k, w in reversed(BY_NAME):
        p.loc[vague & p["name"].str.contains(f"(?:{w})", case=False, regex=True, na=False), "k"] = k
    many = ~vague & p["k"].isin(["temple", "worship"])   # hundreds of thousands: only those the source is sure of
    p = p[(p["k"] != "") & (~many | (p["conf"] >= 0.95)) & p["name"].str.len().between(3, 60)].sort_values("conf", ascending=False, kind="stable")
    p = p[~p["k"].isin(["temple", "worship"]) | (p["k"].isin(["temple", "worship"]).cumsum() <= 40_000)].copy()
    print("sights in India:", p["k"].value_counts().to_dict())
    p["alt"], p["n"], p["src"] = p["en"].fillna(""), 0, 2
    return p


def other_names(name, alt, build, limit, india):
    """The most useful other names: one for each beginning (that is how the search finds them), the most common beginnings first."""
    main = build.norm(name)
    groups = defaultdict(list)
    for a in dict.fromkeys(x.strip() for x in str(alt).split(";")):
        n = build.norm(a)
        if len(n) < 3 or main.startswith(n) or n.startswith(main) or len(a) > 50 or "://" in a or (a.isupper() and len(a) <= 4):
            continue
        groups[build.shard_key(a)].append(a)
    if not india:
        groups.pop(build.shard_key(name), None)
    order = sorted(groups.values(), key=lambda g: (-len(g), len(g[0])))
    return [min(g, key=len) for g in order[:limit]]


def write_out(g, zoom, build):
    """The places as tiles and as search rows."""
    src = OUT / "spot.geojsonl"
    rows = []
    with open(src, "w") as f:
        for r, z in zip(g.to_dict("records"), zoom):
            name, india = build.tidy(r["name"]), r["country"] == "India"
            limit = (8 if r["i"] == 0 else 5 if r["i"] == 1 else 2 if r["i"] == 2 else 1) if not india else 8 if r["src"] == 3 else 5
            alts = other_names(name, f"{r['ascii']};{r['alt']}", build, limit, india)
            if not city_drawn(r):
                p = {"fid": r["fid"], "name": name, "k": r["k"], "g": r["g"], "i": int(r["i"])}
                if r["ele"] > 0:
                    p["ele"] = int(r["ele"])
                latin = next((a for a in alts if a.isascii()), "") if not name[:1].isascii() else ""
                if latin:
                    p["en"] = latin
                f.write(json.dumps({"type": "Feature", "tippecanoe": {"minzoom": int(z)}, "properties": p, "geometry": {"type": "Point", "coordinates": [round(r["lon"], 5), round(r["lat"], 5)]}},
                                   ensure_ascii=False, separators=(",", ":")) + "\n")
            row = {"n": name, "l": "spot", "f": r["fid"], "p": ", ".join(dict.fromkeys(x for x in ((r["district"], r["state"]) if india else (r["country"],)) if x)),
                   "c": [round(r["lon"], 4), round(r["lat"], 4)], "i": int(r["i"]), "k": r["k"]}
            rows.append(row)
            rows += [{**row, "n": a, "d": name} for a in alts]
    subprocess.run(["tippecanoe", "-q", "-f", "-o", str(OUT / "spot.pmtiles"), "-Z4", "-z10", "-l", "spot", "-r1", "-P", "--use-attribute-for-id=fid",
                    "--maximum-tile-bytes=1200000", "--drop-densest-as-needed", str(src)], check=True)
    with gzip.open(OUT / "rows.json.gz", "wt", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))
    src.unlink()
    return len(g), rows


def make():
    import numpy as np
    import pandas as pd
    import geopandas as gpd
    import build

    OUT.mkdir(parents=True, exist_ok=True)
    sets, partial = [geonames(pd, build)], False
    print("GeoNames:", sets[0]["k"].value_counts().to_dict())
    try:
        b = overture_base(pd, build)
        (OUT / "rel.json").write_text(json.dumps({"rel": build.REPORT["notes"]["overture release"]}))
        print("Overture base:", b["k"].value_counts().to_dict())
        sets.append(b)
        sets.append(overture_sights(pd, build))
    except Exception as e:
        print(f"::warning::Overture spots left out: {type(e).__name__}: {e}")
        if (OUT / "info.json").exists():
            sys.exit("keeping the older places, which have them")
        partial = True   # better than none, but not kept for later runs
    d = pd.concat(sets, ignore_index=True)
    must = pd.DataFrame(MUST).assign(src=3)
    d = pd.concat([d, must], ignore_index=True)
    d["name"] = d["name"].astype(str).str.strip()
    d["lat"], d["lon"] = d["lat"].astype(float), d["lon"].astype(float)
    d["alt"] = d["alt"].fillna("")
    for c, v in (("pop", 0), ("n", 0), ("cap", False), ("ele", ""), ("ascii", "")):
        d[c] = d[c].where(d[c].notna(), v)
    d["ele"] = pd.to_numeric(d["ele"], errors="coerce").fillna(0).astype(int)
    # the same place from two sources: same kind and name within about 5 km; the first source wins and keeps its other names
    d["key"] = d["name"].map(build.norm)
    d = d[d["key"].str.len() >= 3]
    d["g"] = d["k"].map(GROUP)
    d = d.sort_values(["src", "n"], ascending=[True, False], kind="stable")
    shift = [(0, 0), (0.025, 0.025)]   # two grids, so that a pair on the edge of a square of one is inside a square of the other
    for dx, dy in shift:
        d = d[~pd.DataFrame({"k": d["key"], "g": d["g"], "x": ((d["lon"] + dx) / 0.05).round(), "y": ((d["lat"] + dy) / 0.05).round()}).duplicated()]
    if (d["src"] < 3).any():   # a place asked for is there already if a source has it nearby under any kind
        for i in d.index[d["src"] == 3]:
            near = d[(d["src"] < 3) & (abs(d["lat"] - d.at[i, "lat"]) < 0.05) & (abs(d["lon"] - d.at[i, "lon"]) < 0.05) & d["key"].str.startswith(d.at[i, "key"][:8])]
            print("asked for:", d.at[i, "name"], "| in the sources:", near["name"].tolist()[:5])
            near_same = near[near["key"] == d.at[i, "key"]]
            d = d.drop(near_same.index)   # ours has the names in every script
    d = d.reset_index(drop=True)
    g = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d["lon"], d["lat"]), crs=4326)
    t = gpd.read_parquet(build.fetch("LGD_Districts.parquet"), columns=["dtname", "stname", "geometry"])
    build.BUILT["district"] = gpd.GeoDataFrame({"name": t.dtname.map(build.tidy), "state": t.stname.map(build.tidy)}, geometry=t.geometry.values).set_crs(4326, allow_override=True)   # India's are enough here
    where = build.admin_parents(g, None)
    for c in ("district", "state", "country"):
        g[c] = where[c].values
    ind = (g["country"] == "India").values
    # importance: 0 = capitals and cities of a million, 1 = known widely, 2 = known in its region, 3 = the rest
    pop, n = g["pop"].values, g["n"].values
    city = (g["k"] == "city").values
    g["i"] = np.where(city, np.select([g["cap"].astype(bool).values | (pop >= 1_000_000), pop >= 100_000, pop >= 10_000], [0, 1, 2], 3), np.select([n >= 12, n >= 5], [1, 2], 3))
    zoom = np.select([g["i"] == 1, g["i"] == 2], [5, 7], np.where(np.isin(g["k"], ["temple", "worship", "monument", "museum", "camp", "view", "boat"]), 10, 9))
    fid = [build.hash_code(f"spot|{k}|{nm}|{a:.3f}|{o:.3f}") for k, nm, a, o in zip(g["k"], g["name"], g["lat"], g["lon"])]
    g["fid"] = fid
    g = g[~g["fid"].duplicated()]
    zoom = pd.Series(zoom, index=range(len(d))).loc[g.index].values
    print(len(g), "places,", int(ind.sum()), "in India;", g["k"].value_counts().to_dict())

    # The whole site must stay under 1 GB: if these places take too much of it, the least known ones outside India go first
    for lowest in (4, 3, 2, 1):   # 4: all; 3: without the obscure peaks, dams, passes and rivers; then by importance
        plain = g["k"].isin(["peak", "dam", "pass", "river", "lake", "island"]) & (g["i"] == 3)
        keep = ((g["country"] == "India") | (g["i"] <= lowest) & (~plain | (lowest == 4)) | (g["src"] == 3)).values
        count, rows = write_out(g[keep], zoom[keep], build)
        tiles, packed = (OUT / "spot.pmtiles").stat().st_size / 1e6, (OUT / "rows.json.gz").stat().st_size / 1e6
        print(f"importance up to {lowest}: {count} places, tiles {tiles:.0f} MB, search rows {packed:.0f} MB")
        if tiles <= 45 and packed <= 25:
            break
    beginnings = Counter(build.shard_key(r["n"]) for r in rows)
    print("largest search files (rows):", beginnings.most_common(10))
    info = {"built": datetime.now(timezone.utc).strftime("%Y%m%d%H%M"), "count": count, "rows": len(rows), "kinds": dict(Counter(g["k"])), "partial": partial,
            "mb": round((OUT / "spot.pmtiles").stat().st_size / 1e6, 1)}
    (OUT / "info.json").write_text(json.dumps(info))
    print(info)


def city_drawn(r):   # the base map labels cities, so they are only in the search
    return r["k"] == "city"


def merge():
    import unicodedata
    if not (OUT / "info.json").exists():
        return print("::warning::no spots to merge: search has borders, stations and airports only")
    info = json.loads((OUT / "info.json").read_text())
    shutil.copy(OUT / "spot.pmtiles", WEB / "tiles" / "spot.pmtiles")
    with gzip.open(OUT / "rows.json.gz", "rt", encoding="utf-8") as f:
        rows = json.load(f)
    # other names of countries (USA, Bharat, Србија) point at the country on the map
    from search_index import read, shard_key
    folder, shards = WEB / "search", {}

    def shard(k):
        if k not in shards:
            p = folder / f"{k}.json"
            shards[k] = [r for r in read(p) if r["l"] != "spot" and not r.get("w")] if p.exists() else []
        return shards[k]

    for p in folder.glob("*.json"):   # a fresh start when run again
        if not p.stem.startswith("~") and b'"l":"spot"' in (gzip.decompress(b) if (b := p.read_bytes())[:2] == b"\x1f\x8b" else b):
            shard(p.stem)
    for c in json.loads((WEB / "countries.json").read_text(encoding="utf-8")):
        main = next((r for r in shard(shard_key(c["m"])) if r["l"] == "country" and r["n"] == c["m"]), None) if c["m"] else None
        if main:
            for a in {c["n"], c["o"], *c["alt"]} - {c["m"]}:
                if len(shard_key(a)) >= 2:
                    shard(shard_key(a)).append({**main, "n": a, "d": c["n"] if a != c["n"] else c["m"], "w": 1})
    for r in rows:
        k = shard_key(r["n"])
        if len(k) >= 2:
            shard(k).append(r)
    for k, v in shards.items():
        (folder / f"{k}.json").write_text(json.dumps(v, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    bj = WEB / "build.json"
    b = json.loads(bj.read_text())
    b["layers"] = [x for x in b["layers"] if x != "spot"] + ["spot"]
    b.setdefault("counts", {})["spot"] = info["count"]
    b["spots"] = info["built"]
    bj.write_text(json.dumps(b))
    print(f"{info['count']} places merged: {len(rows)} search rows, {info['mb']} MB of tiles")


if __name__ == "__main__":
    {"build": make, "merge": merge}[sys.argv[1]]()
