"""Checks for Version 2, Phase B: the exported map data and the page texts."""

import json
import os
import re
from html.parser import HTMLParser

import psycopg
import pytest

from scripts import export_map

MAP = export_map.ROOT / "map"


def read_js(name, prefix):
    text = (MAP / name).read_text(encoding="utf-8")
    assert text.startswith(prefix)
    return json.loads(text[len(prefix):].rstrip().rstrip(";"))


@pytest.fixture(scope="module")
def features():
    collection = read_js("tracts.js", export_map.PREFIX)
    return {f["properties"]["tract_code"]: f for f in collection["features"]}


@pytest.fixture
def con():
    connection = psycopg.connect(os.environ["DATABASE_URL"])
    yield connection
    connection.rollback()
    connection.close()


# 100% of 477 households; a tract at 0% (Itacorubi); and a tract with no tree data.
@pytest.mark.parametrize(
    "code", ["420540705000552", "420540705000520", "420540705000104"]
)
def test_numbers_on_click_match_the_database(con, features, code):
    fields = ["pct_no_trees", "households", "residents",
              "median_income_heads_with_income", "children_0_9", "people_60_plus"]
    row = con.execute(
        f"select {', '.join(fields)} from tracts where tract_code = %s", (code,)
    ).fetchone()
    expected = [None if v is None else float(v) for v in row]
    shown = features[code]["properties"]
    assert [shown[f] for f in fields] == expected


def test_reference_tract(features):
    shown = features["420540705000552"]["properties"]
    assert (shown["pct_no_trees"], shown["households"]) == (100.0, 477)


def test_small_tracts_export_only_neighborhood_and_reason(con, features):
    small = {row[0] for row in con.execute("select tract_code from tracts where households < 30")}
    assert small
    for code in small:
        assert set(features[code]["properties"]) == {"tract_code", "neighborhood", "gray_reason"}


def test_all_with_trees_needs_no_missing_answers(con, features):
    expected = {row[0] for row in con.execute(
        "select tract_code from tracts where pct_no_trees is not null "
        "and households_no_trees = 0 and households_trees_not_declared = 0")}
    flagged = {c for c, f in features.items() if f["properties"].get("all_with_trees")}
    assert flagged == expected


def test_every_tract_is_exported_and_under_3_mb(con, features):
    drawn = "select count(*) from tracts where gray_reason is distinct from 'water'"
    assert len(features) == con.execute(drawn).fetchone()[0]
    assert (MAP / "tracts.js").stat().st_size < 3_000_000


def test_simplification_opens_no_gaps_or_overlaps(con, features):
    con.execute("create temp table exported (geom geometry) on commit drop")
    con.cursor().executemany(
        "insert into exported values (ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326))",
        [(json.dumps(f["geometry"]),) for f in features.values()],
    )
    query = """
        with u as (select ST_Union(geom) as g, sum(ST_Area(geom::geography)) as parts
                   from {table})
        select (select coalesce(sum(ST_NumInteriorRings(d.geom)), 0) from ST_Dump(u.g) d),
               u.parts - ST_Area(u.g::geography)
        from u"""
    assert con.execute("select count(*) from exported where not ST_IsValid(geom)").fetchone()[0] == 0
    holes, overlap = con.execute(query.format(table="exported")).fetchone()
    land = "(select geom from tracts where gray_reason is distinct from 'water') as land"
    original_holes, _ = con.execute(query.format(table=land)).fetchone()
    assert holes <= original_holes
    assert overlap < 1000  # square meters, in a city of hundreds of km2


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack, self.found = [], []

    def handle_starttag(self, tag, attrs):
        if tag not in ("meta", "link"):
            self.stack.append((tag, dict(attrs)))

    def handle_endtag(self, tag):
        self.stack.pop()

    def handle_data(self, data):
        in_credit = any(attrs.get("id") == "credit" for _, attrs in self.stack)
        if data.strip() and data.strip() != "×" and not in_credit:
            self.found.append(data.strip())


def test_every_text_exists_in_both_languages():
    texts = read_js("i18n.js", "window.I18N = ")
    assert texts["pt"].keys() == texts["en"].keys()
    assert all(texts["pt"][k] != texts["en"][k] for k in texts["pt"])
    page = (MAP / "index.html").read_text(encoding="utf-8")
    assert set(re.findall(r'data-i18n="(\w+)"', page)) <= texts["pt"].keys()
    parser = VisibleText()
    parser.feed(page)
    assert parser.found == []  # no text written directly in the page


def test_required_sentence_and_no_heat_claims():
    texts = read_js("i18n.js", "window.I18N = ")
    assert texts["en"]["note"] == ("Trees counted in 2022, on public streets only. "
                                   "Backyards and nearby forest are not included.")
    everything = " ".join(v for language in texts.values() for v in language.values())
    assert not re.search(r"calor|quente|temperatura|heat|hot\b|temperature", everything, re.I)


def test_small_tracts_without_survey_are_hidden_too(con, features):
    small = {row[0] for row in con.execute(
        "select tract_code from tracts where gray_reason is not null "
        "and occupied_households between 1 and 29")}
    assert small
    for code in small:
        assert set(features[code]["properties"]) == {"tract_code", "neighborhood", "gray_reason"}


def test_water_is_not_drawn_nor_counted_as_no_data(con, features):
    rows = con.execute(
        "select tract_code, residents, occupied_households, situation "
        "from tracts where gray_reason = 'water'").fetchall()
    assert len(rows) == 8
    assert all(row[1:] == (0, 0, None) for row in rows)
    assert not {row[0] for row in rows} & features.keys()
