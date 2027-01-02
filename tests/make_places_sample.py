"""Synthetic stand-ins for the sources this workspace can't download (Overture stations, neighbourhoods and names,
GeoNames postal codes), in their real formats, so `pipeline/build.py --only rail,airport,postal,hood` runs offline.
usage: python tests/make_places_sample.py build/raw"""
import io, json, sys, zipfile
from pathlib import Path
import pandas as pd
import shapely

raw = Path(sys.argv[1]); raw.mkdir(parents=True, exist_ok=True)
S = [  # name, class, wikidata, tags, lon, lat
    ("KSR Bengaluru City Junction", "railway_station", "Q3595543", {"railway:ref": "SBC", "operator": "South Western Railway",
                                                                     "old_name": "Bangalore City Junction", "alt_name": "KSR Bengaluru;Bengaluru City"}, 77.5695, 12.9781),
    ("Bengaluru Cantonment", "railway_station", "Q4885129", {"railway:ref": "BNC"}, 77.5980, 12.9936),
    ("Yesvantpur Junction", "railway_station", "Q8053253", {"railway:ref": "YPR"}, 77.5503, 13.0237),
    ("Hebbal", "railway_station", None, {"railway:ref": "HEB"}, 77.5920, 13.0386),
    ("Chikkabanavara", "railway_halt", None, {"railway:ref": "BAW"}, 77.4920, 13.0790),
    ("Majestic", "subway_station", "Q24909066", {"operator": "BMRCL"}, 77.5713, 12.9757),
    ("Nandi Halt", "railway_halt", None, {}, 77.7010, 13.3380),
    ("Berlin Hauptbahnhof", "railway_station", "Q1097", {"operator": "DB InfraGO"}, 13.3694, 52.5251),
    # codes shared with other places: search must rank the airport / the nearer station first
    ("Balganur", "railway_station", None, {"railway:ref": "BLR"}, 75.5300, 15.3600),
    ("Saint-Brieuc", "railway_station", "Q2091290", {"railway:ref": "SBC"}, -2.7652, 48.5075),
    ("Hebertshausen", "railway_station", None, {"railway:ref": "HEB"}, 11.4620, 48.2900),
    ("東京", "railway_station", "Q801124", {"name:en": "Tokyo"}, 139.7671, 35.6812),   # found by its English name
    (None, "railway_station", None, {}, 77.60, 13.00),   # unnamed: dropped
]
pd.DataFrame([{"id": f"o{i}", "name": n, "class": c, "wikidata": w, "tags": json.dumps(t), "lon": x, "lat": y}
              for i, (n, c, w, t, x, y) in enumerate(S)]).to_parquet(raw / "overture_stations_2026-12-16.0.parquet")
# local-language names of places in India: subtype, class, OpenStreetMap name, names by language, lon, lat
N = [("county", None, "Kolar", {"kn": "ಕೋಲಾರ ಜಿಲ್ಲೆ", "en": "Kolar district"}, 78.13, 13.14, "Q1364354"), ("region", None, "Karnataka", {"kn": "ಕರ್ನಾಟಕ", "en": "Karnataka"}, 76.17, 14.52, "Q1185"),
     ("locality", "town", "Kolar", {"kn": "ಕೋಲಾರ", "ta": "கோலார்"}, 78.1326, 13.1367, "Q1023173"), ("locality", "village", "Nowhere Like It", None, 78.10, 13.10, "Q999999999"),   # a name that fits no area
     ("locality", "village", "Nallur", {"kn": "ನಲ್ಲೂರು"}, 77.98, 13.02),          # sounds like Malur (n, m): must not become the taluk's name
     ("locality", "town", "Malur", {"kn": "ಮಾಲೂರು"}, 77.9397, 13.0037), ("locality", "town", "Mulbagal", {"kn": "Mulbagal"}, 78.3936, 13.1637)]   # not in Kannada script
pd.DataFrame([{"subtype": s, "class": c, "name": n, "names": json.dumps([{"key": k, "value": v} for k, v in d.items()], ensure_ascii=False) if d else None, "wd": (q or [None])[0], "lon": x, "lat": y}
              for s, c, n, d, x, y, *q in N]).to_parquet(raw / "overture_names_in_2026-12-16.0.parquet")
def box_wkb(x0, y0, x1, y1):
    return shapely.to_wkb(shapely.box(x0, y0, x1, y1))
# the smallest countries, drawn by hand: about right for the Vatican and Monaco, much too large for San Marino (that one must stay as it was)
V = [(12.4457, 41.9021), (12.4467, 41.9013), (12.4491, 41.9002), (12.4534, 41.9003), (12.4553, 41.9013), (12.4584, 41.9014), (12.4584, 41.9030), (12.4555, 41.9037), (12.4551, 41.9059), (12.4543, 41.9073), (12.4507, 41.9072), (12.4483, 41.9050)]
M = [(7.4091, 43.7275), (7.4150, 43.7255), (7.4290, 43.7300), (7.4400, 43.7480), (7.4370, 43.7519), (7.4260, 43.7430), (7.4140, 43.7340)]
pd.DataFrame([("VA", shapely.to_wkb(shapely.Polygon(V))), ("MC", shapely.to_wkb(shapely.Polygon(M))), ("SM", box_wkb(12.2, 43.8, 12.6, 44.1))], columns=["country", "wkb"]).to_parquet(raw / "overture_small_2026-12-16.0.parquet")
H = [("h1", "neighborhood", "Indiranagar", None, "Bengaluru", "Q3797736", box_wkb(77.63, 12.965, 77.65, 12.985)),
     ("h2", "macrohood", "Bengaluru East", None, "Bengaluru", None, box_wkb(77.60, 12.95, 77.68, 13.00)),
     ("h3", "neighborhood", "赤坂", "Akasaka", "港区", "Q1194234", box_wkb(139.728, 35.665, 139.745, 35.680)), ("h5", "macrohood", "Paris 7e Arrondissement", "7th Arrondissement", "Paris", "Q259463", box_wkb(2.2895, 48.846, 2.333, 48.863)),
     ("h6", "neighborhood", "Quartier du Gros-Caillou", None, "Paris 7e Arrondissement", None, box_wkb(2.2895, 48.854, 2.312, 48.8625))]
pd.DataFrame(H, columns=["id", "subtype", "name", "en", "city", "wd", "wkb"]).to_parquet(raw / "overture_hoods_2026-12-16.0.parquet")
P = [("DE", "10557", "Berlin", "Land Berlin", 52.5244, 13.3647, "6"), ("DE", "10115", "Berlin", "Land Berlin", 52.5323, 13.3846, "6"),
     # a code for one organisation (Großempfänger), placed at its address; the app must prefer the area's 10557
     ("DE", "10863", "Landessozialgericht Berlin", "Land Berlin", 52.5251, 13.3692, "6"),
     ("DE", "10548", "Siemens AG Unternehmensbereich KWU", "Land Berlin", 52.5250, 13.3689, "6"),
     # Munich: regular rows carry the city's name (and an English state name); a company code without a telling name
     # sits right at Marienplatz and must lose to 80331
     ("DE", "80331", "München", "Bavaria", 48.1360, 11.5740, "6", "Kreisfreie Stadt München"),
     ("DE", "80333", "München", "Bavaria", 48.1445, 11.5690, "6", "Kreisfreie Stadt München"),
     ("DE", "80335", "München", "Bavaria", 48.1440, 11.5530, "6", "Kreisfreie Stadt München"),
     ("DE", "80469", "München", "Bavaria", 48.1300, 11.5740, "6", "Kreisfreie Stadt München"),
     ("DE", "80326", "Dinea Restaurant", "Bavaria", 48.1374, 11.5756, "6", "Kreisfreie Stadt München"),
     # a suburb next to the city rows, in another district: a regular code, not flagged
     ("DE", "82008", "Unterhaching", "Bavaria", 48.1420, 11.5600, "6", "Landkreis München"),
     ("DE", "85661", "Forstinning", "Bavaria", 48.1667, 11.9167, "4", "Landkreis Ebersberg"),   # a village: never flagged
     ("FR", "75016", "Paris 16", "Île-de-France", 48.8600, 2.2850, "5"), ("FR", "75007", "Paris 07", "Île-de-France", 48.8548, 2.3115, "5"),   # the Eiffel Tower is nearer to the middle of its neighbour
     ("US", "10001", "New York", "New York", 40.7484, -73.9967, "4"), ("LK", "40000", "Jaffna", "Northern", 9.6615, 80.0255, "4"),
     ("IN", "560001", "Bangalore GPO", "Karnataka", 12.98, 77.59, "4"), ("TH", "76130", "Tha Yang", "Phetchaburi", 12.9400, 100.9200, "4"), ("TH", "20150", "Bang Lamung", "Chon Buri", 12.9700, 100.9300, "4"),   # the first lies across the gulf
     # the names of the places for the areas of pipeline/world.py
     ("CH", "8001", "Zürich", "Kanton Zürich", 47.3667, 8.55, "6"), ("LI", "9490", "Vaduz", "Vaduz", 47.1415, 9.5215, "6"), ("ES", "28013", "Madrid", "Madrid", 40.4165, -3.7026, "4", "Madrid"), ("MX", "06060", "Centro (Área 5)", "Ciudad de México", 19.4342, -99.1386, "4", "", "Cuauhtémoc")]
txt = "\n".join("\t".join([cc, code, place, a1, "", (rest + ["", ""])[1], "", (rest + ["", ""])[0], "", str(lat), str(lon), acc])
                for cc, code, place, a1, lat, lon, acc, *rest in P)
with zipfile.ZipFile(raw / "geonames_postal.zip", "w") as z:
    z.writestr("allCountries.txt", txt + "\n")
print("ok")

# GeoNames' main file and Overture's base and places themes, for pipeline/spots.py
import io, zipfile
R = [("Belgrade", "Belgrade", "Beograd,Belgrad,Београд,Belgrado,Beogradi,Belgrad stad,बेलग्रेड", 44.804, 20.4651, "P", "PPLC", "RS", 1273651, ""), ("Mumbai", "Mumbai", "Bombay,Bombai,Mumbay,मुंबई", 19.0728, 72.8826, "P", "PPLA", "IN", 12691836, ""),
     ("Kolar", "Kolar", "Kolar,Kolara", 13.1377, 78.1299, "P", "PPL", "IN", 138462, ""), ("Springfield", "Springfield", "Спрингфилд,si pu lin fei er de", 39.80, -89.65, "P", "PPLA", "US", 114394, ""),
     ("Smallville", "Smallville", "", 44.9, 20.9, "P", "PPL", "RS", 300, ""), ("Kandy", "Kandy", "Mahanuwara", 7.2955, 80.6356, "P", "PPLA", "LK", 111701, ""), ("Kumamoto", "Kumamoto", "熊本市", 32.80589, 130.69181, "P", "PPLA", "JP", 738000, ""), ("Köln", "Koeln", "Cologne,Colonia,Keulen", 50.93333, 6.95, "P", "PPLA2", "DE", 963395, ""), ("Carthage", "Carthage", "Karthago", 36.8545, 10.3306, "P", "PPL", "TN", 24216, ""), ("Sagara", "Sagara", "", 14.1667, 75.0333, "P", "PPL", "IN", 54550, ""),
     ("Jog Falls", "Jog Falls", "Gersoppa Falls,Joga,Jog Waterfall,Gerosoppa", 14.2294, 74.8125, "H", "FLLS", "IN", 0, ""), ("Nandi Hills", "Nandi Hills", "Nandidurg", 13.3702, 77.6835, "T", "MT", "IN", 0, "1478"),
     ("Mount Everest", "Mount Everest", "Sagarmatha,Chomolungma,Everest,Qomolangma,Monte Everest,Mont Everest,Everestas", 27.98791, 86.92529, "T", "PK", "NP", 0, "8848"), ("Knob", "Knob", "", 40.1, -80.2, "T", "MT", "US", 0, "300"),
     ("Kolar Betta", "Kolar Betta", "", 13.145, 78.10, "T", "HLL", "IN", 0, "1200"), ("Palar", "Palar", "Palar River,Palar Nadi,Palaru", 13.10, 78.20, "H", "STM", "IN", 0, "")]
buf = io.StringIO()
for i, (n, a, alt, la, lo, c, code, cc, pop, ele) in enumerate(R):
    buf.write("\t".join(map(str, [i + 1, n, a, alt, la, lo, c, code, cc, "", "", "", "", "", pop, ele, "", "", "2026-01-01"])) + "\n")
with zipfile.ZipFile(raw / "geonames_all.zip", "w") as z:
    z.writestr("allCountries.txt", buf.getvalue())
pd.DataFrame([("falls", "Jog Falls", None, "Q1", 74.812, 14.229), ("dam", "Betamangala Tank Dam", None, None, 78.33, 13.01), ("view", "Antaragange Viewpoint", None, None, 78.105, 13.140), ("falls", "Antaragange Falls", None, None, 78.108, 13.138)],
             columns=["k", "name", "en", "wd", "lon", "lat"]).to_parquet(raw / "overture_spots_base_2026-12-16.0.parquet")
pd.DataFrame([("Kolaramma Temple", None, "hindu_temple", 0.98, 78.129, 13.134), ("Doubtful Temple", None, "hindu_temple", 0.8, 78.13, 13.13), ("Kolar Boating Point", None, "boat_rental_and_training", 0.8, 78.14, 13.12)],
             columns=["name", "en", "cat", "conf", "lon", "lat"]).to_parquet(raw / "overture_spots_sights_2026-12-16.0.parquet")

# Landmarks as QLever sends them (CSV): eight kinds of pipeline/spots.py in each file
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import spots
L = {"tower": [("Q243", "Eiffel Tower", "POINT(2.294479 48.858296)", 190)], "peak": [("Q513", "Mount Everest", "POINT(86.925 27.988056)", 230), ("Q1934736", "Mintaka Pass", "POINT(74.85 37.0083)", 14), ("Q520", "Olympus Mons", "<http://www.wikidata.org/entity/Q111> Point(226.2 18.65)", 90)],
     "temple": [("Q6426597", "Kolaramma Temple", "POINT(78.1291 13.1341)", 5)], "museum": [("Q19675", "Louvre Museum", "POINT(2.335833 48.861111)", 160), ("Q5", "Nowhere Museum", "", 9), ("Q10285", "Colosseum", "POINT(12.492269 41.890169)", 150), ("Q11", "Closed Museum", "POINT(2.36 48.87)", 9)],
     "ruins": [("Q10285", "Colosseum", "POINT(12.492269 41.890169)", 150), ("Q676203", "Machu Picchu", "POINT(-72.545556 -13.163333)", 140), ("Q10288", "Parthenon", "POINT(23.726592 37.971532)", 130), ("Q1149210", "Japanese destroyer Asashio", "POINT(148.25 -7.25)", 13), ("Q25173", "RMS Titanic", "POINT(-49.947 41.7325)", 170), ("Q6343", "Carthage", "POINT(10.3233 36.8528)", 130), ("Q365", "Cologne", "POINT(6.956944 50.942222)", 190)],
     "fort": [("Q199889", "Kumamoto", "POINT(130.707778 32.803056)", 97)],   # a castle town
     "island": [("Q17", "Japan", "POINT(138.25 36.2)", 300)],
     "monument": [("Q214619", "The Little Mermaid", "POINT(12.599278 55.692861)", 84)], "nature": [("Q177380", "Cape of Good Hope", "POINT(18.471944 -34.358056)", 80)],
     "sight": [("Q548679", "Marina Bay Sands", "POINT(103.860556 1.282778)", 45), ("Q9", "Great Old Station", "POINT(2.37 48.84)", 40), ("Q180901", "", "POINT(4.341389 50.895)", 70)],   # the Atomium: no name of its own in English
     "worship": [("Q12506", "Hagia Sophia", "POINT(28.98 41.008333)", 140), ("Q157229", "Dresden Frauenkirche", "POINT(13.741667 51.051944)", 60), ("Q10288", "Parthenon", "POINT(23.726592 37.971532)", 130), ("Q43018", "Temple of Artemis", "POINT(27.363889 37.949722)", 90), ("Q129846", "St. Basil's Cathedral", "POINT(37.623 55.7525)", 130), ("Q12512", "St. Peter's Basilica", "POINT(12.453333 41.902222)", 150)],
     "region": [("Q5451", "Himalayas", "POINT(83.931 28.598)", 180), ("Q190128", "Hạ Long Bay", "POINT(107.6 20.3)", 60), ("Q6583", "Sahara", "POINT(13 23)", 190)]}
L["island"].append(("Q20883", "Mount Saint-Michel", "POINT(-1.511389 48.636111)", 13))
for i in range(0, len(spots.LANDMARKS), 8):
    (raw / f"wikidata_marks{i // 8}.csv").write_text("item,kind,name,at,links\n" + "".join(f'http://www.wikidata.org/entity/{q},{at}-{kind},{n},"{a}",{k}\n' for at, (kind, _, _) in enumerate(spots.LANDMARKS) if i <= at < i + 8
                                                                                        for q, n, a, k in L.get(kind, [])), encoding="utf-8")
(raw / "wikidata_names0.csv").write_text("item,alt,own\n" + "".join(f"http://www.wikidata.org/entity/{q},{a},{o}\n" for q, a, o in (("Q243", "Tour Eiffel", ""), ("Q243", "La dame de fer", ""), ("Q243", "एफ़िल टॉवर", ""), ("Q19675", "Musée du Louvre", ""), ("Q19675", "The Louvre", 1),
    ("Q5451", "Himalaya", ""), ("Q5451", "हिमालय", ""), ("Q129846", "Saint Basil's Cathedral", 1), ("Q129846", "Pokrovsky Cathedral", 1), ("Q129846", "Basilius-Kathedrale", ""), ("Q214619", "Den lille havfrue", ""), ("Q20883", "mont Saint-Michel", 1))), encoding="utf-8")
(raw / "wikidata_same.csv").write_text("item,name\nhttp://www.wikidata.org/entity/Q180901,Atomium\n", encoding="utf-8")
(raw / "wikidata_size.csv").write_text("item,m2,m\n" + "".join(f"http://www.wikidata.org/entity/{q},{a},{l}\n" for q, a, l in (("Q6583", "9200000000000.0", ""), ("Q20883", "4000000.0", ""), ("Q190128", "1500000000.0", ""), ("Q5451", "", 2400000), ("Q5451", "595000000000", ""))), encoding="utf-8")   # m², m
(raw / "wikidata_claimed.csv").write_text("item,country\nhttp://www.wikidata.org/entity/Q190128,Vietnam\n", encoding="utf-8")
(raw / "wikidata_plugs.csv").write_text("item,iso,plug\n" + "".join(f"http://www.wikidata.org/entity/{q},{c},{p}\n" for q, c, p in (("Q17", "JP", "NEMA 1-15"), ("Q17", "JP", "NEMA 5-15"), ("Q668", "IN", "BS 546"), ("Q668", "IN", "Europlug"),
                                          ("Q668", "IN", "AC power plugs and sockets: British and related types"), ("Q668", "IN", "Some new plug"))), encoding="utf-8")
(raw / "wikidata_volts.csv").write_text("item,iso,volts\nhttp://www.wikidata.org/entity/Q17,JP,100\nhttp://www.wikidata.org/entity/Q668,IN,230\nhttp://www.wikidata.org/entity/Q668,IN,240\nhttp://www.wikidata.org/entity/Q668,IN,66000\n", encoding="utf-8")
# an end date: of the people's leaving, of an earlier church, of a war, of an ancient fire, of a closed museum
(raw / "wikidata_gone.csv").write_text("item,gone,from,listed\n" + "".join(f"http://www.wikidata.org/entity/{q},{a},{b},{c}\n" for q, a, b, c in (
    ("Q676203", "1572-01-01T00:00:00Z", "1450-01-01T00:00:00Z", "http://www.wikidata.org/entity/Q9259"), ("Q12506", "0404-01-01T00:00:00Z", "0532-02-23T00:00:00Z", ""), ("Q12506", "0532-01-14T00:00:00Z", "0532-02-23T00:00:00Z", ""),
    ("Q157229", "1945-02-15T00:00:00Z", "1726-01-01T00:00:00Z", "http://www.wikidata.org/entity/Q11691318"), ("Q43018", "0262-01-01T00:00:00Z", "-0550-01-01T00:00:00Z", ""), ("Q11", "2019-12-31T00:00:00Z", "", ""))), encoding="utf-8")
# embassies and consulates from OpenStreetMap: with and without an English name, with two phone numbers, of no known country, an office of another kind
O = (("way", 1, {"country": "IN", "diplomatic": "embassy", "embassy": "embassy", "name": "インド大使館", "name:en": "Embassy of India", "phone": "+81 3 3262 2391;+81 3 3262 2392", "website": "https://www.indembassy-tokyo.gov.in/", "addr:city": "千代田区"}, 139.7435, 35.6925),
     ("node", 2, {"country": "IN", "diplomatic": "consulate", "consulate": "consulate_general", "name": "インド総領事館", "addr:city": "Osaka"}, 135.5068624, 34.6813990), ("node", 12, {"country": "IN", "diplomatic": "embassy", "name": "Embassy of India"}, 139.7436, 35.6926),
     ("node", 3, {"country": "JP", "diplomatic": "embassy", "name": "Embassy of Japan", "phone": "+91 11 2687 6564", "website": "https://www.in.emb-japan.go.jp/", "addr:city": "New Delhi"}, 77.1889, 28.5950),
     ("node", 4, {"country": "JP", "diplomatic": "consulate", "name": "Consulate of Japan in Bengaluru", "contact:phone": "+91 80 4064 9999", "addr:city": "Bengaluru"}, 77.5990, 12.9790),
     ("node", 5, {"country": "NL", "name": "Ambassade van Nederland", "phone": "call us", "website": "javascript:alert(1)"}, 77.1900, 28.5960), ("node", 6, {"country": "IN", "diplomatic": "embassy", "embassy": "high_commission", "name": "India House", "addr:city": "London"}, -0.1180, 51.5127),
     ("node", 7, {"country": "XX", "diplomatic": "embassy", "name": "Embassy of Nowhere"}, 2, 48), ("node", 8, {"country": "US", "diplomatic": "liaison", "name": "Some Liaison Office"}, 2, 48), ("relation", 10, {"country": "FR", "diplomatic": "embassy", "name": "No Outline"}, None, None),
     ("node", 13, {"country": "IN", "diplomatic": "embassy", "name": "Indian Embassy"}, 139.7600, 35.6990), ("node", 14, {"country": "IN", "diplomatic": "permanent_mission;embassy", "name": "Permanent Mission of India to the United Nations", "phone": "+41 22 906 8686", "addr:city": "Genève"}, 6.1400, 46.2200),
     ("node", 15, {"country": "IN", "diplomatic": "embassy", "name": "Embassy of India", "addr:city": "Bern"}, 7.4600, 46.9400), ("node", 16, {"country": "IN", "diplomatic": "embassy", "name": "Ständige Vertretung Indiens bei den Vereinten Nationen", "phone": "+43 1 1"}, 16.4100, 48.2300),
     ("node", 17, {"country": "IN", "diplomatic": "embassy", "name": "Embassy and Permanent Mission of India"}, 16.3740, 48.2060), ("node", 18, {"country": "IN", "diplomatic": "embassy", "embassy": "residence", "name": "India House Wien"}, 16.3000, 48.2500),
     ("node", 9, {"country": "DE", "diplomatic": "consulate", "consulate": "honorary_consul", "name": "Honorarkonsul der Bundesrepublik Deutschland"}, 135.77, 35.01))
(raw / "osm_missions.json").write_text(json.dumps({"elements": [{"type": k, "id": i, "tags": {"office": "diplomatic", **t}, **({} if x is None else {"lon": x, "lat": y} if k == "node" else {"center": {"lon": x, "lat": y}})} for k, i, t, x, y in O]}, ensure_ascii=False), encoding="utf-8")
(raw / "osm_missions.csv").unlink(missing_ok=True)
# World Heritage: a landmark that has a kind, sites that have none (an old fortress listed as a settlement, a coast), a whole town, a prefecture, a part of a site
(raw / "wikidata_heritage.csv").write_text("item,part,name,at,links\n" + "".join(f'http://www.wikidata.org/entity/{q},{p},{n},"{a}",{k}\n' for q, p, n, a, k in (("Q243", "", "Eiffel Tower", "POINT(2.294479 48.858296)", 190), ("Q90", "", "", "", 300),
    ("Q272153", "", "Sigiriya", "POINT(80.759722 7.956944)", 66), ("Q212077", "", "Amalfi Coast", "POINT(14.6 40.633333)", 58), ("Q203197", "", "Kandy", "POINT(80.635 7.2964)", 89), ("Q120730", "", "Kyoto Prefecture", "POINT(135.43 35.25)", 108), ("Q20883", "1", "Mount Saint-Michel", "POINT(-1.511389 48.636111)", 13))), encoding="utf-8")
(raw / "wikidata_countries.csv").write_text("item,country\n" + "".join(f"http://www.wikidata.org/entity/{q},{c}\n" for q, c in (("Q513", "Nepal"), ("Q513", "People's Republic of China"), ("Q1934736", "Pakistan"), ("Q1934736", "People's Republic of China"), ("Q5451", "Nepal"), ("Q5451", "Bhutan"), ("Q5451", "India"), *(("Q6583", c) for c in ("Algeria", "Chad", "Egypt", "Libya", "Mali", "Niger")))), encoding="utf-8")
