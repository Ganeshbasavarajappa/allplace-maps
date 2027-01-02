"""Spelling-tolerant search (issue #26), made at deploy time from the built search shards (web/search/*.json).

1. Renamed places. For each old name in ALIASES whose new name starts the name of a country, state, district or taluk,
   a row with the old name that points to that place: "Belgaum (Belagavi)", "Bombay City (Mumbai City)". Such rows
   carry "a": 1, so running this again replaces them instead of adding more. Names that begin with an article get one
   without it: "Mont-Saint-Michel (Le Mont-Saint-Michel)", "Hague (The Hague)".
2. A sound-alike index. web/search/~<first 3 letters of the skeleton>.json = {shard key: [[skeleton, row index], ...]}
   for every name, where skeleton() keeps the first letter and the consonants, with common spelling variants folded
   together (ph/f, w/v, q/k, z/j, an h after a consonant, doubled letters): Bangalore and Bengaluru are both "bnglr",
   Tumkur and Tumakuru "tmkr", Chhattisgarh and Chattisgarh "ctsgr". web/app.js skeleton() must make the same ones.

3. What each area is divided into: web/search/~~<country>.json = {"": its states, "<state>": its districts}, and for India also
   ~~india-<state>.json = {"<district>": its taluks}. Names as area_key() writes them, lists of [name, fid].

usage: python pipeline/search_index.py [web/search]
"""
import gzip
import hashlib
import json
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

# old name -> current name, mostly where the old one doesn't sound like the new one (other sound-alikes, such as Simla
# or Trichinopoly-style spellings, need no entry). Only those whose current name starts a name in the index are used.
ALIASES = {
    # Karnataka's twelve renamed cities, 2014: all of them, so each old name is an exact match whatever its skeleton
    "Bangalore": "Bengaluru", "Mangalore": "Mangaluru", "Mysore": "Mysuru", "Belgaum": "Belagavi", "Bellary": "Ballari",
    "Bijapur": "Vijayapura", "Chikmagalur": "Chikkamagaluru", "Gulbarga": "Kalaburagi", "Hospet": "Hosapete",
    "Hubli": "Hubballi", "Shimoga": "Shivamogga", "Tumkur": "Tumakuru",
    # elsewhere in India
    "Bombay": "Mumbai", "Madras": "Chennai", "Calcutta": "Kolkata", "Gurgaon": "Gurugram", "Allahabad": "Prayagraj",
    "Poona": "Pune", "Baroda": "Vadodara", "Cochin": "Kochi", "Trivandrum": "Thiruvananthapuram",
    "Calicut": "Kozhikode", "Quilon": "Kollam", "Alleppey": "Alappuzha", "Cannanore": "Kannur", "Palghat": "Palakkad",
    "Trichur": "Thrissur", "Trichy": "Tiruchirappalli", "Tanjore": "Thanjavur", "Tuticorin": "Thoothukudi",
    "Benares": "Varanasi", "Banaras": "Varanasi", "Ooty": "Udhagamandalam", "Pondicherry": "Puducherry",
    "Orissa": "Odisha", "Uttaranchal": "Uttarakhand", "Faizabad": "Ayodhya", "Hoshangabad": "Narmadapuram",
    "Aurangabad": "Chhatrapati Sambhajinagar", "Osmanabad": "Dharashiv", "Ahmednagar": "Ahilyanagar", "Mewat": "Nuh",
    "Panjim": "Panaji", "Vizag": "Visakhapatnam", "Conjeevaram": "Kanchipuram",
    # countries and states elsewhere
    "Burma": "Myanmar", "Ceylon": "Sri Lanka", "Siam": "Thailand", "Persia": "Iran", "Holland": "Netherlands",
    "Swaziland": "Eswatini", "Czech Republic": "Czechia", "Macedonia": "North Macedonia", "Kiev": "Kyiv",
    "Peking": "Beijing", "Saigon": "Ho Chi Minh", "Rangoon": "Yangon", "Canton": "Guangzhou", "Constantinople": "Istanbul",
}
ALIAS_LAYERS = {"country", "state", "district", "taluk"}
THE = re.compile(r"^the\s+(?=\S{3})", re.I)
LE = re.compile(r"^(?:l['’]\s*|l[ae]s?\s+)(?=\S{3})", re.I)   # where people speak French: one town in seven there has an article
FRENCH = ("France", "Belgium", "Switzerland", "Luxembourg", "Canada", "Réunion", "Martinique", "Guadeloupe", "French Guiana", "Haiti", "Mauritius")


def norm(s: str) -> str:   # as in pipeline/build.py (and norm() in web/app.js)
    s = unicodedata.normalize("NFKD", str(s).lower())
    return "".join(ch for ch in s if ch.isalnum())


def shard_key(name: str) -> str:   # as in pipeline/build.py (and shardKey() in web/app.js)
    n = norm(name)
    return n[:3] if n[:1].isdecimal() or unicodedata.name(n[:1] or " ", "").startswith("LATIN") else n[:2]


def fold(s: str) -> str:   # lower case without accents, keeping spaces: for matching whole words
    s = unicodedata.normalize("NFKD", str(s).lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def skeleton(name: str) -> str:
    s = norm(name).replace("ph", "f").replace("w", "v").replace("q", "k").replace("z", "j")
    s = re.sub(r"([bcdfgjklmnpqrstvx])h+", r"\1", s)   # aspirates and digraphs: bh, chh, dh, kh, sh, th, zh (now jh)…
    s = re.sub(r"(.)\1+", r"\1", s)                    # doubled letters
    return s[:1] + re.sub(r"[aeiouy]", "", s[1:])


def read(p: Path):   # plain, or already gzipped by pipeline/pack.py
    b = p.read_bytes()
    return json.loads(gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b)


def area_key(name: str) -> str:   # as areaKey() in web/app.js: one source writes "Jammu & Kashmir", another "Jammu and Kashmir"
    return norm(re.sub(r"\band\b|&", " ", name, flags=re.I))


def divisions(shards: dict) -> dict:
    files = defaultdict(lambda: defaultdict(list))
    states = {(area_key(r["p"]), area_key(r["n"])) for rows in shards.values() for r in rows if r["l"] == "state"}
    for rows in shards.values():
        for r in rows:
            if r["l"] not in ("state", "district", "taluk") or r.get("d") or r["n"].startswith("Disputed"):
                continue
            *within, top = r["p"].split(", ")
            if r["l"] == "state":
                file, part = area_key(r["p"]), ""
            elif r["l"] == "taluk":
                file, part = f"india-{area_key(top)}", area_key(", ".join(within))
            elif r.get("v") == "in":
                file, part = "india", area_key(r["p"])
            elif within or (area_key(top), area_key(r["n"])) in states:   # abroad: "Illinois, United States"; Iowa County in Iowa doesn't repeat the name
                file, part = area_key(top), area_key(", ".join(within) or r["n"])
            else:
                continue   # its state is not known
            files[file][part].append([r["n"], r["f"]])
    return {f: {p: v for p, v in parts.items() if len(v) > 1 or area_key(v[0][0]) != p} for f, parts in files.items()}   # not a state that is its own only district


def towns_in_sights(shards: dict, sights: Path) -> set:
    """Wikidata has Cologne as a Roman city and Frankfurt as a tourist attraction. In the lists of famous places they are the towns that they are, and the search has the town alone.
    spots.py knows a town by GeoNames' main name (Köln); here is the one in English too. Other names don't count: Nineveh is one of Mosul's, and has its ruins. Returns the files of the
    search that changed."""
    towns, found, changed = defaultdict(list), {}, set()
    for rows in shards.values():
        for r in rows:
            if (r["l"] == "town" or r["l"] == "spot" and r.get("k") == "city") and r.get("i", 3) <= 2 and not r.get("d"):
                x, y = r.get("c") or [(r["b"][0] + r["b"][2]) / 2, (r["b"][1] + r["b"][3]) / 2]
                towns[norm(r["n"])].append((x, y, r["i"]))
    for p in sorted(sights.glob("*.json")):
        parts, n = json.loads(p.read_text(encoding="utf-8")), len(found)
        for place in (x for places in parts.values() for x in places):
            name, kind, lng, lat, fid = place[:5]
            least = {"sight": 2, "fort": 1, "ruins": 1}.get(kind)   # ruins and castles: of a town of 100,000 people or more
            if least and norm(name) not in ("taxila", "pachacamac") and any(i <= least and abs(x - lng) < 0.3 and abs(y - lat) < 0.2 for x, y, i in towns.get(norm(name), ())):   # there the ruins and the town beside them are two places
                place[1], found[fid] = "city", name
        if len(found) > n or any(x[4] in found for places in parts.values() for x in places):
            p.write_text(json.dumps(parts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for key, rows in shards.items():
        keep = [r for r in rows if not (r["l"] == "spot" and r["f"] in found and r.get("k") in ("sight", "fort", "ruins"))]
        if len(keep) < len(rows):
            rows[:] = keep
            changed.add(key)
    print(f"towns among the famous places: {len(found)} {sorted(found.values())[:60]}")
    return changed


def main(folder: str = "web/search"):
    out = Path(folder)
    shards = {p.stem: read(p) for p in sorted(out.glob("*.json")) if not p.stem.startswith("~")}
    for p in out.glob("~*.json"):
        p.unlink()
    changed = set()
    for key, rows in shards.items():   # a fresh start for the alias rows
        if any(r.get("a") for r in rows):
            rows[:] = [r for r in rows if not r.get("a")]
            changed.add(key)
        for r in rows:
            r.pop("o", None)
    changed |= towns_in_sights(shards, out.parent / "sights")

    # 1. renamed places
    new = {fold(v) for v in ALIASES.values()}
    by_old = defaultdict(list)
    for old, cur in ALIASES.items():
        by_old[fold(cur)].append(old)
    added = defaultdict(list)
    for key, rows in shards.items():
        for r in rows:
            if r["l"] not in ALIAS_LAYERS or r.get("d"):
                continue
            f = fold(r["n"])
            for cur in new:
                if f.startswith(cur) and (len(f) == len(cur) or not f[len(cur)].isalnum()):
                    olds = [old + r["n"][len(cur):] for old in by_old[cur]]
                    for n in olds:
                        added[shard_key(n)].append({**r, "n": n, "d": r["n"], "a": 1, "o": olds})
                    r["o"] = r.get("o", []) + olds   # directions find "Mysore (M Corp.)" for Mysuru by this
                    changed.add(key)
    renamed, bare = sum(len(v) for v in added.values()), 0
    for rows in shards.values():
        for r in rows:
            m = None if r.get("d") or r["n"][:1] not in "TtLl" else THE.match(r["n"]) or (LE.match(r["n"]) if r["l"] in ("town", "district", "spot") and r.get("p", "").endswith(FRENCH) else None)
            if m:
                n = r["n"][m.end():]
                added[shard_key(n)].append({**r, "n": n, "d": r["n"], "a": 1})
                bare += 1
    for key, rows in added.items():
        shards.setdefault(key, []).extend(rows)
        changed.add(key)
    for key in changed:
        (out / f"{key}.json").write_text(json.dumps(shards[key], ensure_ascii=False, separators=(",", ":")))

    # 2. the sound-alike index
    index = defaultdict(lambda: defaultdict(list))
    n = 0
    for key, rows in shards.items():
        for i, r in enumerate(rows):
            s = norm(r["n"])
            if len(s) < 4 or any(ch.isdigit() for ch in s) or not unicodedata.name(s[0], "").startswith("LATIN"):
                # short names, codes (PINs, postcodes) and names in other scripts: as typed only
                continue
            sk = skeleton(r["n"])
            if len(sk) >= 3:
                index[sk[:3]][key].append([sk, i])
                n += 1
    size, digest = 0, hashlib.sha256()
    for k in sorted(index):
        text = json.dumps(index[k], ensure_ascii=False, separators=(",", ":"))
        (out / f"~{k}.json").write_text(text)
        size += len(text.encode())
        digest.update(k.encode() + text.encode())
    # 3. what each area is divided into
    areas = divisions(shards)
    for k in sorted(areas):
        text = json.dumps({p: sorted(v) for p, v in sorted(areas[k].items())}, ensure_ascii=False, separators=(",", ":"))
        (out / f"~~{k}.json").write_text(text)
        digest.update(k.encode() + text.encode())
    for key in sorted(changed):
        digest.update(key.encode() + json.dumps(shards[key], ensure_ascii=False, separators=(",", ":")).encode())
    # the app puts this in the search files' URLs (?v=<built>-<search>), so a browser never mixes an old shard with a new index
    build = out.parent / "build.json"
    if build.exists():
        b = json.loads(build.read_text())
        b["search"] = digest.hexdigest()[:10]
        build.write_text(json.dumps(b, ensure_ascii=False, separators=(",", ":")))
    print(f"{renamed} renamed-place rows, {bare} without their article; sound-alike index: {n} names in {len(index)} files, {size / 1e6:.1f} MB; divisions of {len(areas)} countries and Indian states")


if __name__ == "__main__":
    main(*sys.argv[1:])
