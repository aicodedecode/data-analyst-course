---
title: Month-over-month and year-over-year
minutes: 35
job: Monthly business reviews open with "revenue was X, up Y% on last month and Z% on last year", and you are the one who produces those numbers.
objectives:
  - Calculate month-over-month change and growth % with LAG and NULLIF
  - Calculate year-over-year growth with a self join on the month twelve months earlier
  - Compare a partial period fairly with the same period last year
  - Build year-to-date totals with a running SUM partitioned by year
review: Growth % is (current - previous) / previous; get "previous" with LAG or a self join on the shifted date, guard the division with NULLIF, and compare like with like (same months, same days).
---

The finance lead's monthly review asks three questions: "How did revenue move against last month? Against the
same month last year? And where are we for the year so far?" Each needs the current number placed next to a
comparison number on the same row. This lesson shows the reliable ways to get the comparison onto that row.

All examples use monthly revenue: `quantity * unit_price * (1 - discount)` from non-cancelled orders.

## Month-over-month with LAG

Start from one row per month, then let `LAG` fetch the previous row's value. Growth % is
`(current - previous) / previous * 100`.

```sql Revenue and MoM growth, 2024-2025
WITH monthly AS (
  SELECT date(o.order_date, 'start of month') AS month_start,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2024-01-01'
  GROUP BY month_start
),
with_prev AS (
  SELECT month_start,
         revenue,
         LAG(revenue) OVER (ORDER BY month_start) AS prev_revenue
  FROM monthly
)
SELECT strftime('%Y-%m', month_start) AS month,
       ROUND(revenue, 2)                 AS revenue,
       ROUND(prev_revenue, 2)            AS prev_revenue,
       ROUND(revenue - prev_revenue, 2)  AS change,
       ROUND(100.0 * (revenue - prev_revenue) / NULLIF(prev_revenue, 0), 1) AS mom_pct
FROM with_prev
ORDER BY month_start;
```

One row per month. January 2024 has no previous row, so its comparison columns are `NULL`, which is honest:
there is no comparison inside this result. October jumps by roughly 95-105% in both years and December drops by
about 41%: that is the festive season, not a sudden change in the business. Month-over-month numbers swing with
seasonality, which is why reviews also show year-over-year.

Computing `LAG` once in a CTE keeps the final `SELECT` readable; repeating the same `LAG(...) OVER (...)` three
times works but invites typos.

## Guarding the division with NULLIF

`NULLIF(x, 0)` returns `NULL` when `x` is 0 and `x` otherwise. Dividing by `NULL` gives `NULL`, so a month that
follows a zero month shows "no growth figure" instead of failing.

```sql What NULLIF does
SELECT NULLIF(0, 0)            AS zero_becomes_null,
       NULLIF(250, 0)          AS other_values_pass,
       100.0 * 50 / NULLIF(0, 0) AS safe_division;
```

> [!dialect] Division by zero is not the same everywhere
> SQLite returns `NULL` for `x / 0`. MySQL also returns `NULL` by default (with a warning). PostgreSQL and SQL
> Server stop the query with a "division by zero" error. Writing `NULLIF(denominator, 0)` every time makes your
> query behave the same in all four.

Also keep the `100.0`: with two integers, `100 * 3 / 7` is integer division in SQLite, PostgreSQL and SQL Server
and returns 42 instead of 42.86.

## Year-over-year with a self join

For YoY you could write `LAG(revenue, 12)`, but that means "12 rows back", not "12 months back". If any month is
missing, every later comparison is silently shifted. Joining each month to the row dated exactly 12 months earlier
is safer, because it matches on the date itself.

```sql 2025 revenue vs the same month in 2024
WITH monthly AS (
  SELECT date(o.order_date, 'start of month') AS month_start,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY month_start
)
SELECT strftime('%Y-%m', cur.month_start)  AS month,
       ROUND(cur.revenue, 2)               AS revenue,
       ROUND(ly.revenue, 2)                AS revenue_last_year,
       ROUND(100.0 * (cur.revenue - ly.revenue) / NULLIF(ly.revenue, 0), 1) AS yoy_pct
FROM monthly AS cur
LEFT JOIN monthly AS ly
       ON ly.month_start = date(cur.month_start, '-12 months')
WHERE cur.month_start >= '2025-01-01'
ORDER BY cur.month_start;
```

Each 2025 month sits next to its 2024 twin. The `LEFT JOIN` keeps a month even if last year had no sales, and the
YoY figure is then `NULL`. October 2025 is up about 71% on October 2024: a much more useful signal than the
104% MoM jump, because both Octobers include the festive peak.

> [!tip] LAG is fine on a complete series
> If the monthly CTE is built on a [date spine](01-date-spines.html), every month is present and
> `LAG(revenue, 12) OVER (ORDER BY month_start)` is correct. The self join is the safer default when you are not
> sure the series is complete.

## Comparing several categories at once

Add `PARTITION BY` when the series has more than one category, so `LAG` never reaches into a different category's
rows. For a simple two-year comparison, conditional aggregation is often clearer still: one row per category, one
column per year.

```sql Revenue by channel, 2024 vs 2025
SELECT o.channel,
       ROUND(SUM(CASE WHEN o.order_date >= '2024-01-01' AND o.order_date < '2025-01-01'
                      THEN oi.quantity * oi.unit_price * (1 - oi.discount) END), 2) AS revenue_2024,
       ROUND(SUM(CASE WHEN o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
                      THEN oi.quantity * oi.unit_price * (1 - oi.discount) END), 2) AS revenue_2025
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY o.channel
ORDER BY o.channel;
```

> [!mistake] LAG without PARTITION BY on a multi-category series
> `LAG(revenue) OVER (ORDER BY month_start)` on a table with one row per channel per month compares Marketplace
> January with Online January, and so on, depending on how ties are ordered. Use
> `LAG(revenue) OVER (PARTITION BY channel ORDER BY month_start)` so each channel is compared only with itself.

## Same period last year

On 20 November, November is only two-thirds over. Comparing November-to-date with the whole of October or the
whole of last November makes this month look terrible. Compare the same date range instead: 1 to 20 November this
year against 1 to 20 November last year.

```sql November 1-20, 2025 vs the same days in 2024
SELECT ROUND(SUM(CASE WHEN o.order_date >= '2025-11-01' AND o.order_date < '2025-11-21'
                      THEN oi.quantity * oi.unit_price * (1 - oi.discount) END), 2) AS mtd_2025,
       ROUND(SUM(CASE WHEN o.order_date >= '2024-11-01' AND o.order_date < '2024-11-21'
                      THEN oi.quantity * oi.unit_price * (1 - oi.discount) END), 2) AS same_days_2024
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled';
```

Both ranges are half-open (`>=` the first day, `<` the day after the last), so the time part of `order_date` never
cuts off the last day. In production you would compute the boundaries from today's date, for example
`date('now', 'start of month')` and `date('now', '-1 year')`, instead of typing them.

## Year-to-date with a running total

Year-to-date (YTD) is a running sum that restarts every January. That is `SUM(...) OVER (PARTITION BY year ORDER
BY month)`. Combine it with the self join to get "YTD vs last year's YTD at the same point".

```sql Monthly and YTD revenue, with last year's YTD at the same month
WITH monthly AS (
  SELECT date(o.order_date, 'start of month') AS month_start,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY month_start
),
ytd AS (
  SELECT month_start,
         revenue,
         SUM(revenue) OVER (PARTITION BY strftime('%Y', month_start)
                            ORDER BY month_start) AS ytd_revenue
  FROM monthly
)
SELECT strftime('%Y-%m', cur.month_start) AS month,
       ROUND(cur.ytd_revenue, 2)          AS ytd_revenue,
       ROUND(ly.ytd_revenue, 2)           AS ytd_last_year,
       ROUND(100.0 * (cur.ytd_revenue - ly.ytd_revenue) / NULLIF(ly.ytd_revenue, 0), 1) AS ytd_growth_pct
FROM ytd AS cur
LEFT JOIN ytd AS ly ON ly.month_start = date(cur.month_start, '-12 months')
WHERE cur.month_start >= '2025-01-01'
ORDER BY cur.month_start;
```

The December row shows the full-year total for both years. The window function runs inside the `ytd` CTE, before
the self join and the `WHERE`, so filtering to 2025 does not break the 2024 running totals.

> [!dialect] Truncating dates in other databases
> The patterns (LAG, NULLIF, self join on a shifted month, running SUM) are identical; only date truncation and
> date arithmetic change.

```postgres
SELECT DATE_TRUNC('month', order_date)::date AS month_start, COUNT(*) AS orders
FROM orders
GROUP BY 1;
-- shift a month: month_start - INTERVAL '12 months'
```

```tsql
SELECT DATEFROMPARTS(YEAR(order_date), MONTH(order_date), 1) AS month_start, COUNT(*) AS orders
FROM orders
GROUP BY DATEFROMPARTS(YEAR(order_date), MONTH(order_date), 1);
-- SQL Server 2022+: DATETRUNC(month, order_date); shift with DATEADD(month, -12, month_start)
```

```mysql
SELECT DATE_FORMAT(order_date, '%Y-%m-01') AS month_start, COUNT(*) AS orders
FROM orders
GROUP BY month_start;
-- shift: month_start - INTERVAL 12 MONTH
```

## Practice

```exercise
title: Order count MoM growth in 2025
ordered: true
For each month of **2025**, count non-cancelled orders and compare with the previous month. Return `month` (text,
`YYYY-MM`), `orders`, `prev_orders` (the previous month's count, with December 2024 as the comparison for January
2025) and `mom_pct` (growth in percent, rounded to 1 decimal). One row per month, sorted by `month`.
--- hint
Count orders per month from December 2024 onward, apply `LAG(orders) OVER (ORDER BY month)` in a CTE, then keep
only 2025 in the outer query. Use `100.0 * (orders - prev_orders) / NULLIF(prev_orders, 0)`.
--- starter
SELECT strftime('%Y-%m', order_date) AS month,
       COUNT(*) AS orders
FROM orders
WHERE status <> 'Cancelled'
  AND order_date >= '2025-01-01'
GROUP BY month
ORDER BY month;
--- solution
WITH monthly AS (
  SELECT strftime('%Y-%m', order_date) AS month,
         COUNT(*) AS orders
  FROM orders
  WHERE status <> 'Cancelled'
    AND order_date >= '2024-12-01'
  GROUP BY month
),
with_prev AS (
  SELECT month, orders,
         LAG(orders) OVER (ORDER BY month) AS prev_orders
  FROM monthly
)
SELECT month, orders, prev_orders,
       ROUND(100.0 * (orders - prev_orders) / NULLIF(prev_orders, 0), 1) AS mom_pct
FROM with_prev
WHERE month >= '2025-01'
ORDER BY month;
--- explain
Including December 2024 in the CTE gives January a comparison value. The filter to 2025 runs after LAG has
looked back, because it is in the outer query. Filtering inside the CTE would leave January with NULL.
```

```exercise
title: Regional YoY growth
ordered: true
Compare each region's revenue in **2025** with **2024**. Return `region`, `revenue_2024`, `revenue_2025` (both the
sum of `quantity * unit_price * (1 - discount)` for non-cancelled orders, rounded to 2 decimals) and `yoy_pct`
(growth in percent, rounded to 1 decimal). One row per region, sorted by `yoy_pct` descending.
--- hint
Use two `SUM(CASE WHEN ... THEN line revenue END)` columns with half-open year ranges in a CTE, then compute the
percentage from those columns with `NULLIF`.
--- solution
WITH by_year AS (
  SELECT o.region,
         SUM(CASE WHEN o.order_date >= '2024-01-01' AND o.order_date < '2025-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) END) AS rev_2024,
         SUM(CASE WHEN o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) END) AS rev_2025
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.region
)
SELECT region,
       ROUND(rev_2024, 2) AS revenue_2024,
       ROUND(rev_2025, 2) AS revenue_2025,
       ROUND(100.0 * (rev_2025 - rev_2024) / NULLIF(rev_2024, 0), 1) AS yoy_pct
FROM by_year
ORDER BY yoy_pct DESC;
--- explain
Conditional aggregation puts both years on one row, so growth is simple arithmetic. Compute the percentage from
the unrounded sums, then round once at the end. International grows fastest in percentage terms from a small base,
which is worth saying out loud in a review.
```

```exercise
title: Year-to-date order count
ordered: true
For every month of **2024 and 2025**, return `month` (text, `YYYY-MM`), `orders` (non-cancelled orders that month)
and `ytd_orders` (the running total of non-cancelled orders since January of the same year). One row per month,
sorted by `month`.
--- hint
Aggregate per month, then `SUM(orders) OVER (PARTITION BY substr(month, 1, 4) ORDER BY month)`.
--- solution
WITH monthly AS (
  SELECT strftime('%Y-%m', order_date) AS month,
         COUNT(*) AS orders
  FROM orders
  WHERE status <> 'Cancelled'
    AND order_date >= '2024-01-01' AND order_date < '2026-01-01'
  GROUP BY month
)
SELECT month,
       orders,
       SUM(orders) OVER (PARTITION BY substr(month, 1, 4) ORDER BY month) AS ytd_orders
FROM monthly
ORDER BY month;
--- explain
Partitioning by the year restarts the running total every January. Without PARTITION BY you would get a running
total since the start of 2024, which is a "cumulative" figure, not YTD.
```

## Check your understanding

```check
Why is `LAG(revenue, 12) OVER (ORDER BY month_start)` risky for year-over-year comparisons?
- [ ] LAG cannot look back more than one row
- [x] It looks back 12 rows, which is 12 months only if no month is missing from the series
- [ ] LAG ignores ORDER BY when an offset is given
- [ ] It returns the next year's value instead of the previous year's
> LAG counts rows. A missing month shifts every later comparison. A self join on `date(month_start, '-12 months')`, or a date spine that guarantees every month, avoids the problem.
```

```check
Revenue last month was 0 and this month it is 5000. What does `100.0 * (5000 - 0) / NULLIF(0, 0)` return?
- [ ] 0
- [ ] An error in every database
- [x] NULL, because NULLIF turns the 0 into NULL and anything divided by NULL is NULL
- [ ] 100
> Growth from zero is undefined, and NULL says so. Without NULLIF, PostgreSQL and SQL Server would raise a division-by-zero error.
```

```check
On 10 December, a manager wants to know whether December is on track. Which comparison is fair?
- [ ] December 1-10 this year vs all of November
- [ ] December 1-10 this year vs all of December last year
- [x] December 1-10 this year vs December 1-10 last year
- [ ] December 1-10 this year vs the average month of last year
> Comparing a partial period with a full period always makes the current period look small. Same days of the same month last year also matches seasonality.
```

## Key takeaways

- Growth % = `100.0 * (current - previous) / NULLIF(previous, 0)`.
- `LAG` works for MoM; for YoY prefer a self join on the month 12 months earlier, unless the series sits on a
  complete date spine.
- Partition LAG by category on multi-category series.
- Compare partial periods with the same partial period last year, and build YTD with a running SUM partitioned by
  year.
