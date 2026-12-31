---
title: Moving averages and rolling windows
minutes: 35
job: Daily revenue is too noisy to read, so dashboards show a 7-day moving average, and the analyst who built it has to make sure "7 days" really means seven calendar days.
objectives:
  - Build a 7-day moving average of daily revenue with a CTE and a ROWS frame
  - Detect when missing dates make a 7-row window span more than 7 days
  - Build a true calendar window with a date spine or a value-based RANGE frame
  - Hide incomplete windows at the start of a series
review: ROWS BETWEEN 6 PRECEDING AND CURRENT ROW averages the last 7 rows, which equals the last 7 days only when every date is present; fill gaps with a date spine (or use RANGE on a day number) first.
---

Daily revenue jumps around: one big order makes Tuesday look like a record and Wednesday like a collapse. The
operations head wants a smoothed line, "the average of the last 7 days", so trends show through the noise. A
moving average is a window frame that slides one row at a time.

## A 7-day moving average in two steps

First aggregate to one row per day in a CTE, because the frame must slide over days, not over order lines. Then
average the current row and the six rows before it.

```sql 7-row moving average of daily revenue, June 2025
WITH daily AS (
  SELECT date(o.order_date) AS day,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-06-01'
    AND o.order_date <  '2025-07-01'
  GROUP BY date(o.order_date)
)
SELECT day,
       ROUND(revenue, 2) AS revenue,
       ROUND(AVG(revenue) OVER (ORDER BY day
             ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2) AS moving_avg_7
FROM daily
ORDER BY day;
```

`6 PRECEDING AND CURRENT ROW` is seven rows. The smoothed column moves far less than `revenue`, which is the point.
June 2025 has sales every day, so here seven rows really are seven days.

## Gaps: seven rows are not always seven days

A day with no sales produces no row in `daily`. The frame counts rows, so after a gap it reaches further back in
time. February 2025 has no sales on 12, 13 and 22 February. Add the first day each frame covers to see the problem:

```sql How many calendar days does each 7-row frame span?
WITH daily AS (
  SELECT date(o.order_date) AS day,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-02-01'
    AND o.order_date <  '2025-03-01'
  GROUP BY date(o.order_date)
)
SELECT day,
       ROUND(AVG(revenue) OVER w, 2) AS moving_avg_7_rows,
       MIN(day) OVER w AS frame_starts,
       CAST(julianday(day) - julianday(MIN(day) OVER w) + 1 AS INTEGER) AS days_spanned
FROM daily
WINDOW w AS (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)
ORDER BY day;
```

On 14 February the frame starts on 6 February: nine calendar days. The average is also of "days that had sales",
so quiet days are ignored instead of counting as zero, which flatters the number. (The `WINDOW w AS (...)` clause
names a window so three functions can share it; lesson 6 covers it.)

> [!mistake] Calling a 7-row frame a 7-day average when dates are missing
> `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` means "the last seven rows that exist". If the table skips days with no
> activity, the window silently stretches across more days and skips the zeros. Either fill in every date first or
> use a frame defined on the date value, and check `days_spanned` (or row counts) before you publish.

## Fix 1: a date spine, then ROWS

A **date spine** is a table with one row per calendar day. `LEFT JOIN` the daily totals onto it and turn missing
days into 0. Now every day has a row, and seven rows are seven days. A recursive CTE builds the spine (see
[recursive CTEs](../06-subqueries-ctes/05-recursive-ctes.html)).

```sql True 7-day moving average with a date spine
WITH RECURSIVE days(day) AS (
  SELECT '2025-02-01'
  UNION ALL
  SELECT date(day, '+1 day') FROM days WHERE day < '2025-02-28'
),
daily AS (
  SELECT date(o.order_date) AS day,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-02-01'
    AND o.order_date <  '2025-03-01'
  GROUP BY date(o.order_date)
),
filled AS (
  SELECT d.day, COALESCE(x.revenue, 0) AS revenue
  FROM days d
  LEFT JOIN daily x ON x.day = d.day
)
SELECT day,
       ROUND(revenue, 2) AS revenue,
       ROUND(AVG(revenue) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2) AS moving_avg_7
FROM filled
ORDER BY day;
```

12 and 13 February now appear with revenue 0 and pull the average down, as they should. This approach works in
every database, including SQL Server.

## Fix 2: a RANGE frame on the day number

A `RANGE` frame with an offset selects rows by **value**: `RANGE BETWEEN 6 PRECEDING AND CURRENT ROW` keeps rows
whose `ORDER BY` value is within 6 of the current one. SQLite needs a number to subtract from, so order by
`julianday(day)`. Divide the 7-day sum by 7 so empty days count as zero:

```sql 7 calendar days without a spine
WITH daily AS (
  SELECT date(o.order_date) AS day,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-02-01'
    AND o.order_date <  '2025-03-01'
  GROUP BY date(o.order_date)
)
SELECT day,
       ROUND(SUM(revenue) OVER (ORDER BY julianday(day)
             RANGE BETWEEN 6 PRECEDING AND CURRENT ROW) / 7.0, 2) AS avg_daily_last_7_days
FROM daily
ORDER BY day;
```

From 7 February on, the values match the spine version on every day that has sales. (Before that, this version
divides a partial week by 7, while the spine version averages only the days that exist.) The remaining difference:
days with no sales get no output row, so a chart built from this still skips them. Use the spine when every day
must appear.

## Incomplete windows at the start

The first six days have fewer than seven days behind them, so their "7-day" average covers 1 to 6 days. Hide them
by counting the rows in the frame:

```sql Show the average only when the window is full
WITH daily AS (
  SELECT date(o.order_date) AS day,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-06-01'
    AND o.order_date <  '2025-07-01'
  GROUP BY date(o.order_date)
)
SELECT day,
       ROUND(revenue, 2) AS revenue,
       CASE WHEN COUNT(*) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) = 7
            THEN ROUND(AVG(revenue) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 2)
       END AS moving_avg_7
FROM daily
ORDER BY day;
```

A better fix, when the data exists, is to start the CTE six days earlier and filter the output to June in an
outer query, so 1 June has a real seven-day average. You will do that in the last exercise.

Other frame shapes follow the same idea: `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` on monthly data is a 3-month
moving average, and `ROWS BETWEEN 3 PRECEDING AND 3 FOLLOWING` is a centered 7-day average, common in reports
that look back at history.

> [!dialect] Calendar windows in other databases
> PostgreSQL 11+ and MySQL 8 accept interval offsets on a date column, so no day number is needed. SQL Server does
> not allow offsets in `RANGE`; build a date spine (a calendar table) and use `ROWS`. PostgreSQL builds a spine with
> `generate_series`.

```postgres
SELECT day,
       SUM(revenue) OVER (ORDER BY day
                          RANGE BETWEEN INTERVAL '6 days' PRECEDING AND CURRENT ROW) / 7.0 AS avg_last_7_days
FROM daily;

-- date spine
SELECT d::date AS day
FROM generate_series(DATE '2025-02-01', DATE '2025-02-28', INTERVAL '1 day') AS g(d);
```

```mysql
SELECT day,
       SUM(revenue) OVER (ORDER BY day
                          RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW) / 7.0 AS avg_last_7_days
FROM daily;
```

## Practice

```exercise
title: 3-month moving average
ordered: true
For 2025, return one row per month with `month` (`YYYY-MM`), `revenue` (excluding cancelled orders) and
`moving_avg_3m`, the average revenue of that month and the two months before it within 2025, both rounded to
2 decimals. Sort by month.
--- hint
Monthly CTE, then `AVG(revenue) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)`.
--- solution
WITH monthly AS (
  SELECT strftime('%Y-%m', o.order_date) AS month,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY strftime('%Y-%m', o.order_date)
)
SELECT month,
       ROUND(revenue, 2) AS revenue,
       ROUND(AVG(revenue) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS moving_avg_3m
FROM monthly
ORDER BY month;
--- explain
All 12 months of 2025 have sales, so three rows are three months. January averages one month and February two,
because the frame never reaches outside the query's rows.
```

```exercise
title: Rolling 7-day purchases on the website
ordered: true
Using `web_events` with `event_type = 'purchase'`, return one row per day that had at least one purchase, with
`day` (`date(event_time)`), `purchases` (count that day) and `purchases_last_7_days`: purchases on that day and the
6 calendar days before it, counting days with no purchases as zero. Sort by day.
--- hint
Aggregate per day in a CTE, then `SUM(purchases) OVER (ORDER BY julianday(day) RANGE BETWEEN 6 PRECEDING AND CURRENT ROW)`.
A `ROWS` frame would be wrong if a day is missing.
--- solution
WITH daily AS (
  SELECT date(event_time) AS day, COUNT(*) AS purchases
  FROM web_events
  WHERE event_type = 'purchase'
  GROUP BY date(event_time)
)
SELECT day, purchases,
       SUM(purchases) OVER (ORDER BY julianday(day)
                            RANGE BETWEEN 6 PRECEDING AND CURRENT ROW) AS purchases_last_7_days
FROM daily
ORDER BY day;
--- explain
The clickstream covers 91 days but only 86 have a purchase. The value-based `RANGE` frame looks at calendar days,
so a missing day simply contributes nothing, exactly like a zero.
```

```exercise
title: December 7-day average with a full window
ordered: true
Return one row for **every calendar day in December 2025** with `day`, `revenue` (excluding cancelled orders, 0 on
days with no sales) and `moving_avg_7`: the average daily revenue over that day and the 6 calendar days before it,
counting days without sales as 0. The window for 1 December must include 25 to 30 November. Round both to
2 decimals and sort by day.
--- hint
Build a date spine from `'2025-11-25'` to `'2025-12-31'`, LEFT JOIN daily revenue with `COALESCE(..., 0)`, compute the
`ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` average, then keep only December in the outer query.
--- solution
WITH RECURSIVE days(day) AS (
  SELECT '2025-11-25'
  UNION ALL
  SELECT date(day, '+1 day') FROM days WHERE day < '2025-12-31'
),
daily AS (
  SELECT date(o.order_date) AS day,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-11-25'
    AND o.order_date <  '2026-01-01'
  GROUP BY date(o.order_date)
),
smoothed AS (
  SELECT d.day,
         COALESCE(x.revenue, 0) AS revenue,
         AVG(COALESCE(x.revenue, 0)) OVER (ORDER BY d.day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS moving_avg_7
  FROM days d
  LEFT JOIN daily x ON x.day = d.day
)
SELECT day, ROUND(revenue, 2) AS revenue, ROUND(moving_avg_7, 2) AS moving_avg_7
FROM smoothed
WHERE day >= '2025-12-01'
ORDER BY day;
--- explain
Starting the spine six days early gives 1 December a complete window. Filtering to December must happen after the
window is computed, otherwise the November days would be gone before the average runs. The spine also supplies the
one December day with no sales.
```

## Check your understanding

```check
A daily table has no row for 3 March. On the 9 March row, which dates does `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` cover?
- [ ] 3 to 9 March
- [x] 2 to 9 March, skipping 3 March
- [ ] 4 to 9 March
- [ ] An error, because a date is missing
> The frame takes the current row and the 6 rows before it: 8, 7, 6, 5, 4 and 2 March. Seven rows now span eight calendar days.
```

```check
Which approach gives a correct 7-calendar-day moving average in **SQL Server** when some days have no sales?
- [ ] `AVG(revenue) OVER (ORDER BY day RANGE BETWEEN 6 PRECEDING AND CURRENT ROW)`
- [x] Join daily totals to a calendar table with 0 for missing days, then `AVG(revenue) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)`
- [ ] `AVG(revenue) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)` on the daily totals as they are
- [ ] `AVG(revenue) OVER (PARTITION BY day)`
> SQL Server does not support offsets in RANGE frames, and the plain ROWS frame stretches across gaps. A calendar table (date spine) makes every day a row, so seven rows are seven days.
```

```check
Why does the moving average query aggregate to one row per day in a CTE before applying the window?
- [ ] Window functions cannot be used on tables with more than one row per date
- [x] The frame counts rows, so it must slide over days; on order lines, 7 rows would be 7 order lines
- [ ] AVG does not work on order lines
- [ ] It is only a style preference
> A ROWS frame has no idea what a day is. Aggregating first makes each row one day, so the frame size matches the time period you mean.
```

## Key takeaways

- Aggregate to one row per period first, then slide the frame over those rows.
- `ROWS BETWEEN n-1 PRECEDING AND CURRENT ROW` is an n-row average, which is n days only with no gaps.
- Fill gaps with a date spine and `COALESCE(..., 0)`, or use a value-based `RANGE` frame where supported.
- Start the data early and filter afterwards so the first periods have a full window.
