"""Puts every question that pipeline/spots.py asks Wikidata through a real SPARQL parser: the sample answers of make_places_sample.py would
not show a slip in one, and the service would refuse it (400) on the day of the build.

usage: pip install rdflib; python tests/make_places_sample.py build/raw && python tests/check_questions.py"""
import os
import sys
from pathlib import Path

import pandas as pd
from rdflib.plugins.sparql import prepareQuery

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
os.environ["WORLD_SAMPLE"] = "1"
import build
import spots

asked, ask = {}, spots.sparql


def checked(name, query, *rest):
    prepareQuery(spots.PREFIX + query)
    asked[name] = len(query)
    return ask(name, query, *rest)


spots.sparql = checked
w = spots.landmarks(pd, build)
spots.power(pd, build)
spots.claimed(w.assign(country=""), pd, build)
assert not spots.MISSING and {"size", "gone", "heritage", "same", "countries", "plugs", "volts", "claimed"} <= set(asked), (spots.MISSING, list(asked))
print("all", len(asked), "questions can be read:", asked)
