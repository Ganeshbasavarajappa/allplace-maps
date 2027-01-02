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
GROUP = {"city": "city", "region": "city", "embassy": "city", **dict.fromkeys(("falls", "dam", "lake", "beach", "spring", "boat", "river", "canal"), "water"),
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
    ("island", 10, "Q555937"), ("island", 20, "Q23442"), ("lake", 15, "Q23397"), ("peak", 14, "Q8502 Q54050"),   # tidal islands (Mont-Saint-Michel) …; mountains, hills
    ("bridge", 8, "Q474"), ("bridge", 12, "Q44377"), ("stadium", 12, "Q1076486 Q1777138"), ("ruins", 12, "Q152081 Q74047"),   # aqueducts; tunnels; race tracks and other sports grounds; concentration camps, as historic sites, and ghost towns
    ("monument", 14, "Q860861"),   # any other sculpture: the Little Mermaid
    ("nature", 12, "Q631305 Q954501 Q107679 Q185113 Q45776 Q39816 Q43742 Q43197 Q170321 Q4421 Q187223 Q160091"),   # rock formations, arches, cliffs, capes, fjords, valleys, oases, deltas, wetlands, forests, lagoons, plains
    ("nature", 14, "Q55818 Q93267"),   # craters of meteorites, isthmuses
    ("park", 12, "Q473972 Q158454"), ("sight", 6, "Q9259 Q570116 Q2319498 Q184358"),   # other protected areas; World Heritage, tourist attractions, landmarks, reefs
    ("sight", 12, "Q27686 Q133215 Q875157 Q39614 Q194188 Q130003 Q676050 Q15243209 Q1254933 Q820477"),   # hotels, casinos, resorts, cemeteries, spaceports, ski resorts, old towns, historic districts, observatories, mines
    ("square", 14, "Q34442"), ("sight", 14, "Q728937"),   # roads (the Karakoram Highway), railway lines (to Darjeeling)
    ("sight", 20, "Q41176 Q40357"),   # any other building that is known in 20 languages: parliaments, headquarters …, and prisons
    ("sight", 30, "Q31855 Q1497375"), ("sight", 40, "Q123705"),   # research institutes (CERN) and groups of buildings, neighbourhoods (Montmartre)
    ("region", 25, "Q46831 Q8514 Q34763 Q165 Q9430 Q39594 Q37901 Q33837 Q75520")]   # mountain ranges, deserts, peninsulas, seas, oceans, bays, straits, archipelagos, plateaus
# The size of these decides how near the map goes to them. By area all but those that are always small; by length only where the length is how far
# the thing reaches (that of a ski resort is the sum of its slopes, of a race track the way round, of a cave that of all its passages)
SMALL = {"temple", "worship", "fort", "palace", "museum", "tower", "theatre", "market", "cave", "spring", "pass"}
LONG = {"region", "lake", "island", "canal", "canyon", "glacier", "nature", "bridge", "square", "monument", "beach", "dam"}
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


PREFIX = ("PREFIX wd: <http://www.wikidata.org/entity/> PREFIX wdt: <http://www.wikidata.org/prop/direct/> PREFIX wikibase: <http://wikiba.se/ontology#> "
          "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#> PREFIX skos: <http://www.w3.org/2004/02/skos/core#> "
          "PREFIX p: <http://www.wikidata.org/prop/> PREFIX psn: <http://www.wikidata.org/prop/statement/value-normalized/> ")
AGENT = "everyplace-maps data build (github.com/Ganeshbasavarajappa)"


def sparql(name: str, query: str, pd, build):
    """Rows from Wikidata by way of QLever: its public copy answers in a second what Wikidata's own service gives up on. The first
    column is called ?item. An answer is kept in build/spots/src, for a run in which the service refuses."""
    global _refused
    stem = f"wikidata_{name}.csv"
    f, older = build.RAW / stem, OUT / "src" / stem
    if not f.exists():
        build.RAW.mkdir(parents=True, exist_ok=True)
        tmp, code = f.with_suffix(".part"), ""
        text = PREFIX + query
        for wait in (20,) if _refused else (20, 90, 240, 480, 900):   # it refuses (429) after about eight questions in a row: a pause before each, a longer one after a refusal
            time.sleep(wait)
            r = subprocess.run(["curl", "-sSL", "--compressed", "--max-time", "300", "-A", AGENT, "-w", "%{http_code}",
                                "-H", "Accept: text/csv", "--data-urlencode", f"query={text}", "-o", str(tmp), "https://qlever.dev/api/wikidata"], stdout=subprocess.PIPE, text=True)
            code = r.stdout if r.returncode == 0 else f"{r.stdout}, curl error {r.returncode}"   # a transfer that was cut off still says 200
            if code == "200":
                break
            print(f"  {stem}: answer {code}", flush=True)
            if code == "400":   # a mistake in the question: asking again doesn't help
                break
        else:
            _refused = True
        if code == "200" and tmp.read_bytes()[:200].lstrip(b"\xef\xbb\xbf").startswith(b"item"):
            tmp.replace(f)
            older.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(f, older)
        elif older.exists():
            print(f"::warning::{stem}: answer {code}, the one of an earlier build is used")
            shutil.copy(older, f)
        else:
            raise RuntimeError(f"{stem}: answer {code} {tmp.read_bytes()[:200]!r}" if tmp.exists() else f"{stem}: answer {code}")
    d = pd.read_csv(f, dtype=str, keep_default_na=False)
    d["q"] = pd.to_numeric(d["item"].str.extract(r"Q(\d+)>?$")[0], errors="coerce")
    return d[d["q"].notna()].assign(q=lambda x: x["q"].astype("int64"))


def still_there(w, old, pd, build):
    """Leaves out what was pulled down. Wikidata's end date (P576) alone does not say it: for Machu Picchu it is the year when its people left, for
    Hagia Sophia that of the two churches before it. So ruins stay (`old`, also those with a museum); what was begun after the last end stands; an end up to 1700 (so Wikidata writes
    "17th century") makes a building a historic site; a later one counts, unless the place is a listed monument (the Frauenkirche in Dresden, rebuilt after the war)."""
    g = sparql("gone", """SELECT DISTINCT ?item ?gone ?from ?listed WHERE { ?item wdt:P576 ?gone . ?item wikibase:sitelinks ?links . FILTER (?links >= 3) ?item wdt:P625 ?at .
        OPTIONAL { ?item wdt:P571 ?from } OPTIONAL { ?item wdt:P1435 ?listed } }""", pd, build)
    year = lambda c: pd.to_numeric(g[c].str.extract(r"^\+?(-?\d+)-\d\d-")[0], errors="coerce")
    g = pd.DataFrame({"q": g["q"], "end": year("gone"), "start": year("from"), "listed": g["listed"] != ""}).groupby("q").max()
    g = g[g["end"].notna() & ~(g["start"] >= g["end"])]
    end, listed = w["q"].map(g["end"]), w["q"].isin(g.index[g["listed"]])
    w = w.assign(k=w["k"].mask((end <= 1700) & ~w["k"].isin([*BIG, "falls", "cave", "pass", "spring", "sight", "fort", "palace", "temple"]), "ruins"))
    out = (end > 1700) & ~listed & ~w["k"].isin(["ruins", "sight"]) & ~w["q"].isin(old)
    print("landmarks that are gone:", int(out.sum()), w[out].sort_values("n", ascending=False)["name"].head(40).tolist(), "| historic sites now:", w[(end <= 1700)].sort_values("n", ascending=False)["name"].head(12).tolist())
    return w[~out]


def placed(d, pd):
    """The rows with a point on Earth (`lon`, `lat`) and the number of languages `n`."""
    at = d["at"].str.extract(r"(?i)^\s*POINT\s*\(\s*(-?[\d.]+(?:e-?\d+)?)\s+(-?[\d.]+(?:e-?\d+)?)\s*\)")   # mountains on Mars come with their planet in front
    d = d.assign(lon=pd.to_numeric(at[0]), lat=pd.to_numeric(at[1]), n=pd.to_numeric(d["links"], errors="coerce"))
    return d[d["lon"].notna() & d["lat"].notna()]


def fitting(m2, m, lat):
    """The zoom at which something of this area and length (in metres) is as wide as the part of a phone's screen above the card, and can be seen as a
    whole there: a statue from close by, a desert from far. 0 = not known."""
    import numpy as np
    per = 78271.5 * np.cos(np.radians(lat))   # metres on a point of the screen at zoom 0
    z = np.fmin(np.log2(per * 150 / np.sqrt(m2)), np.log2(per * 250 / m))
    return z.clip(3, 14).round(1).fillna(0)


def our_names(build):
    """Every name of a country -> the one that the map has."""
    return {build.norm(x): c["n"] for c in json.loads((WEB / "countries.json").read_text(encoding="utf-8")) for x in (*c["alt"], c["o"], c["n"])}


def landmarks(pd, build):
    """Landmarks worldwide, by how many languages have a Wikipedia article about them (n), with their Wikidata numbers (q)."""
    import numpy as np
    parts = []
    for i in range(0, len(LANDMARKS), 8):   # several kinds in one question
        classes = " ".join(f'(wd:{c} {least} "{at}-{kind}")' for at, (kind, least, cs) in enumerate(LANDMARKS) if i <= at < i + 8 for c in cs.split())
        d = sparql(f"marks{i // 8}", f"""SELECT DISTINCT ?item ?kind ?name ?at ?links WHERE {{ VALUES (?class ?least ?kind) {{ {classes} }}
            ?item wdt:P31/wdt:P279* ?class . ?item wikibase:sitelinks ?links . FILTER (?links >= ?least) ?item wdt:P625 ?at . OPTIONAL {{ ?item rdfs:label ?name . FILTER (LANG(?name) = "en") }} }}""", pd, build)
        d = placed(d, pd)
        d["turn"], d["k"] = d["kind"].str.extract(r"^(\d+)")[0].astype(int), d["kind"].str.replace(r"^\d+-", "", regex=True)
        parts.append(d)
        print("  landmarks:", parts[-1]["k"].value_counts().to_dict(), flush=True)
    w = pd.concat(parts, ignore_index=True).sort_values("turn", kind="stable")
    old = set(w["q"][w["k"] == "ruins"])
    w = w[~((w["k"] == "worship") & w["q"].isin(old))].drop_duplicates("q")[["q", "name", "lat", "lon", "n", "k"]]
    try:
        w = still_there(w, old, pd, build)
    except Exception as e:
        print(f"::warning::landmarks with those that were pulled down: {type(e).__name__}: {e}")
        MISSING.append("gone")
    w["h"], w["only"] = 0, False   # h: 1 a World Heritage site, 2 a part of one. only: known for that alone
    try:   # its sites that are of none of our kinds there: Sigiriya is a settlement, Hội An a town, the Amalfi Coast a coast
        h = sparql("heritage", """SELECT DISTINCT ?item ?part ?name ?at ?links WHERE { VALUES (?listed ?part) { (wd:Q9259 "") (wd:Q43113623 "1") } ?item wdt:P1435 ?listed . ?item wikibase:sitelinks ?links .
            OPTIONAL { ?item wdt:P625 ?at } OPTIONAL { ?item rdfs:label ?name . FILTER (LANG(?name) = "en") } }""", pd, build)
        h = h.reindex(columns=["q", "part", "name", "at", "links"], fill_value="")   # an older answer has only the numbers
        more = placed(h, pd)
        more = more[(more["n"] >= 8) & ~more["q"].isin(w["q"])].drop_duplicates("q")
        w = pd.concat([w, more.assign(k="sight", h=0, only=True)[list(w.columns)]], ignore_index=True)
        w["h"] = np.where(w["q"].isin(h["q"][h["part"] == ""]), 1, np.where(w["q"].isin(h["q"]), 2, 0))
    except Exception as e:
        print(f"::warning::World Heritage sites not marked: {type(e).__name__}: {e}")
        MISSING.append("heritage")
    w["z"] = 0.0
    try:
        cl = lambda yes, more="": " ".join(["wd:" + c for k, _, cs in LANDMARKS if yes(k) for c in cs.split()] + more.split())
        s = sparql("size", f"""SELECT DISTINCT ?item ?m2 ?m WHERE {{ {{ {{ VALUES ?class {{ {cl(lambda k: k not in SMALL)} }} ?item wdt:P31/wdt:P279* ?class }} UNION {{ ?item wdt:P1435 wd:Q9259 }}
                ?item p:P2046 ?s . ?s a wikibase:BestRank ; psn:P2046/wikibase:quantityAmount ?m2 . FILTER (?m2 >= 250000) }}
            UNION {{ VALUES ?class {{ {cl(lambda k: k in LONG, "wd:Q728937")} }} ?item wdt:P31/wdt:P279* ?class . ?item p:P2043 ?s . ?s a wikibase:BestRank ; psn:P2043/wikibase:quantityAmount ?m . FILTER (?m >= 800) }}
            ?item wikibase:sitelinks ?links . FILTER (?links >= 5) }}""", pd, build)
        s = pd.DataFrame({"q": s["q"], "m2": pd.to_numeric(s["m2"], errors="coerce"), "m": pd.to_numeric(s["m"], errors="coerce")}).groupby("q").max()
        w["z"] = fitting(w["q"].map(s["m2"]), w["q"].map(s["m"]), w["lat"])
        print("landmarks with a size:", int((w["z"] > 0).sum()), w[w["z"] > 0].groupby("k")["z"].median().round(1).to_dict())
    except Exception as e:
        print(f"::warning::landmarks without their size: {type(e).__name__}: {e}")
        MISSING.append("size")
    bare = sorted(w["q"][w["name"] == ""])
    if bare:   # a name that is the same in every language stands there once, under "mul": the Atomium
        try:
            m = sparql("same", f"""SELECT DISTINCT ?item ?name WHERE {{ VALUES ?item {{ {' '.join(f'wd:Q{q}' for q in bare)} }} ?item rdfs:label ?name . FILTER (LANG(?name) = "mul") }}""", pd, build)
            w["name"] = w["name"].mask(w["name"] == "", w["q"].map(m.drop_duplicates("q").set_index("q")["name"])).fillna("")
        except Exception as e:
            print(f"::warning::landmarks left out, whose name is the same in every language: {type(e).__name__}: {e}")
            MISSING.append("same")
    print("landmarks without an English name:", len(bare), "| still without any:", int((w["name"] == "").sum()), "| World Heritage of no other kind:", int(w["only"].sum()), w[w["only"]].sort_values("n", ascending=False)["name"].head(40).tolist())
    wrecks = (w["k"] == "ruins") & (w["n"] < 50) & w["name"].str.contains(r"^(?:Japanese|German|Italian|French|British|Soviet|Russian|Spanish|Turkish|Ottoman|Dutch|Austro-Hungarian) (?:battleship|battlecruiser|(?:heavy |light |auxiliary )?cruiser|destroyer|(?:escort )?aircraft carrier|submarine|torpedo boat|seaplane tender)\b")
    print("wrecks of ships left out:", int(wrecks.sum()), w[wrecks]["name"].head(6).tolist())   # hundreds, which would fill the list for "Japan"; the Titanic and the wrecks that divers go to stay
    w = w[~wrecks & (w["name"] != "") & ~((w["k"] == "sight") & ~w["only"] & w["name"].str.contains(r"(?i)\b(?:station|airport)$"))].reset_index(drop=True)   # these have layers of their own
    w["alt"], w["eng"] = "", ""
    try:
        famous, some, got = sorted(w["q"][(w["n"] >= KNOWN) | (w["h"] > 0)]), 4000, []   # by their numbers, some at a time: asked by kind, in one question, the service gave up
        for i in range(0, len(famous), some):
            try:
                got.append(sparql(f"names{i // some}", f"""SELECT DISTINCT ?item ?alt ?own WHERE {{ VALUES ?item {{ {' '.join(f'wd:Q{q}' for q in famous[i:i + some])} }}
                    {{ ?item skos:altLabel ?alt . FILTER (LANG(?alt) = "en") BIND ("1" AS ?own) }} UNION {{ ?item rdfs:label ?alt . FILTER ({' || '.join(f'LANG(?alt) = "{x}"' for x in LANGS)}) }} }}""", pd, build))
            except Exception as e:   # the others still count; the next run asks again
                print(f"::warning::some landmarks without their names in other languages: {type(e).__name__}: {e}")
                MISSING.append(f"names{i // some}")
        o = pd.concat(got)
        o = o[~o["alt"].str.contains(";")]
        listed = lambda x: x.groupby("q")["alt"].agg(lambda a: ";".join(dict.fromkeys(a)))
        w["alt"] = w["q"].map(listed(o)).fillna("")
        if "own" in o:
            w["eng"] = w["q"].map(listed(o[o["own"] == "1"])).fillna("")
    except Exception as e:
        print(f"::warning::landmarks without their names in other languages: {type(e).__name__}: {e}")
    w["both"] = None
    try:   # places that several of today's countries share
        known = our_names(build)
        wide = " ".join("wd:" + c for k, _, cl in LANDMARKS if k in ("peak", "volcano", "pass", "falls", "lake", "glacier", "dam", "canyon", "bridge", "island", "region", "canal", "park", "cave") for c in cl.split())
        o = sparql("countries", f"""SELECT DISTINCT ?item ?country WHERE {{ VALUES ?class {{ {wide} }} ?item wdt:P31/wdt:P279* ?class . ?item wikibase:sitelinks ?links . FILTER (?links >= 12)
            ?item wdt:P17 ?c . ?c rdfs:label ?country . FILTER (LANG(?country) = "en") }}""", pd, build)
        o["country"] = o["country"].map(lambda x: known.get(build.norm(x)))
        o = o[o["country"].notna()].groupby("q")["country"].agg(lambda x: sorted(set(x)))
        w["both"] = w["q"].map(o[o.map(len) > 1].map(lambda x: " / ".join(x) if len(x) < 5 else f"{len(x)} countries"))   # the Sahara
    except Exception as e:
        print(f"::warning::landmarks on a border show one country: {type(e).__name__}: {e}")
    w["src"] = -1
    print("landmarks:", len(w), w["k"].value_counts().to_dict(), "| World Heritage:", int((w["h"] == 1).sum()), "| parts of it:", int((w["h"] == 2).sum()), "| with other names:", int((w["alt"] != "").sum()))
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


THE = set("US GB NL PH MV BS GM AE DO CF KM MH SB CD".split())   # Embassy of the Netherlands


OFFICE = {"country": "country", "kind": "diplomatic", "sub": "consulate", "high": "embassy", "name": "name", "en": "name:en", "phone": "phone", "phone2": "contact:phone",
          "site": "website", "site2": "contact:website", "city": "addr:city"}   # our column: OpenStreetMap's key


def offices(pd, build):
    """Everything that OpenStreetMap has under office=diplomatic with the country it is of: one question to Overpass for the whole world. An answer
    is kept in build/spots/src, for a run in which the service is busy."""
    f, older = build.RAW / "osm_missions.json", OUT / "src" / "osm_missions.json"
    if not f.exists():
        build.RAW.mkdir(parents=True, exist_ok=True)
        tmp, said = f.with_suffix(".part"), ""
        for wait, host in ((0, "overpass-api.de"), (180, "overpass-api.de"), (5, "overpass.private.coffee"), (600, "overpass-api.de")):   # both want a pause after a busy answer
            time.sleep(wait)
            r = subprocess.run(["curl", "-sSL", "--compressed", "--max-time", "400", "-A", AGENT, "-w", "%{http_code}", "-o", str(tmp), f"https://{host}/api/interpreter",
                                "--data-urlencode", 'data=[out:json][timeout:300];nwr["office"="diplomatic"]["country"];out center tags;'], stdout=subprocess.PIPE, text=True)
            try:
                a = json.loads(tmp.read_text(encoding="utf-8")) if r.returncode == 0 and r.stdout == "200" else {}
                said = f"answer {r.stdout}, curl {r.returncode}, {len(a.get('elements', []))} found {a.get('remark', '')}"
            except ValueError:
                a, said = {}, f"answer {r.stdout}, not as JSON"
            if a.get("elements") and not a.get("remark"):   # a remark: out of time or memory there
                tmp.replace(f)
                older.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(f, older)
                break
            print(f"  embassies from {host}: {said}", flush=True)
        else:
            if not older.exists():
                raise RuntimeError(f"OpenStreetMap's offices: {said}")
            print(f"::warning::embassies: {said}; the answer of an earlier build is used")
            shutil.copy(older, f)
    rows = []
    for x in json.loads(f.read_text(encoding="utf-8"))["elements"]:
        t, at = x.get("tags") or {}, x if "lat" in x else x.get("center") or {}
        if "lat" in at:
            rows.append({"item": f"{x['type'][0]}{x['id']}", "lon": float(at["lon"]), "lat": float(at["lat"]), **{c: str(t.get(k, "")) for c, k in OFFICE.items()}})
    return pd.DataFrame(rows).drop_duplicates("item")


def missions(cities, pd, build):
    """Every embassy and consulate that OpenStreetMap knows, with the country it is of (`of`, ISO code), its kind (`mk`: e embassy, c consulate,
    h honorary consulate), phone number, website and city. The names in English: many have only one in the language of the place."""
    import numpy as np
    d = offices(pd, build)
    cs = {c["c"]: c for c in json.loads((WEB / "countries.json").read_text(encoding="utf-8"))}
    d["of"] = d["country"].str.upper().str.extract(r"^\s*([A-Z]{2})\b")[0]
    d = d[d["of"].isin(list(cs))].copy()
    words = d["kind"] + " " + d["sub"] + " " + d["name"] + " " + d["en"]
    consul = d["kind"].str.contains("consul") & ~d["kind"].str.contains("embassy") | (d["kind"] == "") & words.str.contains("(?i)consul|konsul|cónsul")
    d["mk"] = np.where(consul, np.where(words.str.contains("(?i)honou?r|honor"), "h", "c"), "e")
    # to the United Nations, the European Union and the like, in the languages of the cities that have those: no visas, no help. An embassy that is both stays one
    un = (d["high"].str.contains(r"\b(?:mission|delegation|representation)") | d["kind"].str.contains("permanent|delegation|representation") | (d["name"] + " " + d["en"]).str.contains(
        r"(?i)permanent (?:mission|representation|delegation|observer)|mission permanente|(?:représentation|délégation) permanente|ständige (?:vertretung|mission)|(?:misión|representación) permanente|rappresentanza permanente"
        r"|permanente vertegenwoordiging|stała reprezentacja|united nations|nations unies|vereinten nationen|naciones unidas|nazioni unite|european union|union européenne|europäischen union|\b(?:UNO|ONU|UNESCO|NATO|OTAN|OECD|OCDE|OSCE|WTO)\b"))
    d.loc[un & (d["mk"] == "e") & ~(d["name"] + " " + d["en"]).str.contains(r"(?i)\bembass|high commission|\bambass?ad|botschaft|embajad|ambasciat|посольств"), "mk"] = "m"
    d = d[d["kind"].str.contains("embassy|consul") | (d["kind"] == "") & words.str.contains("(?i)embass|ambas|embaj|botschaft|посольств|consul|konsul|high commission|大使|领事|領事|سفارة|elçili")].copy()

    d = d[~(d["high"].str.contains("residence") | (d["name"] + " " + d["en"]).str.contains(r"(?i)\bresidence of the ambass|ambassador['’]?s? residence|résidence de l['’]ambass|\bresidenz des botsch"))].copy()   # where the ambassador lives

    def called(mk, of, sub, high, name, en):   # its English name, else "Consulate General of Japan"
        for n in (en, name):
            n = build.tidy(n.split(";")[0]).strip()
            if 6 < len(n) <= 90 and re.search(r"(?i)\b(embassy|consulate|high commission|mission to|permanent mission|commission|representation|representative|office|nunciature)\b", n):
                return n
        what = "Permanent Mission" if mk == "m" else "Honorary Consulate" if mk == "h" else ("Consulate General" if "general" in sub else "Consulate") if mk == "c" else "High Commission" if "high_commission" in high else "Embassy"
        return f"{what} of {'the ' if of in THE else ''}{cs[of]['n']}"
    local = d["name"].str.split(";").str[0]
    d["name"] = [called(*r) for r in zip(d["mk"], d["of"], d["sub"], d["high"], d["name"], d["en"])]
    d["alt"] = [";".join(dict.fromkeys(x for x in (loc, f"{cs[of].get('dm') or cs[of]['n']} {'Embassy' if mk == 'e' else 'Mission' if mk == 'm' else 'Consulate'}") if x and x != n)) for loc, of, mk, n in zip(local, d["of"], d["mk"], d["name"])]
    first = lambda *cols: d[list(cols)].apply(lambda r: next((x.strip() for x in r if x.strip()), ""), axis=1)
    tel, url = first("phone", "phone2").str.split(r"[;,/]").str[0].str.strip(), first("site", "site2").str.split(";").str[0].str.strip()
    d["tel"] = tel.where(tel.str.fullmatch(r"\+?[\d ().\-]{6,24}"), "")
    d["url"] = url.where(url.str.fullmatch(r"https?://[^\s\"'<>]{4,140}"), "")
    # its city: from the address, else the largest city within about 15 km
    big = cities[(cities["k"] == "city") & (cities["pop"] >= 20_000)].reset_index(drop=True)
    bx, by, bp, bn = big["lon"].astype(float).values, big["lat"].astype(float).values, big["pop"].values, big["name"].values

    def city(x, y, said):
        if said and said.isascii():
            return build.tidy(said.split(";")[0])
        near = np.flatnonzero((np.abs(by - y) < 0.15) & (np.abs(bx - x) * max(np.cos(np.radians(y)), 0.1) < 0.15))
        return str(bn[near[np.argmax(bp[near])]]) if len(near) else ""
    d["town"] = [city(*r) for r in zip(d["lon"], d["lat"], d["city"])]
    d["k"], d["n"], d["src"] = "embassy", 0, 1
    d = d.assign(z=(d["tel"] == "").astype(int) + (d["url"] == "")).sort_values("z", kind="stable")   # of two at one address, the one that says more comes first and stays
    print("embassies and consulates:", d["mk"].value_counts().to_dict(), "of", d["of"].nunique(), "countries; with a phone number:", int((d["tel"] != "").sum()), "| with a website:", int((d["url"] != "").sum()))
    if len(d) < 8000 and not os.environ.get("WORLD_SAMPLE"):
        raise RuntimeError(f"only {len(d)} embassies and consulates")
    return d[["name", "alt", "lat", "lon", "k", "n", "src", "of", "mk", "tel", "url", "town"]]


def write_missions(g, build):
    """missions/IN.json = {"JP": [[name, kind, longitude, latitude, phone, website, city], ...]}: where a country is represented, embassies first, those
    to the United Nations and the like last: they give no visas. An embassy is often mapped twice, as a house and as a point: within 3 km, the one without
    phone number and website goes. kind: e embassy, c consulate, h honorary consulate, m mission to the United Nations or the like."""
    code = {c["m"]: c["c"] for c in json.loads((WEB / "countries.json").read_text(encoding="utf-8")) if c["m"]}
    top, out = defaultdict(lambda: defaultdict(list)), OUT / "missions"
    d = g[g["k"] == "embassy"]
    for r in d.assign(o=d["mk"].map({"e": 0, "c": 1, "h": 2, "m": 3}), less=(d["tel"] == "").astype(int) + (d["url"] == "")).sort_values(["o", "less", "town"], kind="stable").to_dict("records"):
        host = code.get(r["country"])
        if host and host != r["of"]:
            twice = r["mk"] == "e" and not r["tel"] and not r["url"] and any(x[1] == "e" and abs(x[3] - r["lat"]) < 0.027 and abs(x[2] - r["lon"]) < 0.035 for x in top[r["of"]][host])
            if twice:
                continue
            top[r["of"]][host].append([r["name"], r["mk"], round(r["lon"], 5), round(r["lat"], 5), r["tel"], r["url"], r["town"]])
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    for of, hosts in top.items():
        (out / f"{of}.json").write_text(json.dumps(hosts, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"missions: {len(top)} files, {sum(f.stat().st_size for f in out.iterdir()) / 1e6:.1f} MB; India is represented in {len(top['IN'])} countries")


def join_landmarks(w, d, build, np):
    """A landmark that another source has too becomes one place, with the names of both. They are the same if one's name is among the
    other's names and they are close: 1.5 km, or 15 km for lakes, islands and mountains, 80 km for a national park. Returns w completed, and d without those."""
    cell, grid = 0.15, defaultdict(list)
    d = d.reset_index(drop=True)
    keep = ~d["k"].isin(["city", "embassy"])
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


def other_names(name, alt, build, limit, india, english="", most=2):
    """The most useful other names: one for each beginning (that is how the search finds them), the most common beginnings first.
    Up to `most` English ones come before them: in the crowd of languages "Saint Basil's Cathedral" was lost."""
    main = build.norm(name)

    def fits(a):
        n = build.norm(a)
        return not (len(n) < 3 or main.startswith(n) or n.startswith(main) or len(a) > 50 or "://" in a or (a.isupper() and len(a) <= 4) or (a.isascii() and a == a.lower()))   # lower case: Chinese syllables ("bei ru a ze lu")
    first, groups = {}, defaultdict(list)
    for a in english.split(";"):
        if fits(a.strip()):
            first.setdefault(build.shard_key(a), a.strip()[:1].upper() + a.strip()[1:])   # "mont Saint-Michel"
    first = dict(list(first.items())[:most])
    for a in dict.fromkeys(x.strip() for x in str(alt).split(";")):
        if fits(a):
            groups[build.shard_key(a)].append(a)
    for k in (*first, *(() if india else (build.shard_key(name),))):
        groups.pop(k, None)
    order = sorted(groups.values(), key=lambda g: (-len(g), len(g[0])))
    return [*first.values(), *(min(g, key=len) for g in order[:limit])]


def write_out(g, zoom, build):
    """The places as tiles and as search rows."""
    src = OUT / "spot.geojsonl"
    rows = []
    with open(src, "w") as f:
        for r, z in zip(g.to_dict("records"), zoom):
            if r["twin"]:
                continue
            name, india = build.tidy(r["name"]), r["country"] == "India"
            limit = (10 if r["i"] == 0 else 6 if r["i"] == 1 else 2 if r["i"] == 2 else 1) if not india else 8 if r["src"] == 3 else 5
            limit = 3 if r["k"] == "embassy" else limit   # "Indian Embassy" and its name in the language of the place
            alts = other_names(name, f"{r['ascii']};{r['alt']}", build, limit, india, r["eng"], 4 if r["i"] < 2 else 2)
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
                    p["h"] = int(r["h"])
                if r["z"]:
                    p["z"] = r["z"]
                f.write(json.dumps({"type": "Feature", "tippecanoe": {"minzoom": int(z)}, "properties": p, "geometry": {"type": "Point", "coordinates": [round(r["lon"], 5), round(r["lat"], 5)]}},
                                   ensure_ascii=False, separators=(",", ":")) + "\n")
            row = {"n": name, "l": "spot", "f": r["fid"], "p": ", ".join(dict.fromkeys(x for x in ((r["district"], r["state"]) if india else ((r["town"], r["country"]) if r["town"] not in name else (r["country"],))) if x)),
                   "c": [round(r["lon"], 4), round(r["lat"], 4)], "i": int(r["i"]), "k": r["k"]}
            if city_drawn(r):   # not in the tiles: the row says which article is about the Sahara, and how large it is
                row |= {**({"q": int(r["q"])} if r["q"] > 0 else {}), **({"z": r["z"]} if r["z"] else {})}
            rows.append(row)
            rows += [{**row, "n": a, "d": name} for a in alts]
    subprocess.run(["tippecanoe", "-q", "-f", "-o", str(OUT / "spot.pmtiles"), "-Z4", "-z10", "-l", "spot", "-r1", "-P", "--use-attribute-for-id=fid",
                    "--maximum-tile-bytes=1200000", "--drop-densest-as-needed", str(src)], check=True)
    with gzip.open(OUT / "rows.json.gz", "wt", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))
    src.unlink()
    return int((~g["twin"]).sum()), rows


ARGUED = set("IL PS SY LB UA RU GE MA EH AM AZ RS XK SD SS EG KE GY VE CN BT TW CY PK KG TJ UZ".split())   # between two of these, which argue about a border, the line of the country map stays (as in web/app.js)


def whereabouts(g, build):
    """district, state (India) and country of every place, and `region`: its state or province in other countries."""
    import geopandas as gpd
    where = build.admin_parents(g, None)
    for c in ("district", "state", "country"):
        g[c] = where[c].values

    def nearest(rows, areas):   # the area a place lies in (gap 0), else the nearest within 0.1 degrees (about 10 km)
        j = gpd.sjoin_nearest(g.loc[rows, ["geometry"]], areas, max_distance=0.1, distance_col="gap")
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
        a1 = build.ne_states(build.BUILT["country"]).assign(o=1)
    r = nearest(~g["country"].isin(["", "India"]), a1[["name", "country", "o", "geometry"]])
    g["region"] = ""
    g.loc[r.index, "region"] = r["name"]
    # the countries' outlines are coarse and most states' are not (`o` marks the coarse ones): Konstanz lies in Baden-Württemberg, so not in Switzerland
    cs = json.loads((WEB / "countries.json").read_text(encoding="utf-8"))
    listed, argued = {c["m"] for c in cs} - {""}, {c["m"] for c in cs if c["c"] in ARGUED}
    said = g.loc[r.index, "country"]
    fix = r.index[(r["gap"] == 0) & r["o"].isna() & (r["country"] != said) & r["country"].isin(listed - {"India"}) & said.isin(listed) & ~(r["country"].isin(argued) & said.isin(argued))]
    g.loc[fix, "country"] = r.loc[fix, "country"]
    g.loc[g["q"] == 9202, "region"] = "New York"   # the Statue of Liberty stands nearer to New Jersey
    print(f"{len(lost)} places near a shore got the nearest country, e.g. {g.loc[lost.index].sort_values('n', ascending=False)['name'].head(8).tolist()}; {len(r)} abroad have a state;",
          f"{len(fix)} beside a border are in the country of their state, e.g. {g.loc[fix].sort_values('n', ascending=False)['name'].head(8).tolist()}")


def claimed(g, pd, build):
    """Landmarks at sea and on islets outside every outline get the country that Wikidata gives them (Hạ Long Bay: Vietnam), if it is one only and
    the territory is not disputed."""
    rows = (g["country"] == "") & (g["src"] == -1) & (g["q"] > 0) & ~((g["k"] == "region") & g["name"].str.contains(r"\b(?:Sea|Ocean)$"))   # the Arabian Sea is nobody's
    ask = sorted(set(g.loc[rows, "q"].astype(int)))
    if not ask:
        return
    o = sparql("claimed", f"""SELECT DISTINCT ?item ?country WHERE {{ VALUES ?item {{ {' '.join(f'wd:Q{q}' for q in ask)} }} ?item wdt:P17 ?c . ?c rdfs:label ?country . FILTER (LANG(?country) = "en")
        MINUS {{ ?item wdt:P31/wdt:P279* wd:Q15239622 }} }}""", pd, build)
    known, listed = our_names(build), {build.norm(c["n"]): c["m"] for c in json.loads((WEB / "countries.json").read_text(encoding="utf-8")) if c["m"]}
    one = o.groupby("q")["country"].agg(lambda x: x.iloc[0] if x.nunique() == 1 else "")
    one = one.map(lambda x: listed.get(build.norm(known.get(build.norm(x), "")), ""))
    g.loc[rows, "country"] = g.loc[rows, "q"].map(one).fillna("")
    print(f"landmarks outside every outline: {int(rows.sum())}, with the country that Wikidata names: {int((g.loc[rows, 'country'] != '').sum())}, e.g.",
          g[rows & (g["country"] != "")].sort_values("n", ascending=False)[["name", "country"]].head(12).values.tolist())


def towns_too(d, build):
    """Which of the landmarks are whole towns: those known for World Heritage alone (Kandy, Hội An), as a tourist attraction (Lyon), or as a castle town or a Roman city (Kumamoto,
    Cologne; of 50,000 people or more, since the ruins of Carthage lie in a small town of that name, and no World Heritage: Taxila). The search has those as the towns that they are."""
    cell, towns, large = 0.15, defaultdict(set), defaultdict(set)
    c = d[d["k"] == "city"]
    for x, y, n, a, p in zip(c["lon"], c["lat"], c["name"], c["ascii"], c["pop"]):
        for group in (towns, large) if p >= 50_000 else (towns,):
            group[int(x // cell), int(y // cell)] |= {build.norm(n), build.norm(a)}

    def near(group, x, y, names):
        return any(group.get((int(x // cell) + i, int(y // cell) + j), set()) & names for i in (-1, 0, 1) for j in (-1, 0, 1))
    # by its own name alone: Los Alamos National Laboratory is called "Los Alamos" as well
    group = [towns if o or (k == "sight" and s == -1) else large if k in ("fort", "ruins") and s == -1 and not h else None for o, k, s, h in zip(d["only"], d["k"], d["src"], d["h"])]
    yes = [g is not None and near(g, x, y, {build.norm(t) for t in (n, *(str(e).split(";") if o else ())) if t}) for g, o, x, y, n, e in zip(group, d["only"], d["lon"], d["lat"], d["name"], d["eng"])]
    print("castle towns and the like:", [n for n, g, t in zip(d["name"], group, yes) if t and g is large])
    return yes


def file_key(name: str) -> str:   # as areaKey() in app.js: one source writes "Jammu & Kashmir", another "Jammu and Kashmir"
    import build
    return build.norm(re.sub(r"\band\b|&", " ", name, flags=re.I))


def write_sights(g, build):
    """The best-known places of every country and state, and of India's districts, for their cards: sights/JP.json = {"": [...], "Kyoto Prefecture": [...]};
    India has a file for each state too, with its districts: sights/IN-karnataka.json. A place = [name, kind, longitude, latitude, fid, Wikidata number, importance, zoom if known].
    A town has an article in every language, as any town, and so has an island as large as a province: that counts for a fifth."""
    d = g[~g["k"].isin(["city", "embassy", "region", "river", "canal", "pass", "uni", "stadium", "market", "camp", "boat"])]
    worth = np_select(d["src"].values == -1, d["n"].values / np_select(d["twin"].values | ((d["k"] == "island") & (d["z"] > 0) & (d["z"] < 6.7)).values, 5, 1), np_select(d["src"].values == 3, 30, 4 - d["i"].values))   # landmarks: languages; others: a little
    d = d.assign(w=worth).sort_values(["w", "i"], ascending=[False, True], kind="stable")
    code, top = {c["m"]: c["c"] for c in json.loads((WEB / "countries.json").read_text(encoding="utf-8")) if c["m"]}, defaultdict(lambda: defaultdict(list))

    def put(file, part, r, most):
        have, k = top[file][part], "city" if r["twin"] else r["k"]
        if len(have) < most and sum(x[1] == k for x in have) < max(3, most // 3):   # not ten churches
            have.append([build.tidy(r["name"]), k, round(r["lon"], 4), round(r["lat"], 4), int(r["fid"]), int(r["q"]), int(r["i"]), *([r["z"]] if r["z"] else [])])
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
    try:
        sets.append(missions(sets[0], pd, build))
    except Exception as e:   # the cards do without them, and the next run asks again
        print(f"::warning::embassies and consulates left out: {type(e).__name__}: {e}")
        MISSING.append("missions")
    d = pd.concat(sets, ignore_index=True)
    must = pd.DataFrame(MUST).assign(src=3)
    d = pd.concat([d, must], ignore_index=True)
    d["name"] = d["name"].astype(str).str.strip()
    d["lat"], d["lon"] = d["lat"].astype(float), d["lon"].astype(float)
    d["alt"] = d["alt"].fillna("")
    d["q"] = pd.to_numeric(d["wd"].astype(str).str.extract(r"^Q(\d+)$")[0], errors="coerce") if "wd" in d else 0
    for c, v in (("pop", 0), ("n", 0), ("cap", False), ("ele", ""), ("ascii", ""), ("q", 0), ("h", 0), ("only", False), ("eng", ""), ("both", None), ("of", ""), ("mk", ""), ("tel", ""), ("url", ""), ("town", ""), ("z", 0)):
        d[c] = d[c].where(d[c].notna(), v) if c in d else v
    d["ele"] = pd.to_numeric(d["ele"], errors="coerce").fillna(0).astype(int)
    if marks is not None:
        d = d[~(d["q"] > 0) | ~d["q"].isin(set(marks["q"]))]   # the very same item
        marks, d = join_landmarks(marks, d, build, np)
        d = pd.concat([marks.assign(pop=0, cap=False, ascii=""), d], ignore_index=True)
    d["q"] = d["q"].astype("int64")
    d[["of", "mk", "tel", "url", "town"]] = d[["of", "mk", "tel", "url", "town"]].fillna("")   # only embassies have them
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
    d[["h", "only", "eng"]] = d[["h", "only", "eng"]].astype({"h": int, "only": bool, "eng": str})
    d["twin"] = towns_too(d, build)
    g = gpd.GeoDataFrame(d, geometry=gpd.points_from_xy(d["lon"], d["lat"]), crs=4326)
    t = gpd.read_parquet(build.fetch("LGD_Districts.parquet"), columns=["dtname", "stname", "geometry"])
    build.BUILT["district"] = gpd.GeoDataFrame({"name": t.dtname.map(build.tidy), "state": t.stname.map(build.tidy)}, geometry=t.geometry.values).set_crs(4326, allow_override=True)   # India's are enough here
    whereabouts(g, build)
    try:
        claimed(g, pd, build)
    except Exception as e:
        print(f"::warning::landmarks at sea without a country: {type(e).__name__}: {e}")
        MISSING.append("claimed")
    own, land, state = (g[c].map(build.norm) for c in ("name", "country", "region"))   # an island that is a country, a prefecture on the heritage list: the search has those areas, and a list of famous places doesn't begin with the place itself
    g = g[~((g["k"].isin(["island", "region"]) | g["only"]) & (own == land) | g["only"] & ~g["twin"] & (own == state))].reset_index(drop=True)
    ind = (g["country"] == "India").values
    # importance: 0 = capitals and cities of a million, 1 = known widely, 2 = known in its region, 3 = the rest
    pop, n = g["pop"].values, g["n"].values
    city = (g["k"] == "city").values
    mark = (g["src"] == -1).values   # landmarks: n = languages with an article; others: n = other names
    g["i"] = np.select([city, mark], [np.select([g["cap"].astype(bool).values | (pop >= 1_000_000), pop >= 100_000, pop >= 10_000], [0, 1, 2], 3), np.select([n >= 60, n >= 28, n >= 12], [0, 1, 2], 3)],
                       np.select([n >= 12, n >= 5], [1, 2], 3))
    g.loc[(g["h"] > 0) & (g["n"] >= 12) & (g["i"] > 1), "i"] = 1   # World Heritage counts as known widely
    shared = g["both"].notna() & (g["country"] != "India")   # Mount Everest is in Nepal and in China, Niagara Falls in Canada and in the USA
    g.loc[shared, "country"] = g.loc[shared, "both"]
    # the passes from Gilgit to China and to Afghanistan: on our map it is India that reaches them, not Pakistan
    lands = build.BUILT["country"].drop_duplicates("name").set_index("name").geometry
    for i in g.index[shared & g["country"].str.contains("Pakistan") & ~g["country"].str.contains("India")]:
        if g.geometry[i].distance(lands["India"]) < g.geometry[i].distance(lands["Pakistan"]):
            g.loc[i, "country"] = " / ".join(sorted({"India" if c == "Pakistan" else c for c in g.at[i, "country"].split(" / ")}))
    zoom = np.select([g["i"] == 0, g["i"] == 1, g["i"] == 2], [4, 5, 7], np.where(np.isin(g["k"], ["temple", "worship", "monument", "museum", "camp", "view", "boat", "tower", "bridge", "stadium", "square", "uni", "theatre", "market", "sight"]), 10, 9))
    fid = [build.hash_code(f"spot|{k}|{nm}|{a:.3f}|{o:.3f}") for k, nm, a, o in zip(g["k"], g["name"], g["lat"], g["lon"])]
    g["fid"] = fid
    g = g[~g["fid"].duplicated()]
    zoom = pd.Series(zoom).loc[g.index].values
    print(len(g), "places,", int(ind.sum()), "in India;", g["k"].value_counts().to_dict())
    write_sights(g, build)
    write_missions(g, build)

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


def city_drawn(r):   # the base map labels cities, seas and deserts, so they are only in the search; embassies would fill the capitals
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
    if (OUT / "missions").exists():
        shutil.copytree(OUT / "missions", WEB / "missions", dirs_exist_ok=True)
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
