-- Rank cities by the share of households, schools and health facilities
-- on streets without trees. Only the latest collection of each query is used.
with latest as (
  select distinct on (consulta) consulta, resposta
  from raw.ibge_entorno order by consulta, coletado_em desc
), readings as (
  select consulta,
         s -> 'localidade' ->> 'id'   as geocode,
         s -> 'localidade' ->> 'nome' as cidade,
         r -> 'classificacoes' -> 1 -> 'categoria' ? '72278' as no_trees,
         case when s -> 'serie' ->> '2022' = '-' then 0            -- in IBGE, "-" is zero
              when s -> 'serie' ->> '2022' ~ '^[0-9]+$'
              then (s -> 'serie' ->> '2022')::numeric end as amount  -- "X" and "..." become null
  from latest
  cross join lateral jsonb_array_elements(resposta -> 0 -> 'resultados') as r
  cross join lateral jsonb_array_elements(r -> 'series') as s
)
select geocode, cidade,
       max(amount) filter (where consulta = 'domicilios' and not no_trees) as domicilios,
       round(100 * max(amount) filter (where consulta = 'domicilios' and no_trees)
           / nullif(max(amount) filter (where consulta = 'domicilios' and not no_trees), 0), 1) as pct_domicilios,
       round(100 * max(amount) filter (where consulta = 'ensino' and no_trees)
           / nullif(max(amount) filter (where consulta = 'ensino' and not no_trees), 0), 1) as pct_ensino,
       round(100 * max(amount) filter (where consulta = 'saude' and no_trees)
           / nullif(max(amount) filter (where consulta = 'saude' and not no_trees), 0), 1) as pct_saude
from readings
group by geocode, cidade
order by pct_domicilios desc nulls last, geocode;
