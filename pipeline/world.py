#!/usr/bin/env python3
"""Areas outside India with sources of their own: towns and municipalities worldwide (and the counties that the district layer lacks), parliament constituencies, state legislature
seats (USA, Australia), council wards (UK, South Africa) and postcode areas (USA, UK, Canada, Germany, Netherlands, Australia).

Runs after build.py, on its own cache key (like spots.py), so a change here doesn't rebuild India's borders:
  python pipeline/world.py build [pc,zip,...]   downloads and writes build/world/{<key>.pmtiles, rows.json.gz, info.json}
  python pipeline/world.py merge                (every deploy, after `spots.py merge`) puts them into web/: tiles, search files, build.json. To repeat it, run both again.

Every source stands alone. One that is down, or that gives a wildly different number of areas, is left out with a warning; if an
earlier build had it, that copy stays (build/world/src). info.json lists what is missing, and the scheduled run (every five days) tries again.
Constituencies, wards and states' districts are more files of layers that India has too: pc--world, ac--us, ward--uk.
"""
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
OUT, WEB = ROOT / "build" / "world", ROOT / "web"
SRC = OUT / "src"

# the files of each layer, in the order the app tries them ("" = India's own file, from build.py)
FILES = {"town": ["europe-w", "europe-e", "america-n", "america-s", "asia-e", "asia-w", "africa"], "pc": ["", "world"], "ac": ["", "us", "au"],
         "ward": ["", "uk", "za"], "zip": ["us", "uk", "ca", "de", "nl", "au", "fr", "it", "es", "mx", "ch", "no", "fi"], "police": ["", "uk"], "school": ["us"]}
MINE = {f"{lid}--{p}" for lid, parts in FILES.items() for p in parts if p}
TOWN_MB = 108   # all town files together; the detail is lowered until they fit (the whole site must stay under 1 GB)
ONS = "https://services1.arcgis.com/ESMARspQHYMw9BZ9/arcgis/rest/services"
CENSUS = "https://www2.census.gov/geo/tiger"
UK_WARDS = f"{ONS}/WD_DEC_2026_UK_BGC/FeatureServer/0"
PROVINCES = {"10": "Newfoundland and Labrador", "11": "Prince Edward Island", "12": "Nova Scotia", "13": "New Brunswick", "24": "Quebec", "35": "Ontario",
             "46": "Manitoba", "47": "Saskatchewan", "48": "Alberta", "59": "British Columbia", "60": "Yukon", "61": "Northwest Territories", "62": "Nunavut"}


ES_PROVINCES = ("ALAVA ALBACETE ALICANTE ALMERIA ASTURIAS AVILA A_CORUNA BADAJOZ BALEARES BARCELONA BURGOS CACERES CADIZ CANTABRIA CASTELLON CEUTA CIUDAD_REAL CORDOBA CUENCA GIRONA GRANADA GUADALAJARA "
                "GUIPUZCOA HUELVA HUESCA JAEN LAS_PALMAS LA_RIOJA LEON LLEIDA LUGO MADRID MALAGA MELILLA MURCIA NAVARRA OURENSE PALENCIA PONTEVEDRA SALAMANCA SEGOVIA SEVILLA SORIA TARRAGONA TENERIFE "
                "TERUEL TOLEDO VALENCIA VALLADOLID VIZCAYA ZAMORA ZARAGOZA").split()   # the names of the files
MX_STATES = "Ags Bc Bcs Camp Coah Col Chis Chih Cdmx Dgo Gto Gro Hgo Jal Mex Mich Mor Nay NL Oax Pue Qro Qroo SLP Sin Son Tab Tmps Tlax Ver Yuc Zac".split()


# ---------------------------------------------------------------- reading
def pick(df, *patterns, need=True):
    """The first column whose name fits one of the patterns: agencies rename them with every edition (PCON24NM, CD120FP, WD26NM)."""
    for p in patterns:
        for c in df.columns:
            if c != "geometry" and re.search(p, c, re.I):
                return c
    if need:
        raise KeyError(f"no column like {patterns} in {list(df.columns)}")
    return None


def read_zip(path: Path, like="", **more):
    """The shapefile (or GeoJSON) in a .zip, also when it is in a folder; `like`: a part of its name, when there are several."""
    import geopandas as gpd
    there = sorted(n for n in zipfile.ZipFile(path).namelist() if "__MACOSX" not in n)
    inner = next((n for end in (".shp", ".geojson", ".json", ".gpkg") for n in there if n.lower().endswith(end) and re.search(like, n, re.I)), None)
    if not inner:
        raise KeyError(f"no file like {like!r} in {path.name}: {there[:40]}")
    if inner.lower().endswith(".gpkg"):   # a database: read from the disk, it would take ages out of the .zip
        flat = path.with_suffix(".gpkg")
        with zipfile.ZipFile(path) as z, z.open(inner) as a, open(flat, "wb") as b:
            shutil.copyfileobj(a, b)
        return gpd.read_file(flat, engine="pyogrio", **more)
    return gpd.read_file(f"/vsizip/{path}/{inner}", engine="pyogrio", **more)


def arcgis(name: str, url: str, page: int = 100, detail: float = 0.0001):
    """All areas of an ArcGIS REST layer, a page at a time, as longitude / latitude."""
    import geopandas as gpd
    import pandas as pd
    import build
    about = json.loads(build.fetch(f"{name}_about.json", f"{url}?f=json").read_text())
    if "fields" not in about:
        raise RuntimeError(f"{url}: {str(about)[:200]}")
    oid = about.get("objectIdField") or next(f["name"] for f in about["fields"] if f["type"] == "esriFieldTypeOID")
    ask = lambda **k: f"{url}/query?" + urllib.parse.urlencode({"where": "1=1", **k})
    total = json.loads(build.fetch(f"{name}_count.json", ask(returnCountOnly="true", f="json")).read_text())["count"]
    parts = []
    while sum(map(len, parts)) < total:
        at = sum(map(len, parts))
        f = build.fetch(f"{name}_{at}.geojson", ask(outFields="*", returnGeometry="true", outSR=4326, geometryPrecision=6, maxAllowableOffset=detail,
                                                    orderByFields=oid, resultOffset=at, resultRecordCount=page, f="geojson"))
        d = gpd.read_file(f, engine="pyogrio")
        if not len(d):
            raise RuntimeError(f"{url}: {at} of {total} areas, then nothing")
        parts.append(d)
    return gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326)


def overpass(name: str, query: str):
    """Boundary relations of OpenStreetMap as areas with their tags."""
    import geopandas as gpd
    import shapely
    import build
    body, err = f"data={urllib.parse.quote('[out:json][timeout:240];' + query + 'out geom;')}", None
    for host in ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter"):
        f = build.RAW / f"{name}.json"
        try:
            if not f.exists():
                build.RAW.mkdir(parents=True, exist_ok=True)
                subprocess.run(["curl", "-fsSL", "--compressed", "--retry", "3", "--retry-all-errors", "--retry-delay", "30", "--max-time", "300", "-A", "everyplace-maps (github.com/Ganeshbasavarajappa)",
                                "-d", body, "-o", str(f.with_suffix(".part")), host], check=True)
                f.with_suffix(".part").replace(f)
            answer = json.loads(f.read_text())
            got = answer["elements"]
            if answer.get("remark") or not got:   # out of time or memory there: an answer all the same
                raise RuntimeError(f"Overpass: {answer.get('remark') or 'nothing found'}")
            break
        except Exception as e:
            err = e
            f.unlink(missing_ok=True)
    else:
        raise err
    rows, geoms = [], []
    for r in got:
        rings = {"inner": [], "outer": []}
        for m in r.get("members", []):
            if m["type"] == "way" and len(m.get("geometry") or []) > 1:
                rings["inner" if m.get("role") == "inner" else "outer"].append(shapely.LineString([(p["lon"], p["lat"]) for p in m["geometry"] if p]))
        shape = lambda lines: shapely.union_all(shapely.get_parts(shapely.polygonize([shapely.line_merge(shapely.union_all(lines))] if lines else [])))
        g = shape(rings["outer"])
        if rings["inner"]:
            g = g.difference(shape(rings["inner"]))
        if not g.is_empty:
            rows.append({**r.get("tags", {}), "osm": r["id"]})
            geoms.append(g)
    return gpd.GeoDataFrame(rows, geometry=geoms, crs=4326)


def table(g, **cols):
    """A plain table with the areas as longitude / latitude."""
    import geopandas as gpd
    g = g if g.crs is None or g.crs.to_epsg() == 4326 else g.to_crs(4326)
    return gpd.GeoDataFrame({k: list(v) if not isinstance(v, str) else [v] * len(g) for k, v in cols.items()}, geometry=list(g.geometry.values), crs=4326)


def why(e: Exception) -> str:
    return f"{e.cmd[0]} error {e.returncode}: {e.cmd[-1]}" if isinstance(e, subprocess.CalledProcessError) else f"{type(e).__name__}: {str(e)[:300]}"


def ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


# ---------------------------------------------------------------- USA: Census Bureau (public domain)
_states = None


def us_states():
    global _states
    if _states is None:
        import build
        s = build.clean(read_zip(build.fetch("cb_us_state.zip", f"{CENSUS}/GENZ2024/shp/cb_2024_us_state_500k.zip")))
        _states = s.set_index("STATEFP")[["NAME", "STUSPS", "geometry"]]
    return _states


def census(folder: str, least: int = 45):
    """The newest edition of a TIGER/Line folder with one file per state (`least`: how many states have one). Its areas run out to sea, so they are cut at the coast."""
    import geopandas as gpd
    import pandas as pd
    import shapely
    import build
    years = sorted({int(y) for y in re.findall(r"TIGER(20\d\d)/", build.fetch("tiger.html", f"{CENSUS}/").read_text()) if 2024 <= int(y) <= 2099}, reverse=True)
    for year in years:
        try:
            files = sorted(set(re.findall(rf'href="(tl_{year}_(\d\d)_\w+\.zip)"', build.fetch(f"tiger_{year}_{folder}.html", f"{CENSUS}/TIGER{year}/{folder}/").read_text())))
        except subprocess.CalledProcessError:
            continue
        if len(files) >= least:
            break
    else:
        raise RuntimeError(f"no {folder} files in {years}")
    st, parts = us_states(), []
    for f, fips in files:
        if fips not in st.index:
            continue
        g = build.clean(read_zip(build.fetch(f, f"{CENSUS}/TIGER{year}/{folder}/{f}")))
        land = st.geometry[fips]
        shapely.prepare(land)
        g["geometry"] = [build.polygonal(x if land.contains(x) else x.intersection(land)) for x in g.geometry]
        g = g[g.geometry.notna() & ~g.geometry.is_empty].copy()
        g["_state"], g["_abbr"] = st.NAME[fips], st.STUSPS[fips]
        parts.append(build.thin(g, 0.0003))
    print(f"  TIGER{year}/{folder}: {len(parts)} states")
    return gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326), year


def us_congress():
    g, _ = census("CD")
    no = g[pick(g, r"^CD\d+FP")].astype(str)
    g, no = g[no != "ZZ"].reset_index(drop=True), no[no != "ZZ"].reset_index(drop=True)
    delegate = no.eq("98")
    name = [f"{s} (at large)" if n == "00" else f"{s} (delegate)" if d else f"{s} {ordinal(int(n))} District" for s, n, d in zip(g._state, no, delegate)]
    alt = [f"{a}-AL" if n in ("00", "98") else f"{a}-{int(n):02d}" for a, n in zip(g._abbr, no)]
    return table(g, name=name, alt=alt, state=g._state, key=alt)


def us_legislature():
    """Upper and lower chambers: every spot is in one of each (Nebraska has one chamber)."""
    import pandas as pd
    out = []
    for rank, folder in ((0, "SLDL"), (1, "SLDU")):
        g, _ = census(folder)
        no = g[pick(g, r"^SLD[LU]ST")].astype(str)
        g = g[~no.str.startswith("Z")].reset_index(drop=True)
        t = table(g, name=g[pick(g, r"^NAMELSAD")].astype(str), state=g._state, key=[f"{folder}|{x}" for x in g[pick(g, r"^GEOID(?!FQ)")]])
        t["rank"] = rank
        out.append(t)
    return pd.concat(out, ignore_index=True)


def us_schools():
    """Public school districts: one for all grades, or one for the elementary and one for the high schools."""
    import pandas as pd
    out = []
    for rank, folder, least, grades in ((0, "UNSD", 45, ""), (0, "ELSD", 12, "Elementary schools"), (1, "SCSD", 8, "High schools")):
        g, _ = census(folder, least)
        name = g[pick(g, r"^NAME$", r"^NAME(?!LSAD)", r"^NAMELSAD")].astype(str)
        g, name = (x[~name.str.contains("not defined", case=False)].reset_index(drop=True) for x in (g, name))
        t = table(g, name=name, state=g._state, key=[f"{folder}|{x}" for x in g[pick(g, r"^GEOID(?!FQ)")]])
        t["rank"], t["note"] = rank, grades
        out.append(t)
    return pd.concat(out, ignore_index=True)


def us_zip():
    """ZIP Code Tabulation Areas of the 2020 census, drawn to the coast by the Census Bureau."""
    import geopandas as gpd
    import build
    z = build.thin(read_zip(build.fetch("cb_zcta.zip", f"{CENSUS}/GENZ2020/shp/cb_2020_us_zcta520_500k.zip")), 0.0003)
    code = z[pick(z, r"^ZCTA5CE")].astype(str)
    pts = gpd.GeoDataFrame(geometry=z.geometry.representative_point(), crs=4326)
    j = gpd.sjoin(pts, us_states().reset_index()[["NAME", "geometry"]], predicate="within", how="left")
    return table(z, name=code, state=j[~j.index.duplicated()]["NAME"].reindex(z.index).fillna(""), key=code, id=code.astype(int))


# ---------------------------------------------------------------- other countries
def uk_parliament():
    g = arcgis("uk_pcon", f"{ONS}/Westminster_Parliamentary_Constituencies_July_2024_Boundaries_UK_BGC/FeatureServer/0")
    return table(g, name=g[pick(g, r"^PCON\d+NM$")], alt=g[pick(g, r"^PCON\d+NMW$")].fillna("").str.strip(), key=g[pick(g, r"^PCON\d+CD$")])


def uk_wards():
    g = arcgis("uk_ward", UK_WARDS, page=250)
    return table(g, name=g[pick(g, r"^WD\d+NM$")], city=g[pick(g, r"^LAD\d+NM$")], key=g[pick(g, r"^WD\d+CD$")])


def uk_police():
    """The 43 police forces of England and Wales; Scotland and Northern Ireland have one each: the land of all their wards."""
    import geopandas as gpd
    import pandas as pd
    import shapely
    import build
    g = arcgis("uk_police", f"{ONS}/Police_Force_Areas_December_2023_EW_BGC/FeatureServer/0", page=10)
    code = pick(g, r"^PFA\d\dCD")
    t = table(g, name=g[pick(g, r"^PFA\d\dNM$")], key=g[code])
    w = arcgis("uk_ward", UK_WARDS, page=250)
    c = w[pick(w, r"^WD\d\dCD")].astype(str)
    for first, name in (("S", "Police Scotland"), ("N", "Police Service of Northern Ireland")):
        part = w.geometry[c.str.startswith(first)]
        if len(part):
            t = pd.concat([t, gpd.GeoDataFrame({"name": [name], "key": [name]}, geometry=[build.main_parts(shapely.union_all(build.clean(gpd.GeoDataFrame(geometry=part, crs=4326)).geometry.buffer(0.0002).values), 1e-4)], crs=4326)], ignore_index=True)
    return t


def south_africa():
    """The wards of the municipal elections of 4 November 2026."""
    g = arcgis("za_ward", "https://services7.arcgis.com/oeoyTUJC8HEeYsRB/arcgis/rest/services/MDB_Wards_2026/FeatureServer/0", page=250, detail=0.0002)
    return table(g, name=[f"{m} Ward {int(n)}" for m, n in zip(g[pick(g, r"^MUNICNAME")], g[pick(g, r"^WardNo")])], state=g[pick(g, r"^Province")], key=g[pick(g, r"^WardID")].astype(str))


def canada_ridings():
    import build
    g = read_zip(build.fetch("ca_fed.zip", "https://ftp.maps.canada.ca/pub/elections_elections/Electoral-districts_Circonscription-electorale/federal_electoral_districts_boundaries_2023/FED_CA_2023_EN-SHP.zip"))
    no = g[pick(g, r"^(fed|ed)_?(num|code|uid|id)", r"(num|code|uid)")].astype(str).str.extract(r"(\d{5})")[0]
    fr = pick(g, r"^(fed|ed)_?name?_?f", r"name?_?f(r|re|ra)?$", need=False)
    return table(g, name=g[pick(g, r"^(fed|ed)_?name?_?e", r"name?_?e(n|ng)?$", r"name")], alt=g[fr].fillna("") if fr else "", state=no.str[:2].map(PROVINCES).fillna(""), key=no)


def new_zealand():
    import build
    import shapely
    g = build.clean(arcgis("nz_ged", "https://services2.arcgis.com/vKb0s8tBIA3bdocZ/arcgis/rest/services/General_Electorates_2025/FeatureServer/0", page=8))
    try:   # the official areas reach 12 nautical miles out to sea
        land = build.overture("land_nz", "SELECT geometry AS wkb FROM read_parquet('{rel}/theme=divisions/type=division_area/*', hive_partitioning=1) WHERE country = 'NZ' AND subtype = 'country' AND is_land")
        land = shapely.union_all(shapely.simplify(shapely.from_wkb(land["wkb"].map(bytes).values), 0.0002))
        g["geometry"] = [build.polygonal(x.intersection(land)) for x in g.geometry]
    except Exception as e:
        print("  NZ coast:", type(e).__name__, e)
    return table(g, name=g[pick(g, r"_NAME$")], key=g[pick(g, r"^GED\d+_V\d+_\d+$")])


def ireland():
    g = arcgis("ie_dail", "https://services-eu1.arcgis.com/FH5XCsx8rYXqnjF5/arcgis/rest/services/ConstituencyBoundariesUngeneralised_National_Electoral_Boundaries_2023/FeatureServer/0", page=20)
    import build
    g = build.clean(g)
    en, ga = g["ENG_NAME_VALUE"].astype(str), g["GLE_NAME_VALUE"].fillna("").astype(str)
    plain = lambda s: s.str.replace(r"\s*\(\d+\)\s*$", "", regex=True).str.strip()
    g["n"], g["alt"], g["seats"] = plain(en), plain(ga), en.str.extract(r"\((\d+)\)")[0]
    g = g[["n", "alt", "seats", "geometry"]].dissolve(by="n", aggfunc="first", as_index=False)   # islands come as rows of their own
    return table(g, name=g["n"].map(build.tidy), alt=g["alt"].map(build.tidy), seats=g["seats"].fillna(""), key=g["n"])


def germany():
    import build
    g = read_zip(build.fetch("de_wkr.zip", "https://www.bundeswahlleiterin.de/dam/jcr/a3b60aa9-8fa5-4223-9fb4-0a3a3cebd7d1/btw25_geometrie_wahlkreise_vg250_shp_geo.zip"))
    no = g[pick(g, r"^WKR_NR")].astype(int)
    return table(g, name=g[pick(g, r"^WKR_NAME")].str.replace("–", "-"), no=no, state=g[pick(g, r"^LAND_NAME")], key=no)


def france():
    import geopandas as gpd
    import build
    g = gpd.read_file(build.fetch("fr_circo.geojson", "https://www.data.gouv.fr/api/1/datasets/r/67c0f382-dc8d-4d1f-8a76-1162c53b9dfe"), engine="pyogrio")
    code = g[pick(g, r"code.*circ", r"id.*circ", r"circ.*code", r"^ref")].astype(str)
    dep = g[pick(g, r"(nom|lib|name).*dep", r"dep.*(nom|lib|name)")].astype(str)
    no = [int(re.search(r"(\d{1,2})$", c)[1]) for c in code]
    return table(g, name=[f"{d} {n}{'re' if n == 1 else 'e'} circonscription" for d, n in zip(dep, no)], state=dep, key=code)


def malaysia():
    import geopandas as gpd
    import build
    g = gpd.read_file(build.fetch("my_parlimen.geojson", "https://raw.githubusercontent.com/dosm-malaysia/data-open/main/datasets/geodata/electoral_0_parlimen.geojson"), engine="pyogrio")
    return table(g, name=g["parlimen"].str.replace(r"^P\.\d+\s*", "", regex=True), no=g["code_parlimen"], state=g["state"], key=g["code_parlimen"])


def south_korea():
    import geopandas as gpd
    import build
    g = gpd.read_file(build.fetch("kr_sgg.geojson", "https://raw.githubusercontent.com/OhmyNews/2024_22_Elec_map/main/2024_22_Elec_simplify.json"), engine="pyogrio")
    return table(g, name=g["SIDO_SGG"], key=g["SGG_Code"].astype(str))


KEN = ("Hokkaido Aomori Iwate Miyagi Akita Yamagata Fukushima Ibaraki Tochigi Gunma Saitama Chiba Tokyo Kanagawa Niigata Toyama Ishikawa Fukui Yamanashi Nagano Gifu Shizuoka Aichi Mie Shiga Kyoto Osaka Hyogo Nara "
       "Wakayama Tottori Shimane Okayama Hiroshima Yamaguchi Tokushima Kagawa Ehime Kochi Fukuoka Saga Nagasaki Kumamoto Oita Miyazaki Kagoshima Okinawa").split()   # the prefectures by their official number


def japan():
    """The single-seat districts of the House of Representatives: borders of 2022, in use since the election of 2024."""
    import geopandas as gpd
    import build
    g = gpd.read_file(build.fetch("jp_districts.geojson", "https://raw.githubusercontent.com/kyodo-official/japan-choropleth/main/data/geojson/electoral-districts.geojson"), engine="pyogrio")
    return table(g, name=[f"{KEN[int(p) - 1]} {ordinal(int(n))} district" for p, n in zip(g["prefectureCode"], g["districtNumber"])], local=g["name"], alt=g["name"], key=g["name"])


def geoboundaries(iso: str, level: str):
    """The open outlines of one country, in full detail (geoBoundaries gbOpen)."""
    import geopandas as gpd
    import build
    f = build.fetch(f"gb_{iso}_{level}.geojson", f"https://media.githubusercontent.com/media/wmgeolab/geoBoundaries/main/releaseData/gbOpen/{iso}/{level}/geoBoundaries-{iso}-{level}.geojson")
    return gpd.read_file(f, engine="pyogrio")


# The sub-counties of Kenya are its constituencies. Eleven of the 290 carry a name of the commission's first draft there.
KE_NAMES = {"Buret": "Bureti", "Cental Imenti": "Central Imenti", "Dagoretti": "Dagoretti South", "Kilimani": "Dagoretti North", "Dujis": "Garissa Township", "Gachoka": "Mbeere South", "Siakago": "Mbeere North",
            "Homa Bay": "Homa Bay Town", "Mukurweni": "Mukurweini", "Mwingi East": "Mwingi Central", "Nithi": "Chuka/Igambang'ombe"}


def kenya():
    import geopandas as gpd
    g, counties = geoboundaries("KEN", "ADM2"), geoboundaries("KEN", "ADM1")
    j = gpd.sjoin(gpd.GeoDataFrame(geometry=g.representative_point(), crs=g.crs), counties[["shapeName", "geometry"]], predicate="within", how="left")
    county = j[~j.index.duplicated()]["shapeName"].reindex(g.index).fillna("").replace({"Tharaka": "Tharaka-Nithi"}).where(g["shapeName"] != "Buret", "Kericho")   # the two outlines don't meet there
    return table(g, name=g["shapeName"].replace(KE_NAMES), state=[f"{c} County" if c else "" for c in county], key=g["shapeName"])


TH = dict(x.split(" ", 1) for x in ("กรุงเทพมหานคร Bangkok; กระบี่ Krabi; กาญจนบุรี Kanchanaburi; กาฬสินธุ์ Kalasin; กำแพงเพชร Kamphaeng Phet; ขอนแก่น Khon Kaen; จันทบุรี Chanthaburi; ฉะเชิงเทรา Chachoengsao; ชลบุรี Chonburi; "
          "ชัยนาท Chai Nat; ชัยภูมิ Chaiyaphum; ชุมพร Chumphon; เชียงราย Chiang Rai; เชียงใหม่ Chiang Mai; ตรัง Trang; ตราด Trat; ตาก Tak; นครนายก Nakhon Nayok; นครปฐม Nakhon Pathom; นครพนม Nakhon "
          "Phanom; นครราชสีมา Nakhon Ratchasima; นครศรีธรรมราช Nakhon Si Thammarat; นครสวรรค์ Nakhon Sawan; นนทบุรี Nonthaburi; นราธิวาส Narathiwat; น่าน Nan; บึงกาฬ Bueng Kan; บุรีรัมย์ Buriram; "
          "ปทุมธานี Pathum Thani; ประจวบคีรีขันธ์ Prachuap Khiri Khan; ปราจีนบุรี Prachinburi; ปัตตานี Pattani; พระนครศรีอยุธยา Ayutthaya; พะเยา Phayao; พังงา Phang Nga; พัทลุง Phatthalung; พิจิตร "
          "Phichit; พิษณุโลก Phitsanulok; เพชรบุรี Phetchaburi; เพชรบูรณ์ Phetchabun; แพร่ Phrae; ภูเก็ต Phuket; มหาสารคาม Maha Sarakham; มุกดาหาร Mukdahan; แม่ฮ่องสอน Mae Hong Son; ยโสธร Yasothon; "
          "ยะลา Yala; ร้อยเอ็ด Roi Et; ระนอง Ranong; ระยอง Rayong; ราชบุรี Ratchaburi; ลพบุรี Lopburi; ลำปาง Lampang; ลำพูน Lamphun; เลย Loei; ศรีสะเกษ Sisaket; สกลนคร Sakon Nakhon; สงขลา Songkhla; "
          "สตูล Satun; สมุทรปราการ Samut Prakan; สมุทรสงคราม Samut Songkhram; สมุทรสาคร Samut Sakhon; สระแก้ว Sa Kaeo; สระบุรี Saraburi; สิงห์บุรี Sing Buri; สุโขทัย Sukhothai; สุพรรณบุรี Suphan Buri; "
          "สุราษฎร์ธานี Surat Thani; สุรินทร์ Surin; หนองคาย Nong Khai; หนองบัวลำภู Nong Bua Lamphu; อ่างทอง Ang Thong; อำนาจเจริญ Amnat Charoen; อุดรธานี Udon Thani; อุตรดิตถ์ Uttaradit; อุทัยธานี "
          "Uthai Thani; อุบลราชธานี Ubon Ratchathani").split("; "))   # the provinces, as they are written in English


def thailand():
    """The 400 single-seat constituencies of the election of 2026, drawn from the lists in the Royal Gazette."""
    import geopandas as gpd
    import build
    root = "https://raw.githubusercontent.com/KittapatR/Thai-ECT-election-map/main/ECT%20Constituencies/2569/ShapeFile/2569_Election_Constituencies"
    for end in ("dbf", "shx", "prj", "cpg"):
        build.fetch(f"th_2569.{end}", f"{root}.{end}")
    g = gpd.read_file(build.fetch("th_2569.shp", f"{root}.shp"), engine="pyogrio")
    th, no = g["P_name"].str.strip(), g["CONS_no"].astype(int)
    local = [f"{p} เขต {n}" for p, n in zip(th, no)]
    return table(g, name=[f"{TH[p]} constituency {n}" for p, n in zip(th, no)], local=local, alt=local, state=[TH[p] for p in th], key=local)


# Indonesia's 84 constituencies (dapil) for the House of Representatives, each a set of whole regencies and cities: law 7/2017 with its change of 2022, and
# regulation 6/2023 of the election commission. The names are those of the outlines (Mamuju Utara is Pasangkayu today).
ID_DAPIL = """
Aceh I: Kota Banda Aceh, Kota Sabang, Aceh Besar, Pidie, Pidie Jaya, Simeulue, Aceh Singkil, Kota Subulussalam, Aceh Selatan, Aceh Tenggara, Aceh Barat Daya, Gayo Lues, Nagan Raya, Aceh Barat, Aceh Jaya
Aceh II: Bireuen, Aceh Tengah, Bener Meriah, Aceh Utara, Kota Lhokseumawe, Aceh Timur, Kota Langsa, Aceh Tamiang
Sumatera Utara I: Kota Medan, Deli Serdang, Serdang Bedagai, Kota Tebing Tinggi
Sumatera Utara II: Labuhan Batu, Labuhan Batu Selatan, Labuhan Batu Utara, Tapanuli Selatan, Kota Padangsidimpuan, Mandailing Natal, Nias, Nias Selatan, Nias Utara, Nias Barat, Kota Gunungsitoli, Tapanuli Tengah, Kota Sibolga, Tapanuli Utara, Humbang Hasundutan, Toba Samosir, Samosir, Padang Lawas, Padang Lawas Utara
Sumatera Utara III: Langkat, Karo, Simalungun, Asahan, Dairi, Batu Bara, Pakpak Bharat, Kota Pematang Siantar, Kota Binjai, Kota Tanjung Balai
Sumatera Barat I: Kepulauan Mentawai, Pesisir Selatan, Solok, Kota Solok, Solok Selatan, Sijunjung, Kota Sawah Lunto, Dharmasraya, Tanah Datar, Kota Padang Panjang, Kota Padang
Sumatera Barat II: Pasaman, Pasaman Barat, Lima Puluh Kota, Kota Payakumbuh, Agam, Kota Bukittinggi, Padang Pariaman, Kota Pariaman
Riau I: Kota Pekanbaru, Siak, Bengkalis, Kepulauan Meranti, Kota Dumai, Rokan Hulu, Rokan Hilir
Riau II: Kampar, Pelalawan, Kuantan Singingi, Indragiri Hulu, Indragiri Hilir
Jambi: Kerinci, Merangin, Sarolangun, Batang Hari, Muaro Jambi, Tanjung Jabung Timur, Tanjung Jabung Barat, Tebo, Bungo, Kota Jambi, Kota Sungai Penuh
Sumatera Selatan I: Kota Palembang, Banyu Asin, Musi Banyuasin, Musi Rawas, Musi Rawas Utara, Kota Lubuklinggau
Sumatera Selatan II: Ogan Komering Ilir, Ogan Ilir, Kota Prabumulih, Muara Enim, Penukal Abab Lematang Ilir, Lahat, Empat Lawang, Kota Pagar Alam, Ogan Komering Ulu, Ogan Komering Ulu Selatan, Ogan Komering Ulu Timur
Bengkulu: Bengkulu Selatan, Rejang Lebong, Bengkulu Utara, Kaur, Seluma, Mukomuko, Lebong, Kepahiang, Bengkulu Tengah, Kota Bengkulu
Lampung I: Lampung Barat, Pesisir Barat, Tanggamus, Pringsewu, Pesawaran, Lampung Selatan, Kota Bandar Lampung, Kota Metro
Lampung II: Way Kanan, Lampung Utara, Tulangbawang, Tulang Bawang Barat, Mesuji, Lampung Tengah, Lampung Timur
Kepulauan Bangka Belitung: Bangka, Belitung, Bangka Barat, Bangka Tengah, Bangka Selatan, Belitung Timur, Kota Pangkal Pinang
Kepulauan Riau: Karimun, Bintan, Natuna, Lingga, Kepulauan Anambas, Kota Batam, Kota Tanjung Pinang
DKI Jakarta I: Kota Jakarta Timur
DKI Jakarta II: Kota Jakarta Pusat, Kota Jakarta Selatan
DKI Jakarta III: Kota Jakarta Barat, Kota Jakarta Utara, Kepulauan Seribu
Jawa Barat I: Kota Bandung, Kota Cimahi
Jawa Barat II: Bandung, Bandung Barat
Jawa Barat III: Cianjur, Kota Bogor
Jawa Barat IV: Sukabumi, Kota Sukabumi
Jawa Barat V: Bogor
Jawa Barat VI: Kota Depok, Kota Bekasi
Jawa Barat VII: Bekasi, Karawang, Purwakarta
Jawa Barat VIII: Cirebon, Kota Cirebon, Indramayu
Jawa Barat IX: Subang, Majalengka, Sumedang
Jawa Barat X: Kuningan, Ciamis, Kota Banjar, Pangandaran
Jawa Barat XI: Garut, Tasikmalaya, Kota Tasikmalaya
Jawa Tengah I: Semarang, Kota Semarang, Kendal, Kota Salatiga
Jawa Tengah II: Kudus, Jepara, Demak
Jawa Tengah III: Grobogan, Blora, Rembang, Pati
Jawa Tengah IV: Wonogiri, Karanganyar, Sragen
Jawa Tengah V: Boyolali, Klaten, Sukoharjo, Kota Surakarta
Jawa Tengah VI: Purworejo, Magelang, Kota Magelang, Wonosobo, Temanggung
Jawa Tengah VII: Purbalingga, Banjarnegara, Kebumen
Jawa Tengah VIII: Cilacap, Banyumas
Jawa Tengah IX: Tegal, Kota Tegal, Brebes
Jawa Tengah X: Batang, Pekalongan, Kota Pekalongan, Pemalang
Daerah Istimewa Yogyakarta: Kulon Progo, Bantul, Gunung Kidul, Sleman, Kota Yogyakarta
Jawa Timur I: Kota Surabaya, Sidoarjo
Jawa Timur II: Pasuruan, Kota Pasuruan, Probolinggo, Kota Probolinggo
Jawa Timur III: Bondowoso, Situbondo, Banyuwangi
Jawa Timur IV: Jember, Lumajang
Jawa Timur V: Malang, Kota Malang, Kota Batu
Jawa Timur VI: Tulungagung, Kediri, Kota Kediri, Blitar, Kota Blitar
Jawa Timur VII: Pacitan, Ponorogo, Trenggalek, Magetan, Ngawi
Jawa Timur VIII: Jombang, Mojokerto, Kota Mojokerto, Nganjuk, Madiun, Kota Madiun
Jawa Timur IX: Bojonegoro, Tuban
Jawa Timur X: Lamongan, Gresik
Jawa Timur XI: Bangkalan, Sampang, Pamekasan, Sumenep
Banten I: Pandeglang, Lebak
Banten II: Serang, Kota Serang, Kota Cilegon
Banten III: Tangerang, Kota Tangerang, Kota Tangerang Selatan
Bali: Jembrana, Tabanan, Badung, Gianyar, Klungkung, Bangli, Karang Asem, Buleleng, Kota Denpasar
Nusa Tenggara Barat I: Sumbawa, Sumbawa Barat, Dompu, Bima, Kota Bima
Nusa Tenggara Barat II: Lombok Barat, Lombok Tengah, Lombok Timur, Lombok Utara, Kota Mataram
Nusa Tenggara Timur I: Alor, Lembata, Flores Timur, Sikka, Ende, Nagekeo, Ngada, Manggarai, Manggarai Timur, Manggarai Barat
Nusa Tenggara Timur II: Kupang, Kota Kupang, Timor Tengah Selatan, Timor Tengah Utara, Belu, Malaka, Rote Ndao, Sabu Raijua, Sumba Timur, Sumba Barat, Sumba Tengah, Sumba Barat Daya
Kalimantan Barat I: Sambas, Bengkayang, Kota Singkawang, Landak, Mempawah, Kubu Raya, Kota Pontianak, Ketapang, Kayong Utara
Kalimantan Barat II: Sanggau, Sekadau, Sintang, Melawi, Kapuas Hulu
Kalimantan Tengah: Kotawaringin Barat, Kotawaringin Timur, Kapuas, Barito Selatan, Barito Utara, Sukamara, Lamandau, Seruyan, Katingan, Pulang Pisau, Gunung Mas, Barito Timur, Murung Raya, Kota Palangka Raya
Kalimantan Selatan I: Banjar, Barito Kuala, Tapin, Hulu Sungai Selatan, Hulu Sungai Tengah, Hulu Sungai Utara, Balangan, Tabalong
Kalimantan Selatan II: Kota Banjarmasin, Kota Banjar Baru, Tanah Laut, Tanah Bumbu, Kota Baru
Kalimantan Timur: Paser, Kutai Barat, Kutai Kartanegara, Kutai Timur, Berau, Penajam Paser Utara, Mahakam Hulu, Kota Balikpapan, Kota Samarinda, Kota Bontang
Kalimantan Utara: Bulungan, Malinau, Nunukan, Tana Tidung, Kota Tarakan
Sulawesi Utara: Bolaang Mongondow, Minahasa, Kepulauan Sangihe, Kepulauan Talaud, Minahasa Selatan, Minahasa Utara, Bolaang Mongondow Utara, Siau Tagulandang Biaro, Minahasa Tenggara, Bolaang Mongondow Selatan, Bolaang Mongondow Timur, Kota Manado, Kota Bitung, Kota Tomohon, Kota Kotamobagu
Sulawesi Tengah: Banggai, Poso, Donggala, Toli-Toli, Buol, Morowali, Banggai Kepulauan, Parigi Moutong, Tojo Una-Una, Sigi, Banggai Laut, Morowali Utara, Kota Palu
Sulawesi Selatan I: Kota Makassar, Gowa, Takalar, Jeneponto, Bantaeng, Kepulauan Selayar
Sulawesi Selatan II: Bulukumba, Sinjai, Bone, Maros, Pangkajene Dan Kepulauan, Barru, Soppeng, Wajo, Kota Parepare
Sulawesi Selatan III: Sidenreng Rappang, Enrekang, Luwu, Luwu Utara, Luwu Timur, Kota Palopo, Tana Toraja, Toraja Utara, Pinrang
Sulawesi Tenggara: Kolaka, Konawe, Muna, Buton, Konawe Selatan, Bombana, Wakatobi, Kolaka Utara, Konawe Utara, Buton Utara, Kolaka Timur, Konawe Kepulauan, Muna Barat, Buton Tengah, Buton Selatan, Kota Kendari, Kota Baubau
Gorontalo: Gorontalo, Boalemo, Bone Bolango, Pohuwato, Gorontalo Utara, Kota Gorontalo
Sulawesi Barat: Mamuju, Mamuju Utara, Mamuju Tengah, Majene, Polewali Mandar, Mamasa
Maluku: Maluku Tengah, Maluku Tenggara, Maluku Tenggara Barat, Buru, Seram Bagian Timur, Seram Bagian Barat, Kepulauan Aru, Maluku Barat Daya, Buru Selatan, Kota Ambon, Kota Tual
Maluku Utara: Halmahera Barat, Halmahera Tengah, Halmahera Utara, Halmahera Selatan, Kepulauan Sula, Halmahera Timur, Pulau Morotai, Pulau Taliabu, Kota Ternate, Kota Tidore Kepulauan
Papua: Jayapura, Kota Jayapura, Keerom, Sarmi, Mamberamo Raya, Kepulauan Yapen, Waropen, Biak Numfor, Supiori
Papua Barat: Manokwari, Manokwari Selatan, Pegunungan Arfak, Teluk Bintuni, Teluk Wondama, Fakfak, Kaimana
Papua Selatan: Merauke, Boven Digoel, Mappi, Asmat
Papua Tengah: Nabire, Paniai, Mimika, Dogiyai, Deiyai, Intan Jaya, Puncak, Puncak Jaya
Papua Pegunungan: Jayawijaya, Pegunungan Bintang, Yahukimo, Tolikara, Mamberamo Tengah, Yalimo, Lanny Jaya, Nduga
Papua Barat Daya: Kota Sorong, Sorong, Sorong Selatan, Raja Ampat, Maybrat, Tambrauw
"""
ID_ENGLISH = {"Sumatera Utara": "North Sumatra", "Sumatera Barat": "West Sumatra", "Sumatera Selatan": "South Sumatra", "Kepulauan Bangka Belitung": "Bangka Belitung Islands", "Kepulauan Riau": "Riau Islands", "DKI Jakarta": "Jakarta",
              "Jawa Barat": "West Java", "Jawa Tengah": "Central Java", "Daerah Istimewa Yogyakarta": "Yogyakarta", "Jawa Timur": "East Java", "Nusa Tenggara Barat": "West Nusa Tenggara", "Nusa Tenggara Timur": "East Nusa Tenggara",
              "Kalimantan Barat": "West Kalimantan", "Kalimantan Tengah": "Central Kalimantan", "Kalimantan Selatan": "South Kalimantan", "Kalimantan Timur": "East Kalimantan", "Kalimantan Utara": "North Kalimantan",
              "Sulawesi Utara": "North Sulawesi", "Sulawesi Tengah": "Central Sulawesi", "Sulawesi Selatan": "South Sulawesi", "Sulawesi Tenggara": "Southeast Sulawesi", "Sulawesi Barat": "West Sulawesi", "Maluku Utara": "North Maluku",
              "Papua Barat": "West Papua", "Papua Selatan": "South Papua", "Papua Tengah": "Central Papua", "Papua Pegunungan": "Highland Papua", "Papua Barat Daya": "Southwest Papua"}


def indonesia():
    import build
    of = {u.strip(): k for k, units in (x.split(": ") for x in ID_DAPIL.strip().splitlines()) for u in units.split(",")}
    g = geoboundaries("IDN", "ADM2")
    g = g.assign(dapil=g["shapeName"].str.strip().map(of))
    lost = set(of) - set(g["shapeName"].str.strip())
    if lost:   # a new edition with other names: no constituency with holes
        raise RuntimeError(f"regencies not found: {sorted(lost)[:20]}")
    g = build.thin(g[g["dapil"].notna()], 0.0006).dissolve("dapil", as_index=False)   # lakes and forests have outlines of their own there
    province = g["dapil"].str.replace(r" [IVX]+$", "", regex=True)
    english = [d.replace(p, ID_ENGLISH.get(p, p)) for d, p in zip(g["dapil"], province)]
    return table(g, name=english, local=[d if d != e else "" for d, e in zip(g["dapil"], english)], alt=[d if d != e else "" for d, e in zip(g["dapil"], english)], state=[ID_ENGLISH.get(p, p) for p in province], key=g["dapil"])


def abs_areas(tag: str, page: int = 10, detail: float = 0.0001):
    """The newest copy of one kind of area in the statistics office's catalogue, where each edition has a folder of its own."""
    import build
    root = "https://geo.abs.gov.au/arcgis/rest/services"
    folders = json.loads(build.fetch("abs.json", f"{root}?f=json").read_text())["folders"]
    for folder in sorted((f for f in folders if re.fullmatch(r"ASGS20\d\d", f)), reverse=True):
        services = json.loads(build.fetch(f"abs_{folder}.json", f"{root}/{folder}?f=json").read_text())["services"]
        x = next((x for x in services if x["name"].upper().endswith(f"/{tag}")), None)
        if x:
            g = arcgis(f"au_{tag}_{folder}", f"{root}/{x['name']}/{x['type']}/0", page=page, detail=detail)
            name = g[pick(g, rf"^{tag}_name", rf"^{tag}_code")].astype(str)
            real = ~name.str.contains(r"no usual|shipping|outside|^9494|^9797|^zzzz", case=False)
            st = pick(g, r"^state_name|^ste_name", need=False)
            return g[real], name[real], g[st][real].astype(str) if st else ""
    raise RuntimeError(f"no {tag} in {folders}")


def australia():
    g, name, state = abs_areas("CED")
    return table(g, name=name, state=state, key=name)


def australia_state():
    g, name, state = abs_areas("SED", 25, 0.0003)
    return table(g, name=name, state=state, key=[f"{n}|{s}" for n, s in zip(name, state if len(state) else name)])


def australia_postcodes():
    g, name, _ = abs_areas("POA", 50, 0.0005)
    return table(g, name=name.str.extract(r"(\d{3,4})")[0].fillna(name), key=name)


_osm = None


def osm_political():
    global _osm
    if _osm is None:
        _osm = overpass("osm_political", 'rel["boundary"="political"]["political_division"~"^(SG:GRC|SG:SMC|PL:sejm)$"];')
        print("  OpenStreetMap:", _osm["political_division"].value_counts().to_dict())
    return _osm


def singapore():
    g = osm_political()
    g = g[g["political_division"].isin(["SG:GRC", "SG:SMC"])]
    return table(g, name=g["name"].str.replace(r"\s+(GRC|SMC|(Group Representation|Single[- ]Member) Constituency)$", "", regex=True), note=g["political_division"].map({"SG:GRC": "Group Representation Constituency", "SG:SMC": "Single Member Constituency"}), key=g["osm"])


# Eight of Poland's 41 constituencies, Warsaw's among them, have no outline in OpenStreetMap. Each is a set of whole counties, listed in annex 1 of the
# electoral code: those of its voivodeship that the others leave. Two voivodeships have two such constituencies.
PL_LEFT = {"PL-04": 4, "PL-12": 12, "PL-14": 20, "PL-22": 26, "PL-24": 27, "PL-30": 38, "PL-KP": 4, "PL-MA": 12, "PL-MZ": 20, "PL-PM": 26, "PL-SL": 27, "PL-WP": 38}   # the ISO codes of today and of before 2018
PL_TOO = {19: (20, r"(?i)warszawa$|^warsaw$"), 25: (26, r"(?i)gdański|kwidzyński|malborski|nowodworski|starogardzki|sztumski|tczewski|^gdańsk$|^sopot$")}


def poland_left(g):
    """The constituencies that `g` lacks, put together from OpenStreetMap's counties."""
    import geopandas as gpd
    import pandas as pd
    import shapely
    d = pd.concat([pd.read_parquet(f) for f in town_files()["PL"]], ignore_index=True)
    d = d[d["subtype"] == "county"].reset_index(drop=True)
    d = gpd.GeoDataFrame({"name": d["name"].astype(str), "region": d["region"]}, geometry=shapely.make_valid(shapely.from_wkb(d["wkb"].map(bytes).values)), crs=4326)
    d = d[~shapely.contains(shapely.union_all(shapely.buffer(g.geometry.values, 0)), d.geometry.representative_point().values)]
    no = d["region"].map(PL_LEFT)
    for n, (of, names) in PL_TOO.items():
        no = no.mask((no == of) & d["name"].str.contains(names), n)
    if no.isna().any() or len(g) + no.nunique() != 41:
        raise RuntimeError(f"{len(g)} + {sorted(no.dropna().unique())}; counties left over: {d['name'][no.isna()].tolist()[:20]}")
    d = d.assign(no=no.astype(int)).dissolve("no")
    print("  Poland, from whole counties:", list(d.index))
    return table(d, name=[f"Okręg do Sejmu RP nr {n}" for n in d.index], key=[f"PL:sejm:{n}" for n in d.index])


def poland():
    import pandas as pd
    g = osm_political()
    g = g[g["political_division"] == "PL:sejm"]
    g = table(g, name=g["name"], key=g["osm"])
    try:
        return pd.concat([g, poland_left(g)], ignore_index=True) if len(g) < 41 else g
    except Exception as e:
        print(f"::warning::Poland: only those {len(g)} constituencies that OpenStreetMap has: {why(e)}")
        return g


def uk_postcodes():
    """Drawn from the open list of all postcodes (Code-Point Open): an open official file of their borders does not exist. Without Northern Ireland."""
    import geopandas as gpd
    import build
    g = gpd.read_file(build.fetch("uk_postcodes.geojson", "https://raw.githubusercontent.com/geoteamjulius/uk-postcode-geojson/main/uk-postcode-districts.geojson"), engine="pyogrio")
    note = [": ".join(x for x in (a, (p or "").replace(";", ",")) if x) + " · first part of the postcode, border approximate" for a, p in zip(g["area_name"], g["places"])]
    return table(g, name=g["district"], state=g["area_name"], note=note, key=g["district"])


def canada_fsa():
    import build
    g = arcgis("ca_fsa", "https://geo.statcan.gc.ca/geo_wa/rest/services/2021/Cartographic_boundary_files/MapServer/14", page=50, detail=0.0005)
    code = g[pick(g, r"^CFSAUID")].astype(str)
    g["geometry"] = [build.main_parts(x) for x in g.geometry]   # the islets of the Arctic and of Labrador made this file as big as Germany's twice over
    return table(g, name=code, state=g[pick(g, r"^PRNAME")].astype(str).str.split("/").str[0].str.strip(), note="First 3 characters of the postal code", key=code)


def netherlands_pc4():
    """The areas of the first four digits, by Statistics Netherlands."""
    import geopandas as gpd
    import pandas as pd
    import build
    parts, at = [], 0
    for _ in range(100):
        d = gpd.read_file(build.fetch(f"nl_pc4_{at}.geojson", "https://service.pdok.nl/cbs/postcode4/2024/wfs/v1_0?service=WFS&version=2.0.0&request=GetFeature&typeNames=postcode4:postcode4"
                                      f"&count=500&startIndex={at}&propertyName=postcode&outputFormat=application/json&srsName=EPSG:4326"), engine="pyogrio")
        if not len(d):
            break
        parts.append(d)
        at += len(d)
    g = gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326)
    code = g["postcode"].astype(int).astype(str)
    return table(g, name=code, note="First 4 digits of the postal code", key=code)


def germany_plz():
    import brotli
    import geopandas as gpd
    import build
    f = build.RAW / "de_plz.geojson"
    if not f.exists():
        f.write_bytes(brotli.decompress(build.fetch("de_plz.geojson.br", "https://github.com/yetzt/postleitzahlen/releases/download/2026.02/postleitzahlen.geojson.br").read_bytes()))
    g = build.clean(gpd.read_file(f, engine="pyogrio"))
    code = g[pick(g, r"^plz", r"postcode|postal")].astype(str).str.extract(r"(\d{5})")[0]
    g = g[code.notna()].assign(code=code)
    g = g[["code", "geometry"]].dissolve(by="code", as_index=False) if g["code"].duplicated().any() else g
    return table(g, name=g["code"], key=g["code"], id=g["code"].astype(int))


def postcodes(g, code: str, label=None, pop=None, digits=5, **more):
    """One area for each postal code (`code`: its column), with the place that the post office names for it and how many people live there."""
    import shapely
    import build
    g = g if g.crs is None or g.crs.to_epsg() == 4326 else g.to_crs(4326)
    num = g[code].astype(str).str.extract(r"^\s*(\d{3,5})(?:\.0)?\s*$")[0].str.zfill(digits)   # some files have lost the zeros in front
    g = build.clean(g.assign(num=num, label=g[label].fillna("").astype(str) if label else "", pop=g[pop].astype(float).fillna(0) if pop else 0.0)[lambda x: x["num"].notna() & (x["num"] != "0" * digits)])
    size = shapely.area(g.geometry.values)
    names = g.assign(size=size).sort_values("size", ascending=False).drop_duplicates("num").set_index("num")["label"]   # of the largest part
    people = g.groupby("num")["pop"].sum().round().astype(int)
    g = g[["num", "geometry"]].dissolve(by="num", as_index=False) if g["num"].duplicated().any() else g[["num", "geometry"]].reset_index(drop=True)
    cols = {"name": g["num"], "key": g["num"], "id": g["num"].astype(int), "city": [build.tidy(names[n]) for n in g["num"]], **{k: [v(n) for n in g["num"]] if callable(v) else v for k, v in more.items()}}
    return table(g, **cols, **({"pop": [int(people[n]) for n in g["num"]]} if pop else {}))


def open_data_fr(resource: str) -> str:
    return f"https://www.data.gouv.fr/api/1/datasets/r/{resource}"   # the newest file of a resource


def france_postcodes():
    """Drawn by TempoGéo from the census areas and the addresses in them."""
    import build
    g = read_zip(build.fetch("fr_cp.zip", open_data_fr("1bbebd7b-b24f-4301-b5b8-81ac1027d3d1")), r"code_?postal")
    return postcodes(g, pick(g, r"^code_postal$", r"^code_?postal"), pick(g, r"^lib"), pick(g, r"^population$"))


def italy_postcodes():
    """With the Vatican and San Marino, whose codes are Italian ones."""
    import build
    g = read_zip(build.fetch("it_cap.zip", open_data_fr("5b9a4d1a-9ee2-48c5-a32e-1987e2feb547")), r"\.gpkg$", layer="cap_italy")
    code = pick(g, r"^postcode$", r"^cap$")
    abroad = {str(c).zfill(5): {"VA": "Vatican City", "SM": "San Marino"}.get(x) for c, x in zip(g[code], g[pick(g, r"^country")])}
    return postcodes(g, code, pick(g, r"^postcode_label", r"^main_municipality$"), pick(g, r"^population$"), country=lambda n: abroad.get(n) or "Italy")


def spain_postcodes():
    """The areas of 2015, from CartoCiudad: a file for each province."""
    import geopandas as gpd
    import pandas as pd
    import build
    parts = [gpd.read_file(build.fetch(f"es_cp_{n}.geojson", f"https://raw.githubusercontent.com/inigoflores/ds-codigos-postales/master/data/{n}.geojson"), engine="pyogrio")[["COD_POSTAL", "geometry"]] for n in ES_PROVINCES]
    return postcodes(gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326), "COD_POSTAL", note="Area as of 2015")


def mexico_postcodes():
    """By Correos de México: a file for each state."""
    import geopandas as gpd
    import pandas as pd
    import build
    parts = []
    for i, n in enumerate(MX_STATES, 1):
        d = gpd.read_file(build.fetch(f"mx_cp_{i:02d}.geojson", f"https://raw.githubusercontent.com/open-mexico/mexico-geojson/main/{i:02d}-{n}.geojson"), engine="pyogrio")
        parts.append(d.assign(d_codigo=d["d_codigo"].astype(str))[["d_codigo", "geometry"]])
    return postcodes(gpd.GeoDataFrame(pd.concat(parts, ignore_index=True), crs=4326), "d_codigo")


def switzerland_postcodes():
    """With Liechtenstein. The register has the areas of the codes and those of the named places, in two shapefiles."""
    import geopandas as gpd
    import build
    f = build.fetch("ch_plz.zip", "https://data.geo.admin.ch/ch.swisstopo-vd.ortschaftenverzeichnis_plz/ortschaftenverzeichnis_plz/ortschaftenverzeichnis_plz_2056.shp.zip")
    code, place = r"^(zip_?4?|plz_?4?|postleitzahl)$", r"^(name|langtext|ortschaft\w*|locality\w*|ortname)$"
    zips, names, seen = None, None, {}
    for n in sorted(x for x in zipfile.ZipFile(f).namelist() if x.lower().endswith(".shp")):
        g = gpd.read_file(f"/vsizip/{f}/{n}", engine="pyogrio")
        seen[n] = list(g.columns)
        if not g.geometry.geom_type.str.endswith("Polygon").any():
            continue
        if zips is None and pick(g, code, need=False):
            zips = g
        elif names is None and pick(g, place, need=False):
            names = g
    if zips is None:
        raise KeyError(f"no areas with a postal code in {seen}")
    label = pick(zips, place, need=False)
    if not label and names is not None:   # the place in which the middle of the area lies
        at = gpd.sjoin(gpd.GeoDataFrame(geometry=zips.geometry.representative_point(), crs=zips.crs), names[[pick(names, place), "geometry"]].set_axis(["label", "geometry"], axis=1).set_geometry("geometry"), predicate="within")
        zips["label"] = at[~at.index.duplicated()]["label"]
        label = "label"
    return postcodes(zips, pick(zips, code), label, digits=4, country=lambda n: "Liechtenstein" if "9485" <= n <= "9498" else "Switzerland")


def norway_postcodes():
    import geopandas as gpd
    import build
    f = build.fetch("no_post.zip", "https://nedlasting.geonorge.no/geonorge/Basisdata/Postnummeromrader/GeoJSON/Basisdata_0000_Norge_4258_Postnummeromrader_GeoJSON.zip")
    with zipfile.ZipFile(f) as z:
        inner = [n for n in z.namelist() if n.lower().endswith("json")]
        if not inner:
            raise KeyError(f"no JSON in {z.namelist()}")
        d = json.loads(z.read(inner[0]))
    sets = [d] if "features" in d else [v for v in d.values() if isinstance(v, dict) and "features" in v]   # the areas and their borders, two collections in one file
    feats = [x for s in sets for x in s["features"] if x.get("geometry") and x["geometry"]["type"].endswith("Polygon") and any(k.lower() == "postnummer" for k in x["properties"])]
    if not feats:
        raise KeyError(f"no areas with a postal code in {[list(s['features'][0]['properties']) for s in sets if s['features']] or list(d)}")
    g = gpd.GeoDataFrame.from_features([{**x, "properties": {k.lower(): v for k, v in x["properties"].items()}} for x in feats], crs=4326)
    if abs(g.total_bounds).max() > 180:   # metres after all
        g = g.set_crs(25833, allow_override=True)
    return postcodes(g, "postnummer", pick(g, r"^poststed", need=False), digits=4)


def finland_postcodes():
    import geopandas as gpd
    import build
    for year in range(datetime.now().year, 2024, -1):   # the areas of a year come out at its beginning
        try:
            g = gpd.read_file(build.fetch(f"fi_post_{year}.geojson", "https://geo.stat.fi/geoserver/postialue/wfs?service=WFS&version=1.0.0&request=GetFeature&outputFormat=json&srsName=EPSG:4326"
                                          f"&typeName=postialue:pno_{year}"), engine="pyogrio")
            break
        except Exception as e:
            last = e
    else:
        raise last
    return postcodes(g, pick(g, r"^posti_?alue", r"^postinumero"), pick(g, r"^nimi"))


# layer, file, country on the map, what one is called there, loader, areas expected, simplification in degrees, credit
AREAS = [
    ("pc", "world", "United States", "Congressional district", us_congress, 441, 0, "US Census Bureau (public domain)"),
    ("pc", "world", "United Kingdom", "UK Parliament constituency", uk_parliament, 650, 0.0003, "Office for National Statistics, Ordnance Survey (Open Government Licence v3.0)"),
    ("pc", "world", "Canada", "Federal electoral district (riding)", canada_ridings, 343, 0.0006, "Elections Canada (Open Government Licence - Canada)"),
    ("pc", "world", "Australia", "Federal electoral division", australia, 150, 0.0006, "Australian Bureau of Statistics (CC BY 4.0)"),
    ("pc", "world", "New Zealand", "General electorate", new_zealand, 64, 0.0006, "Stats NZ, Representation Commission (CC BY 4.0)"),
    ("pc", "world", "Ireland", "Dáil constituency", ireland, 43, 0.0004, "Tailte Éireann (CC BY 4.0)"),
    ("pc", "world", "Germany", "Bundestag constituency (Wahlkreis)", germany, 299, 0.0004, "Die Bundeswahlleiterin, Geobasis-DE / BKG (dl-de/by-2-0)"),
    ("pc", "world", "France", "National Assembly constituency", france, 566, 0.0004, "data.gouv.fr, J. Desboeufs, INSEE (Licence Ouverte 2.0)"),
    ("pc", "world", "Malaysia", "Parliament constituency", malaysia, 222, 0.0004, "Department of Statistics Malaysia (DOSM Open Data License)"),
    ("pc", "world", "Japan", "House of Representatives district", japan, 289, 0.0003, "A. Nishizawa (public domain), via Kyodo News"),
    ("pc", "world", "South Korea", "National Assembly constituency", south_korea, 254, 0.0003, "OhmyNews (free to use)"),
    ("pc", "world", "Singapore", "Parliament constituency", singapore, 33, 0.0001, "OpenStreetMap contributors (ODbL)"),
    ("pc", "world", "Indonesia", "House of Representatives constituency (dapil)", indonesia, 84, 0, "geoBoundaries: BPS, OCHA (CC BY 3.0 IGO), put together by the lists of the election commission"),
    ("pc", "world", "Thailand", "House of Representatives constituency", thailand, 400, 0.0004, "K. Ratanaphupha, Thai-ECT-election-map (MIT)"),
    ("pc", "world", "Kenya", "National Assembly constituency", kenya, 290, 0.0004, "geoBoundaries: IEBC, OCHA (CC BY 3.0 IGO)"),
    ("pc", "world", "Poland", "Sejm constituency", poland, (30, 43), 0.0006, "OpenStreetMap contributors (ODbL)"),
    ("ac", "us", "United States", "State legislature district", us_legislature, 6790, 0, "US Census Bureau (public domain)"),
    ("ward", "uk", "United Kingdom", "Council ward", uk_wards, 8300, 0.0002, "Office for National Statistics, Ordnance Survey (Open Government Licence v3.0)"),
    ("police", "uk", "United Kingdom", "Police force area", uk_police, 45, 0.0006, "Office for National Statistics, Ordnance Survey (Open Government Licence v3.0)"),
    ("school", "us", "United States", "School district", us_schools, (11000, 14500), 0, "US Census Bureau (public domain)"),
    ("ac", "au", "Australia", "State electoral division", australia_state, 415, 0.0006, "Australian Bureau of Statistics (CC BY 4.0)"),
    ("ward", "za", "South Africa", "Municipal ward", south_africa, 4485, 0.0004, "Municipal Demarcation Board (free to use in applications with this credit)"),
    ("zip", "us", "United States", "ZIP code area", us_zip, 33791, 0, "US Census Bureau (public domain)"),
    ("zip", "uk", "United Kingdom", "Postcode district", uk_postcodes, 2683, 0, "Contains OS, Royal Mail and National Statistics data (Open Government Licence v3.0), via geoteamjulius/uk-postcode-geojson"),
    ("zip", "ca", "Canada", "Postal code area", canada_fsa, 1643, 0.0006, "Statistics Canada (Open Government Licence - Canada)"),
    ("zip", "nl", "Netherlands", "Postcode area", netherlands_pc4, 4071, 0.0003, "Centraal Bureau voor de Statistiek (CC BY 4.0), via PDOK"),
    ("zip", "au", "Australia", "Postcode area", australia_postcodes, 2640, 0.0008, "Australian Bureau of Statistics (CC BY 4.0)"),
    ("zip", "de", "Germany", "Postcode area (PLZ)", germany_plz, 8170, 0.0003, "OpenStreetMap contributors (ODbL), via yetzt/postleitzahlen"),
    ("zip", "fr", "France", "Postcode area (code postal)", france_postcodes, 6272, 0.0004, "TempoGéo, OpenStreetMap contributors (ODbL), INSEE, La Poste, via data.gouv.fr"),
    ("zip", "it", "Italy", "Postcode area (CAP)", italy_postcodes, 4746, 0.0004, "TempoGéo, OpenStreetMap contributors (ODbL), Istat, Agenzia delle Entrate (CC BY 4.0), via data.gouv.fr"),
    ("zip", "es", "Spain", "Postcode area (código postal)", spain_postcodes, 10874, 0.0004, "CartoCiudad 2015, CC BY 4.0 scne.es, via inigoflores/ds-codigos-postales"),
    ("zip", "mx", "Mexico", "Postcode area (código postal)", mexico_postcodes, 36181, 0.0005, "Correos de México (SEPOMEX), via open-mexico/mexico-geojson (MIT)"),
    ("zip", "ch", "Switzerland", "Postcode area (PLZ, NPA)", switzerland_postcodes, (3000, 4300), 0.0003, "swisstopo"),
    ("zip", "no", "Norway", "Postcode area (postnummer)", norway_postcodes, (2600, 5200), 0.0006, "Kartverket (CC BY 4.0)"),
    ("zip", "fi", "Finland", "Postcode area (postinumero)", finland_postcodes, 3026, 0.0006, "Statistics Finland (CC BY 4.0)"),
]


assert all(a[1] in FILES[a[0]] for a in AREAS), "a file that the map would not know"


def load_areas(only):
    """Every source, or its last good copy; and a list of what is missing."""
    import geopandas as gpd
    import build
    got, missing = defaultdict(list), {}
    SRC.mkdir(parents=True, exist_ok=True)
    for lid, part, country, kind, load, expect, tol, credit in AREAS:
        if lid not in only:
            continue
        name, t0 = f"{lid}-{load.__name__}", time.time()
        keep = SRC / f"{name}.parquet"
        try:
            g = load()
            g["name"] = g["name"].astype(str).str.strip() if lid == "zip" else g["name"].map(build.tidy)   # codes: "AB10" is not "Ab10"
            g = g[g["name"] != ""]
            g = build.thin(g, tol) if tol else build.clean(g)
            code = g["id"] if "id" in g else [build.hash_code(f"{lid}|{country}|{k}") for k in g["key"]]
            g = g.assign(fid=code).drop(columns=[c for c in ("id", "key") if c in g])
            g = g[~g["fid"].duplicated()]
            low, high = expect if isinstance(expect, tuple) else (0.94 * expect, 1.06 * expect + 2)
            if not low <= len(g) <= high and not os.environ.get("WORLD_SAMPLE"):   # the sample (tests/make_world_sample.py) has a few of each
                raise RuntimeError(f"{len(g)} areas, expected {low:.0f} to {high:.0f}")
            g["kind"], g["country"] = kind, g["country"] if "country" in g else country   # Liechtenstein has Swiss postcodes, the Vatican Italian ones
            g.to_parquet(SRC / "new.parquet")
            (SRC / "new.parquet").replace(keep)
            print(f"{name}: {len(g)} areas, {time.time() - t0:.0f} s, e.g. {g['name'].head(3).tolist()}", flush=True)
        except Exception as e:
            print(f"::warning::{name} ({country}): {why(e)}", flush=True)
            missing[name] = why(e)
            try:
                g = gpd.read_parquet(keep)
            except Exception:   # none, or a damaged one
                continue
            missing[name] += " (the copy from an earlier build is used)"
        got[(lid, part)].append(g)
    return got, missing


# ---------------------------------------------------------------- towns and municipalities (Overture Maps)
def town_part(c: dict) -> str:
    r, s = c.get("r") or "", c.get("s") or ""
    if r == "Africa":
        return "africa"
    if r == "Americas":
        return "america-s" if s == "South America" else "america-n"
    if r == "Europe":
        return "europe-w" if s in ("Western Europe", "Northern Europe") else "europe-e"
    return "asia-e" if r == "Oceania" or s in ("Eastern Asia", "South-Eastern Asia") else "asia-w" if r == "Asia" else "america-n"


def town_files():
    """The towns of every country but India as build/raw/towns_<release>/country=XX/*.parquet: their outlines don't fit in memory at once."""
    import build
    rel = os.environ.get("OVERTURE_RELEASE") or sorted(re.findall(r"<Prefix>release/([^/<]+)/</Prefix>",
          build.fetch("overture_releases.xml", f"{build.OVERTURE}/?list-type=2&prefix=release/&delimiter=/").read_text()))[-1]
    build.REPORT.setdefault("notes", {})["overture release"] = rel
    out = build.RAW / f"towns_{rel}"
    if not out.exists():
        import duckdb
        tmp, spill = out.with_suffix(".part"), build.RAW / "duckdb_tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        con = duckdb.connect()
        con.execute(f"INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'; SET memory_limit='8GB'; SET temp_directory='{spill}'; SET partitioned_write_flush_threshold=20000; SET preserve_insertion_order=false;")
        con.execute(f"COPY ({TOWNS.replace('{rel}', f's3://overturemaps-us-west-2/release/{rel}')}) TO '{tmp}' (FORMAT PARQUET, PARTITION_BY (country))")
        con.close()
        shutil.rmtree(spill, ignore_errors=True)
        tmp.replace(out)
    return {p.name.split("=")[1]: sorted(p.glob("*.parquet")) for p in sorted(out.glob("country=*"))}


TOWNS = """
    WITH d AS (SELECT id, region, wikidata, population, class AS size, local_type['en'] AS kind
               FROM read_parquet('{rel}/theme=divisions/type=division/*', hive_partitioning=1) WHERE subtype IN ('county', 'localadmin', 'locality') AND country <> 'IN')
    SELECT a.id, a.subtype, a.country, d.region, a.names.primary AS name, a.names.common['en'] AS en, d.wikidata AS wd, d.population AS pop, d.size, d.kind, a.geometry AS wkb
    FROM read_parquet('{rel}/theme=divisions/type=division_area/*', hive_partitioning=1) a LEFT JOIN d ON d.id = a.division_id
    WHERE a.subtype IN ('county', 'localadmin', 'locality') AND a.country <> 'IN' AND a.is_land AND a.names.primary IS NOT NULL"""
# Scripts whose letters change shape with their neighbours: MapLibre can't do that, so these names are not drawn on the map
SHAPED = re.compile("[\u0900-\u0dff\u0e80-\u109f\u1780-\u17ff]")


_known = None


def known_counties():
    """The counties that the district layer has already. It has larger regions in some countries (Germany, Italy) and nothing in others:
    their counties and provinces come with the towns. None if that can't be told: then no county is added."""
    global _known
    if _known is None:
        import build
        try:
            build.BUILT["abroad"] = build.world_districts(None)[["name", "local", "geometry"]]
            _known = build.BUILT["units_known"]
        except Exception as e:
            print(f"::warning::counties left out of the towns: {why(e)}")
            _known = False
    return _known


# what Overture calls "localadmin", the level between a county and a town
LOCALADMIN = {"FR": "Arrondissement", "US": "Township", "CN": "District", "ID": "District"}
# and a county of which it doesn't say what it is called there
COUNTY = {"CA": "county or city", "NC": "commune", "FR": "department", "IT": "province", "ES": "province"} | dict.fromkeys("US GB IE CN TW HU NO SE EE HR RO LT KE LR AU NZ IR JM PL AL".split(), "county")


def beside_district(g, names, local):
    """Each town next to the district layer's area around its middle: 1 = the same area under the same name (one row in the card is enough),
    2 = larger (Singapore isn't in its planning area Downtown Core, nor Cairo in one of its districts)."""
    import geopandas as gpd
    import numpy as np
    import shapely
    import build
    out = np.zeros(len(g), dtype=int)
    d = build.BUILT.get("abroad")
    if d is None:
        return out
    pts = gpd.GeoDataFrame({"i": np.arange(len(g))}, geometry=shapely.point_on_surface(g.geometry.values), crs=4326)
    j = gpd.sjoin(pts, d[["geometry"]], predicate="within").drop_duplicates("i")
    i, k = j["i"].values, j["index_right"].values
    ratio = shapely.area(g.geometry.values)[i] / np.maximum(shapely.area(d.geometry.values)[k], 1e-12)
    dn, dl = d["name"].values, d["local"].values
    alike = np.array([bool({build.plain(names[a]), build.plain(local[a] or names[a])} & {build.plain(dn[b]), build.plain(dl[b] or dn[b])}) for a, b in zip(i, k)], dtype=bool)
    out[i] = np.select([(ratio > 0.6) & (ratio < 1.6) & alike, ratio > 1.25], [1, 2], 0)
    return out


def near_india(g) -> bool:
    import build
    a, b = g.total_bounds, build.india().bounds
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def towns(tol: float):
    """One GeoDataFrame per country, simplified."""
    import geopandas as gpd
    import numpy as np
    import pandas as pd
    import shapely
    import build
    regions = {}
    try:
        u = build.world_units()
        u = u[(u["subtype"] == "region") & u["region"].notna()]
        regions = {r: build.tidy(e if isinstance(e, str) and e else n) for r, e, n in zip(u["region"], u["en"], u["name"])}
    except Exception as e:
        print(f"::warning::no state names for towns: {type(e).__name__}: {e}")
    facts = {c["c"]: c for c in json.loads((WEB / "countries.json").read_text(encoding="utf-8"))}   # the names that build_country() gives them too
    for cc, files in town_files().items():
        d = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
        known = known_counties()
        d = d[(d["subtype"] != "county") | (~d["id"].isin(known) if known is not False else False)]
        if not len(d):
            continue
        g = gpd.GeoDataFrame(d.drop(columns="wkb"), geometry=shapely.from_wkb(d["wkb"].map(bytes).values), crs=4326)
        del d
        g = pd.concat([build.thin(x, tol) for _, x in g.groupby("subtype")], ignore_index=True)   # each level covers the country once, so its borders meet
        if near_india(g):
            g = build.cut_out_india(g)   # India's outline follows the Survey of India
        if not len(g):
            continue
        en = g["en"].fillna("").astype(str).map(build.tidy)
        name = en.where(en != "", g["name"].map(build.tidy))
        kind = g["kind"].fillna("").astype(str)
        kind = kind.where(kind != "", g["size"].fillna("").astype(str).replace({"megacity": "city"}).where(g["subtype"] != "county", COUNTY.get(cc, "county or district")))
        kind = kind.replace({"localadmin": LOCALADMIN.get(cc, "municipality or district"), "area": "local government area" if cc == "NG" else "area"})
        pop = pd.to_numeric(g["pop"], errors="coerce").fillna(0).clip(lower=0).astype("int64")
        local = [build.own_name(a, b) for a, b in zip(g["name"], name)]
        out = gpd.GeoDataFrame({"fid": [build.hash_code(x) for x in g["id"]], "name": name, "local": local, "t": kind.str.replace("_", " ").str.capitalize(),
                                "d": [int(v) if v else "" for v in beside_district(g, name.values, local)],
                                "pop": pop.astype(object).where(pop > 0, ""), "wd": g["wd"].map(build.qid), "cc": cc, "rank": build.size_rank(g) + g["subtype"].map({"localadmin": 1, "county": 2}).fillna(0).astype(int).values,   # Paris is a city first, then an arrondissement and a department of the same size
                                "_state": g["region"].map(regions).fillna(""), "_country": (facts.get(cc) or {}).get("n", ""),
                                "_i": np.select([pop >= 1_000_000, pop >= 100_000, pop >= 10_000], [0, 1, 2], 3)}, geometry=g.geometry.values, crs=4326)
        yield town_part(facts.get(cc, {})), cc, out[~out["fid"].duplicated() & (out["name"] != "")]


def build_towns():
    """The town files, in as much detail as TOWN_MB allows. Returns their search rows and a few numbers."""
    import build
    L = build.LAYERS["town"]
    new = OUT / "new"   # the files of the last build stay until these are complete
    for zoom, tol in ((8, 0.0006), (8, 0.001), (8, 0.002)):   # January 2027: 0.001° gave 86 MB; zoom 9 with 0.0008° 115 MB
        shutil.rmtree(new, ignore_errors=True)
        new.mkdir(parents=True)
        files, rows, count, per = {}, [], 0, Counter()
        L["tiles"] = [zoom, zoom]
        for part, cc, g in towns(tol):
            if part not in files:
                files[part] = (build.CLEAN / f"town--{part}.geojsonl", build.CLEAN / f"town--{part}_label.geojsonl")
                build.CLEAN.mkdir(parents=True, exist_ok=True)
                for f in files[part]:
                    f.unlink(missing_ok=True)
            tmp = build.CLEAN / "town_tmp.geojsonl"
            for f, write in zip(files[part], (lambda: build.write_geojsonl(g, tmp), lambda: build.write_labels(g[~g["name"].str.contains(SHAPED)], tmp))):
                write()
                with open(f, "ab") as a, open(tmp, "rb") as b:
                    shutil.copyfileobj(b, a)
            tmp.unlink()
            for r, where in zip(g.drop(columns="geometry").to_dict("records"), map(build.area_box, g.geometry.values)):
                row = {"n": r["name"], "l": "town", "f": int(r["fid"]), **where, "p": ", ".join(x for x in (r["_state"], r["_country"]) if x and x != r["name"]), "v": part, "i": int(r["_i"])}
                rows.append(row)
                if r["local"]:
                    rows.append({**row, "n": r["local"], "d": r["name"]})
            count += len(g)
            per[cc] += len(g)
        sizes = {}
        for part, (src, lab) in files.items():
            out = new / f"town--{part}.pmtiles"
            build.tippecanoe("town", src, lab, out, part=part)
            sizes[part] = build.mb(out)
            src.unlink(), lab.unlink()
        print(f"towns: {count} areas, zoom {zoom}, {tol}°: {sizes} = {sum(sizes.values()):.0f} MB; most: {per.most_common(12)}", flush=True)
        if sum(sizes.values()) <= TOWN_MB and max(sizes.values(), default=0) <= 92:
            break
    for p in OUT.glob("town--*.pmtiles"):
        p.unlink()
    for p in new.glob("*.pmtiles"):
        p.replace(OUT / p.name)
    shutil.rmtree(new)
    return rows, {"count": count, "zoom": zoom, "countries": len(per), "most": dict(per.most_common(40)), "mb": sizes}


# ---------------------------------------------------------------- build
def setup():
    """build.py's helpers, told about the layers that are made here."""
    import build
    cfg = {l["id"]: l for l in build.CFG["levels"] + build.CFG["overlays"]}
    build.LAYERS.update({lid: dict(cfg[lid]) for lid in FILES if lid in cfg})
    return build


def make(only=None):
    import geopandas as gpd
    import pandas as pd
    build = setup()
    only = only or list(FILES)
    OUT.mkdir(parents=True, exist_ok=True)
    build.CLEAN.mkdir(parents=True, exist_ok=True)
    old = json.loads((OUT / "info.json").read_text()) if (OUT / "info.json").exists() else {}
    before = json.loads(gzip.decompress((OUT / "rows.json.gz").read_bytes())) if (OUT / "rows.json.gz").exists() else []
    rows = [r for r in before if r["l"] not in only]   # layers that are not rebuilt now stay as they are
    kept = lambda d: {k: v for k, v in (d or {}).items() if k.split("--")[0] not in only}
    counts, files = kept(old.get("counts")), kept(old.get("files"))
    got, missing = load_areas(only)
    for (lid, part), gs in got.items():
        g = gpd.GeoDataFrame(pd.concat(gs, ignore_index=True), crs=4326)
        key = f"{lid}--{part}"
        src, lab, new = build.CLEAN / f"{key}.geojsonl", build.CLEAN / f"{key}_label.geojsonl", OUT / f"new-{key}.pmtiles"
        g = g[["fid", *[c for c in g.columns if c not in ("fid", "geometry")], "geometry"]]
        try:
            build.write_geojsonl(g, src)
            build.write_labels(g, lab)
            build.tippecanoe(lid, src, lab, new, part=part)
            if build.mb(new) > 92:
                raise RuntimeError(f"{build.mb(new)} MB: too big for GitHub Pages")
        except Exception as e:   # the others go on; this one stays as the last build made it, if there was one
            new.unlink(missing_ok=True)
            print(f"::warning::{key}: {why(e)}", flush=True)
            missing[key] = why(e)
            if key in (old.get("files") or {}):
                files[key], counts[key] = old["files"][key], (old.get("counts") or {}).get(key, 0)
                rows += [r for r in before if r["l"] == lid and r.get("v") == part]
                missing[key] += " (the file from an earlier build is used)"
            continue
        new.replace(OUT / f"{key}.pmtiles")
        files[key], counts[key] = build.mb(OUT / f"{key}.pmtiles"), len(g)
        for r, where in zip(g.drop(columns="geometry").to_dict("records"), map(build.area_box, g.geometry.values)):
            row = {"n": r["name"], "l": lid, "f": int(r["fid"]), **where, "p": ", ".join(x for x in (r.get("city"), r.get("state"), r["country"]) if isinstance(x, str) and x), "v": part}
            if key == "ac--us":
                continue   # "State House District 12" is in 40 states: found by tapping, not by name
            rows.append(row)
            if isinstance(r.get("alt"), str) and r["alt"]:
                rows.append({**row, "n": r["alt"], "d": r["name"]})
        print(f"{key}: {len(g)} areas, {files[key]} MB", flush=True)
    town = old.get("towns", {})
    if "town" in only:
        try:
            more, town = build_towns()
            rows += more
        except Exception as e:
            print(f"::warning::towns: {why(e)}", flush=True)
            missing["towns"] = why(e)
            rows += [r for r in before if r["l"] == "town"]   # the towns of the last build, if there are any
        if town:
            counts["town"] = town["count"]
            files.update({f"town--{k}": v for k, v in town["mb"].items()})
    with gzip.open(OUT / "rows.json.gz", "wt", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))
    info = {"built": datetime.now(timezone.utc).strftime("%Y%m%d%H%M"), "counts": counts, "files": {k: v for k, v in files.items() if (OUT / f"{k}.pmtiles").exists()}, "rows": len(rows),
            "towns": town, "missing": missing, "partial": bool(missing), "notes": build.REPORT.get("notes", {}), "warnings": build.REPORT.get("warnings", [])}
    (OUT / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1))
    print("search rows:", len(rows), "| largest files:", Counter(build.shard_key(r["n"]) for r in rows).most_common(8))
    print("files:", info["files"], "=", round(sum(info["files"].values())), "MB; missing:", missing or "nothing")


# ---------------------------------------------------------------- merge
def merge():
    from search_index import norm, read, shard_key
    from tilehead import write_bounds
    bj = WEB / "build.json"
    if not (OUT / "info.json").exists():
        write_bounds(WEB)
        return print("::warning::no world data to merge: towns, constituencies and postcode areas outside India are missing")
    info = json.loads((OUT / "info.json").read_text())
    for p in (WEB / "tiles").glob("*.pmtiles"):
        if p.stem in MINE or p.stem in ("zip", "school"):
            p.unlink()
    for key in info["files"]:
        shutil.copy(OUT / f"{key}.pmtiles", WEB / "tiles" / f"{key}.pmtiles")
    rows = json.loads(gzip.decompress((OUT / "rows.json.gz").read_bytes()))
    folder, fresh = WEB / "search", defaultdict(list)
    for r in rows:
        k = shard_key(r["n"])
        if len(k) >= 2:
            fresh[k].append(r)
    mine = lambda r: r["l"] in ("town", "zip", "school") or f"{r['l']}--{r.get('v')}" in MINE
    old = {p.stem for p in folder.glob("*.json") if not p.stem.startswith("~") and re.search(rb'"l":"(?:town|zip|school)"|"v":"(?:world|us|uk|za|au)"', gzip.decompress(b) if (b := p.read_bytes())[:2] == b"\x1f\x8b" else b)}
    dropped, became = 0, {}
    for k in sorted(old | set(fresh)):
        p = folder / f"{k}.json"
        had = [r for r in (read(p) if p.exists() else []) if not mine(r)]
        names = defaultdict(list)
        for r in fresh[k]:
            if r["l"] == "town":
                names[norm(r["n"])].append(r)
        keep = []
        for r in had:   # a city that is now on the map as a town with its border doesn't need its dot in the search as well
            inside = [t for t in names.get(norm(r["n"]), ()) if t["b"][0] - 0.02 <= r["c"][0] <= t["b"][2] + 0.02 and t["b"][1] - 0.02 <= r["c"][1] <= t["b"][3] + 0.02] if r["l"] == "spot" and r.get("k") == "city" else []
            for t in inside:   # the dot is the centre of the town (directions go there), and the city list knows how big it is
                t["c"], t["i"] = r["c"], min(t["i"], r["i"])
            if inside:
                dropped += 1
                became[r["f"]] = min(inside, key=lambda t: (t["b"][2] - t["b"][0]) * (t["b"][3] - t["b"][1]))
            else:
                keep.append(r)
        if keep or fresh[k]:
            p.write_text(json.dumps(keep + fresh[k], ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        elif p.exists():
            p.unlink()
    for p in folder.glob("*.json"):   # its other names (Nayrobi, Naïrobi) point to the town too
        if p.stem.startswith("~") or b'"k":"city"' not in (gzip.decompress(b) if (b := p.read_bytes())[:2] == b"\x1f\x8b" else b):
            continue
        rs = read(p)
        if any(r["l"] == "spot" and r["f"] in became for r in rs):
            seen = {(r["f"], norm(r["n"])) for r in rs if r["l"] == "town"}
            new = []
            for r in rs:
                if r["l"] == "spot" and r["f"] in became:
                    t = became[r["f"]]
                    if (t["f"], norm(r["n"])) in seen:
                        continue
                    seen.add((t["f"], norm(r["n"])))
                    r = {**t, "n": r["n"], "d": t.get("d") or t["n"]}
                new.append(r)
            p.write_text(json.dumps(new, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    b = json.loads(bj.read_text())
    have = {p.stem for p in (WEB / "tiles").glob("*.pmtiles")}
    for lid, parts in FILES.items():
        there = [p for p in parts if (f"{lid}--{p}" if p else lid) in have]
        b["layers"] = [x for x in b["layers"] if x != lid] + ([lid] if there else [])
        b.setdefault("parts", {}).pop(lid, None)
        if any(there):
            b["parts"][lid] = there
    b.setdefault("counts", {}).update({"town": info["counts"].get("town", 0), "zip": sum(v for k, v in info["counts"].items() if k.startswith("zip--"))})
    b["world"] = info["built"]
    b["versions"] = {key: info["built"] for key in info["files"]}   # these files change at other times than the rest: the app adds this to their addresses
    bj.write_text(json.dumps(b))
    write_bounds(WEB)
    print(f"world data of {info['built']} merged: {len(rows)} search rows, {sum(info['files'].values()):.0f} MB of tiles; {dropped} city dots replaced by towns; missing: {info['missing'] or 'nothing'}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "build":
        make(sys.argv[2].split(",") if len(sys.argv) > 2 else None)
    elif cmd == "merge":
        merge()
    else:
        sys.exit(f"unknown command {cmd}: build or merge")
