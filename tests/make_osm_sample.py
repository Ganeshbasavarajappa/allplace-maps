"""A tiny OpenMapTiles-schema tileset near Bengaluru, so the road / railway / water / terrain views can be tested
without network access to OpenFreeMap.  usage: python tests/make_osm_sample.py   (needs tippecanoe on PATH)"""
import json, math, os, shutil, subprocess
from pathlib import Path
from shapely.geometry import LineString, Point, Polygon, mapping

OUT = Path(__file__).resolve().parent / "fixtures"
SRC, TILES = OUT / "osm_src", OUT / "osm_tiles"


def write(name, feats, minzoom=0):
    with open(SRC / f"{name}.geojsonl", "w") as f:
        for p, g in feats:
            f.write(json.dumps({"type": "Feature", "tippecanoe": {"minzoom": minzoom}, "properties": p, "geometry": mapping(g)}) + "\n")


# Two small towns with the same buildings, 40 m wide and 100 m apart: on the plain (900 m) and on the slope of the test hill.
# Heights by row, south to north, and column, west to east; 5 is what the real tiles give a building without a height.
TOWNS = {"plain": (77.6600, 12.9850), "slope": (77.7000, 13.3450)}
HEIGHTS = [[8, 5, 15, 5, 30], [5, 45, 5, 60, 5], [12, 5, 120, 5, 20], [5, 210, 5, 330, 5], [25, 5, 10, 5, 6]]


def spot(town, row, col):   # the middle of a building
    lng, lat = TOWNS[town]
    return lng + col * 100 / 108450, lat + row * 100 / 110600


def square(c, m, deep=None):   # m metres wide
    dx, dy = m / 2 / 108450, (deep or m) / 2 / 110600
    return Polygon([(c[0] - dx, c[1] - dy), (c[0] + dx, c[1] - dy), (c[0] + dx, c[1] + dy), (c[0] - dx, c[1] + dy)])


def behind(c, m, bearing=20):   # m metres beyond the spot c, for someone looking in that direction
    a = math.radians(bearing)
    return c[0] + m * math.sin(a) / 108450, c[1] + m * math.cos(a) / 110600


def buildings():
    out = [({"render_height": h, "render_min_height": 0}, square(spot(t, r, c), 40)) for t in TOWNS for r, row in enumerate(HEIGHTS) for c, h in enumerate(row)]
    # a landmark drawn in parts: a 60 m block and a thin tower on it up to 100 m; the outline itself is not drawn
    c = spot("plain", 1, 6)
    out += [({"render_height": 100, "render_min_height": 0, "hide_3d": True}, square(c, 60)), ({"render_height": 60, "render_min_height": 0}, square(c, 60)),
            ({"render_height": 100, "render_min_height": 60}, square(c, 20))]
    # its neighbour wraps around it: a U, 25 m tall, open to the north; the middle of its box lies inside the landmark
    out.append(({"render_height": 25, "render_min_height": 0}, square(c, 130).difference(square((c[0], c[1] + 15 / 110600), 100, 130))))
    # two towers on one podium, mapped as one building; the outline has no height
    c = spot("plain", 4, 7)
    return out + [({"render_height": 5, "render_min_height": 0, "hide_3d": True}, square(c, 140, 40)), ({"render_height": 12, "render_min_height": 0}, square(c, 140, 40)),
                  ({"render_height": 90, "render_min_height": 12}, square((c[0] - 50 / 108450, c[1]), 24)), ({"render_height": 70, "render_min_height": 12}, square((c[0] + 50 / 108450, c[1]), 24))]


def main():
    SRC.mkdir(parents=True, exist_ok=True)
    nh = LineString([(77.30, 12.80), (77.45, 12.92), (77.594, 12.972), (77.70, 13.10), (77.85, 13.30)])
    sh = LineString([(77.40, 13.20), (77.55, 13.05), (77.62, 12.90)])
    mw = LineString([(77.30, 12.75), (77.60, 12.80), (77.90, 12.86)])
    rail = LineString([(77.30, 13.00), (77.50, 12.98), (77.57, 12.977), (77.75, 13.05), (77.95, 13.15)])
    metro = LineString([(77.52, 12.98), (77.57, 12.976), (77.64, 12.98)])
    river = LineString([(77.30, 13.30), (77.45, 13.20), (77.60, 13.15), (77.80, 13.05)])
    falls_river = LineString([(78.00, 13.20), (78.108, 13.14), (78.20, 13.09)])   # past Antaragange Falls (tests/make_places_sample.py)
    stream = LineString([(77.62, 13.02), (77.64, 13.05), (77.66, 13.09)])
    minor = LineString([(77.60, 13.000), (77.62, 13.004), (77.64, 13.000)])
    track = LineString([(77.60, 13.010), (77.64, 13.012)])
    path = LineString([(77.60, 13.016), (77.64, 13.018)])
    # warnings: a bridge and a road under construction, a ford across the stream, a private road
    bridge = LineString([(77.700, 12.950), (77.712, 12.950)])
    build = LineString([(77.712, 12.950), (77.730, 12.955)])
    ford = LineString([(77.635, 13.040), (77.645, 13.044)])
    closed = LineString([(77.605, 13.025), (77.625, 13.027)])          # a public road closed to traffic
    driveway = LineString([(77.700, 13.060), (77.702, 13.061)])        # private: no warning (OpenMapTiles gives it access=no too)
    write("transportation", [({"class": "minor"}, minor), ({"class": "track"}, track), ({"class": "path"}, path),
                             ({"class": "primary_construction", "brunnel": "bridge"}, bridge), ({"class": "secondary_construction"}, build),
                             ({"class": "minor", "brunnel": "ford"}, ford), ({"class": "minor", "access": "no"}, closed),
                             ({"class": "service", "access": "no"}, driveway),
                             ({"class": "secondary_construction", "brunnel": "bridge"}, LineString([(78.0804, 13.1153), (78.0824, 13.1161)])),   # on the test route Kolar - Malur
                             ({"class": "trunk"}, nh), ({"class": "primary"}, sh), ({"class": "motorway"}, mw),
                             ({"class": "rail", "subclass": "rail"}, rail), ({"class": "transit", "subclass": "subway"}, metro)])
    write("transportation_name", [({"class": "trunk", "ref": "NH44", "name": "Bellary Road"}, nh),
                                  ({"class": "primary", "ref": "SH9", "name": "Hosur Road"}, sh), ({"class": "motorway", "name": "Expressway"}, mw)])
    write("waterway", [({"class": "river", "name": "Arkavathi"}, river), ({"class": "river", "name": "Palar"}, falls_river), ({"class": "stream", "intermittent": 1}, stream)])
    write("water", [({"class": "lake"}, Polygon([(77.60, 12.94), (77.63, 12.94), (77.635, 12.96), (77.60, 12.965)])),
                    ({"class": "lake", "intermittent": 1}, Polygon([(77.66, 13.02), (77.68, 13.02), (77.68, 13.035), (77.66, 13.035)])),
                    ({"class": "ocean"}, Polygon([(74.70, 12.84), (74.82, 12.84), (74.82, 12.90), (74.70, 12.90)]))])   # off Mangaluru
    write("water_name", [({"class": "lake", "name": "Bellandur Lake"}, Point(77.615, 12.952))])
    # a car park hidden by the 330 m tower when the map is tilted 60 degrees and faces 20 degrees, and a cafe on open ground
    write("poi", [({"class": "parking", "subclass": "parking", "name": "Back Lane Parking"}, Point(behind(spot("plain", 3, 3), 150))),
                  ({"class": "cafe", "subclass": "cafe", "name": "Open Ground Cafe"}, Point(spot("plain", -1.5, 1.5))),
                  ({"class": "cafe", "subclass": "cafe", "name": "Corner Cafe"}, Point(behind(spot("plain", 3, 3), -45))),   # in front of the tower
                  ({"class": "railway", "subclass": "station", "name": "KSR Bengaluru"}, Point(77.57, 12.977)),
                  ({"class": "lodging", "subclass": "hotel", "name": "Hotel Mayura"}, Point(77.505, 13.302)), ({"class": "lodging", "subclass": "hostel", "name": "Backpackers"}, Point(77.512, 13.31)),
                  ({"class": "bus", "subclass": "bus_stop", "name": "Temple Road"}, Point(77.503, 13.301)), ({"class": "restaurant", "subclass": "restaurant", "name": "Udupi Grand"}, Point(77.501, 13.299))])
    # two peaks whose names overlap: the lower one comes first in the file
    write("mountain_peak", [({"class": "peak", "name": "Low Shoulder", "ele": 1410}, Point(77.6803, 13.3703)),
                            ({"class": "peak", "name": "ನಂದಿ ಬೆಟ್ಟ", "name_en": "Nandi Hills", "ele": 1478}, Point(77.68, 13.37))])
    park = {"class": "national_park", "name": "Bannerghatta National Park", "name_en": "Bannerghatta National Park"}
    box = lambda w, s, e, n: Polygon([(w, s), (e, s), (e, n), (w, n)])
    # the same class three times: a quarter of Paris, with 300 buildings; hills without any; a forest in India beside 300 houses
    write("park", [(park, box(77.54, 12.76, 77.62, 12.84)), ({**park, "rank": 1}, Point(77.58, 12.80)),
                   ({"class": "protected_area", "name": "Paris, Banks of the Seine"}, box(2.28, 48.85, 2.36, 48.87)), ({"class": "protected_area", "name": "Morvan"}, box(3.9, 46.9, 4.2, 47.3)),
                   ({"class": "protected_area", "name": "Muthathi Forest"}, box(77.15, 12.55, 77.30, 12.70))])
    paris = [({"render_height": 20, "render_min_height": 0}, square((2.2870 + i % 20 * 0.0009, 48.8532 + i // 20 * 0.0006), 20)) for i in range(300)]
    village = [({"render_height": 6, "render_min_height": 0}, square((77.2130 + i % 20 * 0.0008, 12.6215 + i // 20 * 0.0008), 12)) for i in range(300)]
    write("building", buildings() + paris + village, 13)
    shutil.rmtree(TILES, ignore_errors=True)
    cmd = ["tippecanoe", "-q", "-e", str(TILES), "-Z4", "-z14", "--no-tile-compression", "-r1", "--no-feature-limit", "--no-tile-size-limit", "-B0"]
    for n in ["transportation", "transportation_name", "waterway", "water", "water_name", "poi", "mountain_peak", "park", "building"]:
        cmd += ["-L", json.dumps({"file": str(SRC / f"{n}.geojsonl"), "layer": n})]
    subprocess.run(cmd, check=True)
    print("tiles in", TILES)


if __name__ == "__main__":
    main()
