# Onde falta sombra em SC

Se uma cidade de Santa Catarina fosse plantar árvores hoje, por onde deveria começar?

Este projeto responde a essa pergunta com dados públicos. Para cada pedaço da cidade, cruzo três informações: quanto falta de árvore na rua, quanto a superfície esquenta e quem mora ali. O resultado é uma lista de áreas prioritárias e um mapa público.

## O problema

Santa Catarina tem a segunda menor arborização de ruas do país: 41%, contra 66% da média nacional ([NSC Total](https://www.nsctotal.com.br/noticias/brusque-e-a-cidade-menos-arborizada-do-brasil-mostra-levantamento-do-ibge)). O verão de 2026 começou com uma onda de calor que pôs o litoral em alerta vermelho ([NSC Total](https://www.nsctotal.com.br/tempo/onda-de-calor-de-ate-42c-coloca-sc-de-norte-a-sul-em-alerta-vermelho-e-defesa-civil-pede-atencao-na-vespera-de-natal)).

A falta de sombra também chega às escolas. A tabela mostra o percentual em via sem nenhuma árvore, nas áreas urbanas pesquisadas pelo Censo 2022:

| | Domicílios | Estabelecimentos de ensino |
| --- | --- | --- |
| São José | 85,2% | 81,5% |
| Brusque | 76,8% | 73,5% |
| Blumenau | 61,3% | 65,0% |
| Florianópolis | 54,9% | 50,9% |
| Joinville | 44,3% | 44,3% |
| **Santa Catarina** | **58,5%** | **62,5%** |

Fonte: IBGE, tabelas 9585 e 10051.

## O desafio técnico

Rua, quadra e satélite usam recortes diferentes. O IBGE observa cada trecho de rua e publica o resultado por setor censitário, que é um grupo de quadras. O satélite entrega a temperatura numa grade de 30 metros. O centro do projeto é encaixar um no outro.

A manhã de 25 de dezembro de 2026 mostra por que isso vale a pena. No centro de Joinville, a superfície estava a 50,3 °C. Numa área de mata a 2,7 km dali, estava a 36,6 °C.

![Joinville em 25 de dezembro de 2026: foto de satélite e temperatura da superfície](joinville-satelite.png)

Esses valores são pontos isolados. O projeto usa a mediana de cada setor.

A nuvem é a outra dificuldade. Entre 1º de novembro e 29 de dezembro de 2026, a busca retornou cinco passagens do satélite sobre Joinville, e só uma tinha menos de 40% de nuvem. Por isso, todas as passagens ficam registradas, e o descarte acontece depois, com uma regra clara.

## Dados

| Fonte | O que fornece | Cuidado |
| --- | --- | --- |
| IBGE, tabelas [9585](https://servicodados.ibge.gov.br/api/v3/agregados/9585/metadados) e [10051](https://servicodados.ibge.gov.br/api/v3/agregados/10051/metadados) | Domicílios, escolas e unidades de saúde em via sem árvore, por cidade | Retrato de 2022 |
| IBGE, [entorno por setor](https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/Agregados_por_Setores_Censitarios_Caracteristicas_urbanisticas_do_entorno_dos_domicilios/) | Árvores e outras características da rua | O arquivo cobre o Brasil: os setores de SC começam com 42 |
| IBGE, [renda](https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/Agregados_por_Setores_Censitarios_Rendimento_do_Responsavel/) e [demografia](https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/Agregados_por_Setores_Censitarios/Agregados_por_Setor_csv/) por setor | Renda do responsável, idade e número de moradores | Alguns valores são omitidos por sigilo |
| IBGE, [malha dos setores](https://ftp.ibge.gov.br/Censos/Censo_Demografico_2022/Agregados_por_Setores_Censitarios/malha_com_atributos/setores/gpkg/UF/) | O desenho de cada setor | Muda pouco: basta coletar uma vez |
| Landsat 8 e 9, pelo [Planetary Computer](https://planetarycomputer.microsoft.com/api/stac/v1/) | Temperatura da superfície e imagem da cidade | Nuvem inutiliza boa parte das passagens |
| OpenStreetMap (opcional) | Praças e pontos de ônibus | Acesso ainda não confirmado |

## Como um setor vira prioridade

Um setor entra na lista quando está no pior terço da cidade nos três critérios ao mesmo tempo:

| Critério | Medida |
| --- | --- |
| Falta sombra | percentual de domicílios em via sem árvore |
| Esquenta | temperatura mediana da superfície no verão, comparada com a da cidade |
| Tem menos recurso | renda do responsável pelo domicílio |

Dentro da lista, vêm primeiro os setores com mais crianças e idosos.

Para testar a regra, repito a conta com o pior quarto e com a pior metade. Os setores que aparecem nos três cortes são a recomendação mais segura.

Usar renda é uma escolha de política pública, não de estatística: entre dois lugares igualmente quentes e sem sombra, a prioridade vai para quem tem menos recurso para se proteger do calor.

## Arquitetura

```text
IBGE: ruas ─────┐
IBGE: pessoas ──┼─> coleta em Python
Landsat 8 e 9 ──┘         │
                          v
              camada bruta no PostgreSQL
                          │
                          v
        encaixe espacial com PostGIS e Python
                          │
                          v
               transformação com dbt
                          │
                          v
                     mapa público
```

O Censo entra uma vez. O satélite entra a cada passagem nova, com o Airflow cuidando da agenda, das novas tentativas e do aviso de falha.

```text
sombra-sc/
├── README.md
├── docker-compose.yml       PostgreSQL com PostGIS e Airflow
├── coleta/
│   ├── ibge_cidades.py
│   ├── ibge_setores.py
│   └── landsat.py
├── sql/
│   └── ranking.sql
├── espacial/
│   └── temperatura_setor.py
├── dags/
│   └── passagem_nova.py
├── dbt/
│   ├── models/staging/
│   ├── models/marts/
│   └── tests/
├── painel/
│   └── app.py               Streamlit
└── tests/                   pytest da coleta e da conversão
```

Esta é a estrutura final. Cada versão cria só a parte de que precisa.

## Tabelas

O setor censitário é a unidade que une tudo. A temperatura também leva a data da passagem, porque muda a cada imagem.

| Tabela | Uma linha por | Colunas principais |
| --- | --- | --- |
| `raw.ibge_entorno` | consulta e coleta | `consulta`, `coletado_em`, `resposta` (JSON) |
| `raw.landsat_passagem` | passagem do satélite | `cena_id`, `passou_em`, `pct_nuvem`, `caminho_arquivo` |
| `dim_municipio` | cidade | `geocode`, `nome` |
| `dim_setor` | setor | `cd_setor`, `geocode`, `bairro`, `geometria` |
| `stg_setor_pessoas` | setor | `moradores`, `renda_responsavel`, `criancas`, `idosos` |
| `fct_sombra_cidade` | cidade | `pct_domicilios`, `pct_ensino`, `pct_saude` |
| `fct_sombra_setor` | setor | `domicilios`, `pct_sem_arvore` |
| `fct_calor_setor` | setor e passagem | `temp_mediana`, `diferenca_cidade`, `pct_pixels_validos` |
| `mart_prioridade` | setor | `falta_sombra`, `esquenta`, `menos_recurso`, `posicao` |

## Etapas

O projeto avança em quatro versões, e cada uma funciona sozinha.

### Versão 1: ranking das 295 cidades

Compara as cidades de SC pelo percentual de domicílios, escolas e unidades de saúde em via sem árvore.

- Coleta na API do IBGE, com a resposta original guardada no PostgreSQL
- Consulta SQL que transforma o JSON em ranking
- Gráfico com as cidades maiores

**Concluída quando** qualquer pessoa consegue clonar o repositório, seguir o README e chegar aos números da tabela de abertura.

Coleta, em `coleta/ibge_cidades.py`:

```python
import json, os, time
import psycopg, requests

API = os.getenv("IBGE_URL", "https://servicodados.ibge.gov.br/api/v3/agregados")
# nome: (tabela, variável, filtro). 200 = total, 72278 = via sem árvores
CONSULTAS = {
    "domicilios": (9585, 9599, "11275[91176]|14[200,72278]"),
    "ensino": (10051, 13324, "3[490]|14[200,72278]"),
    "saude": (10051, 13324, "3[491]|14[200,72278]"),
}

def buscar(tabela, variavel, filtro, tentativas=4):
    url = f"{API}/{tabela}/periodos/2022/variaveis/{variavel}"
    params = {"localidades": "N6[N3[42]]", "classificacao": filtro}   # todas as cidades de SC
    for n in range(1, tentativas + 1):
        try:
            r = requests.get(url, params=params, timeout=60)
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            if n == tentativas:
                raise
            time.sleep(5 * n)

with psycopg.connect(os.environ["DATABASE_URL"]) as con:
    con.execute("create schema if not exists raw")
    con.execute("""create table if not exists raw.ibge_entorno (
        consulta text, coletado_em timestamptz default now(), resposta jsonb)""")
    for nome, consulta in CONSULTAS.items():
        dados = buscar(*consulta)
        con.execute("insert into raw.ibge_entorno (consulta, resposta) values (%s, %s)",
                    (nome, json.dumps(dados)))
        print(nome, len(dados[0]["resultados"][0]["series"]), "cidades")
        time.sleep(1)
```

Ranking, em `sql/ranking.sql`:

```sql
with ultima as (
  select distinct on (consulta) consulta, resposta
  from raw.ibge_entorno order by consulta, coletado_em desc
), valores as (
  select consulta,
         s -> 'localidade' ->> 'id'   as geocode,
         s -> 'localidade' ->> 'nome' as cidade,
         r -> 'classificacoes' -> 1 -> 'categoria' ? '72278' as sem_arvore,
         case when s -> 'serie' ->> '2022' = '-' then 0            -- no IBGE, "-" é zero
              when s -> 'serie' ->> '2022' ~ '^[0-9]+$'
              then (s -> 'serie' ->> '2022')::numeric end as valor  -- "X" e "..." viram nulo
  from ultima
  cross join lateral jsonb_array_elements(resposta -> 0 -> 'resultados') as r
  cross join lateral jsonb_array_elements(r -> 'series') as s
)
select geocode, cidade,
       max(valor) filter (where consulta = 'domicilios' and not sem_arvore) as domicilios,
       round(100 * max(valor) filter (where consulta = 'domicilios' and sem_arvore)
           / nullif(max(valor) filter (where consulta = 'domicilios' and not sem_arvore), 0), 1) as pct_domicilios,
       round(100 * max(valor) filter (where consulta = 'ensino' and sem_arvore)
           / nullif(max(valor) filter (where consulta = 'ensino' and not sem_arvore), 0), 1) as pct_ensino,
       round(100 * max(valor) filter (where consulta = 'saude' and sem_arvore)
           / nullif(max(valor) filter (where consulta = 'saude' and not sem_arvore), 0), 1) as pct_saude
from valores
group by geocode, cidade
order by pct_domicilios desc nulls last;
```

### Versão 2: uma cidade, setor por setor

Desce do município para o setor censitário. Joinville é a primeira candidata, porque já tem uma imagem de satélite com pouca nuvem.

- Árvores, renda, idade e malha dos setores, filtradas para a cidade
- Malha no PostGIS, unida aos dados pelo código do setor
- Testes de setor único, de percentual entre 0 e 100 e de setor urbano sem desenho
- Mapa da falta de sombra

**Concluída quando** a soma dos setores chega perto do percentual da cidade na versão 1, com a diferença explicada pelos valores sob sigilo.

### Versão 3: temperatura por satélite

Acrescenta o calor e automatiza a rotina.

- Registro de todas as passagens do Landsat, inclusive as com nuvem
- Descarte dos pixels com nuvem pela banda `qa_pixel`
- Conversão para °C: `valor × 0,00341802 + 149 − 273,15`
- Mediana por setor, com `rasterstats` ou `exactextract`
- Agendamento no Airflow, com novas tentativas e aviso de falha

**Concluída quando** uma passagem nova entra no banco sem intervenção e o teste automático converte o valor 51043, do centro de Joinville, em 50,3 °C.

### Versão 4: por onde começar a plantar

Junta tudo na resposta à pergunta inicial.

- Lista de setores pelos três critérios
- Total de moradores, crianças e idosos alcançados
- Comparação entre os três cortes
- Mapa no Streamlit, com a data da última imagem

**Concluída quando** alguém de fora da área abre o link no celular e consegue explicar por que um setor está na lista.

## Limites e cuidados com os dados

- **Superfície não é ar.** O satélite mede telhado, asfalto e copa de árvore. O texto e o mapa dizem sempre "temperatura da superfície".
- **A imagem é da manhã.** A de Joinville é das 10h11. Ela mostra o contraste entre lugares, não o pico da tarde.
- **As datas são diferentes.** As árvores são de 2022 e o calor é de 2026. Uma rua arborizada depois do Censo ainda aparece sem sombra.
- **Nem toda árvore conta.** O IBGE considera árvores na via, a partir de 1,70 m. Quintal e mata vizinha ficam de fora.
- **Galpões esquentam muito.** Um ponto na zona industrial de Joinville marcou 57,3 °C, contra 46,3 °C num bairro residencial. Por isso a lista considera também quem mora em cada setor.
- **Traço é zero, X é sigilo.** Na API do IBGE, `-` significa zero. Nos arquivos por setor, `X` esconde valores para proteger moradores.
- **Cidades pequenas distorcem o ranking.** Abdon Batista tem só 441 domicílios na pesquisa, então o ranking precisa de um mínimo.
- **O código do setor é texto.** Como número, pode perder os últimos dígitos.

## O que o projeto não afirma

- Não diz que a falta de árvore causa o calor. Telhado, asfalto e densidade também pesam.
- Não substitui um plano de arborização. Calçada estreita, fiação e rede enterrada decidem se dá para plantar.
- Não expõe pessoas. Setores com poucos moradores ficam fora do mapa.

## Situação em 29 de dezembro de 2026

- As consultas ao IBGE por cidade e ao catálogo do satélite responderam.
- O código da versão 1 rodou com uma amostra das respostas. Falta rodar contra a API real.
- Os arquivos por setor estão publicados, mas falta baixar e conferir as colunas.

## Créditos

Dados do IBGE e do Landsat (USGS), este último acessado pelo Microsoft Planetary Computer.
