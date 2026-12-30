\# Versão 1: ranking das 295 cidades



\## Construir

\- PostgreSQL 16 com Docker

\- coleta/ibge\_cidades.py e sql/ranking.sql, a partir da proposta

\- dados/ranking.csv, gerado com a API real do IBGE



\## Fora do escopo

Airflow, dbt, PostGIS, satélite, Streamlit



\## Pronto quando

\- 295 cidades, sem repetição, mesmo rodando a coleta duas vezes

\- % sem árvore (domicílios / ensino / saúde):

&#x20; - São José 85,2 / 81,5 / 75,0

&#x20; - Brusque 76,8 / 73,5 / 69,3

&#x20; - Joinville 44,3 / 44,3 / 34,4

