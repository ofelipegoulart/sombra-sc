"""Fetch city-level street tree data from IBGE and store the raw responses."""

import json
import os
import time

import psycopg
import requests
from dotenv import load_dotenv

load_dotenv()

API = os.getenv("IBGE_URL", "https://servicodados.ibge.gov.br/api/v3/agregados")

# name: (table, variable, filter). Category 200 = total, 72278 = street without trees.
# The names are stored in the database and read by sql/ranking.sql.
QUERIES = {
    "domicilios": (9585, 9599, "11275[91176]|14[200,72278]"),  # households
    "ensino": (10051, 13324, "3[490]|14[200,72278]"),  # schools
    "saude": (10051, 13324, "3[491]|14[200,72278]"),  # health facilities
}


def fetch(table, variable, category_filter, attempts=4):
    url = f"{API}/{table}/periodos/2022/variaveis/{variable}"
    # N6[N3[42]] = every city (N6) in Santa Catarina (state 42)
    params = {"localidades": "N6[N3[42]]", "classificacao": category_filter}
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(url, params=params, timeout=60)
            response.raise_for_status()
            return response.json()
        except requests.RequestException:
            if attempt == attempts:
                raise
            time.sleep(5 * attempt)


def main():
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        con.execute("create schema if not exists raw")
        con.execute("""create table if not exists raw.ibge_entorno (
            consulta text, coletado_em timestamptz default now(), resposta jsonb)""")
        for name, query in QUERIES.items():
            data = fetch(*query)
            con.execute(
                "insert into raw.ibge_entorno (consulta, resposta) values (%s, %s)",
                (name, json.dumps(data)),
            )
            print(name, len(data[0]["resultados"][0]["series"]), "cities")
            time.sleep(1)


if __name__ == "__main__":
    main()
