"""Checks for Version 1. They need the database up and the collection already run."""

import csv
import json
import os
from decimal import Decimal
from pathlib import Path

import psycopg
import pytest
from dotenv import load_dotenv

from scripts.plot_ranking import select_cities

ROOT = Path(__file__).resolve().parents[1]
SQL = (ROOT / "sql" / "ranking.sql").read_text(encoding="utf-8")
load_dotenv(ROOT / ".env")

# Percentages from SPEC.md: households / schools / health
EXPECTED = {
    "4216602": ("85.2", "81.5", "75.0"),  # São José
    "4202909": ("76.8", "73.5", "69.3"),  # Brusque
    "4209102": ("44.3", "44.3", "34.4"),  # Joinville
}


def read_csv():
    with open(ROOT / "data" / "ranking.csv", encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


@pytest.fixture
def con():
    connection = psycopg.connect(os.environ["DATABASE_URL"])
    yield connection
    connection.rollback()  # nothing written by a test is kept
    connection.close()


def test_csv_has_295_unique_cities():
    geocodes = [row["geocode"] for row in read_csv()]
    assert len(geocodes) == 295
    assert len(set(geocodes)) == 295


@pytest.mark.parametrize("geocode", EXPECTED)
def test_csv_percentages(geocode):
    row = next(row for row in read_csv() if row["geocode"] == geocode)
    assert (row["pct_households"], row["pct_schools"], row["pct_health"]) == EXPECTED[geocode]


def test_csv_matches_database(con):
    rows = con.execute(SQL).fetchall()
    from_database = [["" if value is None else str(value) for value in row] for row in rows]
    assert from_database == [list(row.values()) for row in read_csv()]


@pytest.mark.parametrize(
    "symbol, expected",
    [("-", Decimal("0.0")), ("X", None), ("...", None)],
)
def test_ibge_symbols(con, symbol, expected):
    def result(category, value):
        return {
            "classificacoes": [{}, {"categoria": {category: ""}}],
            "series": [{"localidade": {"id": "1", "nome": "Test"}, "serie": {"2022": value}}],
        }

    response = [{"resultados": [result("200", "10"), result("72278", symbol)]}]
    con.execute("delete from raw.ibge_surroundings")  # rolled back by the fixture
    con.execute(
        "insert into raw.ibge_surroundings (query, response) values ('households', %s)",
        (json.dumps(response),),
    )
    assert con.execute(SQL).fetchone()[3] == expected


def test_chart_selection():
    shown = select_cities(read_csv())
    shares = [float(city["pct_households"]) for city in shown]
    assert len(shown) == 15
    assert all(int(city["households"]) >= 10_000 for city in shown)
    assert shares == sorted(shares, reverse=True)
