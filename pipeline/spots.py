#!/usr/bin/env python3
"""Named places people look for that are not borders: cities worldwide, landmarks, museums, temples, peaks, waterfalls, dams, forts…

Runs after build.py, on its own cache key, so changing it doesn't rebuild the borders (50 minutes):
  python pipeline/spots.py build     downloads GeoNames and Overture and writes build/spots/{spot.pmtiles, rows.json.gz, info.json}
  python pipeline/spots.py merge     (every deploy) puts them into web/: tiles, search files, build.json. Safe to repeat.

Sources: GeoNames (CC BY 4.0); landmarks worldwide from Wikidata (CC0), read from QLever, the University of Freiburg's copy of it;
waterfalls, dams, peaks, viewpoints and camp sites © OpenStreetMap contributors (ODbL) and sights in India (CDLA-Permissive 2.0 and
Apache 2.0), both via Overture Maps.
"""
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
OUT, WEB = ROOT / "build" / "spots", ROOT / "web"

# kind -> group: the map view that draws it (city: not drawn, only in the search: the base map labels cities, seas and deserts)
GROUP = {"city": "city", "region": "city", **dict.fromkeys(("falls", "dam", "lake", "beach", "spring", "boat", "river", "canal"), "water"),
         **dict.fromkeys(("peak", "volcano", "pass", "cave", "view", "camp", "glacier", "canyon", "nature"), "hike"),
         **dict.fromkeys(("temple", "worship", "fort", "palace", "monument", "ruins", "museum", "park", "zoo", "garden", "fun", "island", "tower", "bridge", "stadium", "square", "uni", "theatre", "market", "sight"), "sights")}
# Landmarks from Wikidata: kind, the fewest languages with a Wikipedia article about one, its classes there (with all their
# subclasses). A place of several classes gets the first kind that fits (and "ruins" before "worship").
LANDMARKS = [
    ("falls", 3, "Q34038"), ("volcano", 6, "Q8072"), ("canyon", 6, "Q150784"), ("cave", 4, "Q35509"), ("beach", 4, "Q40080"), ("spring", 5, "Q177380"), ("glacier", 8, "Q35666"), ("pass", 8, "Q133056"),
    ("temple", 4, "Q842402 Q5393308 Q845945 Q199451 Q180987"), ("worship", 8, "Q2977 Q163687 Q160742 Q44613 Q32815 Q34627 Q16970 Q44539"),   # Hindu, Buddhist, Shinto, pagoda, stupa | cathedral … mosque, synagogue, church, any other temple
    ("fort", 5, "Q23413 Q1785071 Q57831 Q57821"), ("palace", 5, "Q16560 Q751876"), ("ruins", 6, "Q839954 Q109607 Q267596"),   # … ruins, archaeological site, ancient Greek temple
    ("museum", 6, "Q33506 Q1007870"),   # after those: the Forbidden City and the Colosseum are museums too
    ("bridge", 6, "Q12280"), ("monument", 6, "Q12516 Q162875 Q143912 Q179700 Q4989906 Q5003624 Q483453 Q82117"), ("tower", 6, "Q12518 Q11303 Q39715"),
    ("theatre", 6, "Q153562 Q1060829 Q24354 Q7075"), ("stadium", 8, "Q483110 Q641226"), ("zoo", 5, "Q43501 Q2281788"), ("garden", 5, "Q167346 Q1107656"), ("fun", 5, "Q194195 Q2416723"),
    ("park", 6, "Q46169 Q179049 Q22698"), ("market", 5, "Q330284 Q11315"), ("square", 7, "Q174782 Q79007"), ("uni", 14, "Q3918"), ("dam", 6, "Q12323"), ("canal", 10, "Q12284"),
    ("island", 20, "Q23442"), ("lake", 15, "Q23397"), ("peak", 14, "Q8502"),
    ("bridge", 12, "Q44377"), ("stadium", 12, "Q1076486 Q1777138"), ("ruins", 12, "Q152081"),   # tunnels; race tracks and other sports grounds; concentration camps, as historic sites
    ("nature", 12, "Q631305 Q954501 Q107679 Q185113 Q45776 Q39816 Q43742 Q43197 Q170321 Q4421 Q187223 Q160091"),   # rock formations, arches, cliffs, capes, fjords, valleys, oases, deltas, wetlands, forests, lagoons, plains
    ("park", 12, "Q473972 Q158454"), ("sight", 6, "Q9259 Q570116 Q2319498 Q184358"),   # other protected areas; World Heritage, tourist attractions, landmarks, reefs
    ("sight", 12, "Q27686 Q133215 Q875157 Q39614 Q194188 Q130003 Q676050 Q15243209"),   # hotels, casinos, resorts, cemeteries, spaceports, ski resorts, old towns, historic districts
    ("sight", 30, "Q41176"),   # any other building that is known in 30 languages: parliaments, headquarters …
    ("region", 25, "Q46831 Q8514 Q34763 Q165 Q9430 Q39594 Q37901 Q33837 Q75520")]   # mountain ranges, deserts, peninsulas, seas, oceans, bays, straits, archipelagos, plateaus
KNOWN = 20   # with articles in this many languages, a landmark is also found by its name in other languages
LANGS = "fr es de it pt nl pl ru uk tr ar fa he hi bn mr ta te kn ml gu pa ur ne si th vi id ja zh ko el sv cs hu ro sr".split()
BIG = {"lake", "island", "park", "peak", "volcano", "canyon", "glacier", "beach", "region", "canal", "nature"}   # their points may lie kilometres apart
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


MISSING = []   # answers that this build does without: it is not kept for later runs then
_refused = False   # the service gave no answer to one question after all tries: the next ones get a single try


def sparql(name: str, query: str, pd, build):
    """Rows from Wikidata, by way of QLever: its public copy answers in a second what Wikidata's own service gives up on.
    An answer is kept in build/spots/src, for a run in which the service refuses."""
    global _refused
    f, older = build.RAW / f"wikidata_{name}.csv", OUT / "src" / f"wikidata_{name}.csv"
    if not f.exists():
        build.RAW.mkdir(parents=True, exist_ok=True)
        tmp, code = f.with_suffix(".part"), ""
        text = ("PREFIX wd: <http://www.wikidata.org/entity/> PREFIX wdt: <http://www.wikidata.org/prop/direct/> PREFIX wikibase: <http://wikiba.se/ontology#> "
                "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> PREFIX skos: <http://www.w3.org/2004/02/skos/core#> " + query)
        for wait in (20,) if _refused else (20, 90, 240, 480, 900):   # it refuses (429) after about eight questions in a row: a pause before each, a longer one after a refusal
            time.sleep(wait)
            r = subprocess.run(["curl", "-sSL", "--compressed", "--max-time", "300", "-A", "everyplace-maps data build (github.com/Ganeshbasavarajappa)", "-w", "%{http_code}",
                                "-H", "Accept: text/csv", "--data-urlencode", f"query={text}", "-o", str(tmp), "https://qlever.dev/api/wikidata"], stdout=subprocess.PIPE, text=True)
            code = r.stdout if r.returncode == 0 else f"{r.stdout}, curl error {r.returncode}"   # a transfer that was cut off still says 200
            if code == "200":
                break
            print(f"  Wikidata {name}: answer {code}", flush=True)
        else:
            _refused = True
        if code == "200" and tmp.read_bytes()[:200].lstrip(b"\xef\xbb\xbf").startswith(b"item"):
            tmp.replace(f)
            older.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, older)
        elif older.exists():
            print(f"::warning::Wikidata {name}: answer {code}, the one of an earlier build is used")
            shutil.copy(older, f)
        else:
            raise RuntimeError(f"Wikidata {name}: answer {code} {tmp.read_bytes()[:200]!r}" if tmp.exists() else f"Wikidata {name}: answer {code}")
    d = pd.read_csv(f, dtype=str, keep_default_na=False)
    d["q"] = pd.to_numeric(d["item"].str.extract(r"Q(\d+)>?$")[0], errors="coerce")
    return d[d["q"].notna()].assign(q=lambda x: x["q"].astype("int64"))


def still_there(w, pd, build):
    """Leaves out what was pulled down. Wikidata's end date (P576) alone does not say it: for Machu Picchu it is the year when its people left, for
    Hagia Sophia that of the two churches before it. So ruins stay; what was begun after the last end stands; an end up to 1700 (so Wikidata writes
    "17th century") makes a building a historic site; a later one counts, unless the place is a listed monument (the Frauenkirche in Dresden, rebuilt after the war)."""
    g = sparql("gone", """SELECT DISTINCT ?item ?gone ?from ?listed WHERE { ?item wdt:P576 ?gone . ?item wikibase:sitelinks ?links . FILTER (?links >= 3) ?item wdt:P625 ?at .
        OPTIONAL { ?item wdt:P571 ?from } OPTIONAL { ?item wdt:P1435 ?listed } }""", pd, build)
    year = lambda c: pd.to_numeric(g[c].str.extract(r"^\+?(-?\d+)-\d\d-")[0], errors="coerce")
    g = pd.DataFrame({"q": g["q"], "end": year("gone"), "start": year("from"), "listed": g["listed"] != ""}).groupby("q").max()
    g = g[g["end"].notna() & ~(g["start"] >= g["end"])]
    end, listed = w["q"].map(g["end"]), w["q"].isin(g.index[g["listed"]])
    w = w.assign(k=w["k"].mask((end <= 1700) & ~w["k"].isin([*BIG, "falls", "cave", "pass", "spring", "sight", "fort", "palace", "temple"]), "ruins"))
    out = (end > 1700) & ~listed & ~w["k"].isin(["ruins", "sight"])
    print("landmarks that are gone:", int(out.sum()), w[out].sort_values("n", ascending=False)["name"].head(40).tolist(), "| historic sites now:", w[(end <= 1700)].sort_values("n", ascending=False)["name"].head(12).tolist())
    return w[~out]


def landmarks(pd, build):
    """Landmarks worldwide, by how many languages have a Wikipedia article about them (n), with their Wikidata numbers (q)."""
    parts = []
    for i in range(0, len(LANDMARKS), 8):   # several kinds in one question
        classes = " ".join(f'(wd:{c} {least} "{at}-{kind}")' for at, (kind, least, cs) in enumerate(LANDMARKS) if i <= at < i + 8 for c in cs.split())
        d = sparql(f"marks{i // 8}", f"""SELECT DISTINCT ?item ?kind ?name ?at ?links WHERE {{ VALUES (?class ?least ?kind) {{ {classes} }}
            ?item wdt:P31/wdt:P279* ?class . ?item wikibase:sitelinks ?links . FILTER (?links >= ?least) ?item wdt:P625 ?at . ?item rdfs:label ?name . FILTER (LANG(?name) = "en") }}""", pd, build)
        at = d["at"].str.extract(r"(?i)^\s*POINT\s*\(\s*(-?[\d.]+(?:e-?\d+)?)\s+(-?[\d.]+(?:e-?\d+)?)\s*\)")   # mountains on Mars come with their planet in front
        d["lon"], d["lat"], d["n"] = pd.to_numeric(at[0]), pd.to_numeric(at[1]), pd.to_numeric(d["links"])
        d["turn"], d["k"] = d["kind"].str.extract(r"^(\d+)")[0].astype(int), d["kind"].str.replace(r"^\d+-", "", regex=True)
        parts.append(d[d["lon"].notna() & d["lat"].notna()])
        print("  landmarks:", parts[-1]["k"].value_counts().to_dict(), flush=True)
    w = pd.concat(parts, ignore_index=True).sort_values("turn", kind="stable")
    w = w[~((w["k"] == "worship") & w["q"].isin(set(w["q"][w["k"] == "ruins"])))].drop_duplicates("q")[["q", "name", "lat", "lon", "n", "k"]]
    w = w[~((w["k"] == "sight") & w["name"].str.contains(r"(?i)\b(?:station|airport)$"))]   # have layers of their own
    try:
        w = still_there(w, pd, build)
    except Exception as e:
        print(f"::warning::landmarks with those that were pulled down: {type(e).__name__}: {e}")
        MISSING.append("gone")
    w["alt"], w["h"] = "", False
    try:
        famous, some, got = sorted(w["q"][w["n"] >= KNOWN]), 4000, []   # by their numbers, some at a time: asked by kind, in one question, the service gave up
        for i in range(0, len(famous), some):
            try:
                got.append(sparql(f"names{i // some}", f"""SELECT DISTINCT ?item ?alt WHERE {{ VALUES ?item {{ {' '.join(f'wd:Q{q}' for q in famous[i:i + some])} }}
                    {{ ?item skos:altLabel ?alt . FILTER (LANG(?alt) = "en") }} UNION {{ ?item rdfs:label ?alt . FILTER ({' || '.join(f'LANG(?alt) = "{x}"' for x in LANGS)}) }} }}""", pd, build))
            except Exception as e:   # the others still count; the next run asks again
                print(f"::warning::some landmarks without their names in other languages: {type(e).__name__}: {e}")
                MISSING.append(f"names{i // some}")
        o = pd.concat(got)
        names = o[~o["alt"].str.contains(";")].groupby("q")["alt"].agg(lambda a: ";".join(dict.fromkeys(a)))
        w["alt"] = w["q"].map(names).fillna("")
    except Exception as e:
        print(f"::warning::landmarks without their names in other languages: {type(e).__name__}: {e}")
    try:
        h = sparql("heritage", "SELECT DISTINCT ?item WHERE { ?item wdt:P1435 wd:Q9259 }", pd, build)
        w["h"] = w["q"].isin(set(h["q"]))
    except Exception as e:
        print(f"::warning::World Heritage sites not marked: {type(e).__name__}: {e}")
    w["both"] = None
    try:   # places that two to four of today's countries share
        cs = json.loads((WEB / "countries.json").read_text(encoding="utf-8"))
        known = {build.norm(x): c["n"] for c in cs for x in (*c["alt"], c["o"], c["n"])}
        wide = " ".join("wd:" + c for k, _, cl in LANDMARKS if k in ("peak", "volcano", "pass", "falls", "lake", "glacier", "dam", "canyon", "bridge", "island", "region", "canal", "park", "cave") for c in cl.split())
        o = sparql("countries", f"""SELECT DISTINCT ?item ?country WHERE {{ VALUES ?class {{ {wide} }} ?item wdt:P31/wdt:P279* ?class . ?item wikibase:sitelinks ?links . FILTER (?links >= 12)
            ?item wdt:P17 ?c . ?c rdfs:label ?country . FILTER (LANG(?country) = "en") }}""", pd, build)
        o["country"] = o["country"].map(lambda x: known.get(build.norm(x)))
        o = o[o["country"].notna()].groupby("q")["country"].agg(lambda x: sorted(set(x)))
        w["both"] = w["q"].map(o[o.map(len).between(2, 4)].map(" / ".join))
    except Exception as e:
        print(f"::warning::landmarks on a border show one country: {type(e).__name__}: {e}")
    w["src"] = -1
    print("landmarks:", len(w), w["k"].value_counts().to_dict(), "| World Heritage:", int(w["h"].sum()), "| with other names:", int((w["alt"] != "").sum()))
    return w


PLUGS = {"NEMA 1-15": "A", "NEMA 5-15": "B", "Europlug": "C", "AC power plugs and sockets: British and related types": "D", "Type E": "E", "Schuko": "F", "BS 1363": "G", "Type H": "H", "AS/NZS 3112": "I",
         "SN 441011": "J", "Type K": "K", "Type L": "L", "BS 546": "M", "IEC 60906-1": "N"}   # the names of Wikidata's items


def power(pd, build):
    """The sockets of every country: {"IN": ["CDM", "230"]} (plug types, volts), for the country cards."""
    p = sparql("plugs", 'SELECT DISTINCT ?item ?iso ?plug WHERE { ?item wdt:P297 ?iso . ?item wdt:P2853 ?p . ?p rdfs:label ?plug . FILTER (LANG(?plug) = "en") }', pd, build)
    v = sparql("volts", "SELECT DISTINCT ?item ?iso ?volts WHERE { ?item wdt:P297 ?iso . ?item wdt:P2884 ?volts }", pd, build)
    types, volts = p.assign(t=p["plug"].map(PLUGS)).dropna(subset="t").groupby("iso")["t"].agg(lambda s: "".join(sorted(set(s)))), pd.to_numeric(v["volts"], errors="coerce")
    volts = volts[volts.between(90, 260)].groupby(v["iso"]).agg(lambda s: " or ".join(str(round(x)) for x in sorted(set(s))[:2]))
    out = {c: [types.get(c, ""), volts.get(c, "")] for c in sorted({*types.index, *volts.index}) if len(c) == 2}
    if len(out) < 150 and not os.environ.get("WORLD_SAMPLE"):
        raise RuntimeError(f"only {len(out)} countries")
    return out


def join_landmarks(w, d, build, np):
    """A landmark that another source has too becomes one place, with the names of both. They are the same if one's name is among the
    other's names and they are close: 1.5 km, or 15 km for lakes, islands and mountains, 80 km for a national park. Returns w completed, and d without those."""
    cell, grid = 0.15, defaultdict(list)
    d = d.reset_index(drop=True)
    keep = ~d["k"].isin(["city"])
    for i, (x, y, n, a, sub) in enumerate(zip(d["lon"], d["lat"], d["name"], d["alt"], keep)):
        if sub:
            grid[int(x // cell), int(y // cell)].append((i, x, y, {build.norm(t) for t in (n, *str(a).split(";")) if t}))
    gone, alts, ele = set(), [], []
    for x, y, n, a, k in zip(w["lon"], w["lat"], w["name"], w["alt"], w["k"]):
        vast = k == "park" and re.search(r"(?i)national park|(nature|game|national|biosphere) reserve|wildlife", n)   # the middle of the Serengeti is not the same spot for everyone
        mine, far, more, high = {build.norm(t) for t in (n, *str(a).split(";")) if t}, 80 if vast else 15 if k in BIG else 1.5, [a] if a else [], 0
        cx, cy, c = int(x // cell), int(y // cell), max(np.cos(np.radians(y)), 0.05)
        reach, up = (1, 1) if k not in BIG else (int(np.ceil(far / 111 / c / cell)), int(np.ceil(far / 111 / cell)))
        for gx in range(cx - reach, cx + reach + 1):
            for gy in range(cy - up, cy + up + 1):
                for i, px, py, names in grid.get((gx, gy), ()):
                    if np.hypot((px - x) * c, py - y) * 111 <= far and mine & names:
                        gone.add(i)
                        more += [d.at[i, "name"], d.at[i, "alt"]]
                        high = high or d.at[i, "ele"]
        alts.append(";".join(t for t in more if t))
        ele.append(high)
    print(f"landmarks also in other sources: {len(gone)}")
    return w.assign(alt=alts, ele=ele), d.drop(index=sorted(gone))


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
        if len(n) < 3 or main.startswith(n) or n.startswith(main) or len(a) > 50 or "://" in a or (a.isupper() and len(a) <= 4) or (a.isascii() and a == a.lower()):   # lower case: Chinese syllables ("bei ru a ze lu")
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
            limit = (10 if r["i"] == 0 else 6 if r["i"] == 1 else 2 if r["i"] == 2 else 1) if not india else 8 if r["src"] == 3 else 5
            alts = other_names(name, f"{r['ascii']};{r['alt']}", build, limit, india)
            if not city_drawn(r):
                p = {"fid": r["fid"], "name": name, "k": r["k"], "g": r["g"], "i": int(r["i"])}
                if r["ele"] > 0:
                    p["ele"] = int(r["ele"])
                latin = next((a for a in alts if a.isascii()), "") if not name[:1].isascii() else ""
                if latin:
                    p["en"] = latin
                if r["q"] > 0:
                    p["q"] = int(r["q"])
                if r["h"]:
                    p["h"] = 1
                f.write(json.dumps({"type": "Feature", "tippecanoe": {"minzoom": int(z)}, "properties": p, "geometry": {"type": "Point", "coordinates": [round(r["lon"], 5), round(r["lat"], 5)]}},
                                   ensure_ascii=False, separators=(",", ":")) + "\n")
            row = {"n": name, "l": "spot", "f": r["fid"], "p": ", ".join(dict.fromkeys(x for x in ((r["district"], r["state"]) if india else (r["country"],)) if x)),
                   "c": [round(r["lon"], 4), round(r["lat"], 4)], "i": int(r["i"]), "k": r["k"]}
            if city_drawn(r) and r["q"] > 0:   # not in the tiles: the row says which article is about the Sahara
                row["q"] = int(r["q"])
            rows.append(row)
            rows += [{**row, "n": a, "d": name} for a in alts]
    subprocess.run(["tippecanoe", "-q", "-f", "-o", str(OUT / "spot.pmtiles"), "-Z4", "-z10", "-l", "spot", "-r1", "-P", "--use-attribute-for-id=fid",
                    "--maximum-tile-bytes=1200000", "--drop-densest-as-needed", str(src)], check=True)
    with gzip.open(OUT / "rows.json.gz", "wt", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))
    src.unlink()
    return len(g), rows


def whereabouts(g, build):
    """district, state (India) and country of every place, and `region`: its state or province in other countries."""
    import geopandas as gpd
    where = build.admin_parents(g, None)
    for c in ("district", "state", "country"):
        g[c] = where[c].values

    def nearest(rows, areas):   # the area a place lies in, else the nearest within 0.1 degrees (about 10 km)
        j = gpd.sjoin_nearest(g.loc[rows, ["geometry"]], areas, max_distance=0.1)
        return j[~j.index.duplicated()]
    # a statue in a harbour, a bridge, a small island: outside every country's outline
    lost = nearest((g["country"] == "") & (g["k"] != "region"), build.BUILT["country"][["name", "geometry"]])
    g.loc[lost.index, "country"] = lost["name"]
    shore = lost.index[lost["name"] == "India"]
    if len(shore):
        d = nearest(shore, build.BUILT["district"][["name", "state", "geometry"]])
        g.loc[d.index, "district"], g.loc[d.index, "state"] = d["name"], d["state"]
    try:   # the states of the map: the lists of famous places go by their names
        a1 = build.world_states()
    except Exception as e:
        print(f"::warning::states from Natural Earth: {type(e).__name__}: {e}")
        a1 = build.ne_states(build.BUILT["country"])
    r = nearest(~g["country"].isin(["", "India"]), a1[["name", "geometry"]])
    g["region"] = ""
    g.loc[r.index, "region"] = r["name"]
    g.loc[g["q"] == 9202, "region"] = "New York"   # the Statue of Liberty stands nearer to New Jersey
    print(f"{len(lost)} places near a shore got the nearest country, e.g. {g.loc[lost.index].sort_values('n', ascending=False)['name'].head(8).tolist()}; {len(r)} abroad have a state")


def file_key(name: str) -> str:   # as areaKey() in app.js: one source writes "Jammu & Kashmir", another "Jammu and Kashmir"
    import build
    return build.norm(re.sub(r"\band\b|&", " ", name, flags=re.I))


def write_sights(g, build):
    """The best-known places of every country and state, and of India's districts, for their cards: sights/JP.json = {"": [...], "Kyoto Prefecture": [...]};
    India has a file for each state too, with its districts: sights/IN-karnataka.json. A place = [name, kind, longitude, latitude, fid, Wikidata number]."""
    d = g[~g["k"].isin(["city", "region", "river", "canal", "pass", "uni", "stadium", "market", "camp", "boat"])]
    worth = np_select(d["src"].values == -1, d["n"].values, np_select(d["src"].values == 3, 30, 4 - d["i"].values))   # landmarks: languages; others: a little
    d = d.assign(w=worth).sort_values(["w", "i"], ascending=[False, True], kind="stable")
    code, top = {c["m"]: c["c"] for c in json.loads((WEB / "countries.json").read_text(encoding="utf-8")) if c["m"]}, defaultdict(lambda: defaultdict(list))

    def put(file, part, r, most):
        have = top[file][part]
        if len(have) < most and sum(x[1] == r["k"] for x in have) < max(3, most // 3):   # not ten churches
            have.append([build.tidy(r["name"]), r["k"], round(r["lon"], 4), round(r["lat"], 4), int(r["fid"]), int(r["q"])])
    for r in d.to_dict("records"):
        for country in str(r["country"]).split(" / "):
            c = code.get(country)
            if not c:
                continue
            if r["w"] >= 4:
                put(c, "", r, 15)
            if " / " in r["country"]:   # on a border: in the lists of both countries, in no state's
                continue
            if c == "IN" and r["state"]:
                put(f"IN-{file_key(r['state'])}", "", r, 12)
                if r["district"]:
                    put(f"IN-{file_key(r['state'])}", r["district"], r, 8)
            elif r["region"] and r["w"] >= 4:
                put(c, r["region"], r, 10)
    out = OUT / "sights"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    for file, parts in top.items():
        (out / f"{file}.json").write_text(json.dumps(parts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"famous places: {len(top)} files, {sum(f.stat().st_size for f in out.iterdir()) / 1e6:.1f} MB; e.g.", {c: [x[0] for x in top[c][""][:5]] for c in ("IN", "FR", "JP") if c in top})


def np_select(yes, a, b):
    import numpy as np
    return np.where(yes, a, b)


def make():
    import numpy as np
    import pandas as pd
    import geopandas as gpd
    import build

    OUT.mkdir(parents=True, exist_ok=True)
    sets, partial = [geonames(pd, build)], False
    print("GeoNames:", sets[0]["k"].value_counts().to_dict())
    marks = None
    try:
        marks = landmarks(pd, build)
    except Exception as e:
        print(f"::warning::landmarks from Wikidata left out: {type(e).__name__}: {e}")
        if (OUT / "info.json").exists():
            sys.exit("keeping the older places, which may have them")
        partial = True
    try:
        (OUT / "power.json").write_text(json.dumps(power(pd, build), separators=(",", ":")))
    except Exception as e:   # the country cards do without, or keep the older ones
        print(f"::warning::plug types and voltages left out: {type(e).__name__}: {e}")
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
    d["q"] = pd.to_numeric(d["wd"].astype(str).str.extract(r"^Q(\d+)$")[0], errors="coerce") if "wd" in d else 0
    for c, v in (("pop", 0), ("n", 0), ("cap", False), ("ele", ""), ("ascii", ""), ("q", 0), ("h", False), ("both", None)):
        d[c] = d[c].where(d[c].notna(), v) if c in d else v
    d["ele"] = pd.to_numeric(d["ele"], errors="coerce").fillna(0).astype(int)
    if marks is not None:
        d = d[~(d["q"] > 0) | ~d["q"].isin(set(marks["q"]))]   # the very same item
        marks, d = join_landmarks(marks, d, build, np)
        d = pd.concat([marks.assign(pop=0, cap=False, ascii=""), d], ignore_index=True)
    d["q"] = d["q"].astype("int64")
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
    whereabouts(g, build)
    ind = (g["country"] == "India").values
    # importance: 0 = capitals and cities of a million, 1 = known widely, 2 = known in its region, 3 = the rest
    pop, n = g["pop"].values, g["n"].values
    city = (g["k"] == "city").values
    mark = (g["src"] == -1).values   # landmarks: n = languages with an article; others: n = other names
    g["i"] = np.select([city, mark], [np.select([g["cap"].astype(bool).values | (pop >= 1_000_000), pop >= 100_000, pop >= 10_000], [0, 1, 2], 3), np.select([n >= 60, n >= 28, n >= 12], [0, 1, 2], 3)],
                       np.select([n >= 12, n >= 5], [1, 2], 3))
    shared = g["both"].notna() & (g["country"] != "India")   # Mount Everest is in Nepal and in China, Niagara Falls in Canada and in the USA
    g.loc[shared, "country"] = g.loc[shared, "both"]
    zoom = np.select([g["i"] == 0, g["i"] == 1, g["i"] == 2], [4, 5, 7], np.where(np.isin(g["k"], ["temple", "worship", "monument", "museum", "camp", "view", "boat", "tower", "bridge", "stadium", "square", "uni", "theatre", "market", "sight"]), 10, 9))
    fid = [build.hash_code(f"spot|{k}|{nm}|{a:.3f}|{o:.3f}") for k, nm, a, o in zip(g["k"], g["name"], g["lat"], g["lon"])]
    g["fid"] = fid
    g = g[~g["fid"].duplicated()]
    zoom = pd.Series(zoom, index=range(len(d))).loc[g.index].values
    print(len(g), "places,", int(ind.sum()), "in India;", g["k"].value_counts().to_dict())
    write_sights(g, build)

    # The whole site must stay under 1 GB: if these places take too much of it, the least known ones outside India go first
    for lowest in (4, 3, 2, 1):   # 4: all; 3: without the obscure peaks, dams, passes and rivers; then by importance
        plain = g["k"].isin(["peak", "dam", "pass", "river", "lake", "island"]) & (g["i"] == 3) & (g["src"] != -1)   # landmarks stay
        keep = ((g["country"] == "India") | (g["i"] <= lowest) & (~plain | (lowest == 4)) | (g["src"] == 3)).values
        count, rows = write_out(g[keep], zoom[keep], build)
        tiles, packed = (OUT / "spot.pmtiles").stat().st_size / 1e6, (OUT / "rows.json.gz").stat().st_size / 1e6
        print(f"importance up to {lowest}: {count} places, tiles {tiles:.0f} MB, search rows {packed:.0f} MB")
        if tiles <= 60 and packed <= 32:
            break
    beginnings = Counter(build.shard_key(r["n"]) for r in rows)
    print("largest search files (rows):", beginnings.most_common(10))
    info = {"built": datetime.now(timezone.utc).strftime("%Y%m%d%H%M"), "count": count, "rows": len(rows), "kinds": dict(Counter(g["k"])), "partial": partial or bool(MISSING),
            "mb": round((OUT / "spot.pmtiles").stat().st_size / 1e6, 1)}
    (OUT / "info.json").write_text(json.dumps(info))
    print(info)


def city_drawn(r):   # the base map labels cities, seas and deserts, so they are only in the search
    return GROUP[r["k"]] == "city"


def merge():
    import unicodedata
    if not (OUT / "info.json").exists():
        return print("::warning::no spots to merge: search has borders, stations and airports only")
    info = json.loads((OUT / "info.json").read_text())
    shutil.copy(OUT / "spot.pmtiles", WEB / "tiles" / "spot.pmtiles")
    if (OUT / "power.json").exists():
        shutil.copy(OUT / "power.json", WEB / "power.json")
    if (OUT / "sights").exists():
        shutil.copytree(OUT / "sights", WEB / "sights", dirs_exist_ok=True)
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
