"""Checks for Version 2, Phase A. They need the tract files and a loaded table."""

import os

import psycopg
import pytest

from collect import ibge_tracts as tracts


@pytest.fixture(scope="module")
def built():
    return tracts.build()


@pytest.fixture
def con():
    connection = psycopg.connect(os.environ["DATABASE_URL"])
    yield connection
    connection.rollback()  # nothing written by a test is kept
    connection.close()


def one(con, query):
    return con.execute(query).fetchone()[0]


def test_repeated_tracts_differ_only_in_the_drawing():
    rows = tracts.read_shapes(tracts.CITY_CODE)
    by_code = {}
    for row in rows:
        by_code.setdefault(row["CD_SETOR"], []).append(tracts.attributes(row))
    repeated = [group for group in by_code.values() if len(group) > 1]
    assert repeated, "expected some tracts split into several rows"
    assert all(other == group[0] for group in repeated for other in group)


def test_residents_are_not_summed_across_polygons(con):
    expected = {r["CD_SETOR"]: r["v0001"] for r in tracts.read_shapes(tracts.CITY_CODE)}
    loaded = dict(con.execute("select tract_code, residents from tracts").fetchall())
    assert loaded == expected


def test_tract_codes_are_unique_text(con):
    codes = [row[0] for row in con.execute("select tract_code from tracts")]
    assert len(codes) == len(set(codes))
    assert all(isinstance(code, str) and len(code) == 15 for code in codes)


def test_every_tract_with_tree_data_has_a_shape(con):
    with_data = set(tracts.read_csv(tracts.TREES_ZIP, tracts.CITY_CODE))
    query = "select tract_code from tracts where geom is not null and not ST_IsEmpty(geom)"
    assert with_data <= {row[0] for row in con.execute(query)}


def test_shapes_are_valid(con):
    assert one(con, "select count(*) from tracts where not ST_IsValid(geom)") == 0


def test_percentages_between_0_and_100_and_gray_has_none(con):
    assert one(con, "select count(*) from tracts where pct_no_trees not between 0 and 100") == 0
    assert one(con, """select count(*) from tracts
                       where (pct_no_trees is null) = (gray_reason is null)""") == 0
    assert one(con, """select count(*) from tracts
                       where households < 30 and pct_no_trees is not null""") == 0


def test_suppressed_is_null_never_zero():
    assert tracts.number("X") is None
    assert tracts.number("...") is None
    assert tracts.number("-") == 0
    assert tracts.total(5, None) is None


@pytest.mark.parametrize(
    "households, no_trees, expected",
    [
        ("100", "X", (None, "suppressed")),  # only the "no trees" cell is suppressed
        ("X", "X", (None, "suppressed")),
        ("29", "10", (None, "under_30")),
        ("30", "0", (0.0, None)),
        ("200", "-", (0.0, None)),
    ],
)
def test_gray_rules(households, no_trees, expected):
    assert tracts.shade({"V05000": households, "V05030": no_trees}) == expected


def test_suppressed_cells_are_null_in_the_table(con):
    trees = tracts.read_csv(tracts.TREES_ZIP, tracts.CITY_CODE)
    suppressed = [code for code, row in trees.items() if row["V05030"] == "X"]
    assert suppressed, "expected some suppressed tracts"
    rows = con.execute(
        "select households_no_trees, pct_no_trees from tracts where tract_code = any(%s)",
        (suppressed,),
    ).fetchall()
    assert rows == [(None, None)] * len(suppressed)


def test_loading_twice_does_not_duplicate_rows(con, built):
    tracts.load(con, *built)
    first = one(con, "select count(*) from tracts")
    tracts.load(con, *built)
    assert one(con, "select count(*) from tracts") == first == len(built[0])


# City totals from IBGE table 9585 (SPEC.md). The query is maintained by hand.
@pytest.mark.parametrize(
    "column, city_total",
    [("total_households", 217_221), ("total_no_trees", 119_284), ("pct_no_trees", 54.9),
     ("total_not_declared", 306)],
)
def test_sum_of_tracts_within_1_percent_of_city_total(con, column, city_total):
    query = (tracts.ROOT / "sql" / "check_city_total.sql").read_text(encoding="utf-8")
    cursor = con.execute(query)
    result = dict(zip((c.name for c in cursor.description), cursor.fetchone()))
    assert float(result[column]) == pytest.approx(city_total, rel=0.01)


# City totals from IBGE table 9514 (2022 Census, population by age).
@pytest.mark.parametrize(
    "column, city_total", [("children_0_9", 55_065), ("people_60_plus", 91_678)]
)
def test_age_groups_within_1_percent_of_city_total(con, column, city_total):
    assert one(con, f"select sum({column}) from tracts") == pytest.approx(city_total, rel=0.01)
