"""Download the IBGE census tract files listed in SPEC.md into data/raw/."""

from pathlib import Path
from urllib.parse import unquote

import requests

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
BASE = "https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/"
TREES = "Agregados_por_Setores_Censitarios_Caracteristicas_urbanisticas_do_entorno_dos_domicilios/"
INCOME = "Agregados_por_Setores_Censitarios_Rendimento_do_Responsavel/"
TRACTS = "Agregados_por_Setores_Censitarios/"

PATHS = [
    TREES + "Agregados_por_Setor_csv/Agregados_por_setores_entorno_domic%c3%adlios_BR.zip",
    TREES + "dicionarios_de_dados_entorno.zip",
    INCOME + "Agregados_por_setores_renda_responsavel_BR_20260508_csv.zip",
    INCOME + "dicionario_de_dados_renda_responsavel_20260508.xlsx",
    TRACTS + "Agregados_por_Setor_csv/Agregados_por_setores_demografia_BR.zip",
    TRACTS + "dicionario_de_dados_agregados_por_setores_censitarios_20261113.xlsx",
    TRACTS + "malha_com_atributos/setores/gpkg/UF/SC/SC_setores_CD2022.gpkg",
]


def download(path):
    target = RAW / unquote(path.rsplit("/", 1)[-1])
    if target.exists():
        print("already there:", target.name)
        return
    partial = target.with_name(target.name + ".part")  # never keep half a file
    with requests.get(BASE + path, stream=True, timeout=120) as response:
        response.raise_for_status()
        with open(partial, "wb") as file:
            for chunk in response.iter_content(1 << 20):
                file.write(chunk)
    partial.replace(target)
    print("downloaded:", target.name, f"{target.stat().st_size / 1e6:.1f} MB")


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    for path in PATHS:
        download(path)


if __name__ == "__main__":
    main()
