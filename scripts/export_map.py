"""Export the `tracts` table to map/tracts.js, the data of the static map.

The file holds GeoJSON (EPSG:4326) assigned to a variable, so the page also
works when opened straight from disk, where it cannot fetch a .geojson file.
"""

import json
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "map" / "tracts.js"
PREFIX = "window.TRACTS = "
TOLERANCE_M = 3  # simplification, in meters
METRIC_SRID = 31982  # SIRGAS 2000 / UTM 22S, so the tolerance is in meters

FIELDS = [
    "tract_code", "neighborhood", "gray_reason", "pct_no_trees", "households",
    "households_no_trees", "households_trees_not_declared", "residents",
    "median_income_heads_with_income", "children_0_9", "people_60_plus",
    "occupied_households",
]
# Tracts with too few households publish only these: no counts, income or age.
MIN_HOUSEHOLDS = 30
SMALL_TRACT_FIELDS = ["tract_code", "neighborhood", "gray_reason"]


def is_small(row):
    """Under 30 surveyed households, or gray with 1 to 29 occupied ones."""
    if row["gray_reason"] in ("no_data", "suppressed"):
        return 0 < (row["occupied_households"] or 0) < MIN_HOUSEHOLDS
    return row["gray_reason"] == "under_30"


def properties(row):
    """What the page may know about one tract."""
    if is_small(row):
        return {field: row[field] for field in SMALL_TRACT_FIELDS}
    result = {
        field: row[field] for field in FIELDS
        if field not in ("households_no_trees", "households_trees_not_declared",
                         "occupied_households")
    }
    for field in ("pct_no_trees", "median_income_heads_with_income"):
        if result[field] is not None:
            result[field] = float(result[field])
    # True only when every surveyed household is known to have a tree on its street.
    result["all_with_trees"] = (
        row["pct_no_trees"] is not None
        and row["households_no_trees"] == 0
        and row["households_trees_not_declared"] == 0
    )
    return result


def simplified_geometries(con):
    """Simplify each shared border once, so neighbors stay glued together."""
    with con.transaction(force_rollback=True):  # the topology is only a tool
        con.execute("create extension if not exists postgis_topology")
        con.execute("set local search_path = public, topology")
        con.execute("select topology.CreateTopology('map_export', %s, 0)", (METRIC_SRID,))
        con.execute(
            "create table map_export_tracts as "
            "select tract_code, ST_Transform(geom, %s) as geom from tracts "
            "order by tract_code",  # the order shapes the topology, so fix it
            (METRIC_SRID,),
        )
        (layer,) = con.execute(
            "select topology.AddTopoGeometryColumn("
            "'map_export', 'public', 'map_export_tracts', 'topo', 'MULTIPOLYGON')"
        ).fetchone()
        con.execute(
            "update map_export_tracts "
            "set topo = topology.toTopoGeom(geom, 'map_export', %s, 0.5)",
            (layer,),
        )
        rows = con.execute(
            "select tract_code, ST_AsGeoJSON(ST_Normalize(ST_Transform("
            "topology.ST_Simplify(topo, %s)::geometry, 4326)), 6) from map_export_tracts",
            (TOLERANCE_M,),
        ).fetchall()
    return {code: json.loads(geometry) for code, geometry in rows}


def build(con):
    geometries = simplified_geometries(con)
    cursor = con.execute(
        f"select {', '.join(FIELDS)} from tracts "
        "where gray_reason is distinct from 'water' order by tract_code"  # water is not drawn
    )
    features = [
        {
            "type": "Feature",
            "properties": properties(dict(zip(FIELDS, values))),
            "geometry": geometries[values[0]],
        }
        for values in cursor.fetchall()
    ]
    return {"type": "FeatureCollection", "features": features}


def main():
    load_dotenv(ROOT / ".env")
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        collection = build(con)
    text = json.dumps(collection, ensure_ascii=False, separators=(",", ":"))
    OUTPUT.write_text(f"{PREFIX}{text};\n", encoding="utf-8", newline="\n")
    size = OUTPUT.stat().st_size / 1e6
    print(f"{len(collection['features'])} tracts, {size:.2f} MB -> {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
