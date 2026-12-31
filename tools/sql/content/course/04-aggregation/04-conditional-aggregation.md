---
title: Conditional aggregation
minutes: 35
job: Report tables with one row per period and several metric columns (orders, cancellations, returns, revenue, costs) are built with conditional aggregation, the most reused pattern in analyst SQL.
objectives:
  - Count and sum subsets of a group with SUM(CASE ...) and COUNT(CASE ...)
  - Use FILTER (WHERE ...) and know which databases support it
  - Turn category values into columns for a pivot-style report
  - Avoid the ELSE 0 trap in COUNT and AVG
review: Put a CASE inside an aggregate to measure a subset of each group, so one GROUP BY can return many metric columns side by side.
---

Finance wants a table with **one row per year** and three columns: total orders, cancelled orders and returned
orders. A plain `GROUP BY` gives one count per group. `WHERE status = 'Cancelled'` would give the cancelled count but
lose the total. What you need is several counts, each over a different subset of the same group. You get that by
putting a `CASE` expression **inside** the aggregate.

## SUM(CASE ...): count the rows that match

`CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END` is 1 for a cancelled order and 0 for any other. Summing it over
a group counts the cancelled orders in that group.

```sql Orders, cancellations and returns per year
SELECT strftime('%Y', order_date) AS order_year,
       COUNT(*) AS orders,
       SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END) AS cancelled,
       SUM(CASE WHEN status = 'Returned'  THEN 1 ELSE 0 END) AS returned
FROM orders
GROUP BY strftime('%Y', order_date)
ORDER BY order_year;
```

One row per year, with all three metrics side by side. Every order still counts in `orders`; each `CASE` only
decides whether a row contributes 1 or 0 to its own column. That is the key difference from `WHERE`, which removes
rows from every column at once.

## COUNT(CASE ...) without ELSE

`COUNT(expr)` counts non-NULL values, and a `CASE` with no `ELSE` returns NULL when nothing matches. So this is
an equivalent way to count:

```sql Two equivalent counts, one broken one
SELECT COUNT(CASE WHEN status = 'Cancelled' THEN 1 END)          AS count_no_else,
       SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END)     AS sum_else_zero,
       COUNT(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END)   AS broken_count
FROM orders;
```

The first two return 211. The third returns 2,957, every order, because 0 is a value and `COUNT` counts values.

> [!mistake] COUNT with ELSE 0
> `COUNT(CASE WHEN ... THEN 1 ELSE 0 END)` counts every row, because 0 is not NULL. Pair `SUM` with `ELSE 0`, or
> `COUNT` with no `ELSE`. Pick one style for your team and use it consistently.

## Summing amounts conditionally

The `THEN` branch can return any value, not just 1. Return the amount you want to total and you get conditional
sums. In the ledger, accounts 4000 and 4100 are revenue (positive amounts); every other account is a cost
(negative amounts).

```sql Revenue, costs and net per cost center, 2025
SELECT cost_center,
       ROUND(SUM(CASE WHEN account_id IN (4000, 4100) THEN amount ELSE 0 END), 2)     AS revenue,
       ROUND(SUM(CASE WHEN account_id NOT IN (4000, 4100) THEN -amount ELSE 0 END), 2) AS costs,
       ROUND(SUM(amount), 2)                                                       AS net
FROM gl_transactions
WHERE txn_date >= '2025-01-01'
  AND txn_date <  '2026-01-01'
GROUP BY cost_center
ORDER BY cost_center;
```

Costs are negated (`-amount`) so the column shows positive numbers, which is how finance reads a cost line.
`net` is still the plain sum, so `revenue - costs = net` on every row: a quick check that no row fell through
the cracks.

The same pattern gives monthly recurring revenue from active memberships (`end_date IS NULL`):

```sql Members and monthly revenue per plan
SELECT plan,
       COUNT(*)                                                   AS subscriptions_ever,
       SUM(CASE WHEN end_date IS NULL THEN 1 ELSE 0 END)           AS active_now,
       SUM(CASE WHEN end_date IS NULL THEN monthly_fee ELSE 0 END) AS monthly_revenue
FROM subscriptions
GROUP BY plan;
```

## AVG(CASE ...): leave out ELSE

For averages, rows outside the subset must be **ignored**, not counted as zero. Omit `ELSE`, so they become NULL
and `AVG` skips them:

```sql Average salary of active staff, by gender
SELECT gender,
       ROUND(AVG(CASE WHEN termination_date IS NULL THEN salary END), 0)        AS avg_active_salary,
       ROUND(AVG(CASE WHEN termination_date IS NULL THEN salary ELSE 0 END), 0) AS wrong_avg
FROM employees
GROUP BY gender;
```

`wrong_avg` is lower in every row because former employees were averaged in as ₹0. The `gender` NULL row is people
who did not disclose; keep it in the output rather than hiding it.

One exception is useful: `AVG(CASE WHEN cond THEN 1.0 ELSE 0 END)` is the **share** of rows meeting the
condition, because the average of 1s and 0s is the fraction of 1s. The next lesson builds on that.

## Pivot-style counts: categories as columns

Put one conditional aggregate per category value and the categories become columns. This is a pivot table in SQL:

```sql Orders per year and channel, channels as columns
SELECT strftime('%Y', order_date) AS order_year,
       SUM(CASE WHEN channel = 'Online'      THEN 1 ELSE 0 END) AS online,
       SUM(CASE WHEN channel = 'Store'       THEN 1 ELSE 0 END) AS store,
       SUM(CASE WHEN channel = 'Marketplace' THEN 1 ELSE 0 END) AS marketplace,
       COUNT(*)                                                 AS total
FROM orders
GROUP BY strftime('%Y', order_date)
ORDER BY order_year;
```

Two things to know about this pattern:

- You must list the column values yourself. A new channel next year would silently fall outside the three columns.
  The `total` column protects you: if `online + store + marketplace <> total`, a value is missing.
- Some databases have a `PIVOT` operator (SQL Server, Oracle, Snowflake). Conditional aggregation does the same
  job in every database, which is why analysts reach for it first. The analytics-patterns module covers pivoting
  in depth.

## FILTER (WHERE ...): the standard shortcut

The SQL standard has a clearer way to aggregate a subset: add `FILTER (WHERE condition)` after the aggregate.

```sql Active employees by gender per department, with FILTER
SELECT department_id,
       COUNT(*) FILTER (WHERE gender = 'F')    AS female,
       COUNT(*) FILTER (WHERE gender = 'M')    AS male,
       COUNT(*) FILTER (WHERE gender IS NULL)  AS not_disclosed,
       COUNT(*)                                AS headcount
FROM employees
WHERE termination_date IS NULL
GROUP BY department_id
ORDER BY department_id;
```

`FILTER` works with any aggregate: `SUM(amount) FILTER (WHERE account_id = 4000)`,
`AVG(salary) FILTER (WHERE ...)`.

> [!dialect] Who supports FILTER and boolean sums
> `FILTER (WHERE ...)` works in **PostgreSQL** (9.4+) and **SQLite** (3.30+). **SQL Server** and **MySQL** do not
> support it; use `SUM(CASE ...)` there. SQLite and MySQL also treat a comparison as 1 or 0, so `SUM(status = 'Cancelled')`
> counts matches. PostgreSQL rejects summing a boolean (`function sum(boolean) does not exist`) unless you cast it,
> `SUM((status = 'Cancelled')::int)`, and SQL Server does not allow a bare comparison in `SELECT` at all. `CASE`
> runs everywhere, so it is the portable choice.

```postgres
SELECT channel,
       COUNT(*) FILTER (WHERE status = 'Cancelled') AS cancelled,
       COUNT(*)                                     AS orders
FROM orders
GROUP BY channel;
```

```tsql
SELECT channel,
       SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END) AS cancelled,
       COUNT(*)                                              AS orders
FROM orders
GROUP BY channel;
```

## Practice

```exercise
title: Order outcomes by region
ordered: false
Return one row per `region` with four columns: `region`, `orders` (all orders), `cancelled` (orders with status
Cancelled) and `returned` (orders with status Returned).
--- hint
COUNT(*) for all orders, and SUM(CASE WHEN status = '...' THEN 1 ELSE 0 END) for each status.
--- starter
SELECT region,
       COUNT(*) AS orders
FROM orders
GROUP BY region
--- solution
SELECT region,
       COUNT(*) AS orders,
       SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END) AS cancelled,
       SUM(CASE WHEN status = 'Returned'  THEN 1 ELSE 0 END) AS returned
FROM orders
GROUP BY region;
--- explain
Each CASE decides whether a row adds 1 to its column, while COUNT(*) keeps counting every order in the region.
```

```exercise
title: Funnel events by device
ordered: false
Using `web_events`, return one row per `device` with four columns: `device`, `page_views` (events of type
`page_view`), `add_to_carts` (type `add_to_cart`) and `purchases` (type `purchase`).
--- hint
One conditional count per event type, grouped by device.
--- solution
SELECT device,
       SUM(CASE WHEN event_type = 'page_view'   THEN 1 ELSE 0 END) AS page_views,
       SUM(CASE WHEN event_type = 'add_to_cart' THEN 1 ELSE 0 END) AS add_to_carts,
       SUM(CASE WHEN event_type = 'purchase'    THEN 1 ELSE 0 END) AS purchases
FROM web_events
GROUP BY device;
--- explain
This is a pivot: three event types become three columns. COUNT(*) FILTER (WHERE event_type = '...') gives the same result in SQLite and PostgreSQL.
```

```exercise
title: Product revenue vs cost of goods, 2024
ordered: true
Using `gl_transactions` for postings dated in **2024**, return one row per `cost_center` with three columns:
`cost_center`, `product_revenue` (sum of `amount` for account 4000) and `cogs` (cost of goods sold: the sum of
`amount` for account 5000, multiplied by -1 so it is positive). Round both amounts to 2 decimals and sort by
`cost_center`.
--- hint
`SUM(CASE WHEN account_id = 4000 THEN amount ELSE 0 END)` for revenue; use `-amount` in the THEN branch for account 5000.
--- solution
SELECT cost_center,
       ROUND(SUM(CASE WHEN account_id = 4000 THEN amount ELSE 0 END), 2)  AS product_revenue,
       ROUND(SUM(CASE WHEN account_id = 5000 THEN -amount ELSE 0 END), 2) AS cogs
FROM gl_transactions
WHERE txn_date >= '2024-01-01'
  AND txn_date <  '2025-01-01'
GROUP BY cost_center
ORDER BY cost_center;
--- explain
The date filter applies to every column, so it belongs in WHERE. The account conditions differ per column, so they go inside each CASE.
```

## Check your understanding

```check
Which expression counts the cancelled orders in each group correctly?
- [ ] `COUNT(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END)`
- [x] `SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END)`
- [ ] `SUM(CASE WHEN status = 'Cancelled' THEN 1 END) / COUNT(*)`
- [ ] `COUNT(status = 'Cancelled')`
> SUM adds 1 for each match and 0 otherwise. COUNT with ELSE 0 counts every row; the third option is a ratio, not a count; and COUNT of a comparison counts every non-NULL result, 1s and 0s alike.
```

```check
You need the average salary of active employees per department, in one query that also shows total headcount. Which expression is right?
- [ ] `AVG(CASE WHEN termination_date IS NULL THEN salary ELSE 0 END)`
- [x] `AVG(CASE WHEN termination_date IS NULL THEN salary END)`
- [ ] `SUM(CASE WHEN termination_date IS NULL THEN salary END) / COUNT(*)`
- [ ] `AVG(salary) WHERE termination_date IS NULL`
> Without ELSE, former employees become NULL and AVG ignores them. ELSE 0 and dividing by COUNT(*) both pull the average down with people who should not count, and WHERE cannot be attached to a single aggregate (FILTER can, in databases that support it).
```

```check
Your team uses SQL Server. Which way of counting a subset can you use?
- [ ] `COUNT(*) FILTER (WHERE status = 'Cancelled')`
- [ ] `SUM(status = 'Cancelled')`
- [x] `SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END)`
- [ ] `COUNTIF(status = 'Cancelled')`
> SQL Server supports neither FILTER nor summing a bare comparison. `COUNTIF` is a spreadsheet and BigQuery function. CASE inside SUM works in every database.
```

## Key takeaways

- A `CASE` inside an aggregate measures a subset of each group, so one query returns many metric columns.
- `SUM` pairs with `ELSE 0`; `COUNT` and `AVG` pair with no `ELSE`.
- One conditional aggregate per category value gives a pivot; add a total column to catch unlisted values.
- `FILTER (WHERE ...)` is cleaner but only PostgreSQL and SQLite support it; `CASE` is portable.
