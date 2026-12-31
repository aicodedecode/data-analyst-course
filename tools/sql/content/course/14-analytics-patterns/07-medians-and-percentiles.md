---
title: Medians and percentiles without built-ins
minutes: 40
job: Salary benchmarks, typical order values, delivery-time SLAs ("90% of orders ship within 3 days") and outlier cut-offs are all medians or percentiles, and you will often need them in a database that has no function for them.
objectives:
  - Compute a median for odd and even row counts with ROW_NUMBER and COUNT, overall and per group
  - Compute a discrete percentile by picking the row at rank ceil(p * n)
  - Compute a continuous percentile by interpolating at position 1 + p * (n - 1)
  - Explain why NTILE bucket edges are not percentiles, and map the patterns to PERCENTILE_CONT, PERCENTILE_DISC and MEDIAN in other databases
review: Number the non-NULL values with ROW_NUMBER and count them with COUNT(*) OVER (); the median is the AVG of rows (n + 1) / 2 and (n + 2) / 2 (integer division), PERCENTILE_DISC is the row at ceil(p * n), and PERCENTILE_CONT interpolates between the rows around 1 + p * (n - 1).
---

HR asks: "What does a typical Brightcart employee earn?" The average salary of current staff is about 13.08 lakh,
but one salary of 95 lakh (the CEO's) pulls it up. The **median**, the middle salary once they are sorted, is 11.62
lakh, and it does not move when the top salary doubles. SQLite, like MySQL, has no `MEDIAN` or `PERCENTILE_CONT`
function. In this lesson you build them from `ROW_NUMBER` and `COUNT`, which also shows you exactly what the
built-ins in other databases compute.

## Why the median, not the average

The average adds every value, so a few very large values move it a lot. Order values are a typical example: most
orders are small, a few are very large. Compare the average with the smallest and largest 2025 order values:

```sql 2025 order values: average versus range
WITH order_values AS (
  SELECT o.order_id,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY o.order_id
)
SELECT COUNT(*) AS orders,
       ROUND(AVG(order_value), 2) AS avg_order_value,
       ROUND(MIN(order_value), 2) AS min_order_value,
       ROUND(MAX(order_value), 2) AS max_order_value
FROM order_values;
```

1,565 orders with an average of 6,308.80. You will see below that the median is only 2,568: half of all orders are
worth less than that. Reporting "a typical order is worth about 6,300" would mislead the marketing team. For skewed
measures (money, durations, counts per customer), report the median, and often a few percentiles next to it.

## The median with ROW_NUMBER and COUNT

Sort the values, number them 1 to n, and keep the middle:

| n | Middle row(s) | Median |
|---|---|---|
| odd, e.g. 5 | row 3 | that value |
| even, e.g. 6 | rows 3 and 4 | the average of the two |

One formula covers both cases with integer division: keep rows `(n + 1) / 2` and `(n + 2) / 2`. For n = 5 both are
3 (6 / 2 and 7 / 2 both truncate to 3); for n = 6 they are 3 and 4. Then `AVG` of the kept rows is the median: the
value itself when one row is kept, the midpoint when two are.

```sql The even case on four values
WITH v(x) AS (VALUES (10), (20), (30), (40)),
ranked AS (
  SELECT x,
         ROW_NUMBER() OVER (ORDER BY x) AS rn,
         COUNT(*) OVER () AS n
  FROM v
)
SELECT x, rn, n,
       (n + 1) / 2 AS low_middle,
       (n + 2) / 2 AS high_middle
FROM ranked;
```

Rows 2 and 3 (values 20 and 30) are the middle, so the median is 25, a value that does not appear in the data. Now the
real question, the median salary of current employees:

```sql Median salary of active employees
WITH ranked AS (
  SELECT salary,
         ROW_NUMBER() OVER (ORDER BY salary) AS rn,
         COUNT(*) OVER () AS n
  FROM employees
  WHERE termination_date IS NULL
)
SELECT MIN(n) AS employees,
       AVG(salary) AS median_salary
FROM ranked
WHERE rn IN ((n + 1) / 2, (n + 2) / 2);
```

191 employees, an odd count, so only row 96 is kept and the median is 11,62,000. `COUNT(*) OVER ()` puts the total on
every row so the filter can compare each row number with it. Ties do not matter: equal salaries get distinct row
numbers, and whichever one is row 96 has the right value.

> [!mistake] Taking the row at n / 2
> `WHERE rn = n / 2` looks like "the middle" but is wrong twice: for n = 191 it picks row 95, one below the middle,
> and for an even n it returns only the lower of the two middle values instead of their average. Keep both rows
> `(n + 1) / 2` and `(n + 2) / 2` and average them. Watch the arithmetic too: this formula relies on integer
> division, so `n` must be an integer (it is, from `COUNT`); `(n + 1) / 2.0` would give 3.5 for n = 6 and match no
> row at all.

## NULLs must go before you count

Built-in median and percentile functions ignore NULLs. Your version must do the same, and the place to do it is a
`WHERE` before the numbering. Otherwise `COUNT(*)` counts the NULLs, and because SQLite sorts NULLs first, they also
take the first row numbers:

```sql NULLs shift the middle
WITH v(x) AS (VALUES (NULL), (NULL), (10), (20), (30)),
wrong AS (
  SELECT x, ROW_NUMBER() OVER (ORDER BY x) AS rn, COUNT(*) OVER () AS n
  FROM v
),
right_way AS (
  SELECT x, ROW_NUMBER() OVER (ORDER BY x) AS rn, COUNT(*) OVER () AS n
  FROM v
  WHERE x IS NOT NULL
)
SELECT (SELECT AVG(x) FROM wrong     WHERE rn IN ((n + 1) / 2, (n + 2) / 2)) AS median_with_nulls,
       (SELECT AVG(x) FROM right_way WHERE rn IN ((n + 1) / 2, (n + 2) / 2)) AS median_correct;
```

With the NULLs counted, n is 5 and row 3 is the value 10; the true median of 10, 20, 30 is 20. Columns such as
`performance_rating` (NULL for recent hires) need this filter. PostgreSQL sorts NULLs last in ascending order, so
there the unfiltered version gives a different wrong answer: filter first in every database.

## Median per group

Add `PARTITION BY` to both window functions, so each group gets its own numbering and its own count, then group the
kept rows:

```sql Median and average salary per department
WITH ranked AS (
  SELECT d.department_name, e.salary,
         ROW_NUMBER() OVER (PARTITION BY d.department_name ORDER BY e.salary) AS rn,
         COUNT(*)     OVER (PARTITION BY d.department_name) AS n
  FROM employees e
  JOIN departments d ON d.department_id = e.department_id
  WHERE e.termination_date IS NULL
),
medians AS (
  SELECT department_name, MIN(n) AS employees, AVG(salary) AS median_salary
  FROM ranked
  WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
  GROUP BY department_name
),
averages AS (
  SELECT d.department_name, AVG(e.salary) AS avg_salary
  FROM employees e
  JOIN departments d ON d.department_id = e.department_id
  WHERE e.termination_date IS NULL
  GROUP BY d.department_name
)
SELECT m.department_name, m.employees,
       ROUND(m.median_salary, 2) AS median_salary,
       ROUND(a.avg_salary, 2) AS avg_salary
FROM medians m
JOIN averages a ON a.department_name = m.department_name
ORDER BY m.median_salary DESC;
```

One row per department. Customer Support has 18 employees, an even count, so its median (4,14,500) is the average of
rows 9 and 10. In Finance the average (16.27 lakh) is far above the median (11.55 lakh): a few senior salaries pull it
up. The averages come from a separate CTE because the `WHERE rn IN (...)` filter keeps only the middle rows; an `AVG`
in the same query would average those one or two rows, not the department.

## Percentiles: discrete, by rank

A percentile answers "which value has p of the data at or below it?" The 90th percentile (P90) of delivery time is the
time that 90% of orders beat. The **discrete** percentile, `PERCENTILE_DISC` in other databases, always returns a
real value from the data: the first value whose cumulative share reaches p. In row numbers, that is row
`ceil(p * n)`.

For P90 of 191 salaries: 0.9 * 191 = 171.9, so row 172. Row 171 covers only 171 / 191 = 89.5% of employees, row 172
covers 90.1%, the first to reach 90%.

```sql P90 salary of active employees (discrete)
WITH ranked AS (
  SELECT salary,
         ROW_NUMBER() OVER (ORDER BY salary) AS rn,
         COUNT(*) OVER () AS n
  FROM employees
  WHERE termination_date IS NULL
)
SELECT rn, n, salary AS p90_salary
FROM ranked
WHERE rn = ceil(0.9 * n);
```

Row 172, a salary of 20,02,000. `ceil` returns a real number (172.0); comparing it with the integer `rn` works
because SQLite compares numbers by value. The discrete median follows the same rule: `ceil(0.5 * n)` is row 96 for
n = 191, and for an even n it is the **lower** middle row, not the average. For p = 0 the formula gives row 0, which
does not exist; use `max(1, ceil(p * n))` if p can be 0 (the 0th percentile is the minimum).

> [!warning] Floating point near whole numbers
> `p * n` is computed in binary floating point, and a product that should be a whole number can land just above it:
> `0.07 * 100` is `7.000000000000001`, so `ceil` returns 8 instead of 7. When p * n can be a whole number, round the
> product first: `ceil(round(p * n, 9))`.

## Percentiles: continuous, by interpolation

The **continuous** percentile, `PERCENTILE_CONT` in other databases, treats the sorted values as points on a line and
reads the line at position `r = 1 + p * (n - 1)`:

- If r is a whole number, the answer is the value in row r.
- Otherwise take the rows just below and above, `floor(r)` and `ceil(r)`, and move from the lower value toward the
  upper one by the fractional part: `lower + (r - floor(r)) * (upper - lower)`.

p = 0 gives row 1 (the minimum), p = 1 gives row n (the maximum), and p = 0.5 gives exactly the median from the
previous sections, including the average of the two middle rows for an even n. Here are the quartiles and P90 of 2025
order values, with both definitions side by side. The `percentiles` CTE is a small list of the p values you want, so
one query returns one row per percentile:

```sql Quartiles and P90 of 2025 order values, continuous and discrete
WITH order_values AS (
  SELECT o.order_id,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY o.order_id
),
ranked AS (
  SELECT order_value,
         ROW_NUMBER() OVER (ORDER BY order_value) AS rn,
         COUNT(*) OVER () AS n
  FROM order_values
),
percentiles(p) AS (VALUES (0.25), (0.5), (0.75), (0.9)),
positions AS (
  SELECT p, n, 1 + p * (n - 1) AS r
  FROM percentiles
  CROSS JOIN (SELECT COUNT(*) AS n FROM order_values)
)
SELECT pos.p,
       ROUND(pos.r, 2) AS position,
       ROUND(MAX(CASE WHEN k.rn = floor(pos.r) THEN k.order_value END)
             + (pos.r - floor(pos.r))
               * (MAX(CASE WHEN k.rn = ceil(pos.r)  THEN k.order_value END)
                  - MAX(CASE WHEN k.rn = floor(pos.r) THEN k.order_value END)), 2) AS percentile_cont,
       ROUND(MAX(CASE WHEN k.rn = ceil(pos.p * pos.n) THEN k.order_value END), 2) AS percentile_disc
FROM positions pos
JOIN ranked k ON k.rn IN (floor(pos.r), ceil(pos.r), ceil(pos.p * pos.n))
GROUP BY pos.p, pos.r
ORDER BY pos.p;
```

For P90, r = 1 + 0.9 * 1,564 = 1,408.6: the answer is 60% of the way from row 1,408 to row 1,409, which gives
16,623.60, a value no order actually has. The discrete P90 is row ceil(0.9 * 1,565) = 1,409, the order worth
16,716. For the quartiles and median the two definitions agree here: with n = 1,565 their positions are whole numbers
that land on the same rows. The join keeps only the rows each percentile needs, and `MAX(CASE ...)` pulls them onto one line.

> [!tip] Which one to report
> Use the continuous version for measures such as money and time, where a value between two observations makes sense,
> and when you need to match `PERCENTILE_CONT` or `MEDIAN` in another tool. Use the discrete version when the answer
> must be a real observation (an actual order, an actual rating) and to match `PERCENTILE_DISC`. Spreadsheet
> `PERCENTILE.INC` and `MEDIAN` use the same interpolation as `PERCENTILE_CONT`. Whichever you use, say which: on small
> groups the two can differ a lot.

## NTILE is not a percentile

`NTILE(4)` puts rows into four buckets of nearly equal size, and it is tempting to call the largest value in bucket 1
"the 25th percentile". Three things go wrong:

- **Bucket edges follow row counts, not the percentile rules.** When n does not divide evenly, the first buckets get
  one extra row each, so the edges shift.
- **Ties are split.** Equal values can land in different buckets, so "quartile 1" and "quartile 2" can contain the
  same value.
- **Small groups leave buckets empty.** `NTILE(100)` on 46 products fills buckets 1 to 46 only, so there is no
  "bucket 90" to read a P90 from.

Six values show the first problem:

```sql NTILE(4) bucket edges versus percentiles
WITH v(x) AS (VALUES (10), (20), (30), (40), (50), (60)),
ranked AS (
  SELECT x,
         NTILE(4) OVER (ORDER BY x) AS bucket,
         ROW_NUMBER() OVER (ORDER BY x) AS rn,
         COUNT(*) OVER () AS n
  FROM v
)
SELECT bucket,
       COUNT(*) AS rows_in_bucket,
       MAX(x) AS bucket_max
FROM ranked
GROUP BY bucket
ORDER BY bucket;
```

The buckets hold 2, 2, 1 and 1 rows, so bucket 2 ends at 40. The discrete median is row ceil(0.5 * 6) = 3 (the value
30) and the continuous median is 35; neither is 40. NTILE is the right tool for **grouping** rows into equal-sized
bands, as in the RFM scores of the [previous lesson](06-pareto-and-rfm.html). For a cut-off value, compute the
percentile.

## Built-ins in other databases

> [!dialect] Median and percentile functions
> PostgreSQL has `percentile_cont` and `percentile_disc` as ordered-set aggregates with `WITHIN GROUP (ORDER BY ...)`;
> they work with `GROUP BY` but cannot be used as window functions, and there is no `MEDIAN`
> ([docs](https://www.postgresql.org/docs/current/functions-aggregate.html)). SQL Server and Azure SQL have `PERCENTILE_CONT` and
> `PERCENTILE_DISC` only as analytic functions with a required `OVER` clause, so every row gets its group's value and
> you add `DISTINCT` to get one row per group
> ([docs](https://learn.microsoft.com/en-us/sql/t-sql/functions/percentile-cont-transact-sql)). MySQL has neither
> function nor `MEDIAN`: use the `ROW_NUMBER` pattern from this lesson (MySQL 8.0 and later have window functions).
> Oracle and Snowflake have `MEDIAN` plus both percentile functions. BigQuery has `PERCENTILE_CONT(x, p) OVER (...)`
> only as a window function, and `APPROX_QUANTILES` as an approximate aggregate (below). All of them ignore NULLs, and `CONT` uses
> the same 1 + p * (n - 1) interpolation you built.

```postgres
SELECT d.department_name,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY e.salary) AS median_salary,
       percentile_disc(0.9) WITHIN GROUP (ORDER BY e.salary) AS p90_salary
FROM employees e
JOIN departments d ON d.department_id = e.department_id
WHERE e.termination_date IS NULL
GROUP BY d.department_name;
```

```tsql
SELECT DISTINCT d.department_name,
       PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY e.salary)
           OVER (PARTITION BY d.department_name) AS median_salary,
       PERCENTILE_DISC(0.9) WITHIN GROUP (ORDER BY e.salary)
           OVER (PARTITION BY d.department_name) AS p90_salary
FROM employees e
JOIN departments d ON d.department_id = e.department_id
WHERE e.termination_date IS NULL;
```

```bigquery
SELECT department_id,
       APPROX_QUANTILES(salary, 100)[OFFSET(90)] AS approx_p90_salary
FROM employees
WHERE termination_date IS NULL
GROUP BY department_id;
```

Even where built-ins exist, the manual pattern is worth knowing: interviewers ask for it, and it lets you check
what a BI tool's "median" actually computed.

## Practice

```exercise
title: Median 2025 order value per channel
ordered: false
For orders placed in 2025 that are not cancelled, compute each order's value (the sum of `quantity * unit_price * (1 -
discount)` over its lines). Return one row per `channel` with `channel`, `orders` (the number of such orders) and
`median_order_value`, rounded to 2 decimals. When a channel has an even number of orders, the median is the average of
the two middle values.
--- hint
Build order values in a CTE, then number them with `ROW_NUMBER() OVER (PARTITION BY channel ORDER BY order_value)` and
count them with `COUNT(*) OVER (PARTITION BY channel)`. Keep rows `(n + 1) / 2` and `(n + 2) / 2` and average them per
channel.
--- starter
WITH order_values AS (
  SELECT o.order_id, o.channel,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY o.order_id, o.channel
)
SELECT channel, COUNT(*) AS orders, ROUND(AVG(order_value), 2) AS median_order_value
FROM order_values
GROUP BY channel;
--- solution
WITH order_values AS (
  SELECT o.order_id, o.channel,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY o.order_id, o.channel
),
ranked AS (
  SELECT channel, order_value,
         ROW_NUMBER() OVER (PARTITION BY channel ORDER BY order_value) AS rn,
         COUNT(*)     OVER (PARTITION BY channel) AS n
  FROM order_values
)
SELECT channel,
       MIN(n) AS orders,
       ROUND(AVG(order_value), 2) AS median_order_value
FROM ranked
WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
GROUP BY channel;
--- explain
The starter returns the average, which is more than twice the median in every channel. The medians are close
(about 2,500 to 2,700), so a typical order looks similar across channels even though the averages are driven by a
few large orders. Marketplace has 237 orders, an odd count, so its median is a single order's value.
```

```exercise
title: P90 salary per department
ordered: false
For active employees (`termination_date IS NULL`), compute the **discrete** 90th percentile of `salary` in each
department: sort the department's salaries from lowest to highest and take the value in row `ceil(0.9 * n)`, where n
is the number of active employees in that department. Return one row per department with `department_name`,
`employees` (n) and `p90_salary`.
--- hint
Join `employees` to `departments`, then add `ROW_NUMBER()` and `COUNT(*)` windows partitioned by department. Keep the
row where `rn = ceil(0.9 * n)`.
--- starter
SELECT d.department_name, COUNT(*) AS employees, MAX(e.salary) AS p90_salary
FROM employees e
JOIN departments d ON d.department_id = e.department_id
WHERE e.termination_date IS NULL
GROUP BY d.department_name;
--- solution
WITH ranked AS (
  SELECT d.department_name, e.salary,
         ROW_NUMBER() OVER (PARTITION BY d.department_name ORDER BY e.salary) AS rn,
         COUNT(*)     OVER (PARTITION BY d.department_name) AS n
  FROM employees e
  JOIN departments d ON d.department_id = e.department_id
  WHERE e.termination_date IS NULL
)
SELECT department_name, n AS employees, salary AS p90_salary
FROM ranked
WHERE rn = ceil(0.9 * n);
--- explain
For Customer Support (n = 18), 0.9 * 18 = 16.2, so row 17. For Executive (n = 1), ceil(0.9) = 1 and the only salary
is the P90. No department size here makes 0.9 * n a whole number, so the floating-point guard is not needed. This is
what `PERCENTILE_DISC(0.9) WITHIN GROUP (ORDER BY salary)` returns per department in PostgreSQL.
```

```exercise
title: Interquartile range of 2025 order values by region
ordered: false
For orders placed in 2025 that are not cancelled, compute each order's value (the sum of `quantity * unit_price * (1 -
discount)` over its lines). For each `region`, compute the **continuous** 25th and 75th percentiles of order value:
with n orders in the region, the position is `r = 1 + p * (n - 1)`, and the percentile is the value in row `floor(r)`
plus `(r - floor(r))` times the difference between the values in rows `ceil(r)` and `floor(r)` (rows numbered from
the lowest value). Return one row per region with `region`, `p25`, `p75` and `iqr` (`p75 - p25`, computed from the unrounded
percentiles), each rounded to whole rupees with `ROUND(..., 0)`.
--- hint
Number the orders per region and count them. Compute `r25 = 1 + 0.25 * (n - 1)` and `r75 = 1 + 0.75 * (n - 1)` on
every row, then use `MAX(CASE WHEN rn = floor(r25) THEN order_value END)` and the matching `ceil` version per region.
Compute the unrounded percentiles in one CTE and round only in the final SELECT.
--- starter
WITH order_values AS (
  SELECT o.order_id, o.region,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY o.order_id, o.region
)
SELECT region, COUNT(*) AS orders
FROM order_values
GROUP BY region;
--- solution
WITH order_values AS (
  SELECT o.order_id, o.region,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY o.order_id, o.region
),
ranked AS (
  SELECT region, order_value,
         ROW_NUMBER() OVER (PARTITION BY region ORDER BY order_value) AS rn,
         1 + 0.25 * (COUNT(*) OVER (PARTITION BY region) - 1) AS r25,
         1 + 0.75 * (COUNT(*) OVER (PARTITION BY region) - 1) AS r75
  FROM order_values
),
quartiles AS (
  SELECT region,
         MAX(CASE WHEN rn = floor(r25) THEN order_value END)
           + (MAX(r25) - floor(MAX(r25)))
             * (MAX(CASE WHEN rn = ceil(r25)  THEN order_value END)
                - MAX(CASE WHEN rn = floor(r25) THEN order_value END)) AS p25,
         MAX(CASE WHEN rn = floor(r75) THEN order_value END)
           + (MAX(r75) - floor(MAX(r75)))
             * (MAX(CASE WHEN rn = ceil(r75)  THEN order_value END)
                - MAX(CASE WHEN rn = floor(r75) THEN order_value END)) AS p75
  FROM ranked
  GROUP BY region
)
SELECT region,
       ROUND(p25, 0) AS p25,
       ROUND(p75, 0) AS p75,
       ROUND(p75 - p25, 0) AS iqr
FROM quartiles;
--- explain
`r25` and `r75` are the same on every row of a region, so `MAX(r25)` just reads that value in the aggregate. The
interquartile range is the spread of the middle half of orders; unlike the full range, one very large order cannot
stretch it. Analysts often flag values above `p75 + 1.5 * iqr` as outliers for review.
```

## Check your understanding

```check
A table has 8 non-NULL values. Which rows does the filter `rn IN ((n + 1) / 2, (n + 2) / 2)` keep, with `n` an integer?
- [ ] Row 4 only
- [x] Rows 4 and 5
- [ ] Rows 4.5 and 5
- [ ] Rows 5 and 6
> Integer division truncates: (8 + 1) / 2 = 4 and (8 + 2) / 2 = 5. Averaging rows 4 and 5 gives the median of an even
> count. For an odd n, both expressions give the same row, so AVG returns that single value.
```

```check
For 11 sorted, non-NULL values, what does the continuous 75th percentile (`PERCENTILE_CONT(0.75)`) return?
- [ ] The value in row 9, because ceil(0.75 * 11) = 9
- [x] The value halfway between rows 8 and 9, because 1 + 0.75 * 10 = 8.5
- [ ] The value in row 8, because 0.75 * 11 rounds down to 8
- [ ] The average of all values from row 8 to row 11
> The continuous position is 1 + p * (n - 1) = 8.5, so it interpolates halfway between rows 8 and 9. Row 9 is the
> discrete answer (`PERCENTILE_DISC`), which always returns an actual value from the data.
```

```check
A colleague reports the "median order value" as `MAX(order_value)` of bucket 2 from `NTILE(4) OVER (ORDER BY
order_value)`. What is the problem?
- [ ] Nothing; bucket 2 always ends exactly at the median
- [ ] NTILE ignores the ORDER BY, so the buckets are random
- [x] Bucket sizes follow row counts with extra rows in the first buckets, so the edge can miss the median, and for an even count it never averages the two middle values
- [ ] NTILE only works with a PARTITION BY
> NTILE is built for equal-sized groups. Its bucket edges are not defined as percentiles: with 6 values the buckets
> hold 2, 2, 1 and 1 rows, so bucket 2 ends at row 4 while the median sits between rows 3 and 4.
```

## Key takeaways

- Filter out NULLs, then number the values with `ROW_NUMBER()` and count them with `COUNT(*) OVER ()`.
- Median: `AVG` of rows `(n + 1) / 2` and `(n + 2) / 2` (integer division); per group, partition both windows.
- Discrete percentile: the value at row `ceil(p * n)`. Continuous percentile: interpolate at `1 + p * (n - 1)`.
- `NTILE` makes equal-sized groups; its bucket edges are not percentiles.
- PostgreSQL (aggregate), SQL Server (window only), Oracle, Snowflake and BigQuery have built-ins; MySQL does not.
