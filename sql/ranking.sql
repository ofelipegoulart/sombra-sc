-- Rank cities by the share of households, schools and health facilities
-- on streets without trees. Only the latest collection of each query is used.
-- Keys such as 'resultados' and 'localidade' are IBGE field names.
with latest as (
  select distinct on (query) query, response
  from raw.ibge_surroundings order by query, collected_at desc
), readings as (
  select query,
         s -> 'localidade' ->> 'id'   as geocode,
         s -> 'localidade' ->> 'nome' as city,
         r -> 'classificacoes' -> 1 -> 'categoria' ? '72278' as no_trees,
         case when s -> 'serie' ->> '2022' = '-' then 0            -- in IBGE, "-" is zero
              when s -> 'serie' ->> '2022' ~ '^[0-9]+$'
              then (s -> 'serie' ->> '2022')::numeric end as amount  -- "X" and "..." become null
  from latest
  cross join lateral jsonb_array_elements(response -> 0 -> 'resultados') as r
  cross join lateral jsonb_array_elements(r -> 'series') as s
)
select geocode, city,
       max(amount) filter (where query = 'households' and not no_trees) as households,
       round(100 * max(amount) filter (where query = 'households' and no_trees)
           / nullif(max(amount) filter (where query = 'households' and not no_trees), 0), 1) as pct_households,
       round(100 * max(amount) filter (where query = 'schools' and no_trees)
           / nullif(max(amount) filter (where query = 'schools' and not no_trees), 0), 1) as pct_schools,
       round(100 * max(amount) filter (where query = 'health' and no_trees)
           / nullif(max(amount) filter (where query = 'health' and not no_trees), 0), 1) as pct_health
from readings
group by geocode, city
order by pct_households desc nulls last, geocode;
