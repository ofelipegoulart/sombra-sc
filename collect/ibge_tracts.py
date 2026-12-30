"""Load the census tracts of one city into the `tracts` table.

Run collect/download_tract_files.py first. Running this again replaces the
city's rows, so nothing is duplicated.
"""

import csv
import io
import os
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
load_dotenv(ROOT / ".env")

CITY_CODE = "4205407"  # Florianópolis. Change it here to load another city.
MIN_HOUSEHOLDS = 30  # below this, no percentage is shown

SHAPES = "SC_setores_CD2022.gpkg"
SHAPES_TABLE = "SC_setores_CD2022"
TREES_ZIP = "Agregados_por_setores_entorno_*.zip"
INCOME_ZIP = "Agregados_por_setores_renda_responsavel_*.zip"
AGE_ZIP = "Agregados_por_setores_demografia_*.zip"

TABLE = """
create extension if not exists postgis;
create table if not exists tracts (
    tract_code text primary key,
    city_code text not null,
    neighborhood text,
    situation text,
    households integer,
    households_no_trees integer,
    households_trees_not_declared integer,
    pct_no_trees numeric(4,1) check (pct_no_trees between 0 and 100),
    gray_reason text check (gray_reason in ('no_data', 'suppressed', 'under_30', 'water')),
    residents integer,
    -- median monthly income of household heads who have an income (not family income)
    median_income_heads_with_income numeric,
    children_0_9 integer,
    people_60_plus integer,
    geom geometry(MultiPolygon, 4674) not null
);
-- occupied private households (v0007), known even where the street survey has no data
alter table tracts add column if not exists occupied_households integer;
alter table tracts drop constraint if exists tracts_gray_reason_check;
alter table tracts add constraint tracts_gray_reason_check
    check (gray_reason in ('no_data', 'suppressed', 'under_30', 'water'));
"""

COLUMNS = [
    "tract_code", "city_code", "neighborhood", "situation", "households",
    "households_no_trees", "households_trees_not_declared", "pct_no_trees",
    "gray_reason", "residents", "median_income_heads_with_income",
    "children_0_9", "people_60_plus", "occupied_households",
]


def number(text, kind=int):
    """IBGE value to number: "-" is zero; "X" (suppressed) and "..." are null."""
    if text in (None, "X", "..."):
        return None
    if text == "-":
        return kind(0)
    return kind(text)  # anything unexpected fails loudly


def total(*values):
    """Sum that is null when any part is null, so no partial sum is shown."""
    return None if None in values else sum(values)


def shade(trees):
    """Return (pct_no_trees, gray_reason) for a row of the trees file, or None."""
    if trees is None:
        return None, "no_data"
    households, no_trees = number(trees["V05000"]), number(trees["V05030"])
    if households is None:
        return None, "suppressed"
    if households < MIN_HOUSEHOLDS:
        return None, "under_30"
    if no_trees is None:
        return None, "suppressed"
    return round(100 * no_trees / households, 1), None


def is_water(shape):
    """Bays, lagoons and sea: no urban or rural situation and nobody living there."""
    return shape["SITUACAO"] is None and shape["v0001"] == 0


def read_csv(pattern, city_code):
    """Rows of one city from the CSV inside a zip, keyed by tract code (text)."""
    (path,) = RAW.glob(pattern)
    with zipfile.ZipFile(path) as archive:
        (name,) = archive.namelist()
        with archive.open(name) as binary:
            reader = csv.DictReader(io.TextIOWrapper(binary, "utf-8", newline=""), delimiter=";")
            key = next(field for field in reader.fieldnames if field.upper() == "CD_SETOR")
            rows = {}
            for row in reader:
                code = row[key]
                if code.startswith(city_code):
                    if code in rows:
                        raise ValueError(f"tract {code} appears twice in {name}")
                    rows[code] = row
    return rows


def read_shapes(city_code):
    """All polygon rows of a city. A tract may have more than one."""
    uri = f"file:{(RAW / SHAPES).as_posix()}?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        query = f"select * from {SHAPES_TABLE} where CD_MUN = ?"
        return [dict(row) for row in db.execute(query, (city_code,))]


def wkb(blob):
    """Strip the GeoPackage header, leaving standard WKB."""
    envelope_bytes = (0, 32, 48, 48, 64)[(blob[3] >> 1) & 7]
    return blob[8 + envelope_bytes:]


def attributes(row):
    return {key: value for key, value in row.items() if key not in ("id", "geom")}


def build(city_code=CITY_CODE):
    """Join the four files by tract code: (one record per tract, polygon list)."""
    tracts, polygons = {}, []
    for row in read_shapes(city_code):
        code = row["CD_SETOR"]
        # Only the drawing is merged later, so the other columns must agree.
        if tracts.setdefault(code, attributes(row)) != attributes(row):
            raise ValueError(f"tract {code} has rows with different attributes")
        polygons.append((code, wkb(row["geom"])))

    trees = read_csv(TREES_ZIP, city_code)
    income = read_csv(INCOME_ZIP, city_code)
    age = read_csv(AGE_ZIP, city_code)
    for source in (trees, income, age):
        if source.keys() - tracts.keys():
            raise ValueError(f"tracts without a shape: {sorted(source.keys() - tracts.keys())}")

    records = []
    for code, shape in sorted(tracts.items()):
        tree, money, people = trees.get(code), income.get(code), age.get(code)
        pct, reason = shade(tree)
        if reason == "no_data" and is_water(shape):
            reason = "water"  # not missing data: there is no street to survey
        records.append((
            code,
            city_code,
            shape["NM_BAIRRO"],
            shape["SITUACAO"],
            number(tree["V05000"]) if tree else None,
            number(tree["V05030"]) if tree else None,
            number(tree["V05034"]) if tree else None,
            pct,
            reason,
            shape["v0001"],
            number(money["V06006"], float) if money else None,
            total(number(people["V01031"]), number(people["V01032"])) if people else None,
            total(number(people["V01040"]), number(people["V01041"])) if people else None,
            shape["v0007"],
        ))
    return records, polygons


def load(con, records, polygons, city_code=CITY_CODE):
    con.execute(TABLE)
    con.execute("create temp table polygons (tract_code text, geom geometry) on commit drop")
    con.cursor().executemany(
        "insert into polygons values (%s, ST_GeomFromWKB(%s, 4674))", polygons
    )
    con.execute("delete from tracts where city_code = %s", (city_code,))
    names = ", ".join(COLUMNS)
    marks = ", ".join(["%s"] * len(COLUMNS))
    con.cursor().executemany(
        f"insert into tracts ({names}, geom) values ({marks}, "
        "(select ST_Multi(ST_Union(geom)) from polygons where tract_code = %s))",
        [record + (record[0],) for record in records],
    )
    con.execute("drop table polygons")


def main():
    records, polygons = build()
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        load(con, records, polygons)
    print(f"tracts: {len(records)} rows loaded from {len(polygons)} polygons")


if __name__ == "__main__":
    main()
