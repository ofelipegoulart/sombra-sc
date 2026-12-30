# sombra-sc

Where are street trees missing in Santa Catarina, Brazil?

Version 1 ranks the 295 cities of the state by the share of households, schools
and health facilities on streets without trees (IBGE, 2022 Census, tables 9585
and 10051). The result is in [`data/ranking.csv`](data/ranking.csv).

| CSV column | Meaning |
| --- | --- |
| `geocode` | IBGE city code |
| `cidade` | city name |
| `domicilios` | households surveyed |
| `pct_domicilios` | % of households on streets without trees |
| `pct_ensino` | % of schools on streets without trees |
| `pct_saude` | % of health facilities on streets without trees |

Small cities can top the ranking with very few households, so check
`domicilios` before comparing them.

## Run it

You need Docker (running), Python 3.10+ and Git. Run these from the project folder.

1. Create `.env` from the example and set your own password in both lines:

   ```sh
   cp .env.example .env
   ```

2. Start the database and install the dependencies:

   ```sh
   docker compose up -d --wait
   python -m venv .venv
   ```

3. Activate the environment: `.venv\Scripts\Activate.ps1` on Windows
   (PowerShell), or `source .venv/bin/activate` on Linux and macOS. Then:

   ```sh
   pip install -r requirements.txt
   ```

4. Collect from the IBGE API, build the ranking and test it:

   ```sh
   python collect/ibge_cities.py
   docker compose exec -T db psql -U sombra -d sombra -v ON_ERROR_STOP=1 --csv -f /sql/ranking.sql -o /data/ranking.csv
   python -m pytest
   ```

The database listens on port 5433. To stop it, run `docker compose down`.
