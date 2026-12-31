---
title: Date spines and filling gaps
minutes: 30
job: Every trend chart and monthly report you hand over needs one row per day or month, including the days when nothing happened, and a date spine is how you guarantee that.
objectives:
  - Explain why GROUP BY on a date silently drops periods with no rows
  - Generate a daily or monthly date spine with a recursive CTE
  - LEFT JOIN facts to a spine and turn missing periods into zeros with COALESCE
  - Build a complete grid of periods by category with a CROSS JOIN
review: GROUP BY only returns periods that have rows, so start from a generated date spine and LEFT JOIN the data onto it, using COALESCE to turn the gaps into zeros.
---

The store operations lead asks: "Show me Brightcart Kochi's orders for every month of 2025, so I can put it on a
chart next to the other stores." You group by month, paste the result into a chart, and nobody notices that two
months are missing. The line jumps straight from January to March, and the average per month comes out too high.
This lesson fixes that problem at its root.

## GROUP BY cannot invent missing periods

`GROUP BY` builds one group for each value that exists in the data. A month with no orders has no rows, so it has
no group, so it does not appear at all. It does not come back as zero.

```sql Brightcart Kochi (store 10) orders per month in 2025
SELECT strftime('%Y-%m', order_date) AS order_month,
       COUNT(*) AS orders
FROM orders
WHERE store_id = 10
  AND order_date >= '2025-01-01' AND order_date < '2026-01-01'
GROUP BY order_month
ORDER BY order_month;
```

The result has 10 rows, not 12: February and June are missing. Anyone who reads "average orders per month" from
this result divides by 10 instead of 12.

The same thing happens at day level. Brightcart took orders on most days of 2025, but not all of them:

```sql Days in 2025 with at least one order
SELECT COUNT(DISTINCT date(order_date)) AS days_with_orders
FROM orders
WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01';
```

The answer is 358. A year has 365 days, so 7 days are invisible in any daily report built with `GROUP BY` alone.

## Generating a date spine with a recursive CTE

A **date spine** (also called a calendar table or date scaffold) is a list of every period in a range, one row per
day or month, generated independently of the data. A recursive CTE produces it: the anchor row is the first date,
and the recursive part adds one day until it reaches the last date.

```sql Every day of January 2025
WITH RECURSIVE days(day) AS (
  SELECT '2025-01-01'                       -- anchor: the first day
  UNION ALL
  SELECT date(day, '+1 day')                -- recursive step: the next day
  FROM days
  WHERE day < '2025-01-31'                  -- stop condition
)
SELECT day
FROM days;
```

The result has exactly 31 rows. The `WHERE` in the recursive part is the stop condition: the step runs only while
the previous day is before 31 January, so the last row produced is `2025-01-31`.

A monthly spine works the same way with `'+1 month'`. Store month starts (`2025-01-01`) rather than labels such as
`2025-01`, because date functions accept a full date and you can always format it later.

```sql Every month start of 2025
WITH RECURSIVE months(month_start) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month')
  FROM months
  WHERE month_start < '2025-12-01'
)
SELECT month_start,
       strftime('%Y-%m', month_start) AS month_label
FROM months;
```

> [!tip] Step from the first of the month
> Always add months to the first day of a month. Adding one month to 31 January gives 3 March in SQLite (and
> 28 February in PostgreSQL), so a spine anchored on the 31st drifts. Month starts never have this problem.

## LEFT JOIN the data onto the spine

With the spine in hand, the pattern is always the same:

1. Aggregate the facts to the spine's grain (one row per day or month) in a CTE.
2. `LEFT JOIN` that CTE onto the spine, so every spine row survives.
3. Wrap the measure in `COALESCE(..., 0)`, because periods with no data come back as `NULL`.

```sql Store 10 orders for all 12 months of 2025
WITH RECURSIVE months(month_start) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
),
store_orders AS (
  SELECT date(order_date, 'start of month') AS month_start,
         COUNT(*) AS orders
  FROM orders
  WHERE store_id = 10
  GROUP BY month_start
)
SELECT strftime('%Y-%m', m.month_start) AS order_month,
       COALESCE(s.orders, 0) AS orders
FROM months AS m
LEFT JOIN store_orders AS s ON s.month_start = m.month_start
ORDER BY m.month_start;
```

Now there are 12 rows, and February and June show 0. Notice that the date filter lives in the spine, not in the
`store_orders` CTE: the spine decides which periods appear, and the join keeps only the facts that match them.

Both sides of the join must use the same format. `date(order_date, 'start of month')` turns
`2025-03-14 10:22:05` into `2025-03-01`, which matches the spine exactly.

## Finding the days with no activity

The spine is also the easiest way to list the gaps themselves, using the anti-join pattern (`LEFT JOIN ... WHERE
right side IS NULL`):

```sql Days in 2025 with no orders at all
WITH RECURSIVE days(day) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(day, '+1 day') FROM days WHERE day < '2025-12-31'
),
daily AS (
  SELECT date(order_date) AS day, COUNT(*) AS orders
  FROM orders
  GROUP BY date(order_date)
)
SELECT d.day
FROM days AS d
LEFT JOIN daily AS o ON o.day = d.day
WHERE o.day IS NULL
ORDER BY d.day;
```

This returns the 7 missing days. In a data-quality review, a run of empty days in the middle of busy weeks usually
means a broken data feed rather than a quiet week, so this query is worth keeping.

> [!mistake] Filtering the joined table in WHERE
> `FROM months m LEFT JOIN orders o ON ... WHERE o.store_id = 10` throws away every spine row where `o` is
> `NULL`, which turns the LEFT JOIN back into an inner join and deletes the zero months you wanted. Put conditions
> on the right-hand table in a pre-aggregated CTE (as above) or in the `ON` clause, never in `WHERE`.

## Complete grids: spine CROSS JOIN categories

Often you need every period for every category, such as each store for each month. `CROSS JOIN` the spine with
the list of categories first, then `LEFT JOIN` the facts on both keys.

```sql Orders per store per month, Q1 2025, zeros included
WITH RECURSIVE months(month_start) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-03-01'
),
store_month AS (
  SELECT store_id,
         date(order_date, 'start of month') AS month_start,
         COUNT(*) AS orders
  FROM orders
  WHERE store_id IS NOT NULL
  GROUP BY store_id, month_start
)
SELECT s.store_name,
       strftime('%Y-%m', m.month_start) AS order_month,
       COALESCE(sm.orders, 0) AS orders
FROM months AS m
CROSS JOIN stores AS s
LEFT JOIN store_month AS sm
       ON sm.store_id = s.store_id
      AND sm.month_start = m.month_start
ORDER BY s.store_id, m.month_start;
```

The result always has 10 stores x 3 months = 30 rows. This is the shape BI tools and moving-average windows need.

## Why gaps break window functions

Window functions count rows, not days. `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` means "the last 7 rows". If two
days are missing, those 7 rows cover 9 calendar days, and `LAG(x, 1)` compares with whatever row came before, not
with yesterday. Filling the spine first makes "7 rows" mean "7 days".

```sql 7-day average of daily orders, February 2025, on a complete spine
WITH RECURSIVE days(day) AS (
  SELECT '2025-01-26'
  UNION ALL
  SELECT date(day, '+1 day') FROM days WHERE day < '2025-02-28'
),
daily AS (
  SELECT date(order_date) AS day, COUNT(*) AS orders
  FROM orders
  GROUP BY date(order_date)
),
filled AS (
  SELECT d.day, COALESCE(o.orders, 0) AS orders
  FROM days AS d
  LEFT JOIN daily AS o ON o.day = d.day
)
SELECT day,
       orders,
       ROUND(AVG(orders) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2) AS avg_7d
FROM filled
WHERE day >= '2025-02-01'
ORDER BY day;
```

The spine starts six days early so that the first February rows already have a full 7-day window. The final
`WHERE` runs after the window function, so it trims the extra days without changing the averages.

> [!job] Calendar tables at work
> Data warehouses usually keep a permanent `dim_date` table with one row per day for decades, plus columns such as
> `month_start`, `fiscal_quarter`, `is_weekend` and `is_holiday`. When one exists, join to it instead of generating
> a spine. You will build one in the [star schema lesson](../11-data-modeling/03-star-schema.html).

## Date spines in other databases

> [!dialect] Generating series outside SQLite
> PostgreSQL has `generate_series`, which is shorter and faster than recursion. SQL Server needs `OPTION
> (MAXRECURSION ...)` for a recursive spine longer than 100 rows, because its default recursion limit is 100.
> MySQL 8 supports `WITH RECURSIVE` with a default depth limit of 1000 (`cte_max_recursion_depth`).

```postgres
SELECT d::date AS day
FROM generate_series(DATE '2025-01-01', DATE '2025-12-31', INTERVAL '1 day') AS g(d);
```

```tsql
-- T-SQL has no RECURSIVE keyword; raise the 100-level default limit
WITH days AS (
  SELECT CAST('2025-01-01' AS date) AS day
  UNION ALL
  SELECT DATEADD(day, 1, day) FROM days WHERE day < '2025-12-31'
)
SELECT day FROM days
OPTION (MAXRECURSION 400);
```

```mysql
WITH RECURSIVE days AS (
  SELECT DATE '2025-01-01' AS day
  UNION ALL
  SELECT day + INTERVAL 1 DAY FROM days WHERE day < '2025-12-31'
)
SELECT day FROM days;
```

```bigquery
SELECT day
FROM UNNEST(GENERATE_DATE_ARRAY('2025-01-01', '2025-12-31')) AS day;
```

## Practice

```exercise
title: Returns per month, zeros included
ordered: true
Count returns per month for **every month from January 2024 to December 2025** (24 rows), based on `return_date`.
Return `return_month` as text in `YYYY-MM` format and `returns` (0 for months with no returns). Sort by
`return_month`.
--- hint
Generate month starts from `'2024-01-01'` to `'2025-12-01'`, aggregate `returns` by
`date(return_date, 'start of month')`, LEFT JOIN, then `COALESCE(..., 0)`.
--- starter
SELECT strftime('%Y-%m', return_date) AS return_month,
       COUNT(*) AS returns
FROM returns
WHERE return_date >= '2024-01-01' AND return_date < '2026-01-01'
GROUP BY return_month
ORDER BY return_month;
--- solution
WITH RECURSIVE months(month_start) AS (
  SELECT '2024-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
),
monthly AS (
  SELECT date(return_date, 'start of month') AS month_start, COUNT(*) AS returns
  FROM returns
  GROUP BY month_start
)
SELECT strftime('%Y-%m', m.month_start) AS return_month,
       COALESCE(r.returns, 0) AS returns
FROM months AS m
LEFT JOIN monthly AS r ON r.month_start = m.month_start
ORDER BY m.month_start;
--- explain
The starter returns only 21 rows because February 2024, June 2024 and February 2025 had no returns. The spine
supplies all 24 months, and COALESCE turns the three missing months into 0.
```

```exercise
title: Quiet days in the East region
ordered: true
List every day in **March 2025** on which the **East** region had **no orders**. Return one column, `day`, as text in
`YYYY-MM-DD` format, sorted by `day`.
--- hint
Build a daily spine for 1 to 31 March 2025. Aggregate East orders by `date(order_date)` in a CTE, LEFT JOIN, and
keep the rows where the joined side is NULL.
--- solution
WITH RECURSIVE days(day) AS (
  SELECT '2025-03-01'
  UNION ALL
  SELECT date(day, '+1 day') FROM days WHERE day < '2025-03-31'
),
east AS (
  SELECT DISTINCT date(order_date) AS day
  FROM orders
  WHERE region = 'East'
)
SELECT d.day
FROM days AS d
LEFT JOIN east AS e ON e.day = d.day
WHERE e.day IS NULL
ORDER BY d.day;
--- explain
East had orders on only 4 days in March 2025, so 27 days come back. The region filter sits inside the CTE; putting
it in the outer WHERE would remove every unmatched day.
```

```exercise
title: Monthly revenue grid by channel
ordered: true
For every month of **2025** and every channel (`Marketplace`, `Online`, `Store`), return `order_month` (text,
`YYYY-MM`), `channel` and `revenue`: the sum of `quantity * unit_price * (1 - discount)` for non-cancelled orders,
rounded to 2 decimals, with 0 where there were no sales. One row per month per channel (36 rows), sorted by
`order_month`, then `channel`.
--- hint
CROSS JOIN a monthly spine with `SELECT DISTINCT channel FROM orders`. Aggregate revenue by month start and channel
in a CTE (excluding `status = 'Cancelled'`), then LEFT JOIN on both keys.
--- solution
WITH RECURSIVE months(month_start) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
),
channels AS (
  SELECT DISTINCT channel FROM orders
),
rev AS (
  SELECT date(o.order_date, 'start of month') AS month_start,
         o.channel,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY month_start, o.channel
)
SELECT strftime('%Y-%m', m.month_start) AS order_month,
       c.channel,
       ROUND(COALESCE(r.revenue, 0), 2) AS revenue
FROM months AS m
CROSS JOIN channels AS c
LEFT JOIN rev AS r
       ON r.month_start = m.month_start
      AND r.channel = c.channel
ORDER BY order_month, c.channel;
--- explain
The CROSS JOIN guarantees 12 x 3 rows before any data arrives. Brightcart happens to sell in every channel every
month, but the query would still return 36 rows if a channel had a dead month, which is exactly what a dashboard
feed needs.
```

## Check your understanding

```check
A query groups 2025 orders by `strftime('%Y-%m', order_date)` for one store and returns 10 rows. What is the most likely reason?
- [ ] The store opened in March 2025
- [x] Two months had no orders, and GROUP BY cannot create groups for values that do not exist
- [ ] `strftime` returns NULL for some months
- [ ] GROUP BY merges months with equal counts
> GROUP BY only makes groups from existing rows. A month with no orders disappears instead of showing 0. A date spine plus LEFT JOIN restores it. The store might have opened late, but you would have to check; the missing-months behavior is guaranteed.
```

```check
You LEFT JOIN a monthly spine to an aggregated CTE and get `NULL` for months with no orders. What turns them into 0?
- [ ] Adding `WHERE orders IS NOT NULL` to the outer query
- [ ] `COUNT(*)` on the outer query
- [x] `COALESCE(orders, 0)` in the SELECT list
- [ ] Changing the LEFT JOIN to an INNER JOIN
> COALESCE returns its first non-NULL argument, so missing months become 0. `WHERE orders IS NOT NULL` removes those months instead of filling them, an INNER JOIN also drops them, and an outer COUNT(*) would count the spine row itself and return 1.
```

```check
Why does a spine for "every month start" begin at the 1st rather than at the 31st?
- [x] Adding a month to the 31st can overflow into the following month or clamp to a shorter month, so the dates drift
- [ ] `date()` does not accept day numbers above 28
- [ ] Recursive CTEs cannot produce more than 28 rows
- [ ] The 1st is required by the SQL standard
> `date('2025-01-31', '+1 month')` gives `2025-03-03` in SQLite, and PostgreSQL clamps to 28 February. Month starts always step cleanly.
```

## Key takeaways

- `GROUP BY` returns only periods that have rows; empty days and months disappear silently.
- Generate a date spine with a recursive CTE, aggregate the facts in a CTE, LEFT JOIN, and `COALESCE` to 0.
- Keep right-table filters out of the outer `WHERE`, or the LEFT JOIN becomes an inner join.
- CROSS JOIN the spine with a category list for complete period-by-category grids, and fill gaps before using
  row-based window frames.
