#!/usr/bin/env python3
"""What changes by the day, made at every deploy (at least every five days) for the country cards:
  web/rates.json     {"date": "2027-01-01", "usd": {"INR": 93.668, ...}}   units for one US dollar, from fawazahmed0/exchange-api (CC0)
  web/holidays.json  {"IN": [["2027-01-26", "Republic Day"], ...], ...}    the next 13 months, from the Python package `holidays` (MIT)
  web/advice.json    {"JP": ["japan", "2026-12-12"], ...}                  the British government's travel advice: page and last change, from GOV.UK (OGL v3.0)

usage: pip install holidays && python pipeline/today.py web
A part whose source fails is left out with a warning: the card then does without that row."""
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request
from datetime import date, timedelta
from pathlib import Path

WEB = Path(sys.argv[1] if len(sys.argv) > 1 else "web")
RATES = os.environ.get("RATES_URL", "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/usd.min.json https://latest.currency-api.pages.dev/v1/currencies/usd.min.json").split()
COUNTRIES = json.loads((WEB / "countries.json").read_text(encoding="utf-8"))


def write(name, d):
    (WEB / name).write_text(json.dumps(d, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def rates():
    err = None
    for url in RATES * 2:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "everyplace-maps"}), timeout=60) as r:
                d = json.load(r)
            got = {k.upper(): v for k, v in d["usd"].items() if isinstance(v, (int, float)) and v > 0}
            if not (0.5 < got["EUR"] < 2 and 30 < got["INR"] < 300 and 50 < got["JPY"] < 400):
                raise ValueError(f"odd rates: EUR {got['EUR']}, INR {got['INR']}, JPY {got['JPY']}")
            if date.fromisoformat(d["date"]) < date.today() - timedelta(days=10):
                raise ValueError(f"old rates: {d['date']}")
            want = sorted({c for x in COUNTRIES for c in x["cu"]})
            write("rates.json", {"date": d["date"], "usd": {c: float(f"{got[c]:.5g}") for c in want if c in got}})
            return print(f"exchange rates of {d['date']}: {sum(c in got for c in want)} of {len(want)} currencies; without: {[c for c in want if c not in got]}")
        except Exception as e:
            err = e
            time.sleep(5)
    raise err


def public_holidays():
    import holidays
    first, last = date.today() - timedelta(days=1), date.today() + timedelta(days=400)
    known, out = set(holidays.utils.list_supported_countries()), {}
    for c in COUNTRIES:
        if c["c"] not in known:
            continue
        try:
            english = "en_US" if "en_US" in (getattr(holidays, c["c"]).supported_languages or ()) else None
            h = holidays.country_holidays(c["c"], years=range(first.year, last.year + 1), language=english)
            days = sorted([d.isoformat(), " / ".join(dict.fromkeys(n.split("; ")))] for d, n in h.items() if first <= d <= last)
        except Exception as e:
            print(f"  {c['c']}: {type(e).__name__}: {e}")
            continue
        if days:
            out[c["c"]] = days
    if len(out) < 150:
        raise ValueError(f"only {len(out)} countries")
    write("holidays.json", out)
    print(f"public holidays until {last}: {len(out)} countries, {sum(map(len, out.values()))} days (package {holidays.__version__})")


def advice():
    """Which of GOV.UK's travel advice pages is about which country, and when it last changed."""
    with urllib.request.urlopen(urllib.request.Request(os.environ.get("ADVICE_URL", "https://www.gov.uk/api/content/foreign-travel-advice"), headers={"User-Agent": "everyplace-maps"}), timeout=90) as r:
        pages = json.load(r)["links"]["children"]
    plain = lambda s: "".join(ch for ch in unicodedata.normalize("NFKD", re.sub(r"\s*\([^)]*\)", "", s.lower()).replace("&", "and").replace("saint", "st")) if ch.isalnum())   # "Hong Kong (SAR of China)"
    by, other, out, lost = {plain(n): c["c"] for c in COUNTRIES for n in (*c["alt"], c["o"], c["n"])}, {"stmartinandstbarthelemy": ("MF", "BL"), "bonairesteustatiussaba": ("BQ",), "theoccupiedpalestinianterritories": ("PS",), "sthelenaascensionandtristandacunha": ("SH",),
             "southgeorgiaandthesouthsandwichislands": ("GS",), "frenchguiana": ("GF",), "reunion": ("RE",), "democraticrepublicofthecongo": ("CD",), "congo": ("CG",), "thegambia": ("GM",), "thebahamas": ("BS",), "myanmarburma": ("MM",), "timorleste": ("TL",), "koreadpr": ("KP",), "naoero": ("NR",), "stmaarten": ("SX",), "pitcairnisland": ("PN",), "cookislandstokelauandniue": ("CK", "TK", "NU"),
             "southgeorgiaandsouthsandwichislands": ("GS",)}, {}, []
    for p in pages:
        slug, name = p["base_path"].rstrip("/").split("/")[-1], plain(re.sub(r" travel advice$", "", p["title"].strip()))
        for cc in other.get(name) or ([by[name]] if name in by else []):
            out[cc] = [slug, str(p.get("public_updated_at") or "")[:10]]
        if not (name in other or name in by):
            lost.append(slug)
    if len(out) < 180:
        raise ValueError(f"only {len(out)} countries of {len(pages)} pages")
    write("advice.json", out)
    print(f"travel advice: {len(out)} countries; no country for {lost}")


for part in (rates, public_holidays, advice):
    try:
        part()
    except Exception as e:
        print(f"::warning::{part.__name__.replace('_', ' ')} left out: {type(e).__name__}: {e}")
