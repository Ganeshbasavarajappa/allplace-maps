"""Synthetic stand-ins for the sources of pipeline/world.py, in their real formats and with their real column names, so that it runs
offline: Overture towns, the Census Bureau's folders and zip files, ArcGIS answers, GeoJSON, OpenStreetMap relations.

usage: python tests/make_world_sample.py build/raw
       WORLD_SAMPLE=1 OVERTURE_RELEASE=2026-12-16.0 python pipeline/world.py build && python pipeline/world.py merge
Towns: Kyoto and Uji (Japan), Köln with Deutz inside it, Berlin, Springfield (in two states), Kathmandu, and one that claims ground inside India."""
import json, shutil, sys, tempfile, zipfile
from datetime import datetime
from pathlib import Path
import brotli
import geopandas as gpd
import pandas as pd
import shapely
import shapely.affinity

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import seats
import world

raw = Path(sys.argv[1]); raw.mkdir(parents=True, exist_ok=True)
REL = "2026-12-16.0"
box = shapely.box


def put(name, obj):
    (raw / name).write_text(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def features(rows):   # [(properties, geometry)]
    return {"type": "FeatureCollection", "features": [{"type": "Feature", "properties": p, "geometry": shapely.geometry.mapping(g)} for p, g in rows]}


def arcgis(name, rows, oid="OBJECTID", page=100):
    put(f"{name}_about.json", {"objectIdField": oid, "fields": [{"name": k, "type": "esriFieldTypeString"} for k in rows[0][0]] + [{"name": oid, "type": "esriFieldTypeOID"}]})
    put(f"{name}_count.json", {"count": len(rows)})
    for at in range(0, len(rows), page):
        put(f"{name}_{at}.geojson", features([({**p, oid: at + i + 1}, g) for i, (p, g) in enumerate(rows[at:at + page])]))


def shp(name, rows, crs=4326, folder="", stem="areas"):
    with tempfile.TemporaryDirectory() as t:
        gpd.GeoDataFrame([p for p, _ in rows], geometry=[g for _, g in rows], crs=4326).to_crs(crs).to_file(f"{t}/{stem}.shp")
        with zipfile.ZipFile(raw / name, "w") as z:
            for f in Path(t).iterdir():
                z.write(f, folder + f.name)


# ---- Overture: states and counties (pipeline/build.py world_units), towns
# regions: only one in Japan, Germany and the USA, so their states stay Natural Earth's; all of them in Nepal (today's provinces, here as
# strips from west to east) and in the United Kingdom (its four nations, where Natural Earth has 232 boroughs and counties)
U = [("u1", "region", "JP", "JP-26", "京都府", "Kyoto Prefecture", "Q120730", None, box(135.0, 34.7, 136.0, 35.7)), ("u2", "region", "DE", "DE-NW", "Nordrhein-Westfalen", "North Rhine-Westphalia", "Q1198", "state", box(5.9, 50.3, 9.5, 52.5)),
     ("u3", "region", "US", "US-IL", "Illinois", "Illinois", "Q1204", "state", box(-91, 37, -87, 42)), ("u5", "county", "DE", "DE-BE", "Berlin", None, "Q64", None, box(13.15, 52.37, 13.70, 52.64)),   # about Berlin's size and place: recognised as the district of that name
     ("u6", "region", "FR", "FR-GUA", "Guadeloupe", "Guadeloupe", "Q17012", "region", box(-61.9, 15.8, -61.0, 16.6))]
ne = gpd.read_file(raw / "ne_admin1.geojson")
nepal = ne[ne["adm0_a3"] == "NPL"].geometry.union_all()
for i, (nm, en, wd) in enumerate((("सुदूरपश्चिम प्रदेश", "Sudurpashchim Province", "Q28173807"), ("कर्णाली प्रदेश", "Karnali Province", "Q28173806"), ("लुम्बिनी प्रदेश", "Lumbini Province", "Q28173805"), ("गण्डकी प्रदेश", "Gandaki Province", "Q28173804"),
                                  ("बागमती प्रदेश", "Bagmati Province", "Q28173803"), ("मधेश प्रदेश", "Madhesh Province", "Q28173801"), ("कोशी प्रदेश", "Koshi Province", "Q28173799"))):
    edge = [80.0, 81.3, 82.4, 83.4, 84.6, 86.0, 86.8, 88.3]
    U.append((f"np{i}", "region", "NP", f"NP-P{7 - i}", nm, en, wd, "province", nepal.intersection(box(edge[i], 26, edge[i + 1], 31))))
for code, nm, wd in (("ENG", "England", "Q21"), ("SCT", "Scotland", "Q22"), ("WLS", "Wales", "Q25"), ("NIR", "Northern Ireland", "Q26")):
    U.append((f"gb{code}", "region", "GB", f"GB-{code}", nm, nm, wd, "country", ne[(ne["adm0_a3"] == "GBR") & (ne["geonunit"] == nm)].geometry.union_all()))
pd.DataFrame([(*u[:8], shapely.to_wkb(u[8])) for u in U], columns=["id", "subtype", "country", "region", "name", "en", "wd", "kind", "wkb"]).to_parquet(raw / f"overture_units_{REL}.parquet")
T = [("t1", "locality", "JP", "JP-26", "京都市", "Kyoto", "Q34600", 1463723, "city", "city", box(135.6, 34.9, 135.9, 35.3)), ("t2", "locality", "JP", "JP-26", "宇治市", "Uji", "Q200935", 179630, "city", None, box(135.75, 34.8, 135.9, 34.9)),
     ("t3", "locality", "DE", "DE-NW", "Köln", "Cologne", "Q365", 1084831, "city", "city", box(6.77, 50.83, 7.16, 51.08)), ("t4", "localadmin", "DE", "DE-NW", "Deutz", None, "Q163026", 0, None, "municipality", box(6.96, 50.92, 7.00, 50.95)),
     ("t5", "locality", "DE", "DE-BE", "Berlin", "Berlin", "Q64", 3769495, "city", "city", box(13.09, 52.34, 13.76, 52.68)), ("t6", "locality", "US", "US-IL", "Springfield", None, "Q28515", 114394, "city", "city", box(-89.77, 39.67, -89.55, 39.88)),
     ("t7", "locality", "US", "US-MO", "Springfield", None, "Q135615", 169176, "city", "city", box(-93.41, 37.08, -93.18, 37.28)), ("t8", "locality", "NP", "NP-P3", "काठमाडौँ", "Kathmandu", "Q3037", 845767, "city", "metropolitan city", box(85.27, 27.66, 85.38, 27.75)),
     ("t9", "localadmin", "PK", None, "Claimed Town", None, None, 5000, None, None, box(75.0, 35.0, 75.3, 35.2)), ("t11", "county", "DE", "DE-NW", "Rheinkreis", None, "Q999", 0, None, "rural district", box(6.5, 50.6, 7.4, 51.2)), ("u5", "county", "DE", "DE-BE", "Berlin", None, "Q64", 0, None, None, box(13.15, 52.37, 13.70, 52.64)),
     ("t13", "locality", "MY", "MY-14", "Brickfields", None, None, 0, None, "locality", box(101.67, 3.07, 101.69, 3.09)), ("t14", "county", "MY", "MY-14", "Seputeh", None, None, 0, None, None, box(101.65, 3.05, 101.71, 3.11)),   # Kuala Lumpur's district is the whole state
     ("t15", "locality", "IT", "IT-25", "Lacchiarella", None, "Q42422", 9178, "town", None, box(9.17, 45.30, 9.22, 45.35)), ("t18", "localadmin", "IT", "IT-25", "Lacchiarella", None, None, 0, None, None, box(9.15, 45.28, 9.25, 45.37)),
     ("t16", "localadmin", "KR", "KR-11", "중구", "Jung-gu", "Q50412", 0, None, "district", box(126.960, 37.553, 127.020, 37.5785)),   # most of it lies where the district layer puts its neighbour: it isn't recognised as that layer's Jung-gu
     ("t22", "locality", "ID", "ID-JB", "Bogor", None, "Q10473", 1000000, "city", "city", box(106.74, -6.68, 106.85, -6.51)), ("t23", "locality", "RW", "RW-01", "Kigali", None, "Q3859", 1132686, "city", "city", box(29.96, -2.08, 30.28, -1.78)),
     ("t24", "locality", "IT", "IT-62", "Roma", "Rome", "Q220", 2748109, "city", "city", box(12.35, 41.80, 12.62, 41.98)),   # with the Vatican in it, as a simplified outline may have
     ("t25", "locality", "GH", "GH-TV", "Aflao", None, "Q396863", 96550, "city", "city", box(1.17, 6.10, 1.199, 6.14)),
     ("t21", "locality", "RU", "RU-MOW", "Москва", "Moscow", "Q649", 12700000, "megacity", "city", box(37.0, 55.45, 37.95, 55.95)),
     ("t19", "locality", "US", "US-NY", "New York", None, "Q60", 8804190, "megacity", "city", box(-74.05, 40.68, -73.90, 40.82)), ("t20", "localadmin", "US", "US-NY", "Manhattan", None, "Q11299", 1694251, None, "borough", box(-74.02, 40.70, -73.93, 40.80)),
     ("t17", "locality", "KR", "KR-11", "명동", "Myeong-dong", None, 0, None, "locality", box(126.97, 37.56, 126.99, 37.568)),
     ("t12", "locality", "US", "US-IL", "Capital Township", None, None, 0, None, "locality", box(-89.70, 39.75, -89.60, 39.85)),
     ("t10", "locality", "FR", "FR-IDF", "Paris", "Paris", "Q90", 2133111, "city", "commune", box(2.22, 48.81, 2.47, 48.91))]
d = pd.DataFrame([(*t[:10], shapely.to_wkb(t[10])) for t in T], columns=["id", "subtype", "country", "region", "name", "en", "wd", "pop", "size", "kind", "wkb"])
out = raw / f"towns_{REL}"
shutil.rmtree(out, ignore_errors=True)
for cc, g in d.groupby("country"):
    (out / f"country={cc}").mkdir(parents=True)
    g.drop(columns="country").to_parquet(out / f"country={cc}" / "data_0.parquet")
pd.DataFrame({"wkb": [shapely.to_wkb(box(174.0, -37.5, 175.5, -36.0))]}).to_parquet(raw / f"overture_land_nz_{REL}.parquet")

# ---- US Census Bureau
IL, MO = box(-91, 37, -87.5, 42.5), box(-95.7, 36, -90, 40.6)
shp("cb_us_state.zip", [({"STATEFP": "17", "STUSPS": "IL", "NAME": "Illinois"}, IL), ({"STATEFP": "29", "STUSPS": "MO", "NAME": "Missouri"}, MO.difference(IL))], 4269)
put("tiger.html", "".join(f'<a href="TIGER{y}/">TIGER{y}/</a>' for y in (2024, 2025, 2026)) + '<a href="TIGER2020PL/">x</a>')
for folder, tag, rows in (("CD", "cd120", [({"CD120FP": "13", "NAMELSAD": "Congressional District 13", "GEOID": "1713"}, box(-91, 38, -87, 40)), ({"CD120FP": "ZZ", "NAMELSAD": "Undefined", "GEOID": "17ZZ"}, box(-87.2, 41, -86.8, 42))]),
                          ("SLDL", "sldl", [({"SLDLST": "095", "NAMELSAD": "State House District 95", "GEOID": "17095"}, box(-90, 39, -89, 40))]),
                          ("UNSD", "unsd", [({"UNSDLEA": "37740", "NAME": "Springfield School District 186", "GEOID": "1737740"}, box(-89.75, 39.7, -89.55, 39.9)), ({"UNSDLEA": "99997", "NAME": "School District Not Defined", "GEOID": "1799997"}, box(-88, 41, -87.6, 41.2))]),
                          ("ELSD", "elsd", [({"ELSDLEA": "09930", "NAME": "Chatham Elementary District", "GEOID": "1709930"}, box(-89.9, 39.6, -89.76, 39.69))]), ("SCSD", "scsd", [({"SCSDLEA": "09940", "NAME": "Chatham High School District", "GEOID": "1709940"}, box(-89.95, 39.55, -89.76, 39.69))]),
                          ("SLDU", "sldu", [({"SLDUST": "048", "NAMELSAD": "State Senate District 48", "GEOID": "17048"}, box(-91, 39, -89, 40.5))])):
    put(f"tiger_2026_{folder}.html", "".join(f'<tr><td><a href="tl_2026_{f:02d}_{tag}.zip">tl_2026_{f:02d}_{tag}.zip</a></td></tr>' for f in range(1, 57)))
    for f in (17, 29):   # the same districts in both states: each is cut to its own state
        shp(f"tl_2026_{f}_{tag}.zip", [({"STATEFP": f"{f}", **p, "GEOID": p["GEOID"].replace("17", f"{f}", 1), "GEOIDFQ": "x" + p["GEOID"]}, g if f == 17 else shapely.affinity.translate(g, -3)) for p, g in rows], 4269)
shp("cb_zcta.zip", [({"ZCTA5CE20": "62701"}, box(-89.66, 39.79, -89.64, 39.81)), ({"ZCTA5CE20": "10001"}, box(-74.01, 40.74, -73.98, 40.76))], 4269)

# ---- other countries
arcgis("uk_pcon", [({"PCON24CD": "E14001290", "PCON24NM": "Holborn and St Pancras", "PCON24NMW": " "}, box(-0.17, 51.51, -0.11, 51.57)), ({"PCON24CD": "W07000112", "PCON24NM": "Ynys Môn", "PCON24NMW": "Ynys Môn"}, box(-4.7, 53.1, -4.0, 53.45))], "FID")
arcgis("uk_ward", [({"WD26CD": "E05013662", "WD26NM": "King's Cross", "WD26NMW": " ", "LAD26CD": "E09000007", "LAD26NM": "Camden"}, box(-0.135, 51.525, -0.11, 51.54)),
                   ({"WD26CD": "S13002920", "WD26NM": "City Centre", "WD26NMW": " ", "LAD26CD": "S12000036", "LAD26NM": "City of Edinburgh"}, box(-3.22, 55.94, -3.16, 55.97))], "FID", 250)
arcgis("uk_police", [({"PFA23CD": "E23000001", "PFA23NM": "Metropolitan Police"}, box(-0.51, 51.28, 0.33, 51.69)), ({"PFA23CD": "E23000002", "PFA23NM": "Cumbria"}, box(-3.6, 54.1, -2.2, 55.1))], "FID", 10)
shp("ca_fed.zip", [({"FED_NUM": 35075, "ED_NAMEE": "Ottawa Centre", "ED_NAMEF": "Ottawa-Centre"}, box(-75.75, 45.36, -75.66, 45.43))], 3347, "FED_CA_2023_EN/")
arcgis("ca_fsa", [({"CFSAUID": "K1P", "PRUID": "35", "PRNAME": "Ontario"}, box(-75.71, 45.41, -75.69, 45.43))], page=50)
arcgis("nz_ged", [({"GED2025_V1_00": "001", "GED2025_V1_00_NAME": "Auckland Central", "LAND_AREA_SQ_KM": 488.1}, box(174.7, -36.9, 176.2, -36.0))], page=8)
arcgis("ie_dail", [({"ENG_NAME_VALUE": n, "GLE_NAME_VALUE": g}, b) for n, g, b in (("MAYO (5)", "MAIGH EO (5)", box(-10, 53.6, -8.9, 54.3)), ("MAYO (5)", "MAIGH EO (5)", box(-10.2, 53.95, -10.05, 54.0)), ("Dublin Central (4)", "Baile Átha Cliath Láir (4)", box(-6.29, 53.34, -6.23, 53.37)))], "ESRI_OID", 20)
shp("de_wkr.zip", [({"WKR_NR": 92, "WKR_NAME": "Köln I", "LAND_NR": "05", "LAND_NAME": "Nordrhein-Westfalen"}, box(6.9, 50.85, 7.16, 51.0))])
put("fr_circo.geojson", features([({"codeDepartement": "75", "nomDepartement": "Paris", "codeCirconscription": "7501", "nomCirconscription": "1ère circonscription"}, box(2.28, 48.85, 2.34, 48.89))]))
put("my_parlimen.geojson", features([({"state": "W.P. Kuala Lumpur", "parlimen": "P.120 Bukit Bintang", "code_state": 14, "code_parlimen": "P.120"}, box(101.69, 3.13, 101.73, 3.16))]))
put("kr_sgg.geojson", features([({"SGG_Code": 2110101, "SIDO_SGG": "서울 종로", "SIDO": "서울", "SGG": "종로"}, box(126.95, 37.57, 127.02, 37.63))]))
put("jp_districts.geojson", features([({"prefectureCode": "26", "districtNumber": "1", "name": "京都1区"}, box(135.70, 34.95, 135.80, 35.12)), ({"prefectureCode": "1", "districtNumber": "12", "name": "北海道12区"}, box(142, 43.5, 145, 45.5))]))
# Kenya's sub-counties, Indonesia's regencies (all names, as squares in rows; those of Jakarta in their place), Bangkok's first six constituencies
adm = lambda rows: features([({"shapeName": n, "shapeGroup": "", "shapeType": "ADM2"}, g) for n, g in rows])
put("gb_KEN_ADM1.geojson", adm([("Nairobi", box(36.65, -1.45, 37.1, -1.16))]))
put("gb_KEN_ADM2.geojson", adm([("Kilimani", box(36.76, -1.32, 36.81, -1.27)), ("Westlands", box(36.76, -1.27, 36.81, -1.2)), ("Kabete", box(36.68, -1.27, 36.76, -1.2))]))
units = [u.strip() for x in seats.INDONESIA.strip().splitlines() for u in x.split(": ")[1].split(",")]
jakarta = {"Kota Jakarta Pusat": box(106.79, -6.22, 106.88, -6.14), "Kota Jakarta Selatan": box(106.74, -6.37, 106.88, -6.22), "Kota Jakarta Timur": box(106.88, -6.37, 106.98, -6.16)}
put("gb_IDN_ADM2.geojson", adm([(u, jakarta.get(u) or box(96 + i % 40, -10 + i // 40, 96.1 + i % 40, -9.9 + i // 40)) for i, u in enumerate(units)] + [("Danau", box(99.5, 2.5, 99.6, 2.6))]))
# Nigeria: each state a box with its areas as small squares in it; Lagos and its Surulere in their place
ng = {s: [u for one in rest.split("; ") for u in one.split("=")[-1].split("+")] for s, rest in (x.split(": ") for x in seats.NIGERIA.strip().splitlines())}
at = {s: (3.0, 6.3) if s == "Lagos" else (30 + 2 * (i % 8), 10 + 2 * (i // 8)) for i, s in enumerate(ng)}
put("gb_NGA_ADM1.geojson", adm([(s.replace("Federal Capital", "Abuja Federal Capital"), box(x, y, x + 1.5, y + 1.5)) for s, (x, y) in at.items()]))
put("gb_NGA_ADM2.geojson", adm([(u, box(3.33, 6.48, 3.37, 6.52) if (s, u) == ("Lagos", "Surulere") else box(at[s][0] + 0.1 * (i % 9), at[s][1] + 0.4 + 0.1 * (i // 9), at[s][0] + 0.1 * (i % 9) + 0.08, at[s][1] + 0.48 + 0.1 * (i // 9))) for s, us in ng.items() for i, u in enumerate(us)]))
gpd.GeoDataFrame({"P_name": ["กรุงเทพมหานคร"] * 6, "CONS_no": range(1, 7)}, geometry=[box(100.48 + i * 0.03, 13.72, 100.51 + i * 0.03, 13.78) for i in range(6)], crs=4326).to_file(raw / "th_2569.shp", encoding="utf-8")
put("uk_postcodes.geojson", features([({"district": "WC1", "area": "WC", "area_name": "London West Central", "places": "Bloomsbury; King's Cross"}, box(-0.135, 51.515, -0.11, 51.535))]))
put("abs.json", {"folders": ["ASGS2016", "ASGS2021", "ASGS2025", "Census2021"]})
put("abs_ASGS2025.json", {"services": [{"name": "ASGS2025/LGA", "type": "MapServer"}]})
put("abs_ASGS2021.json", {"services": [{"name": "ASGS2021/SED", "type": "MapServer"}, {"name": "ASGS2021/CED", "type": "MapServer"}, {"name": "ASGS2021/POA", "type": "MapServer"}]})
arcgis("au_SED_ASGS2021", [({"sed_code_2021": "10001", "sed_name_2021": "Sydney", "state_name_2021": "New South Wales"}, box(151.18, -33.90, 151.23, -33.86)), ({"sed_code_2021": "19494", "sed_name_2021": "No usual address (NSW)", "state_name_2021": "New South Wales"}, box(151.3, -33.9, 151.31, -33.89))], "objectid", 25)
arcgis("au_POA_ASGS2021", [({"poa_code_2021": "2000", "poa_name_2021": "2000"}, box(151.20, -33.88, 151.22, -33.855)), ({"poa_code_2021": "9797", "poa_name_2021": "9797"}, box(151.3, -33.9, 151.31, -33.89))], "objectid", 50)
arcgis("za_ward", [({"Province": "Western Cape", "MUNICNAME": "City of Cape Town", "WardID": "19100077", "WardNo": 77}, box(18.40, -33.95, 18.43, -33.92))], "FID", 250)
put("nl_pc4_0.geojson", features([({"postcode": 1012}, box(4.885, 52.367, 4.905, 52.380))]))
put("nl_pc4_1.geojson", features([]))
arcgis("au_CED_ASGS2021", [({"ced_code_2021": "101", "ced_name_2021": "Sydney", "state_name_2021": "New South Wales"}, box(151.17, -33.93, 151.24, -33.85)), ({"ced_code_2021": "197", "ced_name_2021": "Migratory - Offshore - Shipping (NSW)", "state_name_2021": "New South Wales"}, box(151.3, -33.9, 151.31, -33.89))], "objectid", 10)
# postcode areas of seven more countries: two collections in one .zip, a database in a .zip, files by province or state (one with numbers that lost their zeros), shapefiles, collections inside an object
with zipfile.ZipFile(raw / "fr_cp.zip", "w") as z:
    z.writestr("geojson/code_postal_fr.geojson", json.dumps(features([({"code_postal": "84220", "lib_acheminement": "GORDES", "population": 9120.4}, box(5.15, 43.87, 5.25, 43.95)), ({"code_postal": "1000", "lib_acheminement": "BOURG EN BRESSE", "population": 41000}, box(5.2, 46.18, 5.28, 46.23))])))
    z.writestr("geojson/departement_fr.geojson", json.dumps(features([({"dep": "84"}, box(4.6, 43.6, 5.8, 44.5))])))
with tempfile.TemporaryDirectory() as t:
    it = [({"postcode": "20121", "country": "IT", "postcode_label": "Milano - Brera", "population": 13250.2}, box(9.18, 45.46, 9.20, 45.48)), ({"postcode": "00120", "country": "VA", "postcode_label": "Città del Vaticano", "population": 764}, box(12.4457, 41.9002, 12.4584, 41.9075)),
          ({"postcode": "47890", "country": "SM", "postcode_label": "San Marino", "population": 4100}, box(12.43, 43.92, 12.46, 43.95))]
    gpd.GeoDataFrame([p for p, _ in it], geometry=[g for _, g in it], crs=4326).to_file(f"{t}/cap.gpkg", layer="cap_italy")
    with zipfile.ZipFile(raw / "it_cap.zip", "w") as z:
        z.write(f"{t}/cap.gpkg", "cap-postalcode-italy-2026/cap-postalcode-italy-2026.gpkg")
(raw / "it_cap.gpkg").unlink(missing_ok=True)
for i, n in enumerate(world.ES_PROVINCES, 1):
    put(f"es_cp_{n}.geojson", features([({"ID_CP": 1.0, "COD_POSTAL": "28013" if n == "MADRID" else f"{i:02d}901", "CODIGO_INE": 28079}, box(-3.715, 40.413, -3.700, 40.425) if n == "MADRID" else box(-9 + i / 9, 38, -8.95 + i / 9, 38.05))]))
for i, n in enumerate(world.MX_STATES, 1):
    put(f"mx_cp_{i:02d}.geojson", features([({"d_codigo": "06060" if n == "Cdmx" else 1000 * i + 20}, box(-99.14, 19.425, -99.125, 19.44) if n == "Cdmx" else box(-108 + i / 9, 22, -107.95 + i / 9, 22.05))]))
with tempfile.TemporaryDirectory() as t:
    for stem, rows in (("AMTOVZ_LOCALITY", [({"NAME": "Zürich", "STATUS": "real"}, box(8.50, 47.33, 8.60, 47.42)), ({"NAME": "Vaduz", "STATUS": "real"}, box(9.50, 47.12, 9.54, 47.16))]),
                       ("AMTOVZ_ZIP", [({"ZIP4": 8001, "ZIPZ": 0}, box(8.53, 47.365, 8.55, 47.38)), ({"ZIP4": 8001, "ZIPZ": 1}, box(8.55, 47.365, 8.56, 47.38)), ({"ZIP4": 9490, "ZIPZ": 0}, box(9.50, 47.12, 9.54, 47.16))])):
        gpd.GeoDataFrame([p for p, _ in rows], geometry=[g for _, g in rows], crs=4326).to_crs(2056).to_file(f"{t}/{stem}.shp")
    with zipfile.ZipFile(raw / "ch_plz.zip", "w") as z:
        for f in Path(t).iterdir():
            z.write(f, "AMTOVZ_SHP_LV95/" + f.name)
with zipfile.ZipFile(raw / "no_post.zip", "w") as z:
    z.writestr("Basisdata_0000_Norge_4258_Postnummeromrader_GeoJSON.geojson", json.dumps({"Postnummerområde": features([({"Postnummer": "0150", "Poststed": "OSLO", "kommunenummer": "0301"}, box(10.73, 59.905, 10.76, 59.92))]),
                                                                                       "PostnummerområdeGrense": features([({"objtype": "PostnummerområdeGrense"}, shapely.geometry.LineString([(10.73, 59.9), (10.76, 59.92)]))])}))
put(f"fi_post_{datetime.now().year}.geojson", features([({"posti_alue": "00100", "nimi": "Helsinki keskusta - Etu-Töölö", "kunta": "091"}, box(24.90, 60.165, 24.945, 60.18))]))
ring = lambda x0, y0, x1, y1: [{"lat": y, "lon": x} for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0))]
put("osm_political.json", {"elements": [
    {"type": "relation", "id": 1, "tags": {"name": "Tanjong Pagar GRC", "political_division": "SG:GRC"}, "members": [{"type": "way", "role": "outer", "geometry": ring(103.80, 1.26, 103.86, 1.31)[:3]},
     {"type": "way", "role": "outer", "geometry": ring(103.80, 1.26, 103.86, 1.31)[2:]}, {"type": "way", "role": "inner", "geometry": ring(103.82, 1.28, 103.84, 1.30)}]},
    {"type": "relation", "id": 2, "tags": {"name": "Radin Mas SMC", "political_division": "SG:SMC"}, "members": [{"type": "way", "role": "outer", "geometry": ring(103.82, 1.28, 103.84, 1.30)}]},
    {"type": "relation", "id": 3, "tags": {"name": "Okręg wyborczy nr 19", "political_division": "PL:sejm"}, "members": [{"type": "way", "role": "outer", "geometry": ring(20.85, 52.1, 21.27, 52.37)}]}]})
(raw / "de_plz.geojson").unlink(missing_ok=True)
(raw / "de_plz.geojson.br").write_bytes(brotli.compress(json.dumps(features([({"plz": "50679", "note": "50679 Köln"}, box(6.95, 50.92, 6.99, 50.95)), ({"plz": "01067", "note": "01067 Dresden"}, box(13.70, 51.05, 13.74, 51.07))])).encode()))
print("ok")
