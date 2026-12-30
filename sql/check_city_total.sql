select
  sum(households)                 as total_households,
  sum(households_no_trees)                  as total_no_trees,
  round(100.0 * sum(households_no_trees)/sum(households), 1)                 as pct_no_trees,
  sum(households_trees_not_declared) as total_not_declared,
  count(*) - count(households) as tracts_without_data
from tracts;