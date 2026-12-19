-- Fails (returns a row) unless billing has exactly one row.
select count(*) as n from {{ ref('stg_assumptions__billing') }} having count(*) <> 1
