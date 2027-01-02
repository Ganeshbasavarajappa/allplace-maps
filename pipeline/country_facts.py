#!/usr/bin/env python3
"""More facts for the country cards: web/country_facts.json (kept in git, read when a country's card is opened).

Usage: python pipeline/country_facts.py <folder with github.com/factbook/factbook.json> ne_countries_ind.geojson
  The CIA World Factbook (public domain) ended on 4 February 2026; factbook.json keeps its last edition of January 2026. What
  changes often, such as who governs, is not taken from it: the app asks Wikidata.
  Natural Earth (public domain) links the Factbook's country codes with ISO's and gives each country's Wikidata number.
"""
import html
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

# the rest of the world drives on the right
LEFT = set("AU NZ PG FJ SB KI TV TO WS NR CK NU TK NF PN CX CC JP HK MO TH MY SG BN ID TL IN PK BD LK NP BT MV GB IE IM JE GG MT CY ZA NA BW ZW ZM MZ MW TZ KE UG LS SZ MU SC SH "
           "FK JM BB TT GY SR BS AG DM GD KN LC VC AI BM KY MS TC VG VI".split())
FIPS = {"UK": "GB", "GZ": "PS", "WE": "PS", "KV": "XK", "RI": "RS", "MJ": "ME", "OD": "SS", "VT": "VA", "AY": "AQ", "WI": "EH", "TB": "BL", "RN": "MF", "NN": "SX", "UC": "CW", "AA": "AW", "JN": "SJ", "SV": "SJ"}


KEEP = {"NATO", "USSR", "DPRK", "ASEAN", "UNESCO", "UNHCR", "OPEC", "ICCT", "MERCOSUR"}


def clean(t) -> str:
    """Plain text: no tags, no entities, and no notes, which come after a line break."""
    t = re.split(r"<br\s*/?>|</p>", str(t or ""))
    t = next((x for x in t if re.sub(r"<[^>]+>|&nbsp;|\s", "", x)), "")
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", t))).replace("\xa0", " ").strip()
    t = re.split(r";?\s*note(?: \d)?\s*[-:]", t)[0].strip(" ;,")
    t = re.sub(r"\b[A-ZÀ-Þ]{4,}(?:['-][A-ZÀ-Þ]{2,})*\b", lambda m: m[0] if m[0] in KEEP else "-".join(w.capitalize() for w in m[0].split("-")), t)   # surnames come in capitals
    return t.replace("Gulf of America", "Gulf").replace("Mombassa", "Mombasa")


def short(t, n=150) -> str:
    """At most n characters, cut where a part ends."""
    t = re.sub(r"^(?:metropolitan \w+|mainland|[A-Z][\w ]{2,30}):\s*", "", clean(t))
    if len(t) > n:
        cut = max(t.rfind(x, 40, n) for x in ("; ", ", ", ". "))
        t = (t[:cut] if cut > 0 else t[:n].rsplit(" ", 1)[0]).rstrip(" ;,.(") + "…"
        if t.count("(") > t.count(")"):
            t = t[:t.rfind("(")].rstrip(" ;,") + "…"
    return t[:1].upper() + t[1:]


def get(d, path):
    for k in path.split(" > "):
        d = d.get(k) if isinstance(d, dict) else None
    return d.get("text") if isinstance(d, dict) else d


def newest(d, path):
    """The latest of yearly figures: 'Real GDP per capita 2024', '… 2023'."""
    for k in path.split(" > "):
        d = d.get(k) if isinstance(d, dict) else None
    years = sorted((k for k in d or {} if re.search(r" 20\d\d$", k)), reverse=True)
    return d[years[0]].get("text") if years else None


def figure(t, pattern=r"^(.+?)$"):
    """[value, year] of '82.6 years (2024 est.)'."""
    t = clean(t)
    y = re.search(r"\((\d{4})(?:[-–]\d+)?(?: est\.)?\)", t)
    v = re.search(pattern, re.sub(r"\s*\([^)]*\)", "", t).strip())
    return [v[1].strip(), int(y[1])] if v and y else [v[1].strip()] if v else None


def cities(t):
    out = []
    for n, big, name, cap in re.findall(r"([\d.,]+)( million)? ([^,(\d][^(\d]*?)(?:,? (?=\d|$)|,?\s*(\(capital\)),?\s*|\s*(?=\(\d{4})|$)", re.sub(r"\s*\((\d{4}).*$", "", clean(t)) + " "):
        name = name.strip(" ,")
        v = float(n.replace(",", "")) * (1e6 if big else 1)
        out.append([name.title() if name.isupper() else name, round(v)])
    return sorted(out, key=lambda x: -x[1])[:5]


def facts(d) -> dict:
    g, p, v, e = "Geography > ", "People and Society > ", "Government > ", "Economy > "
    point = lambda t: re.sub(r"(\d)$", r"\1 m", re.sub(r"\s*\([^)]*\)", "", clean(t))).replace("Mount McKinley", "Denali (Mount McKinley)")
    seats = lambda c: (clean(get(d, v + c + " > chamber name")), re.match(r"\d+", clean(get(d, v + c + " > number of seats"))))
    houses = [f"{n}: {m[0]} seats" for n, m in map(seats, ("Legislative branch - lower chamber", "Legislative branch - upper chamber")) if n and m]
    one = re.match(r"\d+", clean(get(d, v + "Legislative branch > number of seats")))
    law = re.sub(r"\s*\(.*", "", clean(get(d, v + "Legislative branch > legislature name")))
    adm = clean(get(d, v + "Administrative divisions"))
    at = re.match(r"(\d+) (\d+) ([NS]), ?(\d+) (\d+) ([EW])", clean(get(d, v + "Capital > geographic coordinates")))
    hymn = re.search(r"[\"“]([^\"”]{3,60})[\"”]", clean(get(d, v + "National anthem(s) > title")))
    whs = re.match(r"\d+", clean(get(d, v + "National heritage > total World Heritage Sites")))
    hol = clean(get(d, v + "National holiday"))
    out = {
        "gov": short(get(d, v + "Government type"), 90), "adm": short(re.sub(r"\s*\([^)]*\)|\*", "", adm.split(";")[0]), 90) if re.match(r"\d", adm) else "",
        "leg": "; ".join(x for x in (law, *houses) if x) if houses else f"{law}: {one[0]} seats" if one and law else law, "vote": short(get(d, v + "Suffrage"), 90),
        "ind": short(re.split(r";", clean(get(d, v + "Independence")))[0], 90), "hol": short(re.sub(r"\s*\(\d{4}[^)]*\)", "", hol.split(";")[0]), 90),
        "at": [round((int(at[4]) + int(at[5]) / 60) * (-1 if at[6] == "W" else 1), 2), round((int(at[1]) + int(at[2]) / 60) * (-1 if at[3] == "S" else 1), 2)] if at else None, "cli": short(get(d, g + "Climate")), "ter": short(get(d, g + "Terrain"), 130),
        "hi": point(get(d, g + "Elevation > highest point")), "lo": point(get(d, g + "Elevation > lowest point")), "coast": short(re.sub(r"\s*\(.*", "", clean(get(d, g + "Coastline"))), 40),
        "haz": short(get(d, g + "Natural hazards"), 130), "forest": figure(get(d, g + "Land use > forest"), r"^([\d.]+%)"),
        "pop": figure(get(d, p + "Population > total"), r"^([\d,]+)$"),
        "cities": cities(get(d, p + "Major urban areas - population")), "med": figure(get(d, p + "Median age > total"), r"^([\d.]+)"), "life": figure(get(d, p + "Life expectancy at birth > total population"), r"^([\d.]+)"),
        "lit": figure(get(d, p + "Literacy > total population"), r"^([\d.]+%)"), "urb": figure(get(d, p + "Urbanization > urban population"), r"^([\d.]+%)"), "rel": short(re.sub(r"\s*\(\d{4}[^)]*\)\s*$", "", clean(get(d, p + "Religions"))), 130),
        "gdp": figure(newest(d, e + "Real GDP per capita"), r"^(\$[\d,.]+)"), "gdpt": figure(get(d, e + "GDP (official exchange rate)"), r"^(\$[\d,.]+ (?:trillion|billion|million))"),
        "infl": figure(newest(d, e + "Inflation rate (consumer prices)"), r"^(-?[\d.]+%)"), "job": figure(newest(d, e + "Unemployment rate"), r"^(-?[\d.]+%)"),
        "work": short(get(d, e + "Industries"), 130), "farm": short(re.sub(r"\s*\(\d{4}[^)]*\)\s*$", "", clean(get(d, e + "Agricultural products"))), 110), "exp": short(re.sub(r"\s*\(\d{4}[^)]*\)\s*$", "", clean(get(d, e + "Exports - commodities"))), 110),
        "buy": short(re.sub(r"\s*\(\d{4}[^)]*\)\s*$", "", clean(get(d, e + "Exports - partners"))), 90), "net": figure(get(d, "Communications > Internet users > percent of population"), r"^([\d.]+%)"),
        "tld": (re.search(r"\.[a-z]{2}\b", clean(get(d, "Communications > Internet country code"))) or [""])[0], "whs": int(whs[0]) if whs else 0, "song": hymn[1].strip(" ,") if hymn else "",
        "sym": short(get(d, v + "National symbol(s)"), 110), "ety": short(get(d, v + "Country name > etymology"), 230)}
    return {k: x for k, x in out.items() if x and x not in ("None", "NA", "N/A", "none")}


def zones() -> dict:
    """Time zones by country from the tz database: {cc: [(name, lng, lat)]}. With a zone's name, a browser knows the time there."""
    out = {}
    deg = lambda x: (1 if x[0] == "+" else -1) * (int(x[1:-2]) + int(x[-2:]) / 60 if len(x) in (5, 6) else int(x[1:-4]) + int(x[-4:-2]) / 60)
    for line in open("/usr/share/zoneinfo/zone.tab", encoding="utf-8"):
        if not line.startswith("#"):
            cc, at, name = line.rstrip("\n").split("\t")[:3]
            m = re.match(r"([+-]\d+)([+-]\d+)", at)
            out.setdefault(cc, []).append((name, deg(m[2]), deg(m[1])))
    return out


def offsets(names) -> int:
    """How many different times a country has in winter or in summer, whichever is more."""
    return max(len({datetime(2027, m, 15, 12, tzinfo=ZoneInfo(n)).utcoffset() for n in names}) for m in (1, 7))


def main(book: str, ne: str):
    iso, wd = dict(FIPS), {}
    for f in json.load(open(ne, encoding="utf-8"))["features"]:
        p = f["properties"]
        cc = p.get("ISO_A2_EH") or ""
        if len(cc) == 2 and cc != "-9":
            iso.setdefault(p.get("FIPS_10") or "", cc)
            if re.fullmatch(r"Q\d+", p.get("WIKIDATAID") or "") and p.get("TYPE") != "Lease":
                wd.setdefault(cc, int(p["WIKIDATAID"][1:]))
    have = {c["c"]: c for c in json.loads((Path(__file__).resolve().parents[1] / "web" / "countries.json").read_text(encoding="utf-8"))}
    names = {re.sub(r"\W", "", n).lower(): c["c"] for c in have.values() for n in (c["n"], c["m"]) if n}
    out, lost, pages = {}, [], []
    for f in Path(book).glob("*/*.json"):
        if f.parent.name not in ("meta", "oceans", "world", "antarctica") and f.stem != "gz":   # the West Bank's page speaks for Gaza too
            d = json.load(open(f, encoding="utf-8"))
            name = clean(get(d, "Government > Country name > conventional short form"))
            cc = names.get(re.sub(r"\W", "", name).lower())
            pages.append((cc is None, f.stem, cc or iso.get(f.stem.upper()), name, d))
    for _, stem, cc, name, d in sorted(pages, key=lambda x: x[:2]):   # those found by name first: Clipperton Island has France's code
        if cc not in have or cc in out:
            lost.append(f"{stem} {name}")
            continue
        out[cc] = facts(d)
    for cc, k in (("PK", "adm"), ("PK", "hi"), ("CN", "adm")):   # these count ground that is not theirs on every map
        out[cc].pop(k, None)
    for cc, song in (("AU", "Advance Australia Fair"), ("NZ", "God Defend New Zealand"), ("CA", "O Canada")):   # the Factbook names the royal anthem first
        out[cc]["song"] = song
    for cc, row in out.items():   # elsewhere too it gives only the royal anthem and not the country's own
        if row.get("song") == "God Save the King" and cc != "GB":
            del row["song"]
    for cc, row in out.items():   # newer than the map source's estimates of 2019
        if (n := row.pop("pop", None)) and len(n) == 2 and int(n[0].replace(",", "")) > 0 and cc != "PS":   # its page counts the West Bank only
            have[cc]["pop"], have[cc]["py"] = int(n[0].replace(",", "")), n[1]
    tz = zones()
    out["IN"]["leg"] = "Parliament (Sansad); Lok Sabha: 543 seats; Rajya Sabha: 245 seats"   # no nominated Lok Sabha members since 2020
    for cc in have:
        row = out.setdefault(cc, {})
        row["side"] = "left" if cc in LEFT else "right"
        if cc in tz:
            x, y = row.get("at") or have[cc].get("ll") or (0, 0)
            row["tz"] = min(tz[cc], key=lambda z: (z[1] - x) ** 2 + (z[2] - y) ** 2)[0]   # the capital's
            if len(tz[cc]) > 1:   # the others: they tell where a phone is at home
                row["zs"] = [z[0] for z in tz[cc] if z[0] != row["tz"]]
            if (n := offsets([z[0] for z in tz[cc]])) > 1:
                row["tzn"] = n
        if cc in wd:
            row["q"] = wd[cc]
    (Path(__file__).resolve().parents[1] / "web" / "countries.json").write_text(json.dumps(list(have.values()), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    dst = Path(__file__).resolve().parents[1] / "web" / "country_facts.json"
    dst.write_text(json.dumps(dict(sorted(out.items())), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(len(out), "countries and territories,", dst.stat().st_size // 1024, "KB; with facts:", sum(len(r) > 5 for r in out.values()), "| with Wikidata:", sum("q" in r for r in out.values()), "| not used:", lost)
    print("no facts:", [have[c]["n"] for c, r in out.items() if len(r) <= 5])


if __name__ == "__main__":
    main(*sys.argv[1:])
