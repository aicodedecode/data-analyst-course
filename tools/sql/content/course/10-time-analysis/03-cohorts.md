---
title: Cohort analysis
minutes: 40
job: When someone asks "are the customers we acquire now better or worse than last year's?", a cohort retention table is the standard answer, and building it in SQL is a common take-home task.
objectives:
  - Assign each customer to a cohort by the month of their first order
  - Calculate the number of months between a cohort month and each later order
  - Pivot cohort activity into a retention matrix with conditional aggregation
  - Mark periods that have not happened yet as NULL instead of 0
review: A cohort table groups customers by when they started (first order month), measures activity by months since that start, and pivots the months into columns with COUNT(DISTINCT CASE ...).
---

Brightcart acquired 211 new customers in 2025, more than in any earlier year. The marketing lead asks: "Do these
new customers come back as often as the ones we won in 2024?" Total monthly active customers cannot answer that,
because old and new customers are mixed together. A **cohort analysis** separates them: it groups customers by when
they started and follows each group over time.

## Step 1: one cohort per customer

A cohort is a group of customers who share a starting event in the same period. The most common choice is the
month of the first order. Define it from the **whole** history, using non-cancelled orders, so the first order is
one the customer actually completed.

```sql First-order month per customer
SELECT customer_id,
       MIN(order_date) AS first_order_at,
       date(MIN(order_date), 'start of month') AS cohort_month
FROM orders
WHERE status <> 'Cancelled'
GROUP BY customer_id
ORDER BY customer_id
LIMIT 10;
```

One row per customer. Counting customers per `cohort_month` gives the cohort sizes, which is also the "new
customers per month" metric:

```sql New customers (cohort size) per month in 2025
WITH first_orders AS (
  SELECT customer_id,
         date(MIN(order_date), 'start of month') AS cohort_month
  FROM orders
  WHERE status <> 'Cancelled'
  GROUP BY customer_id
)
SELECT strftime('%Y-%m', cohort_month) AS cohort,
       COUNT(*) AS new_customers
FROM first_orders
WHERE cohort_month >= '2025-01-01'
GROUP BY cohort_month
ORDER BY cohort_month;
```

> [!mistake] Finding the "first" order after filtering the date range
> `SELECT customer_id, MIN(order_date) FROM orders WHERE status <> 'Cancelled' AND order_date >= '2025-01-01' GROUP BY customer_id` finds each
> customer's first order **in 2025**, so every returning customer from 2023 and 2024 looks new. That query
> finds 462 "new" customers in 2025; the true number is 211. Compute the first order over all history in a CTE,
> then filter the cohorts.

## Step 2: months since the first order

To line cohorts up, measure every later order as "month 0, month 1, month 2..." after the cohort month. Turn each
month into a single number (`year * 12 + month`) and subtract:

```sql Month numbers for a few orders
SELECT order_date,
       CAST(strftime('%Y', order_date) AS INTEGER) * 12
         + CAST(strftime('%m', order_date) AS INTEGER) AS month_index
FROM orders
WHERE order_id IN (1, 500, 1500);
```

The difference between two month indexes is the number of calendar months between them: an order on 31 March and
another on 1 April are one month apart, which is exactly what a monthly cohort table needs. Now attach a
`month_number` to every non-cancelled order. `DISTINCT` keeps one row per customer per month, because a customer
who orders three times in one month is still one active customer that month.

```sql Activity by months since first order
WITH first_orders AS (
  SELECT customer_id,
         date(MIN(order_date), 'start of month') AS cohort_month
  FROM orders
  WHERE status <> 'Cancelled'
  GROUP BY customer_id
),
activity AS (
  SELECT DISTINCT
         f.customer_id,
         f.cohort_month,
         (CAST(strftime('%Y', o.order_date) AS INTEGER) * 12 + CAST(strftime('%m', o.order_date) AS INTEGER))
       - (CAST(strftime('%Y', f.cohort_month) AS INTEGER) * 12 + CAST(strftime('%m', f.cohort_month) AS INTEGER))
         AS month_number
  FROM first_orders AS f
  JOIN orders AS o
    ON o.customer_id = f.customer_id
   AND o.status <> 'Cancelled'
)
SELECT strftime('%Y-%m', cohort_month) AS cohort,
       month_number,
       COUNT(*) AS active_customers
FROM activity
WHERE cohort_month = '2025-01-01'
GROUP BY cohort_month, month_number
ORDER BY month_number;
```

This is the "long" shape: one row per cohort per month number. Month 0 always equals the cohort size (20 for
January 2025), because every customer ordered in their own first month. Month numbers with nobody active simply do
not appear, the same gap problem as in the [date spines lesson](01-date-spines.html).

## Step 3: pivot into a retention matrix

Stakeholders read cohorts as a matrix: one row per cohort, one column per month number, each cell the percentage
of the cohort still active. Conditional aggregation does the pivot: `COUNT(DISTINCT CASE WHEN month_number = 1
THEN customer_id END)` counts only customers active in month 1.

```sql Retention matrix for the 2024 cohorts (% of cohort active)
WITH first_orders AS (
  SELECT customer_id,
         date(MIN(order_date), 'start of month') AS cohort_month
  FROM orders
  WHERE status <> 'Cancelled'
  GROUP BY customer_id
),
activity AS (
  SELECT DISTINCT
         f.customer_id,
         f.cohort_month,
         (CAST(strftime('%Y', o.order_date) AS INTEGER) * 12 + CAST(strftime('%m', o.order_date) AS INTEGER))
       - (CAST(strftime('%Y', f.cohort_month) AS INTEGER) * 12 + CAST(strftime('%m', f.cohort_month) AS INTEGER))
         AS month_number
  FROM first_orders AS f
  JOIN orders AS o
    ON o.customer_id = f.customer_id
   AND o.status <> 'Cancelled'
)
SELECT strftime('%Y-%m', cohort_month) AS cohort,
       COUNT(DISTINCT customer_id) AS cohort_size,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN month_number = 1  THEN customer_id END) / COUNT(DISTINCT customer_id), 1) AS m1,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN month_number = 2  THEN customer_id END) / COUNT(DISTINCT customer_id), 1) AS m2,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN month_number = 3  THEN customer_id END) / COUNT(DISTINCT customer_id), 1) AS m3,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN month_number = 6  THEN customer_id END) / COUNT(DISTINCT customer_id), 1) AS m6,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN month_number = 12 THEN customer_id END) / COUNT(DISTINCT customer_id), 1) AS m12
FROM activity
WHERE cohort_month >= '2024-01-01' AND cohort_month < '2025-01-01'
GROUP BY cohort_month
ORDER BY cohort_month;
```

Each row is one cohort; `COUNT(DISTINCT customer_id)` over all its activity rows is the cohort size, because every
customer has a month-0 row. Read across a row to see how one cohort decays; read down a column to see whether newer
cohorts retain better at the same age. The cohorts are small (8 to 20 customers), so a single customer moves a cell
by 5 to 12.5 points: always show the cohort size next to the percentages.

`CASE` without `ELSE` returns `NULL`, and `COUNT(DISTINCT ...)` ignores `NULL`, so each column counts only the
customers whose activity matches that month.

## Step 4: do not report the future as zero

For the 2025 cohorts, many cells are in the future. The October 2025 cohort cannot have month-3 activity yet,
because month 3 is January 2026 and the data ends in December 2025. Showing 0% there tells the reader the cohort
collapsed. Return `NULL` for cells that cannot be observed yet.

```sql 2025 cohorts with unobservable cells as NULL
WITH first_orders AS (
  SELECT customer_id,
         date(MIN(order_date), 'start of month') AS cohort_month
  FROM orders
  WHERE status <> 'Cancelled'
  GROUP BY customer_id
),
activity AS (
  SELECT DISTINCT
         f.customer_id,
         f.cohort_month,
         (CAST(strftime('%Y', o.order_date) AS INTEGER) * 12 + CAST(strftime('%m', o.order_date) AS INTEGER))
       - (CAST(strftime('%Y', f.cohort_month) AS INTEGER) * 12 + CAST(strftime('%m', f.cohort_month) AS INTEGER))
         AS month_number
  FROM first_orders AS f
  JOIN orders AS o
    ON o.customer_id = f.customer_id
   AND o.status <> 'Cancelled'
)
SELECT strftime('%Y-%m', cohort_month) AS cohort,
       COUNT(DISTINCT customer_id) AS cohort_size,
       CASE WHEN date(cohort_month, '+1 month') <= '2025-12-01'
            THEN ROUND(100.0 * COUNT(DISTINCT CASE WHEN month_number = 1 THEN customer_id END) / COUNT(DISTINCT customer_id), 1)
       END AS m1,
       CASE WHEN date(cohort_month, '+3 months') <= '2025-12-01'
            THEN ROUND(100.0 * COUNT(DISTINCT CASE WHEN month_number = 3 THEN customer_id END) / COUNT(DISTINCT customer_id), 1)
       END AS m3,
       CASE WHEN date(cohort_month, '+6 months') <= '2025-12-01'
            THEN ROUND(100.0 * COUNT(DISTINCT CASE WHEN month_number = 6 THEN customer_id END) / COUNT(DISTINCT customer_id), 1)
       END AS m6
FROM activity
WHERE cohort_month >= '2025-01-01'
GROUP BY cohort_month
ORDER BY cohort_month;
```

`'2025-12-01'` is the last month in the data. In production you would compute it, for example
`(SELECT date(MAX(order_date), 'start of month') FROM orders)`. Note also that December 2025 is still a partial
month if the data was extracted mid-month; many teams exclude the current month from cohort tables for that reason.

> [!job] Variations you will be asked for
> The same skeleton answers many questions: change the starting event (signup date, first subscription), the
> period (weeks, quarters), or the measure (revenue per cohort member instead of % active). "Revenue retention"
> cells use `SUM(CASE WHEN month_number = k THEN revenue END) / cohort_size`.

> [!dialect] Month differences in other databases
> SQL Server's `DATEDIFF(month, a, b)` counts month boundaries crossed, which is exactly the cohort month number.
> MySQL's `TIMESTAMPDIFF(MONTH, a, b)` counts **complete** months (31 March to 1 April is 0), so apply it to month
> starts only. PostgreSQL has no direct function; use the year*12 + month arithmetic.

```tsql
SELECT DATEDIFF(month, f.cohort_month, o.order_date) AS month_number
FROM first_orders AS f
JOIN orders AS o ON o.customer_id = f.customer_id;
```

```mysql
SELECT TIMESTAMPDIFF(MONTH, f.cohort_month, DATE_FORMAT(o.order_date, '%Y-%m-01')) AS month_number
FROM first_orders AS f
JOIN orders AS o ON o.customer_id = f.customer_id;
```

```postgres
SELECT (EXTRACT(YEAR FROM o.order_date) - EXTRACT(YEAR FROM f.cohort_month)) * 12
     + (EXTRACT(MONTH FROM o.order_date) - EXTRACT(MONTH FROM f.cohort_month)) AS month_number
FROM first_orders AS f
JOIN orders AS o ON o.customer_id = f.customer_id;
```

## Practice

```exercise
title: New customers per quarter
ordered: true
Count new customers by the **quarter** of their first non-cancelled order, for all quarters in the data. Return
`cohort_quarter` as text like `2024-Q3` and `new_customers`. One row per quarter, sorted by `cohort_quarter`.
--- hint
Find `MIN(order_date)` per customer first. The quarter number is `(month + 2) / 3` with integer division; build the
label with `strftime('%Y', ...) || '-Q' || ...`.
--- starter
SELECT customer_id, MIN(order_date) AS first_order_at
FROM orders
WHERE status <> 'Cancelled'
GROUP BY customer_id;
--- solution
WITH first_orders AS (
  SELECT customer_id, MIN(order_date) AS first_order_at
  FROM orders
  WHERE status <> 'Cancelled'
  GROUP BY customer_id
)
SELECT strftime('%Y', first_order_at) || '-Q' ||
       ((CAST(strftime('%m', first_order_at) AS INTEGER) + 2) / 3) AS cohort_quarter,
       COUNT(*) AS new_customers
FROM first_orders
GROUP BY cohort_quarter
ORDER BY cohort_quarter;
--- explain
Integer division maps months 1-3 to 1, 4-6 to 2, and so on. The labels sort correctly as text because the year
comes first.
```

```exercise
title: Active customers by month number, 2024 cohorts
ordered: true
For customers whose first non-cancelled order was in **2024**, count how many were active (placed at least one
non-cancelled order) in each month after their first order, for month numbers **0 to 6**. Return `month_number` and
`active_customers`. One row per month number, sorted by `month_number`.
--- hint
Build `first_orders` and the `activity` CTE with `DISTINCT customer_id, cohort_month, month_number`, then filter to
2024 cohorts and `month_number <= 6`, and group by `month_number`.
--- solution
WITH first_orders AS (
  SELECT customer_id,
         date(MIN(order_date), 'start of month') AS cohort_month
  FROM orders
  WHERE status <> 'Cancelled'
  GROUP BY customer_id
),
activity AS (
  SELECT DISTINCT
         f.customer_id,
         f.cohort_month,
         (CAST(strftime('%Y', o.order_date) AS INTEGER) * 12 + CAST(strftime('%m', o.order_date) AS INTEGER))
       - (CAST(strftime('%Y', f.cohort_month) AS INTEGER) * 12 + CAST(strftime('%m', f.cohort_month) AS INTEGER))
         AS month_number
  FROM first_orders AS f
  JOIN orders AS o
    ON o.customer_id = f.customer_id
   AND o.status <> 'Cancelled'
)
SELECT month_number,
       COUNT(*) AS active_customers
FROM activity
WHERE cohort_month >= '2024-01-01' AND cohort_month < '2025-01-01'
  AND month_number <= 6
GROUP BY month_number
ORDER BY month_number;
--- explain
Month 0 is the combined size of the twelve 2024 cohorts (176). The DISTINCT in `activity` is what makes each row
"one customer active in one month"; without it, a customer with two orders in a month would count twice.
```

```exercise
title: Repeat rate within three months
ordered: true
For each **2024** cohort month, return `cohort` (text, `YYYY-MM`), `cohort_size`, and `repeat_3m_pct`: the
percentage of the cohort that placed a non-cancelled order in **month 1, 2 or 3** after their first month, rounded
to 1 decimal. One row per cohort, sorted by `cohort`.
--- hint
Use the same `activity` CTE. A customer active in both month 1 and month 3 must count once, so use
`COUNT(DISTINCT CASE WHEN month_number BETWEEN 1 AND 3 THEN customer_id END)`.
--- solution
WITH first_orders AS (
  SELECT customer_id,
         date(MIN(order_date), 'start of month') AS cohort_month
  FROM orders
  WHERE status <> 'Cancelled'
  GROUP BY customer_id
),
activity AS (
  SELECT DISTINCT
         f.customer_id,
         f.cohort_month,
         (CAST(strftime('%Y', o.order_date) AS INTEGER) * 12 + CAST(strftime('%m', o.order_date) AS INTEGER))
       - (CAST(strftime('%Y', f.cohort_month) AS INTEGER) * 12 + CAST(strftime('%m', f.cohort_month) AS INTEGER))
         AS month_number
  FROM first_orders AS f
  JOIN orders AS o
    ON o.customer_id = f.customer_id
   AND o.status <> 'Cancelled'
)
SELECT strftime('%Y-%m', cohort_month) AS cohort,
       COUNT(DISTINCT customer_id) AS cohort_size,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN month_number BETWEEN 1 AND 3 THEN customer_id END)
             / COUNT(DISTINCT customer_id), 1) AS repeat_3m_pct
FROM activity
WHERE cohort_month >= '2024-01-01' AND cohort_month < '2025-01-01'
GROUP BY cohort_month
ORDER BY cohort_month;
--- explain
COUNT(DISTINCT ...) counts a customer once even if they ordered in several of the three months. Summing the m1,
m2 and m3 percentages instead would double count those customers.
```

## Check your understanding

```check
Why must the first-order date be calculated over all history rather than inside the reporting window?
- [ ] MIN() does not work with a WHERE clause
- [x] Otherwise customers who first ordered before the window look like new customers
- [ ] A WHERE clause makes MIN() return the latest date
- [ ] Cohorts must always start in January
> Filtering first and then taking MIN finds the first order inside the window. A customer from 2023 who ordered again in 2025 would be counted as a 2025 cohort member.
```

```check
In a retention matrix, the October 2025 cohort shows 0% in the month-6 column, and the data ends in December 2025. What is wrong?
- [ ] Nothing; nobody from that cohort came back
- [ ] The cohort size is wrong
- [x] Month 6 is April 2026, which has not happened yet, so the cell should be NULL, not 0
- [ ] Month numbers should start at 1, not 0
> A cell you cannot observe yet must be NULL (blank). Showing 0 makes the newest cohorts look as if they collapsed.
```

```check
What does `COUNT(DISTINCT CASE WHEN month_number = 2 THEN customer_id END)` count?
- [ ] All customers, with month 2 customers counted twice
- [x] Customers with activity in month 2; the CASE returns NULL for other rows and COUNT ignores NULLs
- [ ] The number of orders placed in month 2
- [ ] Customers with no activity in month 2
> CASE without ELSE yields NULL for non-matching rows, and COUNT skips NULLs. DISTINCT makes it customers, not activity rows.
```

## Key takeaways

- Cohort = customers grouped by their starting period, computed over all history.
- Month number = (order year*12 + month) minus (cohort year*12 + month).
- Pivot month numbers into columns with `COUNT(DISTINCT CASE WHEN month_number = k THEN customer_id END)`.
- Show cohort sizes next to percentages, and use NULL for cells that have not happened yet.
