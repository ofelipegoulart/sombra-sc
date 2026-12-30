# sombra-sc

**Where are street trees missing in Santa Catarina?** ("Sombra" is Portuguese for shade.)

- **Santa Catarina (SC)** is a state in southern Brazil, with 295 cities.
- **IBGE** is Brazil's national statistics institute, which runs the Census.
- A **census tract** is a small area, usually a group of blocks, used to collect and publish Census data.

![Share of households on streets with no trees in the 15 largest cities of Santa Catarina with 10,000 or more surveyed households](docs/ranking.png)

In the urban areas surveyed by the 2022 Census, 58.5% of households in the state
were on streets with no trees. Among the cities in the chart, the share goes from
28.1% (Balneário Camboriú) to 85.2% (São José).

## Why it matters

Street trees give shade. In the 2022 Census, 58.5% of surveyed households in Santa
Catarina were on streets with no trees, against 33.2% in Brazil as a whole
([IBGE table 9585](https://servicodados.ibge.gov.br/api/v3/agregados/9585/metadados)). Among the 27 states, only Sergipe has a higher share.

Surfaces in a city can differ a lot in temperature. On the morning of
December 25, 2026, the satellite measured 50.3 °C at a point in downtown
Joinville and 36.6 °C in a forested area 2.7 km away.

![Satellite image and surface temperature of Joinville](docs/joinville-satellite.png)

*Illustrative. Landsat 9 scene LC09_L2SP_220078_20261225_02_T1, band lwir11, via Microsoft Planetary Computer. Single-pixel readings of surface, not air, temperature: value \* 0.00341802 + 149 - 273.15. A script to reproduce it is planned for Version 3.*

These are single points on one day. They do not show that missing street trees
cause the difference, and this version does not analyze temperature.

## What is in the data

[`data/ranking.csv`](data/ranking.csv) has one row for each of the 295 cities:

| Column | Meaning |
| --- | --- |
| `geocode` | IBGE city code |
| `city` | city name |
| `households` | households surveyed |
| `pct_households` | % of households on streets with no trees |
| `pct_schools` | % of schools on streets with no trees |
| `pct_health` | % of health facilities on streets with no trees |

**Why is Paial in the CSV but not in the chart?** Paial ranks first in the CSV,
with 100% of its households on streets with no trees, but it has only 196
surveyed households. The CSV lists every city. The chart only takes cities with
10,000 or more, so that very small places are not compared with large ones.

## Census tracts (Version 2, in progress)

For Florianópolis, the four IBGE files by census tract are joined into the
`tracts` table, one row per tract, and shown on the map below.

The column `median_income_heads_with_income` is the **median monthly income of
household heads who have an income**. It is not family income: it leaves out
what other residents earn, and heads with no income.

## The map

![Map of Florianópolis by census tract, colored by the share of households on streets with no trees, with one tract selected](docs/map.png)

The map is a static page in [`map/`](map/). Open it with one command, from the
project folder. No server or database is needed:

| System | Command |
| --- | --- |
| Windows | `start map/index.html` |
| macOS | `open map/index.html` |
| Linux | `xdg-open map/index.html` |

It works in Portuguese and English. The street map behind the tracts comes from
[OpenFreeMap](https://openfreemap.org) © [OpenMapTiles](https://openmaptiles.org),
with data from [OpenStreetMap](https://www.openstreetmap.org/copyright); without
internet, the tracts still show. Tracts with fewer than 30 surveyed households,
or gray with 1 to 29 occupied households, show only the
neighborhood and why they are gray. The 8 water tracts (no residents) are not
drawn. Neighborhood and street names appear above the colors.

Trees counted in 2022, on public streets only. Backyards and nearby forest are
not included.

## Run it

You need Docker (running), Python 3.10+ and Git. Run these from the project folder.

1. Create `.env` from the example and set your own password in both lines:

   ```sh
   cp .env.example .env
   ```

2. Start the database and create a Python environment:

   ```sh
   docker compose up -d --wait
   python -m venv .venv
   ```

3. Activate it with `.venv\Scripts\Activate.ps1` on Windows (PowerShell), or
   `source .venv/bin/activate` on Linux and macOS. Then:

   ```sh
   pip install -r requirements.txt
   ```

4. Collect from the IBGE API, build the ranking, draw the chart, load the census
   tracts (the download is about 165 MB), export the map data and test:

   ```sh
   python collect/ibge_cities.py
   docker compose exec -T db psql -U sombra -d sombra -v ON_ERROR_STOP=1 --csv -f /sql/ranking.sql -o /data/ranking.csv
   python scripts/plot_ranking.py
   python collect/download_tract_files.py
   python collect/ibge_tracts.py
   python scripts/export_map.py
   pytest
   ```

The database listens on port 5433. To stop it, run `docker compose down`.

## Decisions

- **Raw responses are kept.** The IBGE answer is stored in PostgreSQL as it
  arrived, and the ranking is computed from it in SQL.
- **Only the latest collection counts,** so collecting twice does not duplicate cities.
- **IBGE symbols:** `-` means zero; `X` and `...` are treated as missing values.
- **Chart cutoff:** of the cities with 10,000+ surveyed households, only the 15
  with the most households are drawn. It is **not** a list of the 15 worst:
  some smaller cities have higher shares than most of those shown.
- **Statewide figure:** the 58.5% is IBGE's figure for the whole state, not an
  average of the city percentages.

## Limitations

- **Nearby forest is not counted.** The survey covers street trees, not
  hillsides or backyards. A neighborhood next to a forest, such as Saco dos
  Limões, may be cooler than its number suggests.
  IBGE disregards elements inside lots and buildings, especially for trees
  ([survey publication](https://biblioteca.ibge.gov.br/visualizacao/livros/liv102168.pdf),
  in Portuguese, p. 18).
- **Busy streets with few homes weigh little.** The percentage counts
  households, not people passing by. A commercial street without shade can
  affect many workers and bus riders and barely change the result.
- **Only one side of the street counts.** IBGE recorded trees on the
  household's own block face and on the central median, not on the opposite
  sidewalk.
- **It counts trees, not shade.** Trees under 1.70 m were left out, and the
  data does not describe canopy size.
- **The data comes from the 2022 Census.** Trees planted or cut since then
  do not appear.
- It covers the surveyed urban areas only.
- A city percentage hides differences between neighborhoods.
- Percentages from small cities rest on few households, schools or health facilities.

## Roadmap

1. **City ranking** (this version, done).
2. One city, tract by tract, starting with Florianópolis (in progress).
3. Surface temperature from Landsat satellite images.
4. A map of where to start planting.

Details in the [proposal](docs/proposal.md).

## Credits and license

Data from [IBGE](https://www.ibge.gov.br/) (2022 Census, tables 9585 and 10051).
Satellite image: Landsat 9 (USGS), via Microsoft Planetary Computer.
Map library: [MapLibre GL JS](https://maplibre.org) 5.24.1, under its own
[license](map/vendor/LICENSE.txt).

The code is under the [MIT License](LICENSE). The data belongs to its sources,
and the license does not cover it.
