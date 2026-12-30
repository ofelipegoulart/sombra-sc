# Where shade is missing in Santa Catarina

If a city in Santa Catarina (a state in southern Brazil) were to plant trees today, where should it start?

This project answers that with public data. For each part of a city, it crosses three things: how many street trees are missing, how hot the surface gets, and who lives there. The result is a list of priority areas and a public map.

## The problem

According to [NSC Total](https://www.nsctotal.com.br/noticias/brusque-e-a-cidade-menos-arborizada-do-brasil-mostra-levantamento-do-ibge) (in Portuguese), Santa Catarina has the second lowest share of tree-lined streets in the country: 41%, against a national average of 66%. The 2026 summer began with a heat wave that put the coast on red alert ([NSC Total](https://www.nsctotal.com.br/tempo/onda-de-calor-de-ate-42c-coloca-sc-de-norte-a-sul-em-alerta-vermelho-e-defesa-civil-pede-atencao-na-vespera-de-natal), in Portuguese).

The lack of shade also reaches schools. The table shows the percentage on streets with no trees at all, in the urban areas surveyed by the 2022 Census:

| | Households | Schools |
| --- | --- | --- |
| São José | 85.2% | 81.5% |
| Brusque | 76.8% | 73.5% |
| Blumenau | 61.3% | 65.0% |
| Florianópolis | 54.9% | 50.9% |
| Joinville | 44.3% | 44.3% |
| **Santa Catarina** | **58.5%** | **62.5%** |

Source: IBGE (Brazil's national statistics institute), tables 9585 and 10051.

## The technical challenge

Streets, blocks and satellite pixels cut the city in different ways. IBGE observes each stretch of street and publishes the result by census tract, which is a group of blocks. The satellite delivers temperature on a 30-meter grid. The core of the project is fitting one into the other.

The morning of December 25, 2026 shows why it is worth it. In downtown Joinville, the surface was at 50.3 °C. In a forested area 2.7 km away, it was at 36.6 °C.

![Joinville on December 25, 2026: satellite image and surface temperature](joinville-satellite.png)

*Illustrative. Landsat 9 scene LC09_L2SP_220078_20261225_02_T1, band lwir11, via Microsoft Planetary Computer. Single-pixel readings of surface, not air, temperature: value \* 0.00341802 + 149 - 273.15. A script to reproduce it is planned for Version 3.*

These values are single points. The project uses the median of each tract.

Clouds are the other difficulty. Between November 1 and December 29, 2026, the search returned five satellite passes over Joinville, and only one had less than 40% cloud cover. So every pass is recorded, and discarding happens later, with a clear rule.

## Data

| Source | What it provides | Caveat |
| --- | --- | --- |
| IBGE, tables [9585](https://servicodados.ibge.gov.br/api/v3/agregados/9585/metadados) and [10051](https://servicodados.ibge.gov.br/api/v3/agregados/10051/metadados) | Households, schools and health facilities on streets with no trees, by city | A 2022 snapshot |
| IBGE, [street surroundings by tract](https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/Agregados_por_Setores_Censitarios_Caracteristicas_urbanisticas_do_entorno_dos_domicilios/) | Trees and other street features | The file covers all of Brazil: tracts in Santa Catarina start with 42 |
| IBGE, [income](https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/Agregados_por_Setores_Censitarios_Rendimento_do_Responsavel/) and [demographics](https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/Agregados_por_Setores_Censitarios/Agregados_por_Setor_csv/) by tract | Income of the head of household, age and number of residents | Some values are withheld for confidentiality |
| IBGE, [tract boundaries](https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/Agregados_por_Setores_Censitarios/malha_com_atributos/setores/gpkg/UF/) | The shape of each tract | Changes little: collecting once is enough |
| Landsat 8 and 9, through the [Planetary Computer](https://planetarycomputer.microsoft.com/api/stac/v1/) | Surface temperature and city imagery | Clouds ruin many of the passes |
| OpenStreetMap (optional) | Squares and bus stops | Access not yet confirmed |

## How a tract becomes a priority

A tract enters the list when it is in the city's worst third on all three criteria at once:

| Criterion | Measure |
| --- | --- |
| Lacks shade | percentage of households on streets with no trees |
| Gets hot | median summer surface temperature, compared with the city's |
| Has fewer resources | income of the head of household |

Within the list, tracts with more children and older people come first.

To test the rule, the calculation is repeated with the worst quarter and the worst half. Tracts that appear in all three cuts are the safest recommendation.

Using income is a public policy choice, not a statistical one: between two places equally hot and without shade, priority goes to those with fewer resources to protect themselves from the heat.

## Architecture

```text
IBGE: streets ──┐
IBGE: people ───┼─> collection in Python
Landsat 8 and 9 ┘         │
                          v
              raw layer in PostgreSQL
                          │
                          v
        spatial join with PostGIS and Python
                          │
                          v
              transformation with dbt
                          │
                          v
                     public map
```

The Census is loaded once. The satellite comes in with every new pass, with Airflow handling the schedule, the retries and the failure alert.

```text
sombra-sc/
├── README.md
├── docker-compose.yml       PostgreSQL with PostGIS and Airflow
├── collect/
│   ├── ibge_cities.py
│   ├── ibge_tracts.py
│   └── landsat.py
├── sql/
│   └── ranking.sql
├── scripts/
│   └── plot_ranking.py
├── spatial/
│   └── tract_temperature.py
├── dags/
│   └── new_pass.py
├── dbt/
│   ├── models/staging/
│   ├── models/marts/
│   └── tests/
├── dashboard/
│   └── app.py               Streamlit
└── tests/                   pytest for collection and conversion
```

This is the final structure. Each version creates only the part it needs.

## Tables

The census tract is the unit that ties everything together. Temperature also carries the date of the pass, because it changes with every image.

| Table | One row per | Main columns |
| --- | --- | --- |
| `raw.ibge_surroundings` | query and collection | `query`, `collected_at`, `response` (JSON) |
| `raw.landsat_scene` | satellite pass | `scene_id`, `passed_at`, `pct_cloud`, `file_path` |
| `dim_city` | city | `geocode`, `name` |
| `dim_tract` | tract | `tract_code`, `geocode`, `neighborhood`, `geometry` |
| `stg_tract_people` | tract | `residents`, `head_income`, `children`, `elderly` |
| `fct_shade_city` | city | `pct_households`, `pct_schools`, `pct_health` |
| `fct_shade_tract` | tract | `households`, `pct_no_trees` |
| `fct_heat_tract` | tract and pass | `median_temp`, `city_difference`, `pct_valid_pixels` |
| `mart_priority` | tract | `lacks_shade`, `gets_hot`, `fewer_resources`, `position` |

## Stages

The project advances in four versions, and each one works on its own.

### Version 1: ranking of the 295 cities

Compares the cities of Santa Catarina by the percentage of households, schools and health facilities on streets with no trees.

- Collection from the IBGE API, with the original response stored in PostgreSQL ([collect/ibge_cities.py](../collect/ibge_cities.py))
- SQL query that turns the JSON into a ranking ([sql/ranking.sql](../sql/ranking.sql), result in [data/ranking.csv](../data/ranking.csv))
- Chart of the larger cities ([scripts/plot_ranking.py](../scripts/plot_ranking.py), result in [ranking.png](ranking.png))

**Done when** anyone can clone the repository, follow the README and reach the numbers in the opening table.

### Version 2: one city, tract by tract

Goes down from the city to the census tract. Joinville is the first candidate, because it already has a satellite image with few clouds.

- Trees, income, age and tract boundaries, filtered to the city
- Boundaries in PostGIS, joined to the data by tract code
- Tests for unique tracts, percentages between 0 and 100, and urban tracts with no shape
- Map of missing shade

**Done when** the sum of the tracts comes close to the city percentage from version 1, with the difference explained by the confidential values.

### Version 3: temperature from satellite

Adds heat and automates the routine.

- A record of every Landsat pass, including cloudy ones
- Cloudy pixels discarded using the `qa_pixel` band
- Conversion to °C: `value × 0.00341802 + 149 − 273.15`
- Median per tract, with `rasterstats` or `exactextract`
- Scheduling in Airflow, with retries and failure alerts

**Done when** a new pass enters the database without intervention and the automated test converts the value 51043, from downtown Joinville, into 50.3 °C.

### Version 4: where to start planting

Puts everything together to answer the opening question.

- List of tracts by the three criteria
- Total residents, children and older people reached
- Comparison of the three cuts
- Map in Streamlit, with the date of the latest image

**Done when** someone outside the field opens the link on a phone and can explain why a tract is on the list.

## Limits and data caveats

- **Surface is not air.** The satellite measures roofs, asphalt and tree canopy. The text and the map always say "surface temperature".
- **The image is from the morning.** The Joinville one is from 10:11 a.m. It shows the contrast between places, not the afternoon peak.
- **The dates differ.** The trees are from 2022 and the heat from 2026. A street planted after the Census still shows up without shade.
- **Not every tree counts.** IBGE counts trees on the street, from 1.70 m tall. Backyards and neighboring forest are left out.
- **Warehouses get very hot.** A point in Joinville's industrial zone reached 57.3 °C, against 46.3 °C in a residential neighborhood. That is why the list also considers who lives in each tract.
- **A dash is zero, X is confidential.** In the IBGE API, `-` means zero. In the tract files, `X` hides values to protect residents.
- **Small cities distort the ranking.** Abdon Batista has only 441 households in the survey, so comparisons need a minimum.
- **The tract code is text.** As a number, it can lose its last digits.

## What the project does not claim

- It does not say that missing trees cause the heat. Roofs, asphalt and density also matter.
- It does not replace a tree planting plan. Narrow sidewalks, overhead wires and buried utilities decide whether planting is possible.
- It does not expose people. Tracts with few residents are left off the map.

## Status as of December 29, 2026

- Version 1 ran against the real IBGE API. The ranking has 295 cities, the reference numbers match and the tests pass.
- The chart of the larger cities is in [ranking.png](ranking.png).
- The satellite catalog query responded. Satellite processing has not been built yet.
- The tract files are published, but they still need to be downloaded and their columns checked.

## Credits

Data from IBGE and Landsat (USGS), the latter accessed through the Microsoft Planetary Computer.
