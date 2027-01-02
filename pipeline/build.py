"""Everyplace Maps: border data build.

Downloads open boundary data, normalises one layer per level, then writes:
  web/tiles/<layer>.pmtiles        vector tiles (tippecanoe), one file per layer
  web/search/<abc>.json            prefix search index (first 3 letters/digits; 2 in non-Latin scripts)
  web/shapes/<layer>/<fid>.json    simplified single-feature GeoJSON for KML/GeoJSON download
  web/build.json + build/report.md what was built (the workflow publishes the report)

usage:
  python pipeline/build.py                       # everything, villages for all states
  python pipeline/build.py --villages KARNATAKA --police Karnataka   # quick local build
  python pipeline/build.py --only village,ac      # rebuild some layers, keep the rest
"""
import argparse, io, json, math, os, re, shutil, subprocess, sys, time, unicodedata, urllib.request, zipfile, zlib
from collections import defaultdict
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path

os.environ.setdefault("OGR_GEOJSON_MAX_OBJ_SIZE", "0")  # some sea zones are single GeoJSON features over GDAL's 200 MB default
import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

ROOT = Path(__file__).resolve().parents[1]
RAW, CLEAN, WEB = ROOT / "build" / "raw", ROOT / "build" / "clean", ROOT / "web"
CFG = json.loads((ROOT / "config" / "layers.json").read_text())
LAYERS = {l["id"]: l for l in CFG["levels"] + CFG["overlays"] + CFG.get("places", []) if "made_by" not in l}

RS = "https://github.com/ramSeraph/indian_admin_boundaries/releases/download"
NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson"
URLS = {
    "SOI_States.parquet": f"{RS}/states/SOI_States.parquet",
    "LGD_Districts.parquet": f"{RS}/districts/LGD_Districts.parquet",
    "LGD_Subdistricts.parquet": f"{RS}/subdistricts/LGD_Subdistricts.parquet",
    "LGD_Villages.parquet": f"{RS}/villages/LGD_Villages.parquet",
    "LGD_Assembly_Constituencies.parquet": f"{RS}/constituencies/LGD_Assembly_Constituencies.parquet",
    "LGD_Parliament_Constituencies.parquet": f"{RS}/constituencies/LGD_Parliament_Constituencies.parquet",
    "Datagov_Pincode_Boundaries.parquet": f"{RS}/postal/Datagov_Pincode_Boundaries.parquet",
    "ne_countries_ind.geojson": f"{NE}/ne_10m_admin_0_countries_ind.geojson",
    "ne_admin1.geojson": f"{NE}/ne_10m_admin_1_states_provinces.geojson",
    "bhuvan_villages.geojsonl.7z": f"{RS}/villages/bhuvan_villages.geojsonl.7z",
    "SOI_villages.geojsonl.7z": f"{RS}/villages/SOI_villages.geojsonl.7z",
    "Bhuvan_JK_Villages.geojsonl.7z": f"{RS}/villages/Bhuvan_JK_Villages.geojsonl.7z",
    "cgaz_adm2.geojson": "https://media.githubusercontent.com/media/wmgeolab/geoBoundaries/main/releaseData/CGAZ/geoBoundariesCGAZ_ADM2.geojson",
    "ne_railroads.geojson": f"{NE}/ne_10m_railroads.geojson",
    "ourairports_airports.csv": "https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/airports.csv",
    "ourairports_runways.csv": "https://raw.githubusercontent.com/davidmegginson/ourairports-data/main/runways.csv",
    "geonames_postal.zip": "https://download.geonames.org/export/zip/allCountries.zip",
}
WARDS = "https://raw.githubusercontent.com/datameet/Municipal_Spatial_Data/master"
OLD = "Ward map as published by DataMeet; the city may have redrawn its wards since"
CITY_WARDS = [  # city, file, name column, number column, note. Licences: CC BY-SA 2.5 IN or CC BY 4.0 (docs/DATA_SOURCES.md)
    ("Bengaluru (BBMP, 243 wards)", "Bangalore/BBMP.geojson", "KGISWardName", "KGISWardNo", ""),
    ("Ahmedabad", "Ahmedabad/Wards.geojson", "Name", None, OLD),
    ("Bhopal", "Bhopal/Bhopal_wards.geojson", "Name", "Ward_Number", OLD),
    ("Bodh Gaya", "Bodh_Gaya/Bodh_Gaya_Wards.geojson", None, "Ward_No", OLD),
    ("Chandigarh", "Chandigarh/Chandigarh_Wards.geojson", None, "Ward_name", OLD),
    ("Chennai", "Chennai/Wards.geojson", "Zone_Name", "Ward_No", OLD),
    ("Coimbatore", "Coimbatore/Cbe2011Wards.geojson", None, "2011WardNumbers", "Wards of 2011; the city may have redrawn them since"),
    ("Delhi", "Delhi/Delhi_Wards.geojson", "Ward_Name", "Ward_No", "Wards before the 2022 redrawing (MCD now has 250)"),
    ("Faridabad", "Faridabad/Faridabad_Wards.geojson", None, "Ward_No", OLD),
    ("Hyderabad (GHMC)", "Hyderabad/ghmc-wards.geojson", "name", None, "Wards as mapped in OpenStreetMap in 2018"),
    ("Jaipur", "Jaipur/Jaipur_Wards.geojson", "ZONE_NAME", "WARD_NO", OLD),
    ("Kanpur", "Kanpur/Kanpur_wards.geojson", "Ward Name", "Ward No", OLD),
    ("Katihar", "Katihar/Katihar_Wards.geojson", None, "Ward_No", OLD),
    ("Kishangarh", "Kishangarh/Kishangarh_Wards.geojson", None, "Ward_No", OLD),
    ("Kochi", "Kochi/KCH_wards.geojson", "Ward_Name", "Ward_No", "Wards of 2022; the city may have redrawn them since"),
    ("Kolkata", "Kolkata/kolkata.geojson", None, "WARD", OLD),
    ("Lucknow", "Lucknow/Lucknow_ward_boundary.geojson", "Ward Name", "Ward Num", OLD),
    ("Mumbai (BMC administrative ward)", "Mumbai/BMC_Wards.geojson", "name", None, "BMC's 24 administrative wards, not the electoral wards"),
    ("Pimpri-Chinchwad", "PCMC/pcmc-electoral-wards.geojson", None, "wardnum", OLD),
    ("Pune", "Pune/pune-electoral-wards_2022.geojson", "Name2", "wardnum", "Electoral wards of 2022; the city may have redrawn them since"),
    ("Purnia", "Purnia/Purnia_Wards.geojson", None, "Ward_No", OLD),
    ("Vadodara", "Vadodara/vardodara_wards.geojson", "ward_name", "ward_no", OLD),
    ("Vijayawada", "Vijayawada/Vijayawada_Wards.geojson", None, "WARD_NO", OLD),
]
# Overture Maps (bulk copies of OpenStreetMap among others): railway and metro stations from its base theme
OVERTURE = "https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com"
BIG_STATION = re.compile(r"\b(?:junction|jn|jct|central|terminus|terminal|cantonment|cantt|hauptbahnhof|hbf|centraal|centrale|termini|gare)\b", re.I)
POLICE = {  # state -> (release asset, police-station name column); polygons published by state GIS portals
    "Karnataka": ("KGISMAPS_KN_Police_Station_Boundaries", "PS_BOUNDName"),
    "Tamil Nadu": ("TNGIS_TN_Police_Station_Boundaries", "police_station_name"),
    "Telangana": ("TRACGIS_TG_Police_Station_Boundaries", "PS_Name"),
    "Andhra Pradesh": ("APSAC_Police_station_boundaries", "police_station_name"),
    "Bihar": ("Bhugoal_BH_Police_Thana_Boundaries", "PS_NAME"),
    "Delhi": ("GSDL_DL_Police_Station_Boundaries", "POL_STN_NM"),
    "Rajasthan": ("Rajdharaa_RJ_Police_Thana_Boundary", "NAME"),
}
# What the districts of geoBoundaries are called in each country (from its list of sources, where that says more than "Unknown")
DISTRICT_KIND = {code: kind for kind, codes in {
    "District": "ALB AZE BGD BHS CHE CZE DJI GHA GMB HUN IRQ KAZ KHM LAO LBN LBR LKA MDG MMR MNG MOZ MWI MYS NPL PAK PAN PNG PRY RWA SDN SLE SOM STP SVK SYR THA TJK TKM TON TUR TZA UZB WSM YEM ZMB ZWE AFG AUT COG ERI GEO",
    "Municipality": "AGO BGR BRA COL CUB DNK DOM FSM GNQ GTM HND HRV ISL LTU MEX MKD NIC NLD NOR PRI PRT SLV SRB SVN SWE URY VEN XKX JPN",
    "Municipality or community": "ARM CYP", "Municipality or parish": "EST LVA", "Commune": "BDI BEN LUX", "Commune or town": "ROU", "Community": "JAM LCA",
    "Province": "BEL BFA BOL CHL DZA ESP FJI PER PHL", "Prefecture or province": "MAR", "Prefecture": "COM GIN TGO", "Sub-prefecture": "CAF",
    "Region": "CIV GRC ITA SYC", "Sub-region": "FIN", "Government region (Regierungsbezirk)": "DEU", "Economic region": "CAN", "Canton": "CRI ECU", "Canton or entity": "BIH",
    "Department": "ARG CMR FRA GAB MRT NER SEN TCD", "Arrondissement": "HTI", "County": "IRN POL SSD UGA USA", "County or city": "CHN PRK", "Sub-county": "KEN", "City, county or district": "KOR",
    "Regency or city": "IDN", "Local authority": "GBR", "Local authority area": "NZL", "Local government area": "AUS NGA", "Local electoral area": "IRL", "District municipality": "ZAF",
    "District (raion)": "BLR KGZ RUS", "District (raion) before 2020": "UKR", "District, until July 2025": "VNM", "District (markaz or qism)": "EGY", "Subdistrict": "BWA ISR JOR",
    "Governorate": "PSE SAU", "Province (wilayat)": "OMN", "Delegation": "TUN", "Cercle": "MLI", "Zone": "ETH QAT", "Township or district": "TWN", "Sector": "GNB", "Parish": "CPV", "Mukim": "BRN", "Gewog": "BTN", "Quarter": "MCO",
    "Constituency": "BLZ LSO NAM SLB SWZ", "Territory or city": "COD", "Administrative post": "TLS", "Administrative atoll": "MDV", "Island": "KIR", "Area": "KWT", "Area council": "VUT",
    "Village": "GUM TUV", "Hamlet": "PLW", "Neighbourhood council": "GUY", "Planning area": "SGP", "Resort": "SUR"}.items() for code in codes.split()}
OLD_DISTRICTS = {code: year for year, codes in {2005: "BLR", 2006: "AGO BRN JOR NPL UGA UKR", 2007: "BDI BEN COG GEO NAM SLV", 2008: "BLZ", 2009: "CYP TKM", 2010: "CZE KGZ", 2011: "KWT WSM", 2012: "DZA MEX PAN PRY RWA", 2013: "BIH GNQ NOR URY", 2014: "AFG KHM"}.items() for code in codes.split()}   # the year these were drawn for, where that is long ago
# Marine Regions Maritime Boundaries v12 (Flanders Marine Institute, CC BY 4.0), read from its WFS
MR_WFS = "https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=1.0.0&request=GetFeature&outputFormat=application/json"
SEA_ZONES = [  # (WFS layer, rank: most specific first, zone, name, what it means). Wording follows UNCLOS.
    # Simplification per zone is in SEA_SIMPLIFY: the EEZ's coastal edge always lies under the 12 nm band, so it can be coarse.
    ("eez_internal_waters", 0, "internal", "Internal waters of {c}", "Inside the baselines (bays, gulfs, ports): under the country's full sovereignty, like land"),
    ("eez_archipelagic_waters", 0, "archipelagic", "Archipelagic waters of {c}", "Inside the archipelago's baselines: the country's sovereign waters, where ships of all countries may pass"),
    ("eez_12nm", 1, "territorial", "Territorial sea of {c}", "Sovereign waters, normally up to 12 nautical miles (22 km) from the baseline"),
    ("eez_24nm", 2, "contiguous", "Contiguous zone of {c}", "Normally 12 to 24 nautical miles out: the country can enforce its customs, tax, immigration and health laws"),
    ("eez", 3, "eez", "Exclusive Economic Zone of {c}", "Up to 200 nautical miles (370 km): the country's rights to fish, oil, gas and the seabed"),
    ("high_seas", 4, "high", "High seas", "Beyond every country's 200-nautical-mile zone: open to all countries"),
]
SEA_SIMPLIFY = {"eez_internal_waters": 0.001, "eez_archipelagic_waters": 0.001, "eez_12nm": 0.001, "eez_24nm": 0.002,
                "eez": 0.004, "high_seas": 0.004}   # degrees: ~110 m along coasts, ~450 m for the 200 nm zones
EXTRA = {}  # layer id -> {tile layer name: GeoDataFrame}: more layers written into the same .pmtiles file
REPORT = {"started": datetime.now(timezone.utc).isoformat(timespec="seconds"), "layers": {}, "warnings": []}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def warn(msg):
    log("WARNING:", msg)
    REPORT["warnings"].append(msg)


# ---------------------------------------------------------------- download
def fetch(name: str, url: str | None = None) -> Path:
    dest = RAW / name
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    RAW.mkdir(parents=True, exist_ok=True)
    url = url or URLS[name]
    log("download", url)
    tmp = dest.with_suffix(dest.suffix + ".part")
    # --compressed: the Marine Regions WFS sends gzip if asked; --speed-*: give up on a stalled server instead of hanging the job
    subprocess.run(["curl", "-fsSL", "--compressed", "--retry", "6", "--retry-all-errors", "--retry-delay", "10", "--speed-limit", "1000", "--speed-time", "300",
                    "-o", str(tmp), url], check=True)
    if dest.suffix in (".geojson", ".json"):   # Marine Regions' GeoServer reports errors as XML with HTTP 200
        head = tmp.read_bytes()[:400].lstrip()
        if not head.startswith(b"{"):
            tmp.unlink()
            raise RuntimeError(f"not GeoJSON from {url[:120]}: {head[:200]!r}")
    tmp.replace(dest)
    return dest


def extract_7z(path: Path) -> Path:
    out = path.parent / (path.name.replace(".7z", "") + ".d")
    if not out.exists():
        out.mkdir()
        if shutil.which("7z"):
            subprocess.run(["7z", "x", "-y", f"-o{out}", str(path)], check=True, stdout=subprocess.DEVNULL)
        else:
            import py7zr
            with py7zr.SevenZipFile(path) as z:
                z.extractall(out)
    files = [p for p in out.rglob("*") if p.is_file()]
    return files[0]


# ---------------------------------------------------------------- helpers
def mend(s: str) -> str:
    """Names whose UTF-8 was read as Latin-1 once too often: "Waitemat\u00c4\u0081" is Waitemat\u0101."""
    if re.search("[\u00c2-\u00f4][\u0080-\u00bf]", s):
        try:
            return s.encode("latin-1").decode("utf-8")
        except UnicodeError:
            pass
    return s


def tidy(s) -> str:
    """Trim, and Title-case names that arrive in ALL CAPS ('KOLAR GOLD FIELD' -> 'Kolar Gold Field')."""
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return ""
    s = re.sub(r"\s+", " ", mend(str(s))).strip()
    if s and s.upper() == s and re.search(r"[A-Z]", s):
        s = s.title().replace("'S ", "'s ").replace(" And ", " and ").replace(" Of ", " of ")
    return s


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(ch for ch in s if ch.isalnum())


def shard_key(name: str) -> str:
    """Which search file a name is in: its first 3 letters or digits, or 2 in other scripts (as shardKey() in web/app.js).
    Vowel signs don't count: norm() drops them."""
    n = norm(name)
    return n[:3] if n[:1].isdecimal() or unicodedata.name(n[:1] or " ", "").startswith("LATIN") else n[:2]


def polygonal(g):
    """Keep only the polygon parts of a geometry (make_valid can leave lines/points behind)."""
    if g is None or g.is_empty:
        return None
    if g.geom_type in ("Polygon", "MultiPolygon"):
        return g
    parts = [p for p in shapely.get_parts(g) if p.geom_type in ("Polygon", "MultiPolygon")]
    return shapely.union_all(parts) if parts else None


def clean(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    if gdf.crs is None or gdf.crs.to_string() in ("OGC:CRS84", "EPSG:4326"):
        gdf = gdf.set_crs("EPSG:4326", allow_override=True)  # same lon/lat axes; skip a costly no-op transform
    else:
        gdf = gdf.to_crs("EPSG:4326")
    gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty].copy()
    bad = ~gdf.geometry.is_valid
    if bad.any():
        try:
            fixed = gdf.loc[bad, "geometry"].make_valid()
        except shapely.errors.GEOSException:   # GEOS gives up on some tangled outlines; its other method builds the areas anew from the rings
            fixed = shapely.make_valid(np.asarray(gdf.loc[bad, "geometry"].values, dtype=object), method="structure", keep_collapsed=False)
        gdf.loc[bad, "geometry"] = fixed
    gdf["geometry"] = [polygonal(g) for g in gdf.geometry]
    return gdf[gdf.geometry.notna()].reset_index(drop=True)


def thin(gdf, tol: float):
    """Simplifies areas that share borders so that they go on sharing them."""
    g = clean(gdf)
    try:
        g["geometry"] = shapely.coverage_simplify(g.geometry.values, tol)
    except Exception as e:
        print("  coverage_simplify:", type(e).__name__, str(e)[:120])
        g["geometry"] = shapely.simplify(g.geometry.values, tol, preserve_topology=True)
    return clean(g)


def main_parts(g, least=2e-5):
    """An area without its islets (below about 0.15 km²), but never without its biggest part."""
    parts = shapely.get_parts(g)
    size = shapely.area(parts)
    return shapely.multipolygons(parts[(size >= least) | (size == size.max())]) if len(parts) > 1 else g


def main_box(g) -> tuple[list, list | None]:
    """The box to show an area in: around its main parts, without what lies far off (the islands 1,000 km south of Tokyo, French
    Guiana, the Aleutians beyond 180°). And a point inside the area if the middle of that box isn't."""
    box, parts = list(g.bounds), shapely.get_parts(g)
    if len(parts) > 1:
        size, b = shapely.area(parts), shapely.bounds(parts)
        order, held = np.argsort(-size), 0
        main = b[order[0]].tolist()
        for i in order:
            x0, y0, x1, y1 = b[i].tolist()
            gap = np.hypot(max(x0 - main[2], main[0] - x1, 0), max(y0 - main[3], main[1] - y1, 0))
            if size[i] >= 0.005 * size[order[0]] and gap <= 0.6 * np.hypot(main[2] - main[0], main[3] - main[1]):
                main, held = [min(main[0], x0), min(main[1], y0), max(main[2], x1), max(main[3], y1)], held + size[i]
        if held >= 0.8 * size.sum():
            box = main
        elif box[2] - box[0] > 180:   # islands on both sides of 180°: eastwards from the western ones
            x = np.where(b[:, [0, 2]] < 0, b[:, [0, 2]] + 360, b[:, [0, 2]])
            box = [float(x.min()), box[1], float(x.max()), box[3]]
    mid = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    if shapely.contains_xy(g, mid[0] - 360 if mid[0] > 180 else mid[0], mid[1]):
        return [round(float(v), 3) for v in box], None
    p = max(parts, key=lambda x: x.area).representative_point()
    return [round(float(v), 3) for v in box], [round(p.x, 4), round(p.y, 4)]


def area_box(g) -> dict:
    """What the search files say about where an area is. b, c: see main_box(). far: the boxes of its parts outside b (French
    Guiana, the Galápagos), neighbours in one box, so that a download leaves nothing out."""
    b, c = main_box(g)
    row = {"b": b, **({"c": c} if c else {})}
    parts = shapely.bounds(shapely.get_parts(g))
    out = [p for p in parts if not any(p[0] + t >= b[0] - 0.001 and p[2] + t <= b[2] + 0.001 for t in (0, 360)) or p[1] < b[1] - 0.001 or p[3] > b[3] + 0.001]
    far = []
    for p in out:
        p, near = [float(v) for v in p], True
        while near:   # joined with the boxes around it
            near = next((q for q in far if p[0] <= q[2] + 1 and q[0] <= p[2] + 1 and p[1] <= q[3] + 1 and q[1] <= p[3] + 1), None)
            if near:
                far.remove(near)
                p = [min(p[0], near[0]), min(p[1], near[1]), max(p[2], near[2]), max(p[3], near[3])]
        far.append(p)
    if far:
        row["far"] = [[math.floor(x0 * 100) / 100, math.floor(y0 * 100) / 100, math.ceil(x1 * 100) / 100, math.ceil(y1 * 100) / 100] for x0, y0, x1, y1 in far]
    return row


_INDIA = None


def india():
    """India outline = union of Survey of India state polygons (so it matches the state borders exactly)."""
    global _INDIA
    if _INDIA is None:
        st = clean(gpd.read_parquet(fetch("SOI_States.parquet")))
        _INDIA = shapely.union_all(st.geometry.buffer(0).values)
        shapely.prepare(_INDIA)
    return _INDIA


def cut_out_india(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Remove any part of a non-Indian polygon that falls inside India's official outline."""
    ind = india()
    near = shapely.intersects(ind, gdf.geometry.values)   # in this order: the outline is prepared, which makes it 200 times faster

    def cut(g):
        size = g.area
        g = polygonal(g.difference(ind))
        if g is None or g.area < 0.1 * size:   # an area of India under another name (Gilgit-Baltistan): no strip of it along the border
            return None
        keep = [p for p in shapely.get_parts(g) if p.area > 2e-5]  # drop slivers left along the border
        return shapely.union_all(keep) if keep else None
    gdf.loc[near, "geometry"] = [cut(g) for g in gdf.loc[near, "geometry"]]
    return gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty].copy()


SMALL = """
    SELECT country, geometry AS wkb FROM read_parquet('{rel}/theme=divisions/type=division_area/*', hive_partitioning=1)
    WHERE country IN ('AD', 'GI', 'LI', 'MC', 'MF', 'MO', 'SM', 'SX', 'VA') AND subtype IN ('country', 'dependency') AND is_land"""


def small_countries(ne: gpd.GeoDataFrame, iso2: pd.Series) -> set:
    """Natural Earth draws the smallest countries with a handful of points: St. Peter's Square was in Italy, and Monaco nine times its size.
    Theirs come from Overture (OpenStreetMap). What one gains is taken from its neighbours, and what it loses goes to the nearest of them.
    Changes `ne`; returns the codes of the countries that have such an outline now."""
    try:
        o = overture("small", SMALL)
        o = gpd.GeoDataFrame({"c": o["country"]}, geometry=shapely.simplify(shapely.from_wkb(o["wkb"].map(bytes).values), 0.00005, preserve_topology=True), crs=4326).dissolve("c").geometry
    except Exception as e:
        warn(f"country: the smallest ones as Natural Earth draws them ({type(e).__name__}: {e})")
        return set()
    known, size = {c["c"]: max(c["area"], 0.49) for c in json.loads((WEB / "countries.json").read_text(encoding="utf-8"))}, o.to_crs(6933).area / 1e6
    fine = {c: polygonal(g) for c, g in o.items() if (iso2 == c).sum() == 1 and 0.6 < size[c] / known.get(c, 1e-9) < 1.6}
    for c, g in fine.items():
        i = iso2.index[iso2 == c][0]
        was = ne.geometry[i]
        near = [j for j in ne.sindex.query(shapely.union(was, g).buffer(0.01), predicate="intersects") if j != i]
        plain_ones = [j for j in near if iso2[j] not in fine]
        heir = max(plain_ones, key=lambda j: ne.geometry[j].intersection(was.buffer(0.003)).area, default=None)
        for j in near:
            whole = ne.geometry[j].union(was) if j == heir else ne.geometry[j]
            ne.loc[[j], "geometry"] = [polygonal(whole.difference(g))]
        ne.loc[[i], "geometry"] = [g]
    REPORT.setdefault("notes", {})["small countries from Overture (km²)"] = {c: round(float(size[c]), 2) for c in o.index}
    if left := sorted(set(re.findall(r"'([A-Z]{2})'", SMALL)) - set(fine)):
        warn(f"country: Natural Earth's outline for {', '.join(left)}: none from Overture, or not of about the right size")
    return set(fine)


# ---------------------------------------------------------------- layers
def build_country(args):
    ne = clean(gpd.read_file(fetch("ne_countries_ind.geojson")))
    ne = ne[ne["ADM0_A3"] != "IND"]
    ne = cut_out_india(ne).reset_index(drop=True)
    iso2 = (ne["ISO_A2_EH"] if "ISO_A2_EH" in ne else ne["ISO_A2"]).fillna("").astype(str).replace("-99", "")
    fine = small_countries(ne, iso2)
    # the name people know ("South Korea", "French Polynesia"), where the source writes "Republic of Korea" and "Fr. Polynesia"
    known = {c["c"]: c["n"] for c in json.loads((WEB / "countries.json").read_text(encoding="utf-8"))}
    size = pd.Series(shapely.area(ne.geometry.values), index=ne.index)
    main = (iso2 != "") & (size == size.groupby(iso2).transform("max"))   # Clipperton Island has France's code, and the Coral Sea Islands Australia's
    name = iso2.map(known).where(main).fillna(ne["ADMIN"] if "ADMIN" in ne else ne["NAME"]).map(tidy)
    kind = ne["TYPE"].fillna("") if "TYPE" in ne else pd.Series("", index=ne.index)
    t = kind.map({"Dependency": "Territory", "Lease": "Leased area"}).fillna("").mask((kind == "Indeterminate") & ~main, "Disputed area").mask(iso2.isin(["CK", "NU"]), "Associated state")
    sovereign = dict(zip(ne.get("ADMIN", ne["NAME"]), name))
    within = (ne["SOVEREIGNT"].map(sovereign) if "SOVEREIGNT" in ne else pd.Series("", index=ne.index)).where(t.isin(["Territory", "Leased area", "Associated state"]), "").fillna("")
    world = gpd.GeoDataFrame({"name": name, "iso": ne["ADM0_A3"], "iso2": iso2, "wd": ne["WIKIDATAID"].map(qid) if "WIKIDATAID" in ne else "", "t": t, "within": within,
                              "f": iso2.isin(fine).map({True: 1, False: ""})},   # f: a fine outline, which the app believes more than those of its neighbours
                             geometry=ne.geometry, crs=4326)
    ind = gpd.GeoDataFrame({"name": ["India"], "iso": ["IND"], "iso2": ["IN"], "wd": [668], "t": [""], "within": [""], "f": [""]}, geometry=[india()], crs=4326)
    return pd.concat([ind, world], ignore_index=True)


def ne_states(lands: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """States and provinces outside India from Natural Earth: of every country, but coarse, and some are years old (Nepal's zones)."""
    a1 = clean(gpd.read_file(fetch("ne_admin1.geojson")))
    a1 = cut_out_india(a1[a1["adm0_a3"] != "IND"])
    nm = a1["name_en"].where(a1["name_en"].notna() & (a1["name_en"] != ""), a1["name"])
    of = lands.drop_duplicates("iso").set_index("iso")
    out = gpd.GeoDataFrame({"name": nm.map(tidy), "country": a1["adm0_a3"].map(of["name"]).fillna(a1["admin"].map(tidy)), "code": a1["iso_3166_2"].fillna(""), "iso2": a1["adm0_a3"].map(of["iso2"]).fillna("")},
                           geometry=a1.geometry, crs=4326)
    kind = lambda t: re.sub(r"\(.*", "", t.split("|")[0].split("/")[0]).replace("Automonous", "Autonomous").replace("Captial", "Capital").replace("Single-Tier ", "")
    out["t"] = a1["type_en"].fillna("").map(lambda t: tidy(kind(t))) if "type_en" in a1 else ""   # Prefecture, Canton, Governorate …
    out["wd"] = a1["wikidataid"].map(qid) if "wikidataid" in a1 else ""
    # the larger region that people name first, where these are small: Camden is in Greater London, England, and Manche in Normandie
    region = a1["region"].fillna("").where(a1["adm0_a3"].isin(["FRA", "ITA", "ESP", "PHL", "JPN"]) | (a1["geonunit"] == "England"), "")
    unit = a1["geonunit"].fillna("").where(a1["adm0_a3"].isin(["GBR", "BEL"]), "")
    out["within"] = [", ".join(dict.fromkeys(x for x in (r, u) if x and norm(x) != norm(n))) for r, u, n in zip(region, unit, out["name"])]
    out["local"] = ""
    return out[out["name"] != ""].reset_index(drop=True)


def regions():
    """Overture's states, provinces and regions outside India, one country at a time: their outlines in full don't fit in memory at once."""
    import duckdb
    src, out = overture("units", UNITS, load=False), RAW / "regions"
    shutil.rmtree(out, ignore_errors=True)
    con = duckdb.connect()
    con.execute(f"SET memory_limit='8GB'; SET temp_directory='{RAW / 'duckdb_tmp'}'; SET partitioned_write_flush_threshold=400; SET preserve_insertion_order=false; COPY (SELECT * FROM read_parquet('{src}') WHERE subtype = 'region') TO '{out}' (FORMAT PARQUET, PARTITION_BY (country))")
    con.close()
    for d in sorted(out.glob("country=*")):
        g = pd.concat([pd.read_parquet(f) for f in sorted(d.glob("*.parquet"))], ignore_index=True)
        g = gpd.GeoDataFrame(g.drop(columns="wkb"), geometry=[main_parts(x) for x in shapely.from_wkb(g["wkb"].map(bytes).values)], crs=4326)
        yield d.name.split("=")[1], thin(g, 0.0008)
    shutil.rmtree(out)


def world_states() -> gpd.GeoDataFrame:
    """States, provinces and regions outside India. Overture's (OpenStreetMap, geoBoundaries): today's, and with the borders that the towns have.
    Natural Earth's for countries where Overture has none or where the two don't agree on the ground, and for what is missing."""
    lands = BUILT.get("country")
    if lands is None:
        lands = build_country(None)
    ne = ne_states(lands)
    pts = gpd.GeoDataFrame({"i": np.arange(len(ne))}, geometry=ne.geometry.representative_point().values, crs=4326)
    by_code = ne[ne["code"] != ""].drop_duplicates("code").set_index("code")
    names = {c: n for c, n in zip(lands["iso2"][::-1], lands["name"][::-1]) if c}   # the first one of a code counts
    got, used, left, known, size = [], {}, {}, {}, shapely.area(ne.geometry.values)
    for cc, g in regions():
        known |= {c: (n, qid(q)) for c, n, q in zip(g["region"], g["name"], g["wd"]) if isinstance(c, str)}
        mine = np.flatnonzero((ne["iso2"] == cc).values)
        if not len(mine) or not len(g):
            left[cc] = "not a country on the map" if len(g) else "no outlines"
            continue
        at = gpd.sjoin(gpd.GeoDataFrame(geometry=g.geometry.representative_point().values, crs=4326), lands[["iso2", "geometry"]], predicate="within")
        g = g.drop(index=at.index[~at["iso2"].isin([cc, ""])].unique()).reset_index(drop=True)   # claimed by two countries: as on the country map
        once = gpd.sjoin(pts.iloc[mine], g[["geometry"]], predicate="within")["i"].value_counts()
        sole = once.index[once == 1].values
        share, land = len(sole) / len(mine), size[sole].sum() / size[mine].sum()
        if share < 0.85 and not (share >= 0.6 and land >= 0.95):   # only some of them, or two levels on top of each other. A few islets may be missing (Australia, the Netherlands)
            left[cc] = f"{len(g)} for {len(mine)}, {share:.0%} in one of them, {land:.0%} of the land"
            continue
        code, en, prim = g["region"].fillna("").astype(str), g["en"].map(tidy), g["name"].map(tidy)
        name = en.where(en != "", code.map(by_code["name"]).astype(object).fillna(prim))
        t = code.map(by_code["t"]).astype(object).fillna("")
        kind = g["kind"].fillna("").astype(str).str.replace("_", " ") if "kind" in g else pd.Series("", index=g.index)
        t = t.where(t != "", kind.replace({"country": "nation", "administrative": "", "region": "region", "locality": ""}).str.capitalize())
        wd = g["wd"].map(qid)
        got.append(gpd.GeoDataFrame({"name": name, "country": names.get(cc, ""), "code": code, "iso2": cc, "t": t, "wd": wd.where(wd != "", code.map(by_code["wd"]).astype(object).fillna("")), "within": "",
                                     "local": [own_name(a, b) for a, b in zip(prim, name)]}, geometry=g.geometry.values, crs=4326))
        used[cc] = len(g)
    if not got:
        raise RuntimeError("no country's states could be used")
    st = cut_out_india(pd.concat(got, ignore_index=True)).reset_index(drop=True)
    inside = set(gpd.sjoin(pts, st[["geometry"]], predicate="within")["i"])
    rest = ne[~ne.index.isin(inside)]
    twice = []   # an island's middle can lie in the sea of the finer map: only what is mostly missing is added
    for i in rest.index[rest["iso2"].isin(used)]:
        a = ne.geometry[i]
        near = st.geometry.values[st.sindex.query(a, predicate="intersects")]
        if len(near) and shapely.area(shapely.intersection(near, a)).sum() > 0.3 * a.area:
            twice.append(i)
    rest = rest.drop(index=twice)
    rest["local"] = [own_name(known.get(c, ("",))[0], n) for c, n in zip(rest["code"], rest["name"])]
    rest["wd"] = [w or known.get(c, ("", ""))[1] for c, w in zip(rest["code"], rest["wd"])]
    rest["o"] = 1   # a coarse outline: near a border the app believes the district more
    REPORT.setdefault("notes", {})["states outside India"] = {"from Overture": len(st), "of countries": len(used), "from Natural Earth": len(rest), "most": dict(sorted(used.items(), key=lambda x: -x[1])[:25]),
                                                              "left out": left, "added to Overture's": {c: n for c, n in rest["country"][rest["iso2"].isin(used)].value_counts().items()}}
    return pd.concat([st, rest], ignore_index=True)


def build_state(args):
    try:
        world = world_states()
    except Exception as e:
        warn(f"state: Natural Earth's coarser states outside India this build ({type(e).__name__}: {e})")
        world = ne_states(BUILT["country"] if "country" in BUILT else build_country(args)).assign(o=1)
    st = clean(gpd.read_parquet(fetch("SOI_States.parquet")))
    names = st["STATE_C"].map(tidy).str.replace(r"^Disputed", "Disputed area", regex=True)
    ind = gpd.GeoDataFrame({"name": names, "country": "India", "code": st["State_LGD"].astype(str)}, geometry=st.geometry, crs=4326)
    add_names(ind, "state")
    return pd.concat([ind, world.drop(columns="iso2").assign(rank=size_rank(world).astype(object))], ignore_index=True)


def build_district(args):
    """Districts: India from LGD; other countries from geoBoundaries CGAZ (second-level divisions: county, district, ...)."""
    d = clean(gpd.read_parquet(fetch("LGD_Districts.parquet"), columns=["dtname", "stname", "dist_lgd", "geometry"]))
    ind = gpd.GeoDataFrame({"name": d.dtname.map(tidy), "state": d.stname.map(tidy), "code": d.dist_lgd.fillna(0).astype(int),
                            "_minzoom": LAYERS["district"]["tiles"][0], "_rank": 0, "_part": "in"}, geometry=d.geometry, crs=4326)
    world = world_districts(args)   # if this fails the build stops and the live site stays as it is, rather than losing 48,000 districts
    try:   # its state: thirty counties of the USA are called Washington. And d: the whole state (Kuala Lumpur): one row in the card is enough
        st = BUILT["state"]
        pts = gpd.GeoDataFrame({"i": np.arange(len(world))}, geometry=world.geometry.representative_point().values, crs=4326)
        at = gpd.sjoin(pts, st[["geometry"]], predicate="within").drop_duplicates("i")
        off = gpd.sjoin_nearest(pts[~pts["i"].isin(at["i"])], st[["geometry"]], max_distance=0.1).drop_duplicates("i")   # on a coast
        state = np.full(len(world), "", dtype=object)
        for x in (at, off):
            same = st["country"].values[x["index_right"].values] == world["country"].values[x["i"].values]
            state[x["i"].values[same]] = st["name"].values[x["index_right"].values[same]]
        world["state"] = state
        i, k = at["i"].values, at["index_right"].values
        share = shapely.area(world.geometry.values)[i] / np.maximum(shapely.area(st.geometry.values)[k], 1e-12)
        whole = i[(share > 0.8) & (share < 1.25)]   # not one that reaches over several small states
        d = np.full(len(world), "", dtype=object)
        d[whole] = 1
        world["d"] = d
        REPORT.setdefault("notes", {})["districts that are a whole state"] = {"count": len(whole), "e.g.": world["name"].iloc[whole[:12]].tolist(), "districts without a state": int((state == "").sum())}
    except Exception as e:
        warn(f"district: not compared with the states ({type(e).__name__}: {e})")
    world["rank"] = size_rank(world).astype(object)
    add_names(ind, "district")
    return pd.concat([ind, world], ignore_index=True)


def hash_code(key: str) -> int:
    """A feature id that survives rebuilds, for data without an official code (official codes are below 10,000,000)."""
    return 10_000_000 + zlib.crc32(key.encode()) % 1_900_000_000


def county_of_china(name: str) -> str:
    """The source writes Chinese names in one word, with what they are at the end: "Dingrixian" is Dingri County."""
    for end, word in (("zizhixian", "Autonomous County"), ("zizhiqi", "Autonomous Banner"), ("xian", "County"), ("shi", "City"), ("qu", "District"), ("qi", "Banner")):
        if name.endswith(end) and len(name) > len(end):
            return f"{name[:-len(end)]} {word}"
    return name


def world_districts(args) -> gpd.GeoDataFrame:
    w = gpd.read_file(fetch("cgaz_adm2.geojson"), engine="pyogrio")
    w = w[(w.shapeType == "ADM2") & (w.shapeGroup != "IND") & w.shapeName.notna()].copy()   # ADM0/ADM1 rows fill countries without a second level
    w["geometry"] = shapely.simplify(w.geometry.values, 0.0005, preserve_topology=True)
    w = cut_out_india(clean(w)).reset_index(drop=True)
    names = build_country(args)
    iso = dict(zip(names["iso"], names["name"]))
    iso["SSD"] = iso.get("SDS", "South Sudan")   # Natural Earth's own code
    iso.setdefault("XKX", "Kosovo")              # not in Natural Earth's India edition; geoBoundaries' name
    key = w.shapeGroup + "|" + w.shapeID.astype(str)
    out = gpd.GeoDataFrame({"name": w.shapeName.map(tidy), "country": w.shapeGroup.map(iso).fillna(w.shapeGroup),
                            # ids that survive a rebuild: LGD district codes are below 10,000
                            "code": [hash_code(k) for k in key], "t": w.shapeGroup.map(DISTRICT_KIND).fillna(""), "y": [OLD_DISTRICTS.get(c, "") for c in w.shapeGroup],
                            "_minzoom": 5, "_rank": 1, "_part": "world"}, geometry=w.geometry.values, crs=4326)
    number = out["name"].str.fullmatch(r"\d+")   # Qatar's zones
    out.loc[number, "name"] = out["t"].where(out["t"] != "", "District")[number] + " " + out["name"][number]
    out["name"] = out["name"].str.replace(r"(?i)\s*(?:\[[^\]]*\]|\((?:municipio|merkez[^)]*|part|municipal formation)\))\s*$", "", regex=True).str.replace(r"(?<=\w)\(", " (", regex=True)   # "Jung-gu [Central District]", "Graz(Stadt)"
    nor = (w.shapeGroup == "NOR").values   # "Vadsø nor": a code for the language
    out.loc[nor, "name"] = out.loc[nor, "name"].str.replace(r" (?:nor|sm[aejns]|fkv)(?: \d)?$", "", regex=True)
    cn = (w.shapeGroup == "CHN").values
    out.loc[cn, "name"] = out.loc[cn, "name"].map(county_of_china)
    out["within"] = ""
    try:
        part = ne_states(names)
        part = part[part["iso2"] == "GB"]
        gb = (w.shapeGroup == "GBR").values
        at = gpd.sjoin(gpd.GeoDataFrame(geometry=out.geometry[gb].representative_point(), crs=4326), part[["within", "geometry"]], predicate="within")
        at = at[~at.index.duplicated()]["within"].str.split(", ").str[0]
        out.loc[at.index, "within"] = at.where(~at.isin(["England", "Scotland", "Wales", "Northern Ireland"]), "")
    except Exception as e:
        warn(f"district: no regions of England this build ({type(e).__name__}: {e})")
    match_units(out)
    REPORT.setdefault("notes", {})["world districts"] = {"features": len(out), "countries": int(w.shapeGroup.nunique())}
    return out


def build_taluk(args):
    t = clean(gpd.read_parquet(fetch("LGD_Subdistricts.parquet"), columns=["sdtname", "dtname", "stname", "subdt_lgd", "geometry"]))
    out = gpd.GeoDataFrame({"name": t.sdtname.map(tidy), "district": t.dtname.map(tidy), "state": t.stname.map(tidy),
                            "code": t.subdt_lgd.fillna(0).astype(int)}, geometry=t.geometry, crs=4326)
    add_names(out, "taluk")
    return out


def village_part(state: pd.Series) -> pd.Series:
    part_of = {st: part for part, states in LAYERS["village"].get("parts", {}).items() for st in states}
    return state.str.upper().map(part_of).fillna("other")


def geojsonl(path: Path, keep=None) -> gpd.GeoDataFrame:
    """Read line-delimited GeoJSON, only the lines that contain one of `keep` (these files are several GB unpacked)."""
    props, geoms = [], []
    with open(path) as f:
        for line in f:
            if keep and not any(k in line[:800] for k in keep):
                continue
            j = json.loads(line)
            if j.get("geometry"):
                props.append(j["properties"])
                geoms.append(json.dumps(j["geometry"]))
    return gpd.GeoDataFrame(props, geometry=shapely.from_geojson(geoms), crs=4326)


GAP_STATES = ["Himachal Pradesh", "Meghalaya", "Manipur", "Mizoram", "Sikkim", "Nagaland"]   # not in the LGD village file


def gap_villages(args) -> gpd.GeoDataFrame:
    """Villages for the states the LGD file lacks: ISRO Bhuvan, and the Survey of India for Himachal Pradesh and Sikkim
    where Bhuvan has none. Meghalaya, Manipur and Nagaland are covered only in part, Arunachal Pradesh not at all."""
    parts = []
    want = [g for g in GAP_STATES if args.villages.upper() == "ALL" or g.upper() in args.villages.upper()]
    if want:
        g = clean(geojsonl(extract_7z(fetch("bhuvan_villages.geojsonl.7z")), keep=[f'"{x}"' for x in want]))
        g = g[g.s_name.isin(want)]
        parts.append(gpd.GeoDataFrame({"name": g.v_name.fillna("").str.replace(r"\s*\(\d+\)\s*$", "", regex=True).map(tidy), "gp": g.gp_name.map(tidy),
                                       "block": g.b_name.map(tidy), "code": pd.to_numeric(g.v_code, errors="coerce").fillna(0).astype(int),
                                       "gpc": pd.to_numeric(g.gp_code, errors="coerce").fillna(0).astype(int)}, geometry=g.geometry.values, crs=4326))
    soi = [g for g in ("Himachal Pradesh", "Sikkim") if g in want]
    if soi:
        s = clean(geojsonl(extract_7z(fetch("SOI_villages.geojsonl.7z")), keep=[f'"{x}"' for x in soi]))
        s = s[s.STATE.isin(soi)]
        have = shapely.STRtree(parts[0].geometry.values)
        area = shapely.area(s.geometry.values)
        done = np.zeros(len(s))
        a, b = have.query(s.geometry.values, predicate="intersects")
        np.add.at(done, a, shapely.area(shapely.intersection(shapely.make_valid(s.geometry.values[a]), parts[0].geometry.values[b])))
        s = s[done < 0.5 * area]   # keep Bhuvan's finer villages where they exist
        parts.append(gpd.GeoDataFrame({"name": s.VILLAGE_C.map(tidy), "gp": "", "block": "", "gpc": 0,
                                       "code": pd.to_numeric(s.get("Vill_LGD", pd.Series(0, index=s.index)), errors="coerce").fillna(0).astype(int)},
                                      geometry=s.geometry.values, crs=4326))
    if args.villages.upper() == "ALL" or "JAMMU" in args.villages.upper():
        j = clean(geojsonl(extract_7z(fetch("Bhuvan_JK_Villages.geojsonl.7z"))))
        parts.append(gpd.GeoDataFrame({"name": j.NAME.map(tidy), "gp": "", "block": "", "code": 0, "gpc": 0}, geometry=j.geometry.values, crs=4326))
    if not parts:
        return gpd.GeoDataFrame()
    v = pd.concat(parts, ignore_index=True)
    # taluk, district and state from the taluk layer, so every layer uses the same names
    t = gpd.read_parquet(fetch("LGD_Subdistricts.parquet"), columns=["sdtname", "dtname", "stname", "geometry"]).set_crs(4326, allow_override=True)
    pts = gpd.GeoDataFrame(geometry=v.geometry.representative_point(), crs=4326)
    j = gpd.sjoin(pts, t, how="left", predicate="within")
    j = j[~j.index.duplicated()]
    for col, src in (("taluk", "sdtname"), ("district", "dtname"), ("state", "stname")):
        v[col] = j[src].map(tidy)
    v = v[(v["state"] != "") & (v["name"] != "")].reset_index(drop=True)
    v["_part"] = village_part(v["state"])
    v["alt"] = ""
    REPORT.setdefault("notes", {})["villages from Bhuvan and Survey of India"] = v["state"].value_counts().to_dict()
    return v


def build_village(args):
    cols = ["vilname11", "vilnam_soi", "sdtname", "dtname", "stname", "gp_name", "gp_code", "block_name", "vil_lgd", "geometry"]
    filt = None if args.villages.upper() == "ALL" else [("stname", "in", [s.strip().upper() for s in args.villages.split(",")])]
    v = clean(gpd.read_parquet(fetch("LGD_Villages.parquet"), columns=cols, filters=filt))
    name = v.vilname11.map(tidy)
    soi = v.vilnam_soi.map(tidy)
    name = name.where(name != "", soi)
    alt = soi.where([norm(a) != norm(b) for a, b in zip(soi, name)], "")
    out = gpd.GeoDataFrame({"name": name, "alt": alt, "taluk": v.sdtname.map(tidy), "district": v.dtname.map(tidy),
                            "state": v.stname.map(tidy), "gp": v.gp_name.map(tidy), "block": v.block_name.map(tidy),
                            "code": v.vil_lgd.fillna(0).astype(int), "gpc": pd.to_numeric(v.gp_code, errors="coerce").fillna(0).astype(int),
                            "_part": village_part(v.stname)}, geometry=v.geometry, crs=4326)
    try:
        gap = gap_villages(args)
        if len(gap):
            gap.loc[gap["code"].isin(set(out["code"])), "code"] = 0   # a shared code would cost the LGD village its stable link
            out = pd.concat([out, gap[list(out.columns)]], ignore_index=True)
    except Exception as e:
        warn(f"villages from Bhuvan / Survey of India: {type(e).__name__}: {e}")
    add_names(out, "village")
    if not BUILT.get("no_panchayat"):
        BUILT["village"] = out
    return out.drop(columns="gpc")


def build_panchayat(args):
    """Gram panchayats: the villages of each, merged (LGD gives every village its panchayat's code)."""
    v = BUILT.pop("village", None)
    if v is None:
        build_village(args)
        v = BUILT.pop("village")
    v = v[(v["gpc"] > 0) & (v["gp"] != "")]

    def merge(g):
        try:
            return shapely.coverage_union_all(g.values)
        except shapely.errors.GEOSException:   # neighbours that overlap
            return shapely.union_all(g.values)
    g = v.groupby(["state", "gpc"]).agg(name=("gp", "first"), taluk=("taluk", "first"), district=("district", "first"),
                                        _part=("_part", "first"), geometry=("geometry", merge)).reset_index()
    g["geometry"] = [polygonal(x) for x in shapely.make_valid(g["geometry"].values)]
    g = g[g["geometry"].notna()].rename(columns={"gpc": "code"}).reset_index(drop=True)
    return gpd.GeoDataFrame(g[["name", "taluk", "district", "state", "code", "_part", "geometry"]], geometry="geometry", crs=4326)


def build_ac(args):
    a = clean(gpd.read_parquet(fetch("LGD_Assembly_Constituencies.parquet"),
                               columns=["st_name", "dist_name", "ac_no", "ac_name", "pc_name", "status", "AC_ID", "geometry"]))
    a = a[a.ac_no.fillna(0) > 0]
    a = clean(a.dissolve(by="AC_ID", aggfunc="first", as_index=False))  # some constituencies come in several pieces
    note = a.status.fillna("").str.strip().map(lambda s: "Pre-delimitation boundary" if s else "")
    return gpd.GeoDataFrame({"name": [f"{tidy(n)} ({int(no)})" if pd.notna(no) else tidy(n) for n, no in zip(a.ac_name, a.ac_no)],
                             "state": a.st_name.map(tidy), "district": a.dist_name.map(tidy), "pc": a.pc_name.map(tidy),
                             "note": note, "code": a.AC_ID.fillna("").astype(str)}, geometry=a.geometry, crs=4326)


def build_pc(args):
    p = clean(gpd.read_parquet(fetch("LGD_Parliament_Constituencies.parquet"), columns=["st_name", "pc_no", "pc_name", "status", "geometry"]))
    p = clean(p.dissolve(by=["st_name", "pc_no"], aggfunc="first", as_index=False))
    note = p.status.fillna("").str.strip().map(lambda s: "Pre-delimitation boundary" if s else "")
    return gpd.GeoDataFrame({"name": [f"{tidy(n)} ({int(no)})" if pd.notna(no) else tidy(n) for n, no in zip(p.pc_name, p.pc_no)],
                             "state": p.st_name.map(tidy), "note": note}, geometry=p.geometry, crs=4326)


def build_pin(args):
    p = clean(gpd.read_parquet(fetch("Datagov_Pincode_Boundaries.parquet"),
                               columns=["Pincode", "Office_Name", "Division", "Circle", "geometry"]))
    return gpd.GeoDataFrame({"name": p.Pincode.astype(str).str.strip(), "office": p.Office_Name.map(tidy),
                             "division": p.Division.map(tidy), "circle": p.Circle.map(tidy)}, geometry=p.geometry, crs=4326)


def ward_label(name: str, no: str) -> str:
    no = re.sub(r"\.0$", "", str(no or "").strip())
    no = "" if no.lower() in ("nan", "none") else no
    return f"{name} ({no})" if name and no else name or (f"Ward {no}" if no else "")


def build_ward(args):
    parts = []
    for city, path, ncol, kcol, note in CITY_WARDS:
        try:
            f = fetch("ward_" + path.replace("/", "_"), f"{WARDS}/{path}")
            w = clean(gpd.read_file(f, engine="pyogrio", on_invalid="ignore"))
            if np.abs(w.total_bounds).max() > 360:   # Kanpur's file is in Web Mercator metres without saying so
                w = w.set_crs(3857, allow_override=True).to_crs(4326)
            blank = pd.Series("", index=w.index)
            names, nos = w[ncol].map(tidy) if ncol else blank, w[kcol].astype(str) if kcol else blank
            labels = [ward_label(n, k) for n, k in zip(names, nos)]
            code = w["LGD_WardCode"].fillna(0).astype(int) if "LGD_WardCode" in w else [hash_code(f"{city}|{x}") for x in labels]
            parts.append(gpd.GeoDataFrame({"name": labels, "city": city, "note": note, "code": code},
                                          geometry=shapely.force_2d(w.geometry.values), crs=4326))
        except Exception as e:   # one city's file failing must not drop the others
            warn(f"wards {city}: {type(e).__name__}: {e}")
    if not parts:
        raise RuntimeError("no ward data")
    out = pd.concat(parts, ignore_index=True)
    REPORT.setdefault("notes", {})["wards"] = out["city"].value_counts().to_dict()
    return out


def mr_url(layer: str, fields: list) -> str:
    return f"{MR_WFS}&typeName=MarineRegions:{layer}&propertyName={','.join(fields + ['the_geom'])}"


def line_style(t: str) -> str:
    """Group Marine Regions line types into the few styles the app draws."""
    t = (t or "").lower()
    if "baseline" in t:
        return "baseline"
    if "200" in t or t.endswith(" nm"):   # "200 NM", "12 NM" limits
        return "limit"
    if "unsettled" in t:
        return "unsettled"
    if "joint" in t:
        return "joint"
    if "treaty" in t or "court" in t or "agreed" in t:
        return "agreed"
    return "median"  # median lines, unilateral claims, connection lines


def build_sea(args):
    """Sea zones (polygons, for "whose waters is this?") plus maritime boundary lines (drawn on the map).
    Zones overlap on purpose: the territorial sea lies inside the EEZ. 'rank' tells the app which is most specific."""
    zones = []
    for layer, rank, zone, pattern, note in SEA_ZONES:
        fields = (["mrgid", "name"] if layer == "high_seas" else
                  ["mrgid", "geoname", "pol_type", "territory1", "sovereign1"] + (["sovereign2", "sovereign3"] if layer == "eez" else []))
        try:
            z = clean(gpd.read_file(fetch(f"mr_{layer}.geojson", mr_url(layer, fields)), engine="pyogrio"))
        except Exception as e:
            if layer == "eez":  # without the EEZs, most of the sea would look unclaimed: better no sea layer at all
                raise
            warn(f"sea {layer}: {type(e).__name__}: {e}")
            continue
        # along the coast the land layers sit on top, and taps on land skip sea zones
        z["geometry"] = shapely.simplify(z.geometry.values, SEA_SIMPLIFY[layer], preserve_topology=True)
        z = clean(z)
        if layer == "high_seas":
            zones.append(gpd.GeoDataFrame({"name": pattern, "alt": "", "zone": zone, "rank": rank, "country": "", "note": note,
                                           "code": pd.to_numeric(z.mrgid, errors="coerce").fillna(0).astype(int)}, geometry=z.geometry, crs=4326))
            log(f"sea {layer}: {len(z)} polygons")
            continue
        sov, ter = z.sovereign1.map(tidy), z.territory1.map(tidy)
        where = [f"{s} ({t})" if t and t != s else s for s, t in zip(sov, ter)]
        name, notes, country = [pattern.format(c=w) for w in where], [note] * len(z), list(sov)
        alt = [f"{w} territorial sea" for w in where] if zone == "territorial" else [""] * len(z)
        if zone == "eez":
            for i, kind in enumerate(z.pol_type.fillna("200NM")):
                if kind == "200NM":
                    alt[i] = f"{where[i]} EEZ"
                    continue
                name[i] = tidy(z.geoname.iloc[i])
                notes[i] = "Claimed by more than one country" if "claim" in kind.lower() else "Shared by agreement between countries"
                country[i] = " / ".join(x for x in (z.sovereign1.iloc[i], z.sovereign2.iloc[i], z.sovereign3.iloc[i]) if isinstance(x, str) and x)
        zones.append(gpd.GeoDataFrame({"name": name, "alt": alt, "zone": zone, "rank": rank, "country": country, "note": notes,
                                       "code": pd.to_numeric(z.mrgid, errors="coerce").fillna(0).astype(int)}, geometry=z.geometry, crs=4326))
        log(f"sea {layer}: {len(z)} zones")
    if not zones:
        raise RuntimeError("no Marine Regions data")
    sea = pd.concat(zones, ignore_index=True)
    foreign = sea["country"] != "India"  # other countries' waters never cover land inside India's official outline
    sea = pd.concat([sea[~foreign], cut_out_india(sea[foreign].copy())], ignore_index=True)
    sea["_nolabel"] = sea["rank"] != 3   # label only the EEZs; the 12/24 nm bands would repeat along every coast
    REPORT.setdefault("notes", {})["sea zones"] = sea["zone"].value_counts().to_dict()

    try:
        ln = gpd.read_file(fetch("mr_eez_boundaries.geojson", mr_url("eez_boundaries", ["line_name", "line_type", "doc_date"])), engine="pyogrio")
        ln = ln.set_crs("EPSG:4326", allow_override=True)
        ln = ln[ln.geometry.notna() & ~ln.geometry.is_empty]
        kind = ln.line_type.fillna("")
        ln, kind = ln[~kind.str.contains("normal baseline", case=False)], kind[~kind.str.contains("normal baseline", case=False)]
        style = kind.map(line_style)
        year = pd.to_datetime(ln.doc_date.astype(str).str.slice(0, 10), errors="coerce").dt.year
        agreed = style == "agreed"
        label = ~kind.str.contains("connection", case=False) & (style != "baseline")
        lines = gpd.GeoDataFrame({"name": ln.line_name.map(tidy).where(label, ""), "type": kind, "style": style,
                                  "year": year.where(agreed).fillna(0).astype(int).astype(str).replace("0", "")},
                                 geometry=shapely.simplify(ln.geometry.values, 0.0003), crs=4326)
        ind = india()  # no maritime line may be drawn across land inside India's official outline (e.g. at Sir Creek)
        near = lines.geometry.intersects(ind)
        lines.loc[near, "geometry"] = lines.loc[near, "geometry"].difference(ind)
        lines = lines[lines.geometry.notna() & ~lines.geometry.is_empty & lines.geom_type.isin(["LineString", "MultiLineString"])]
        EXTRA["sea"] = {"sea_lines": lines}
        REPORT["notes"]["sea line types"] = kind.value_counts().to_dict()
        log(f"sea lines: {len(lines)}")
    except Exception as e:
        warn(f"sea lines: {type(e).__name__}: {e}")
    return sea


def guess_name_col(df: pd.DataFrame) -> str:
    cols = [c for c in df.columns if c != "geometry" and pd.api.types.is_string_dtype(df[c])]
    def score(c):
        lc = c.lower()
        s = 0
        if any(k in lc for k in ("ps_", "psname", "station", "stn", "thana")): s += 20
        if "name" in lc or lc.endswith("_nm"): s += 5
        if any(k in lc for k in ("dist", "sub", "circle", "zone", "range", "div", "state", "code", "st_", "d_", "mandal", "village", "phone")): s -= 15
        return s
    return max(cols, key=score)


def build_police(args):
    wanted = list(POLICE) if args.police.upper() == "ALL" else [s.strip() for s in args.police.split(",")]
    parts = []
    for state in wanted:
        if state not in POLICE:
            warn(f"police: unknown state '{state}'")
            continue
        asset, col = POLICE[state]
        try:
            f = extract_7z(fetch(f"{asset}.geojsonl.7z", f"{RS}/police/{asset}.geojsonl.7z"))
            g = clean(gpd.read_file(f, engine="pyogrio"))
            if col not in g.columns:
                warn(f"police {state}: column '{col}' missing, guessing from {list(g.columns)}")
                col = guess_name_col(g)
            log(f"police {state}: {len(g)} features, name column '{col}'")
            REPORT.setdefault("police_name_columns", {})[state] = col
            parts.append(gpd.GeoDataFrame({"name": g[col].map(tidy), "state": state}, geometry=g.geometry, crs=4326))
        except Exception as e:  # one state's file failing must not stop the build
            warn(f"police {state}: {e}")
    if not parts:
        raise RuntimeError("no police data")
    return pd.concat(parts, ignore_index=True)


BUILT = {}   # small layers kept for later builders (country, district): places get their country / district from them


def admin_parents(pts: gpd.GeoDataFrame, args) -> pd.DataFrame:
    """Country for each point, plus district and state inside India (shown in search results and the sheet)."""
    country = BUILT.get("country")
    if country is None:
        country = BUILT["country"] = build_country(args)
    j = gpd.sjoin(pts[["geometry"]], country[["name", "geometry"]], how="left", predicate="within")
    out = pd.DataFrame({"country": j[~j.index.duplicated()]["name"].reindex(pts.index)}, index=pts.index)
    ind = out["country"] == "India"
    if ind.any():
        dist = BUILT.get("district")
        if dist is None:
            dist = BUILT["district"] = build_district(args)
        jd = gpd.sjoin(pts.loc[ind, ["geometry"]], dist[["name", "state", "geometry"]], how="left", predicate="within")
        jd = jd[~jd.index.duplicated()]
        out.loc[ind, "district"] = jd["name"]
        out.loc[ind, "state"] = jd["state"]
    return out.reindex(columns=["district", "state", "country"]).fillna("")


def overture(name: str, sql: str, load: bool = True):
    """Rows of the newest Overture Maps release. `sql` reads from {rel}, the release's folder; the result is kept as
    build/raw/overture_<name>_<release>.parquet. OVERTURE_RELEASE pins a release (offline tests:
    tests/make_places_sample.py writes those files). load=False: the path of that file, for results too big for memory."""
    RAW.mkdir(parents=True, exist_ok=True)
    try:
        rel = os.environ.get("OVERTURE_RELEASE") or sorted(re.findall(r"<Prefix>release/([^/<]+)/</Prefix>",
              fetch("overture_releases.xml", f"{OVERTURE}/?list-type=2&prefix=release/&delimiter=/").read_text()))[-1]   # curl, with retries
    except Exception as e:
        cached = sorted(RAW.glob(f"overture_{name}_*.parquet"))
        if not cached:
            raise
        warn(f"Overture release list unavailable ({type(e).__name__}); using {cached[-1].name}")
        return pd.read_parquet(cached[-1]) if load else cached[-1]
    out = RAW / f"overture_{name}_{rel}.parquet"
    if not out.exists():
        import duckdb
        con = duckdb.connect()
        con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2';")
        tmp = out.with_suffix(".part")
        con.execute(f"COPY ({sql.replace('{rel}', f's3://overturemaps-us-west-2/release/{rel}')}) TO '{tmp}' (FORMAT PARQUET)")
        tmp.replace(out)
    REPORT.setdefault("notes", {})["overture release"] = rel
    return pd.read_parquet(out) if load else out


def overture_stations() -> pd.DataFrame:
    """Railway, halt and metro stations worldwide: OpenStreetMap features as published by Overture Maps."""
    return overture("stations", """
        SELECT names.primary AS name, class, wikidata, to_json(source_tags) AS tags,
               (bbox.xmin + bbox.xmax) / 2 AS lon, (bbox.ymin + bbox.ymax) / 2 AS lat
        FROM read_parquet('{rel}/theme=base/type=infrastructure/*', hive_partitioning=1)
        WHERE subtype = 'transit' AND class IN ('railway_station', 'railway_halt', 'subway_station')""")


def build_hood(args):
    """Neighbourhoods and city districts worldwide: OpenStreetMap areas as published by Overture Maps (macrohood:
    a part of a city; neighborhood; the smaller microhoods are left out to keep the file small)."""
    a = overture("hoods", """
        WITH d AS (SELECT id, wikidata, [x.name FOR x IN flatten(hierarchies) IF x.subtype = 'locality'] AS towns
                   FROM read_parquet('{rel}/theme=divisions/type=division/*', hive_partitioning=1)
                   WHERE subtype IN ('macrohood', 'neighborhood'))
        SELECT a.id, a.subtype, a.names.primary AS name, a.names.common['en'] AS en, d.towns[-1] AS city, d.wikidata AS wd, a.geometry AS wkb
        FROM read_parquet('{rel}/theme=divisions/type=division_area/*', hive_partitioning=1) a LEFT JOIN d ON d.id = a.division_id
        WHERE a.subtype IN ('macrohood', 'neighborhood') AND a.names.primary IS NOT NULL""")
    g = gpd.GeoDataFrame(a.drop(columns="wkb"), geometry=shapely.from_wkb(a["wkb"].map(bytes).values), crs=4326)
    g["geometry"] = shapely.simplify(g.geometry.values, 0.0001, preserve_topology=True)
    g = clean(g)
    pts = gpd.GeoDataFrame(geometry=g.geometry.representative_point(), crs=4326)
    where = admin_parents(pts, args)
    size = shapely.area(g.geometry.values)   # square degrees; 0.002 is about 25 km² in the tropics
    z0, z1 = LAYERS["hood"]["tiles"]
    en = g["en"].fillna("").astype(str).str.strip()
    REPORT.setdefault("notes", {})["neighbourhoods"] = where["country"].value_counts().head(12).to_dict()
    return gpd.GeoDataFrame({"name": g["name"].map(tidy), "alt": en.where([norm(x) != norm(y) for x, y in zip(en, g["name"])], ""),
                             "city": g["city"].fillna("").astype(str), "state": where["state"], "country": where["country"],
                             "rank": (np.log2(np.maximum(size, 1e-12)) * 4 + 200).round().astype(int),   # by area: they nest, and the smaller one comes first
                             "wd": g["wd"].map(qid) if "wd" in g else "",
                             "code": [hash_code(x) for x in g["id"]], "_rank": 1, "_minzoom": np.where(size > 0.002, z0, z1)},
                            geometry=g.geometry.values, crs=4326)


# ---------------------------------------------------------------- names in the local language
STATE_LANGS = {"kn": "Karnataka", "ta": "Tamil Nadu|Puducherry", "te": "Andhra Pradesh|Telangana", "ml": "Kerala|Lakshadweep",
               "mr": "Maharashtra", "gu": "Gujarat|Dadra", "bn": "West Bengal|Tripura", "or": "Odisha", "pa": "Punjab", "as": "Assam",
               "kok": "Goa", "ne": "Sikkim", "ur": "Jammu",
               "hi": "Uttar Pradesh|Uttarakhand|Bihar|Jharkhand|Madhya Pradesh|Chhattisgarh|Rajasthan|Haryana|Himachal|Delhi|Chandigarh|Andaman"}
SCRIPT = {"hi": 0x900, "mr": 0x900, "kok": 0x900, "ne": 0x900, "bn": 0x980, "as": 0x980, "pa": 0xA00, "gu": 0xA80, "or": 0xB00,
          "ta": 0xB80, "te": 0xC00, "kn": 0xC80, "ml": 0xD00, "ur": 0x600}   # start of the language's Unicode block
UNIT_WORDS = ("ಜಿಲ್ಲೆ ತಾಲ್ಲೂಕು ತಾಲೂಕು जिला ज़िला ज़िला जनपद तहसील जिल्हा तालुका மாவட்டம் வட்டம் జిల్లా మండలం জেলা জিলা જિલ્લો જીલ્લો તાલુકો "
              "ਜ਼ਿਲ੍ਹਾ ਜ਼ਿਲ੍ਹਾ ਤਹਿਸੀਲ ଜିଲ୍ଲା ଜିଲ୍ଲାପାଳ ജില്ല താലൂക്ക് ضلع تحصیل")
UNIT_WORDS = {unicodedata.normalize("NFC", w) for w in UNIT_WORDS.split()}
# The Indic blocks share one layout, so a letter's place in its block gives its sound. Sounds that spellings mix up
# (voiced / unvoiced, s / sh / ch / j, b / v, m / n, l / zh) are one class; h, y and vowels count only at the start.
_SOUND = dict(enumerate("kkkkn" "ssssn" "ttttn" "ttttnn" "ppppn" "yrrlllpsssh", 0x15))
_SOUND.update({0x43: "r", 0x01: "n", 0x02: "n", 0x4E: "t", 0x58: "k", 0x59: "k", 0x5A: "k", 0x5B: "s", 0x5C: "r", 0x5D: "r", 0x5E: "p", 0x5F: "y"})
_EXTRA = {"ৰ": "r", "ৱ": "p", "ੰ": "n", "ൺ": "n", "ൻ": "n", "ർ": "r", "ൽ": "l", "ൾ": "l", "ൿ": "k"}
_LATIN = str.maketrans({**dict.fromkeys("kgqc", "k"), **dict.fromkeys("szj", "s"), **dict.fromkeys("td", "t"), **dict.fromkeys("nm", "n"),
                        **dict.fromkeys("pbfvw", "p"), "x": "ks", **dict.fromkeys("aeiou", "a")})


def nfc(s) -> str:   # one way of writing each letter (the Hindi za is one character or two)
    return unicodedata.normalize("NFC", str(s))


def sound(s: str) -> str:
    """A rough consonant skeleton that is the same for a name in Latin letters and in an Indian script:
    sound('Kolar') == sound('ಕೋಲಾರ') == 'klr'."""
    s = re.sub(r"\(.*?\)", "", str(s))
    if re.search(r"[a-zA-Z]", s):
        t = norm(s).replace("zh", "l").replace("ch", "s").replace("sh", "s").translate(_LATIN)
    else:
        t = "".join(_EXTRA.get(c) or ("a" if 0x05 <= (ord(c) - 0x900) % 0x80 <= 0x14 else _SOUND.get((ord(c) - 0x900) % 0x80, ""))
                    for c in s if 0x900 <= ord(c) < 0xD80)
    return re.sub(r"(.)\1+", r"\1", t[:1] + re.sub("[ahy]", "", t[1:]))


# Words that tell neighbours apart (Khurd / Budruk, Chikka / Dodda, old / new, upper / lower, north / south …):
# (axis, value, Latin spellings, spellings in Indian scripts). "Turbhe Bk." must not get the name of Turbhe Khurd.
QUALIFIERS = [
    ("size", "khurd", "khurd|kh|k h", "खुर्द|ಖುರ್ದ|খুর্দ|ਖੁਰਦ|ખુર્દ|ఖుర్ద్"),
    ("size", "budruk", "budruk|budrukh|bujurg|buzurg|buzrug|bk|b k", "बुद्रुक|बुद्रुख|बुजुर्ग|बुज़ुर्ग|ಬುದ್ರುಕ|ಬುದ್ರುಕ್|બુઝર્ગ|બુજર્ગ"),
    ("size", "kalan", "kalan", "कलां|कलाँ|कला|ਕਲਾਂ"),
    ("size", "small", "chikka|chik|chinna|china|chhota|chhoti|chota|choto|nana|nani", "ಚಿಕ್ಕ|ಚಿಕ್|చిన్న|చిన|சின்ன|छोटा|छोटी|ছোট|નાના|નાની"),
    ("size", "big", "dodda|dod|pedda|peda|periya|bada|badi|boro|mota|moti|hire", "ದೊಡ್ಡ|ಹಿರೇ|ಹಿರೆ|ಹಿರಿಯ|పెద్ద|పెద|பெரிய|बड़ा|बड़ी|বড়|મોટા|મોટી"),
    ("age", "old", "hale|old|purana|purani|juna|juni|patha|pazhaya", "ಹಳೆ|ಹಳೇ|ಹಲೆ|ಹಲೇ|पुराना|पुरानी|जुना|जुनी|পুরাতন|జూనా|పాత|பழைய|പഴയ|જુના|જૂના"),
    ("age", "new", "hosa|new|naya|nayi|nava|navi|kotha|pudu|pudhu|puthiya", "ಹೊಸ|नया|नयी|नई|नवा|नवी|নতুন|కొత్త|புது|புதிய|പുതിയ|નવા|નવી"),
    ("level", "upper", "upper|melina|melin|mel|mele|melu|uparla|upar|yeguva|eguva", "ಮೇಲಿನ|ಮೇಲ್|ಮೇಲು|மேல்|ఎగువ|ऊपर|ऊपरी|મેલ"),
    ("level", "lower", "lower|kelagina|kelgin|kelagin|kela|kil|keel|diguva", "ಕೆಳಗಿನ|ಕೆಳ|ಕೇಳಗಿನ|கீழ்|దిగువ|नीचे|निचला"),
    ("side", "north", "north|uttar|uttara|vadakku|vada|uttari", "उत्तर|उत्तरी|ಉತ್ತರ|ఉత్తర|উত্তর|வடக்கு|വടക്ക്|ଉତ୍ତର|ઉત્તર"),
    ("side", "south", "south|dakshin|dakshina|therku|then|dakkhin", "दक्षिण|दक्षिणी|ದಕ್ಷಿಣ|దక్షిణ|দক্ষিণ|தெற்கு|തെക്ക്|ଦକ୍ଷିଣ|દક્ષિણ"),
    ("side", "east", "east|purba|purva|poorva|purbi|kizhakku", "पूर्व|पूर्वी|ಪೂರ್ವ|తూర్పు|পূর্ব|கிழக்கு|കിഴക്ക്|ପୂର୍ବ|પૂર્વ"),
    ("side", "west", "west|paschim|paschima|pashchim|merku|pachhim", "पश्चिम|पश्चिमी|ಪಶ್ಚಿಮ|పడమర|పశ్చిమ|পশ্চিম|மேற்கு|പടിഞ്ഞാറ്|ପଶ୍ଚିମ|પશ્ચિમ"),
]
JOINED = {"small": "chikka|chinna", "big": "dodda|pedda|periya|hire", "old": "hale", "new": "hosa"}   # also written as one word


def qualifiers(name: str) -> tuple[dict, set]:
    """({axis: value} found anywhere, also joined to the front of the name; the values that stand as a word of their own)."""
    t = nfc(name).lower()
    words = " " + " ".join(re.split(r"[\s.()\-,]+", t)).strip() + " "
    found, alone = {}, set()
    for axis, value, latin, native in QUALIFIERS:
        native = nfc(native)
        if re.search(rf" (?:{latin}|{native}) ", words):
            found[axis] = value
            alone.add((axis, value))
        elif axis not in found and re.match(rf"(?:{JOINED.get(value, '$^')}|{native})", t):
            found[axis] = value
    return found, alone


def same_place(a: str, b: str) -> bool:
    """False when a qualifier says that two similar names are two places."""
    (fa, wa), (fb, wb) = qualifiers(a), qualifiers(b)
    return all(fb.get(x, v) == v for x, v in fa.items()) and all(fb.get(x) == v for x, v in wa) and all(fa.get(x) == v for x, v in wb)


def local_places() -> gpd.GeoDataFrame:
    """Places in India with their names by language and Wikidata entry: OpenStreetMap, as published by Overture Maps (cached in BUILT)."""
    if "local" not in BUILT:
        p = overture("names_in", """
            SELECT subtype, class, names.primary AS name, to_json(map_entries(names.common)) AS names, wikidata AS wd,
                   (bbox.xmin + bbox.xmax) / 2 AS lon, (bbox.ymin + bbox.ymax) / 2 AS lat
            FROM read_parquet('{rel}/theme=divisions/type=division/*', hive_partitioning=1)
            WHERE country = 'IN' AND names.primary IS NOT NULL AND (names.common IS NOT NULL OR wikidata IS NOT NULL)""")
        p["names"] = [{e["key"]: e["value"] for e in json.loads(x)} if isinstance(x, str) else {} for x in p["names"]]
        big = p["subtype"].isin(["region", "county"])
        p["order"] = np.where(big, 0, np.where(p["class"].isin(["city", "town"]), 1, np.where(p["class"] == "village", 2, 3)))
        BUILT["local"] = gpd.GeoDataFrame(p, geometry=gpd.points_from_xy(p["lon"], p["lat"]), crs=4326)
    return BUILT["local"]


def add_names(gdf: gpd.GeoDataFrame, lid: str):
    """For Indian states, districts, taluks and villages: `local`, the name in the state's own language, and `wd`, the number of
    the place's Wikidata item (facts and the Wikipedia article in the sheet). Both come from a place inside the area whose name
    sounds like the area's. Nothing is transliterated: no match, no local name."""
    gdf["local"], gdf["wd"] = "", ""
    try:
        gdf["local"], gdf["wd"] = match_names(gdf, lid, local_places())
    except Exception as e:   # names are an extra: the layer is built without them
        warn(f"{lid}: no local-language names this build ({type(e).__name__}: {e})")


def match_names(gdf: gpd.GeoDataFrame, lid: str, pts: gpd.GeoDataFrame) -> tuple[pd.Series, pd.Series]:
    out, wd = pd.Series("", index=gdf.index), pd.Series("", index=gdf.index, dtype=object)
    state = gdf["name"] if lid == "state" else gdf["state"]
    ind = gdf["country"].eq("India") if lid == "state" else (gdf["country"].fillna("") == "") if "country" in gdf else pd.Series(True, index=gdf.index)
    lang = pd.Series("", index=gdf.index)
    for code, states in STATE_LANGS.items():
        lang[ind & state.str.contains(states, case=False, regex=True)] = code
    want = gdf[lang != ""]
    if lid == "state":
        pts = pts[pts["subtype"] == "region"]
    if "wd" not in pts:
        pts = pts.assign(wd=None)
    j = gpd.sjoin(pts[["order", "subtype", "names", "name", "wd", "geometry"]].rename(columns={"name": "osm"}), want[["name", "geometry"]], predicate="within")
    best, item = {}, {}
    for order, unit, names, osm, q, i, name in zip(j["order"], j["subtype"], j["names"], j["osm"], j["wd"], j["index_right"], j["name"]):
        lg = lang[i]
        loc = " ".join(w for w in re.split(r"[\s/;,(]+", nfc(names.get(lg) or "").split(";")[0].split("/")[0].split("(")[0]) if w and (order or w not in UNIT_WORDS))
        if not all(ch in " .-'’\u200c\u200d" or 0 <= ord(ch) - SCRIPT[lg] < (0x100 if lg == "ur" else 0x80) for ch in loc):
            loc = ""
        q = qid(q)
        if not loc and not q:
            continue
        a, b = sound(name), "" if lg == "ur" else sound(loc)
        heard = SequenceMatcher(None, a, b, autojunk=False).ratio() if min(len(a), len(b)) > 2 else float(a == b != "")
        latin = [re.sub(r"(?i)\s+(district|taluka?|tehsil|tahsil|mandal)$", "", x) for x in (names.get("en"), osm) if isinstance(x, str) and re.search("[A-Za-z]", x)]
        spelt = max((SequenceMatcher(None, norm(x), norm(name), autojunk=False).ratio() for x in latin), default=None)
        same_unit = order == 0 and lid != "village"
        alike = same_unit or (all(same_place(name, x) for x in latin) and (not loc or same_place(name, loc)))
        if q and alike and not (lid == "taluk" and order == 0):   # the area's own entry first; for a taluk or village also the town or village with its name
            own = same_unit or (lid == "taluk" and unit == "localadmin")
            sure = (spelt or 0) >= (0.8 if own else 0.9) or (own and heard >= 0.9) or (lid == "village" and heard >= 0.95)
            if sure and (own or lid in ("taluk", "village")):
                rank = (own, max(heard, spelt or 0), -order)
                if i not in item or rank > item[i][0]:
                    item[i] = (rank, q)
        if not loc:
            continue
        if lid == "village" or same_unit:   # inside a village (or for the district's own entry) near enough will do
            ok = (heard >= 0.8 and (spelt is None or spelt >= 0.6)) or ((spelt or 0) >= 0.9 and (heard >= 0.75 or same_unit or lg == "ur"))
        else:   # one of the many places inside a taluk or district: only the one with the same name
            ok = spelt is not None and spelt >= 0.85 and (heard >= 0.99 or spelt >= 0.95)
        if not ok or not alike:
            continue
        s = heard + (spelt or 0)
        key = (s, -order)
        if i not in best or key > best[i][0]:
            best[i] = (key, loc)
    for i, (_, loc) in best.items():
        out[i] = loc
    for i, (_, q) in item.items():
        wd[i] = q
    REPORT.setdefault("notes", {})[f"local names: {lid}"] = {c: f"{int((out[lang == c] != '').sum())} of {int((lang == c).sum())}" for c in STATE_LANGS if (lang == c).any()}
    REPORT["notes"][f"local names: {lid}, examples"] = {gdf.at[i, "name"]: out[i] for i in list(best)[:: max(1, len(best) // 25)][:25]}
    REPORT["notes"][f"Wikidata: {lid}"] = f"{len(item)} of {len(want)}, e.g. " + ", ".join(f"{gdf.at[i, 'name']} Q{wd[i]}" for i in list(item)[:: max(1, len(item) // 6)][:6])
    return out, wd


def qid(v) -> int | str:
    """The number of a Wikidata item ('Q1055' -> 1055); '' when there is none. Numbers take half the room in the tiles."""
    m = re.fullmatch(r"Q?(\d+)", str(v or "").strip())
    return int(m[1]) if m and int(m[1]) else ""


def own_name(local, name) -> str:
    """The name a place has in its own language, '' if it says no more than the name shown: Cook County for Cook, Lagos for Lagos State.
    Of a name in several languages the others are kept: "Alba / Scotland", "Bolzano - Bozen", "灣仔區 Wan Chai District"."""
    words = lambda s: set(re.findall(r"[^\W_]+", "".join(ch for ch in unicodedata.normalize("NFKD", s.lower()) if not unicodedata.combining(ch))))
    script = lambda w: next((unicodedata.name(ch, "?").split()[0] for ch in w if ch.isalpha()), None)
    shown, names = words(str(name)), []
    for part in re.split(r"\s+[-–/]\s+|/", re.sub(r"^Woj\.?\s+", "Województwo ", tidy(local))):
        last = ""   # no name begun in this part
        for w in part.split():   # a new name begins where the script changes
            s = script(w)
            if last != "" and (s is None or last is None or s == last):
                names[-1] += " " + w
            else:
                names.append(w)
            last = s or last or None
    local = " / ".join(dict.fromkeys(n for n in names if words(n) and not (words(n) <= shown or shown <= words(n))))
    return local if 0 < len(local) <= 80 and norm(local) != norm(str(name)) else ""


def size_rank(g) -> np.ndarray:
    """The size of areas as a small number, 4 more for twice the land: the app tells New York, the city, from New York, the state."""
    return (np.log2(np.maximum(shapely.area(g.geometry.values), 1e-12)) * 4 + 200).round().astype(int)


def overture_areas(name: str, sql: str, tol: float) -> gpd.GeoDataFrame:
    """Areas from Overture, simplified while they are read: their outlines in full don't fit in memory. `sql` gives the outline as `wkb`."""
    import pyarrow.parquet as pq
    parts = []
    for batch in pq.ParquetFile(overture(name, sql, load=False)).iter_batches(batch_size=4000):
        d = batch.to_pandas()
        parts.append(gpd.GeoDataFrame(d.drop(columns="wkb"), geometry=shapely.simplify(shapely.from_wkb(d["wkb"].map(bytes).values), tol, preserve_topology=True), crs=4326))
    return clean(pd.concat(parts, ignore_index=True))


UNITS = """
    WITH d AS (SELECT id, region, wikidata, local_type['en'] AS kind FROM read_parquet('{rel}/theme=divisions/type=division/*', hive_partitioning=1)
               WHERE subtype IN ('region', 'county') AND country <> 'IN')
    SELECT a.id, a.subtype, a.country, d.region, a.names.primary AS name, a.names.common['en'] AS en, d.wikidata AS wd, d.kind, a.geometry AS wkb
    FROM read_parquet('{rel}/theme=divisions/type=division_area/*', hive_partitioning=1) a JOIN d ON d.id = a.division_id
    WHERE a.subtype IN ('region', 'county') AND a.country <> 'IN' AND a.is_land AND a.names.primary IS NOT NULL"""


def world_units() -> gpd.GeoDataFrame:
    """States and counties outside India with their name in their own language and Wikidata entry: OpenStreetMap and geoBoundaries,
    as published by Overture Maps. Only used to recognise the areas on the map, so their outlines can be coarse."""
    if "units" not in BUILT:
        BUILT["units"] = overture_areas("units", UNITS, 0.004)
    return BUILT["units"]


# words that say what an area is, not which: Cook and Cook County are the same
WHAT = re.compile(r"\b(?:county|district|province|provinc[ei]a|provincie|department|departamento|d[ée]partement|municipality|munic[ií]pio|city|region|regi[óo]n|prefecture|governorate|regency|kota|kabupaten"
                  r"|ra[iy]on|(?:land)?kreis|stadt|borough|council|division|shi|xian|qu|of|de|the)\b|(?<=\w)[市县縣区區郡]$", re.I)


def plain(name) -> str:
    return norm(WHAT.sub(" ", str(name))) or norm(str(name))


def match_units(w: gpd.GeoDataFrame):
    """Adds `local` and `wd` to the districts outside India: from the county that covers the same ground."""
    w["local"], w["wd"] = "", ""
    try:
        u = world_units()
        u = u[u["subtype"] == "county"].reset_index(drop=True)
        pts = gpd.GeoDataFrame({"i": range(len(w))}, geometry=w.geometry.representative_point().values, crs=4326)
        j = gpd.sjoin(pts, u[["geometry"]], predicate="within")
        aw, au = shapely.area(w.geometry.values), shapely.area(u.geometry.values)
        cw, cu = shapely.centroid(w.geometry.values), shapely.centroid(u.geometry.values)
        i, k = j["i"].values, j["index_right"].values
        same = np.minimum(aw[i], au[k]) / np.maximum(aw[i], au[k])                 # 1 = the same size
        off = shapely.distance(cw[i], cu[k]) / np.sqrt(aw[i])                      # how far apart their middles are, in widths
        names, prim, en = w["name"].values, u["name"].values, u["en"].values
        alike = np.array([max((SequenceMatcher(None, plain(x), plain(names[a]), autojunk=False).ratio() for x in (prim[b], en[b]) if isinstance(x, str) and x), default=0) for a, b in zip(i, k)])
        ok = ((same > 0.9) & (off < 0.12)) | ((same > 0.6) & (off < 0.3) & (alike > 0.75)) | ((same > 0.35) & (off < 0.5) & (alike > 0.97))   # the last: one source counts the county's part of a lake
        found = pd.DataFrame({"i": i, "k": k, "s": same + alike})[ok].sort_values("s", ascending=False).drop_duplicates("i")
        local, wd = w["local"].values.copy(), w["wd"].astype(object).values.copy()
        for a, b in zip(found["i"], found["k"]):
            local[a], wd[a] = own_name(prim[b], names[a]), qid(u["wd"].values[b])
        w["local"], w["wd"] = local, wd
        BUILT["units_known"] = set(u["id"].values[found["k"]])   # the other counties are added by world.py
        some = found.iloc[:: max(1, len(found) // 25)].head(25)
        REPORT.setdefault("notes", {})["world districts recognised"] = {"found": len(found), "of": len(w), "with Wikidata": int((wd != "").sum()), "with a local name": int((local != "").sum()),
                                                                        "e.g.": {str(names[a]): f"{local[a]} Q{wd[a]}" for a in some["i"]}}
    except Exception as e:
        warn(f"districts outside India: no local names or Wikidata ids this build ({type(e).__name__}: {e})")


def alt_names(name, *values, sep=";", limit=6) -> str:
    """Other names a place is searched by (codes, old and English names), ';'-separated, without the main name."""
    seen, out = {str(name).strip().casefold()}, []
    for v in values:
        for a in str(v or "").split(sep):
            a = a.strip()[:60]
            if a and a.casefold() not in seen:
                seen.add(a.casefold())
                out.append(a)
    return ";".join(out[:limit])


def build_rail(args):
    """Stations worldwide, shown from zoom 7 to 11 by importance, plus overview railway lines for zooms 3 to 8
    (from zoom 8 the OpenStreetMap railways in the base map take over)."""
    ne = gpd.read_file(fetch("ne_railroads.geojson"), engine="pyogrio")
    ne = ne[ne.geometry.notna() & ~ne.geometry.is_empty]
    rank = pd.to_numeric(ne.get("scalerank", pd.Series(10, index=ne.index)), errors="coerce").fillna(10)
    ferry = ne.get("featurecla", pd.Series("", index=ne.index)).astype(str).str.contains("ferry", case=False)
    # up to zoom 9: OpenFreeMap has main lines from zoom 8 and every railway from 10
    lines = gpd.GeoDataFrame({"kind": np.where(ferry, "ferry", "rail"), "_minzoom": np.clip(rank - 3, 3, 7).astype(int), "_maxzoom": 9},
                             geometry=ne.geometry.values, crs=4326)
    EXTRA["rail"] = {"rail_lines": lines}

    try:
        st = overture_stations()
    except Exception as e:   # keep the overview lines; the app falls back to OpenFreeMap's stations (zoom 12+)
        warn(f"rail: no stations this build ({type(e).__name__}: {e})")
        st = pd.DataFrame(columns=["name", "class", "wikidata", "tags", "lon", "lat"])
    st = st[st["name"].notna() & st["lon"].notna() & st["lat"].notna()].reset_index(drop=True)
    if 0 < len(st) < 50000:
        warn(f"rail: only {len(st)} stations from Overture (expected over 100,000)")
    tags = st["tags"].map(lambda t: json.loads(t) if isinstance(t, str) else {}).map(lambda t: t if isinstance(t, dict) else {})
    name = st["name"].astype(str).str.strip()
    ref = tags.map(lambda t: str(t.get("railway:ref") or t.get("ref") or "").strip()[:12])
    kind = st["class"].map({"railway_station": "station", "railway_halt": "halt", "subway_station": "metro"}).fillna("station")
    wd = st["wikidata"].fillna("").astype(str)
    wd = wd.where(wd != "", tags.map(lambda t: str(t.get("wikidata") or "")))
    big = name.str.contains(BIG_STATION)
    minz = np.select([(kind == "station") & big, (kind == "station") & (wd != ""), kind == "station"], [7, 8, 9], 11)
    # searched by code and by OpenStreetMap's other names: alternate, old (renamed stations), official, short, English
    alt = [alt_names(n, r, *(t.get(k) for k in ("alt_name", "old_name", "official_name", "short_name", "name:en")))
           for n, r, t in zip(name, ref, tags)]
    gdf = gpd.GeoDataFrame({"name": name, "ref": ref, "kind": kind, "op": tags.map(lambda t: str(t.get("operator") or "")[:60]),
                            "wd": wd, "alt": alt, "z": minz, "_minzoom": minz,   # z: first zoom, also used to rank labels
                            "_rank": np.select([minz == 7, minz == 8], [0, 1], 2)},   # search: big stations first
                           geometry=gpd.points_from_xy(st["lon"], st["lat"]), crs=4326)
    gdf = pd.concat([gdf, admin_parents(gdf, args)], axis=1)
    REPORT.setdefault("notes", {})["rail stations"] = {**gdf["kind"].value_counts().to_dict(),
                                                       "by first zoom": pd.Series(minz).value_counts().sort_index().to_dict()}
    return gdf


def build_airport(args):
    """International and domestic airports worldwide (OurAirports, public domain): large and medium airports and
    small ones with scheduled flights. Runways come along as a second tile layer."""
    a = pd.read_csv(fetch("ourairports_airports.csv"), dtype=str, keep_default_na=False)
    sched = a["scheduled_service"] == "yes"
    a = a[a["type"].isin(["large_airport", "medium_airport"]) | ((a["type"] == "small_airport") & sched)].copy()
    sched = a["scheduled_service"] == "yes"
    lat, lon = pd.to_numeric(a["latitude_deg"], errors="coerce"), pd.to_numeric(a["longitude_deg"], errors="coerce")
    ok = lat.between(-90, 90) & lon.between(-180, 180)
    a, lat, lon, sched = a[ok], lat[ok], lon[ok], sched[ok]
    # "international": large airports, or scheduled ones named International; "scheduled": other airports with
    # scheduled flights (domestic or international: OurAirports doesn't say); "airfield": no scheduled flights
    intl = (a["type"] == "large_airport") | (a["name"].str.contains("international", case=False) & sched)
    kind = np.where(intl, "international", np.where(sched, "scheduled", "airfield"))
    minz = np.select([intl & (a["type"] == "large_airport"), intl, sched], [3, 4, 5], 7)   # first zoom at which each shows
    # searched by IATA code, OurAirports keywords and, for airports with flights, "<city> Airport"
    city_ap = np.where(sched & (a["municipality"].str.strip() != ""), a["municipality"].str.strip() + " Airport", "")
    alt = [alt_names(n, i, c, *str(k).split(",")) for n, i, c, k in zip(a["name"].str.strip(), a["iata_code"], city_ap, a["keywords"])]
    gdf = gpd.GeoDataFrame({"name": a["name"].str.strip(), "iata": a["iata_code"], "icao": a["icao_code"],
                            "kind": kind, "city": a["municipality"], "web": a["home_link"], "wiki": a["wikipedia_link"],
                            "alt": alt, "code": pd.to_numeric(a["id"], errors="coerce").fillna(0).astype(int), "_minzoom": minz,
                            "_rank": np.select([kind == "international", kind == "scheduled"], [0, 1], 2)},
                           geometry=gpd.points_from_xy(lon, lat), crs=4326).reset_index(drop=True)
    gdf = pd.concat([gdf, admin_parents(gdf, args)], axis=1)

    r = pd.read_csv(fetch("ourairports_runways.csv"), dtype=str, keep_default_na=False)
    r = r[r["airport_ref"].isin(set(a["id"])) & (r["closed"] != "1")]
    c = r[["le_longitude_deg", "le_latitude_deg", "he_longitude_deg", "he_latitude_deg"]].apply(pd.to_numeric, errors="coerce")
    r, c = r[c.notna().all(axis=1)], c[c.notna().all(axis=1)]
    runways = gpd.GeoDataFrame({"name": (r["le_ident"] + "/" + r["he_ident"]).str.strip("/"), "_minzoom": 9},
                               geometry=shapely.linestrings(np.stack([c.iloc[:, [0, 1]].values, c.iloc[:, [2, 3]].values], axis=1)), crs=4326)
    EXTRA["airport"] = {"runways": runways}
    REPORT.setdefault("notes", {})["airports"] = {**pd.Series(kind).value_counts().to_dict(), "runways": len(runways)}
    return gdf


# GeoNames' German rows include large-recipient codes (Großempfänger: one code for a court, company or agency, placed at
# its address, e.g. 10863 for Berlin's courts). They are no answer to "what's the postal code here", so rows whose name
# marks an organisation are flagged and used only when no regular code is near. (The state name is no guide: GeoNames
# writes some states in English and Berlin as "Land Berlin" on regular rows too.)
ORG_ANY = re.compile(r"\b(?:gmbh|mbh|kgaa|cedex|postfach|postbus|apartado|p\.?\s?o\.?\s?box)\b", re.I)
ORG_DE = re.compile(r"\b(?:ag|kg|ohg|se|e\.\s?v)\b|gericht\b|\bamt$|finanzamt|bezirksamt|landratsamt|landesamt|bundesamt|bundesanstalt"
                    r"|ministerium|senatsverwaltung|stadtverwaltung|kreisverwaltung|agentur|versicherung|sparkasse|krankenkasse"
                    r"|bank\b|verlag\b|\baok\b|\bbkk\b|deutsche (?:post|telekom)", re.I)


def city_org_rows(names: pd.Series, district: pd.Series, lat: pd.Series, lon: pd.Series, km: float = 2.0, min_same: int = 3) -> np.ndarray:
    """Organisation codes without a telling name ("Dinea Restaurant" in Munich). In a German city every regular row
    carries the city's name ("Berlin", "München"), so a row with another name, in the same district, among at least
    `min_same` rows of one name within `km` is an organisation's code. Villages never have three same-named rows that
    close; a suburb or a neighbouring city is another district ("Landkreis München", "Kreisfreie Stadt Bochum")."""
    n = len(names)
    if n == 0:
        return np.zeros(0, dtype=bool)
    y = lat.values * 110.57
    x = lon.values * 111.32 * np.cos(np.radians(lat.values))
    tree = shapely.STRtree(shapely.points(x, y))
    i, j = tree.query(shapely.points(x, y), predicate="dwithin", distance=km)
    keep = i != j
    pairs = pd.DataFrame({"i": i[keep], "name": names.values[j[keep]], "dist": district.values[j[keep]]})
    counts = (pairs.groupby(["i", "name", "dist"]).size().rename("k").reset_index()
              .sort_values("k", ascending=False).drop_duplicates("i"))
    flag = np.zeros(n, dtype=bool)
    for r in counts[counts["k"] >= min_same].itertuples(index=False):
        own, dom = names.values[r.i], r.name
        if own != dom and district.values[r.i] == r.dist and not own.startswith((dom + " ", dom + "-", dom + ",")):
            flag[r.i] = True
    return flag


def build_postal(args):
    """Postal codes outside India (GeoNames, CC BY 4.0): points, used for "nearest postal code" when you tap.
    For Canada, the Netherlands and the UK only the first part of the code is in this file. India has PIN code areas."""
    with zipfile.ZipFile(fetch("geonames_postal.zip")) as z:
        df = pd.read_csv(z.open("allCountries.txt"), sep="\t", header=None, dtype=str, keep_default_na=False, quoting=3,
                         names=["cc", "code", "place", "a1", "a1c", "a2", "a2c", "a3", "a3c", "lat", "lon", "acc"])
    df = df[df["cc"] != "IN"]
    lat, lon = pd.to_numeric(df["lat"], errors="coerce"), pd.to_numeric(df["lon"], errors="coerce")
    ok = lat.between(-90, 90) & lon.between(-180, 180) & (df["code"].str.strip() != "")
    df, lat, lon = df[ok], lat[ok], lon[ok]
    ind = india()
    x0, y0, x1, y1 = ind.bounds
    near = lon.between(x0, x1) & lat.between(y0, y1)
    inside = pd.Series(False, index=df.index)
    inside[near] = shapely.contains_xy(ind, lon[near].values, lat[near].values)
    df, lat, lon = df[~inside], lat[~inside], lon[~inside]
    # q: how good an answer to "the postal code here" a row is. 2 = a regular code; 1 = position estimated by GeoNames
    # (accuracy 1 or 2: averaged from neighbouring codes); 0 = a code for one organisation or a PO box. The app takes
    # the nearest q 2 code, and a lower one only if no q 2 code is within 30 km.
    acc = pd.to_numeric(df["acc"], errors="coerce").fillna(0).astype(int)
    place, a1 = df["place"].str.strip(), df["a1"].str.strip()
    de = df["cc"] == "DE"
    org = place.str.contains(ORG_ANY) | (de & place.str.contains(ORG_DE))
    city = pd.Series(False, index=df.index)
    city[de] = city_org_rows(place[de], df["a3"][de].str.strip(), lat[de], lon[de])
    org |= city
    share = (df["cc"][org].value_counts() / df["cc"].value_counts()).dropna()
    for cc, f in share[share > 0.5].items():   # a rule that matches most of a country is a wrong rule
        warn(f"postal: {f:.0%} of {cc} rows flagged as single-organisation codes; check ORG_ANY / ORG_DE")
    q = np.where(org, 0, np.where(acc.isin([1, 2]), 1, 2))
    gdf = gpd.GeoDataFrame({"name": df["code"].str.strip(), "place": place, "region": a1, "cc": df["cc"], "q": q},
                           geometry=gpd.points_from_xy(lon, lat), crs=4326).reset_index(drop=True)
    REPORT.setdefault("notes", {})["postal codes"] = {
        "points": len(gdf), "countries": int(gdf["cc"].nunique()),
        "accuracy": {int(k): int(v) for k, v in acc.value_counts().sort_index().items()},
        "regular / estimated / organisation": [int((q == 2).sum()), int((q == 1).sum()), int((q == 0).sum())],
        "organisation rows by country": df["cc"][org].value_counts().head(8).to_dict(),
        "DE organisation rows found by the city rule": int(city.sum()),
        "DE state names: regular rows": a1[de & ~org].value_counts().to_dict(),
        "DE state names: organisation rows": a1[de & org].value_counts().head(12).to_dict()}
    return gdf


BUILDERS = {"country": build_country, "state": build_state, "district": build_district, "taluk": build_taluk,
            "village": build_village, "panchayat": build_panchayat, "ac": build_ac, "pc": build_pc, "pin": build_pin, "police": build_police, "ward": build_ward, "hood": build_hood,
            "sea": build_sea, "rail": build_rail, "airport": build_airport, "postal": build_postal}
CORE = {"country", "state", "district", "taluk"}


# ---------------------------------------------------------------- outputs
def stable_ids(lid: str, gdf: gpd.GeoDataFrame):
    """Feature ids used in shared links and export file names. Where the official code (LGD code, AC id,
    PIN) is a unique positive integer it is used as the id, so links keep working after a data refresh;
    the rest get ids from 2,000,000,000 upwards (row based, may change between builds)."""
    col = "name" if lid == "pin" else "code"
    fallback = pd.Series(range(2_000_000_001, 2_000_000_001 + len(gdf)), index=gdf.index)
    if col not in gdf:
        return fallback.values
    code = pd.to_numeric(gdf[col], errors="coerce")
    ok = code.notna() & (code > 0) & (code < 2_000_000_000) & ~code.duplicated(keep=False)
    if (~ok).any():
        log(f"[{lid}] {int((~ok).sum())} features without a unique official code get build-specific ids")
    return code.where(ok, fallback).astype("int64").values


def write_geojsonl(gdf: gpd.GeoDataFrame, path: Path):
    """Line-delimited GeoJSON for tippecanoe. Columns starting with _ are not written as properties, nor a code that is the
    feature's id already; _minzoom / _maxzoom become tippecanoe's per-feature zoom range."""
    props = [c for c in gdf.columns if c != "geometry" and not c.startswith("_")]
    zcols = [c for c in ("_minzoom", "_maxzoom") if c in gdf.columns]
    with open(path, "w") as f:
        for start in range(0, len(gdf), 20000):
            chunk = gdf.iloc[start:start + 20000]
            geoms = shapely.to_geojson(chunk.geometry.values)
            recs = chunk[props].to_dict("records")
            zooms = chunk[zcols].to_dict("records") if zcols else [{}] * len(chunk)
            for g, r, z in zip(geoms, recs, zooms):
                p = {k: v for k, v in r.items() if v not in ("", None) and v == v and not (k == "code" and str(v) == str(r.get("fid")))}
                tip = ',"tippecanoe":' + json.dumps({k[1:]: int(v) for k, v in z.items()}) if z else ""
                f.write('{"type":"Feature","properties":' + json.dumps(p, ensure_ascii=False, separators=(",", ":")) + tip + ',"geometry":' + g + "}\n")


def write_labels(gdf: gpd.GeoDataFrame, path: Path):
    """One point per feature (inside the polygon) so each name is labelled once, not once per tile."""
    pts = gpd.GeoDataFrame(gdf[["fid", "name"]], geometry=gdf.geometry.representative_point(), crs=4326)
    write_geojsonl(pts, path)


def tippecanoe(lid: str, src: Path, labels: Path, out: Path, extra: dict | None = None, part: str | None = None):
    L = LAYERS[lid]
    zmin, zmax = L.get("part_tiles", {}).get(part, L["tiles"])
    cmd = ["tippecanoe", "-q", "-f", "-o", str(out), f"-Z{zmin}", f"-z{zmax}",
           "-L", json.dumps({"file": str(src), "layer": lid}),
           "-L", json.dumps({"file": str(labels), "layer": f"{lid}_label"}),
           *[a for name, path in (extra or {}).items() for a in ("-L", json.dumps({"file": str(path), "layer": name}))],
           "--use-attribute-for-id=fid", "--detect-shared-borders", "--simplification=2", "-r1", "-P",  # -r1: keep every label point
           # coalescing merges features (and drops their names) when a tile is too big; overlapping sea zones must stay apart
           *(["--coalesce-densest-as-needed"] if L.get("coalesce", True) else []), *L.get("tippecanoe", [])]
    subprocess.run(cmd, check=True)


def write_shapes(lid: str, gdf: gpd.GeoDataFrame):
    out = WEB / "shapes" / lid
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    if "country" in gdf:   # districts: a file each for India's; the world's 49,000 would not fit
        gdf = gdf[gdf["country"].isna() | (gdf["country"] == "")]
    gdf = gdf[[c for c in gdf.columns if not c.startswith("_")]]
    # simplify in proportion to size: ~20 m for a ward, ~60 m for a taluk, ~150 m for a big district
    tol = pd.Series(shapely.area(gdf.geometry.values) ** 0.5 * 0.002).clip(0.0001, 0.002).values  # degrees on purpose
    simp = shapely.set_precision(shapely.simplify(gdf.geometry.values, tol, preserve_topology=True), 1e-5)
    props = [c for c in gdf.columns if c not in ("geometry",)]
    for g, r in zip(shapely.to_geojson(simp), gdf[props].to_dict("records")):
        p = {k: v for k, v in r.items() if v not in ("", None) and v == v}
        (out / f"{int(p['fid'])}.json").write_text('{"type":"Feature","properties":' + json.dumps(p, ensure_ascii=False) + ',"geometry":' + g + "}")


PARENT_KEYS = ["gp", "taluk", "district", "state", "country", "city"]


def search_rows(lid: str, gdf: gpd.GeoDataFrame, part: str | None = None):
    small = lid == "village" or LAYERS[lid].get("geom") == "point"   # a point is enough to fly to, and keeps the index small
    geo = gdf.geometry.representative_point().get_coordinates().round(4).values.tolist() if small else [area_box(g) for g in gdf.geometry.values]
    cols = gdf.columns
    extra = {"pin": "office", "ac": "pc", "airport": "city"}
    keys = [k for k in PARENT_KEYS if (k != "gp" or lid != "village") and not (lid in extra and k == extra[lid])]
    for i, r in enumerate(gdf.drop(columns="geometry").to_dict("records")):
        parents = [r[k] for k in keys if k in cols and r.get(k) and r[k] == r[k] and not (r.get("_rank") == 1 and norm(r[k]) == norm(r["name"]))]   # not NaN; abroad (_rank 1) not its own name again
        if lid in extra and r.get(extra[lid]):
            parents.insert(0, r[extra[lid]])
        if r.get("t") == "Disputed area":   # reefs and border strips that no country holds: on the map, not in the search
            continue
        row = {"n": r["name"], "l": lid, "f": int(r["fid"]), "p": ", ".join(parents)}
        row |= {"c": geo[i]} if small else geo[i]
        if part:
            row["v"] = part
        if "_rank" in r:
            row["i"] = int(r["_rank"])   # stations and airports: 0 = major, 1 = notable, 2 = other (ranks equal matches)
        yield row
        if r.get("alt"):
            for a in (str(r["alt"]).split(";") if LAYERS[lid].get("geom") == "point" else [r["alt"]]):
                if a.strip():
                    yield {**row, "n": a.strip(), "d": r["name"]}
        if r.get("local") and r["local"] == r["local"]:
            yield {**row, "n": r["local"], "d": r["name"]}


def write_search(rows_by_key: dict):
    out = WEB / "search"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    order = {lid: i for i, lid in enumerate(LAYERS)}
    for key, rows in rows_by_key.items():
        rows.sort(key=lambda r: (order[r["l"]], r["n"]))
        (out / f"{key}.json").write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")))
    log(f"search: {sum(len(v) for v in rows_by_key.values())} rows in {len(rows_by_key)} shards")


def mb(p: Path) -> float:
    return round(p.stat().st_size / 1e6, 1) if p.exists() else 0


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--villages", default=os.environ.get("VILLAGE_STATES", "ALL"), help="ALL or comma-separated state names")
    ap.add_argument("--police", default=os.environ.get("POLICE_STATES", "ALL"), help="ALL or comma-separated state names")
    ap.add_argument("--only", default="", help="comma-separated layer ids to rebuild")
    args = ap.parse_args()
    REPORT["options"] = {"villages": args.villages, "police": args.police, "only": args.only}

    only = [s for s in args.only.split(",") if s] or list(LAYERS)
    for d in (CLEAN, WEB / "tiles"):
        d.mkdir(parents=True, exist_ok=True)

    # existing search rows for layers we don't rebuild (so --only keeps the index complete)
    rows_by_key = defaultdict(list)
    kept = CLEAN / "search_rows.jsonl"
    old_rows = [json.loads(l) for l in open(kept)] if kept.exists() and args.only else []
    for r in old_rows:
        if r["l"] not in only and r["l"] in LAYERS:
            rows_by_key[r.get("k") or shard_key(r["n"])].append(r)

    # panchayats are merged from the villages, so they come right after them
    todo = [l for lid in LAYERS if lid != "panchayat" for l in ([lid, "panchayat"] if lid == "village" and "panchayat" in LAYERS else [lid])]
    if "panchayat" not in only:
        BUILT["no_panchayat"] = True
    for lid in todo:
        if lid not in only:
            continue
        t0 = time.time()
        try:
            gdf = BUILDERS[lid](args)
            gdf = gdf[gdf["name"].astype(str).str.len() > 0].reset_index(drop=True)
            gdf.insert(0, "fid", stable_ids(lid, gdf))
            if lid in ("country", "state", "district"):
                BUILT[lid] = gdf
            for old in (WEB / "tiles").glob(f"{lid}.pmtiles"):
                old.unlink()
            for old in (WEB / "tiles").glob(f"{lid}--*.pmtiles"):
                old.unlink()
            groups = [(p, g.drop(columns="_part")) for p, g in gdf.groupby("_part")] if "_part" in gdf else [(None, gdf)]
            sizes = {}
            for part, sub in groups:
                key = f"{lid}--{part}" if part else lid
                src, lab = CLEAN / f"{key}.geojsonl", CLEAN / f"{key}_label.geojsonl"
                nolabel = sub.pop("_nolabel").values if "_nolabel" in sub else None
                if LAYERS[lid].get("geom") == "point":   # points label themselves: no separate label layer
                    nolabel = np.ones(len(sub), dtype=bool)
                write_geojsonl(sub.drop(columns=[c for c in LAYERS[lid].get("search_only", []) if c in sub]), src)
                write_labels(sub if nolabel is None else sub[~nolabel], lab)
                extra = {}
                for name, eg in EXTRA.get(lid, {}).items():
                    extra[name] = CLEAN / f"{key}__{name}.geojsonl"
                    write_geojsonl(eg, extra[name])
                tippecanoe(lid, src, lab, WEB / "tiles" / f"{key}.pmtiles", extra, part)
                sizes[key] = mb(WEB / "tiles" / f"{key}.pmtiles")
                if sizes[key] > 95:
                    raise RuntimeError(f"{key}.pmtiles is {sizes[key]} MB, over GitHub Pages' ~100 MB file limit")
                if sum(sizes.values()) > LAYERS[lid].get("max_mb", 1e9):   # before its search rows are added
                    raise RuntimeError(f"{sum(sizes.values()):.0f} MB, over its limit of {LAYERS[lid]['max_mb']} MB")
                if LAYERS[lid].get("search"):
                    for row in search_rows(lid, sub, part):
                        k = shard_key(row["n"])
                        if k:
                            rows_by_key[k].append(row)
            if LAYERS[lid].get("export"):
                write_shapes(lid, gdf)
            REPORT["layers"][lid] = {"features": len(gdf), "pmtiles_mb": round(sum(sizes.values()), 1),
                                     "files": sizes if len(sizes) > 1 else None,
                                     "seconds": round(time.time() - t0), "columns": [c for c in gdf.columns if c != "geometry" and not c.startswith("_")]}
            log(f"[{lid}] {len(gdf)} features, {REPORT['layers'][lid]['pmtiles_mb']} MB tiles, {time.time() - t0:.0f}s")
            del gdf
        except Exception as e:
            REPORT["layers"][lid] = {"error": f"{type(e).__name__}: {e}"}
            if lid in CORE:
                write_report()
                raise
            for f in [*(WEB / "tiles").glob(f"{lid}.pmtiles"), *(WEB / "tiles").glob(f"{lid}--*.pmtiles")]:
                f.unlink()   # never publish a half-built or oversized layer
            warn(f"[{lid}] skipped: {type(e).__name__}: {e}")

    with open(kept, "w") as f:
        for k, rows in rows_by_key.items():
            for r in rows:
                f.write(json.dumps({**r, "k": k}, ensure_ascii=False) + "\n")
    write_search({k: [{kk: vv for kk, vv in r.items() if kk != "k"} for r in rows] for k, rows in rows_by_key.items()})
    shutil.copy(ROOT / "config" / "layers.json", WEB / "layers.json")
    write_report()


def write_report():
    REPORT["finished"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    stems = sorted(p.stem for p in (WEB / "tiles").glob("*.pmtiles"))
    present = sorted({s.split("--")[0] for s in stems})
    parts = {lid: sorted(s.split("--", 1)[1] for s in stems if s.startswith(lid + "--")) for lid in present}
    REPORT["present"] = stems
    counts = json.loads((WEB / "build.json").read_text()).get("counts", {}) if (WEB / "build.json").exists() else {}
    counts.update({k: v["features"] for k, v in REPORT["layers"].items() if "features" in v})   # 0 too: the app checks rail stations
    (WEB / "build.json").write_text(json.dumps({"built": REPORT["finished"], "layers": present,
                                                "parts": {k: v for k, v in parts.items() if v},
                                                "counts": counts}, indent=1))
    lines = [f"# Build report", f"started {REPORT['started']} · finished {REPORT['finished']}", "",
             f"options: `{json.dumps(REPORT.get('options', {}))}`", "", "| layer | features | tiles MB | seconds | notes |", "|---|---|---|---|---|"]
    for lid, r in REPORT["layers"].items():
        lines.append(f"| {lid} | {r.get('features', '')} | {r.get('pmtiles_mb', '')} | {r.get('seconds', '')} | {r.get('error', ', '.join(r.get('columns', [])))} |")
        if r.get("files"):
            lines.append(f"| ↳ files | | {json.dumps(r['files'])} | | |")
    site = sum(f.stat().st_size for d in ("tiles", "search", "shapes") if (WEB / d).exists() for f in (WEB / d).rglob("*") if f.is_file())
    lines += ["", f"site data: {site / 1e6:.0f} MB (GitHub Pages allows about 1,000 MB)"]
    if site > 950e6:
        lines += ["", "**Over 950 MB: drop or shrink a layer before the next deploy.**"]
    for k, v in REPORT.get("notes", {}).items():
        lines += ["", f"{k}: `{json.dumps(v, ensure_ascii=False)}`"]
    if REPORT.get("police_name_columns"):
        lines += ["", "police name columns: `" + json.dumps(REPORT["police_name_columns"]) + "`"]
    if REPORT["warnings"]:
        lines += ["", "## Warnings", *[f"- {w}" for w in REPORT["warnings"]]]
    (ROOT / "build").mkdir(exist_ok=True)
    (ROOT / "build" / "report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
