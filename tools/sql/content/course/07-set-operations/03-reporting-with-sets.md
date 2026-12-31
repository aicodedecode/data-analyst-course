---
title: Building reports with set operations
minutes: 40
job: Finance and operations reports need total rows, KPI sheets that stack unrelated metrics, budget-vs-actual tables and reconciliations that prove two sources agree, and set operations build all four.
objectives:
  - Add a total row to a grouped report and keep it at the bottom
  - Stack unrelated KPIs into one metric-and-value table
  - Combine two sources in long format with UNION ALL, then pivot them with conditional aggregation
  - Reconcile two tables row by row with EXCEPT in both directions
review: Use UNION ALL with a label and a sort key to build report rows, and EXCEPT in both directions to prove two tables match.
---

Month-end at Brightcart: the finance lead wants a 2025 revenue table by region **with a total line**, a one-page
KPI sheet, product revenue against budget for each month, and proof that a staging copy of the product catalogue
matches production before it is loaded. None of these is a single `GROUP BY`. Each one stacks rows from different
queries, and that is exactly what `UNION ALL` and `EXCEPT` are for.

## Adding a total row

A grouped query returns one row per group. The total is a second query with no `GROUP BY`. Stack them, labeling the
total row:

```sql 2025 revenue by region, plus a total row
SELECT region, revenue
FROM (
    SELECT 1 AS sort_key,
           o.region,
           ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id = o.order_id
    WHERE o.status <> 'Cancelled'
      AND o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
    GROUP BY o.region
    UNION ALL
    SELECT 2, 'Total',
           ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2)
    FROM orders AS o
    JOIN order_items AS oi ON oi.order_id = o.order_id
    WHERE o.status <> 'Cancelled'
      AND o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
) AS report
ORDER BY sort_key, revenue DESC;
```

Three details make this work:

- The total branch puts the text `'Total'` in the `region` column, so both branches have the same shape.
- `sort_key` (1 for regions, 2 for the total) keeps the total at the bottom whatever the revenue values are.
  Sorting by `revenue DESC` alone would put the total first, since it is the largest number.
- The whole set operation sits in a subquery, so the outer query can sort by `sort_key` without displaying it.
  An `ORDER BY` attached directly to the `UNION ALL` can only use output columns, so `sort_key` would have to
  appear in the report.

The total is computed from the detail rows, not by adding the rounded regional figures, so it is exact. Both
branches must use identical filters, or the total will not match the sum of the lines. Readers check that first.

> [!dialect] ROLLUP does this in one pass
> PostgreSQL and SQL Server support `GROUP BY ROLLUP (region)`, and MySQL supports `GROUP BY region WITH ROLLUP`,
> which add subtotal and total rows automatically (the total row has NULL in `region`; use `GROUPING(region)` to tell it
> apart from a real NULL). SQLite has no `ROLLUP`, and the `UNION ALL` pattern works in every database.

```postgres
SELECT COALESCE(o.region, 'Total') AS region,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
GROUP BY ROLLUP (o.region)
ORDER BY GROUPING(o.region), revenue DESC;
```

## Stacking unrelated KPIs into one table

A KPI sheet shows numbers that come from different tables and different filters. Write one small query per metric,
each returning the same two columns, and stack them:

```sql 2025 KPI sheet
SELECT 1 AS line, 'Orders placed' AS metric,
       CAST(COUNT(*) AS REAL) AS value
FROM orders
WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01'
UNION ALL
SELECT 2, 'Cancelled orders', COUNT(*)
FROM orders
WHERE status = 'Cancelled'
  AND order_date >= '2025-01-01' AND order_date < '2026-01-01'
UNION ALL
SELECT 3, 'Customers who ordered', COUNT(DISTINCT customer_id)
FROM orders
WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01'
UNION ALL
SELECT 4, 'New signups', COUNT(*)
FROM customers
WHERE signup_date >= '2025-01-01' AND signup_date < '2026-01-01'
UNION ALL
SELECT 5, 'Active members (today)', COUNT(*)
FROM subscriptions
WHERE end_date IS NULL
ORDER BY line;
```

This "long" shape (one row per metric) is easy to extend, easy to load into a spreadsheet or BI tool, and easy to
compare across periods. Notes on getting it right:

- The `value` column must have one type. The first branch casts to `REAL` so that a later branch returning a
  decimal (an average, a rate) fits. PostgreSQL and SQL Server resolve mixed numeric branches to a common type on
  their own, but an explicit cast such as `CAST(... AS NUMERIC(18, 2))` keeps the output type predictable, and a
  text branch mixed with numbers fails there.
- Each metric keeps its own filter, so you can mix "during 2025" metrics with "as of today" metrics. Say which is which
  in the label, as above.
- A `line` number fixes the display order.

## Long format plus conditional aggregation: budget vs actual

Actuals live in `gl_transactions` (one row per posting) and budgets in `budgets` (one row per month, account and
cost center). Stack both in the same long shape, tagged with their source, then pivot the tag into columns with
conditional aggregation from the aggregation module:

```sql Product revenue (account 4000): actual vs budget, 2025
SELECT month,
       ROUND(SUM(CASE WHEN source = 'Actual' THEN amount ELSE 0 END), 2) AS actual,
       ROUND(SUM(CASE WHEN source = 'Budget' THEN amount ELSE 0 END), 2) AS budget,
       ROUND(SUM(CASE WHEN source = 'Actual' THEN amount ELSE -amount END), 2) AS variance
FROM (
    SELECT strftime('%Y-%m', txn_date) AS month, 'Actual' AS source, amount
    FROM gl_transactions
    WHERE account_id = 4000
      AND txn_date >= '2025-01-01' AND txn_date < '2026-01-01'
    UNION ALL
    SELECT budget_month, 'Budget', budget_amount
    FROM budgets
    WHERE account_id = 4000
      AND budget_month >= '2025-01' AND budget_month <= '2025-12'
) AS combined
GROUP BY month
ORDER BY month;
```

Why not join the two tables? A join needs both sides at the same grain first, and a month with a budget but no
postings (or the reverse) would vanish from an inner join. Stacking keeps every row from both sources, and the
`ELSE 0` turns a missing side into 0 instead of losing the month. This "stack, then pivot" pattern handles any number
of sources: add a `'Forecast'` branch and a `forecast` column.

> [!mistake] UNION instead of UNION ALL in a report
> In the budget query, two postings in the same month with the same amount produce identical `(month, 'Actual', amount)`
> rows. `UNION` would keep only one of them and understate revenue, with no error and no warning. In reports that add
> things up, always use `UNION ALL`.

## Reconciling two tables with EXCEPT

Before loading a new product file, you need to know exactly how a staging copy differs from production. `EXCEPT`
compares whole rows (treating NULLs as equal), so running it in both directions lists every difference. The block
below creates a staging copy, changes one price, deletes one product and adds one, then compares:

```sql Compare production and staging row by row
CREATE TEMP TABLE products_staging AS SELECT * FROM products;
UPDATE products_staging SET unit_price = 13999 WHERE product_id = 1;
DELETE FROM products_staging WHERE product_id = 46;
INSERT INTO products_staging
VALUES (47, 'Orbit Earbuds Mini', 'Electronics', 'Audio', 'Orbit', 1499, 650, '2025-12-01', 1);

SELECT 'Only in products' AS side, d.*
FROM (SELECT * FROM products EXCEPT SELECT * FROM products_staging) AS d
UNION ALL
SELECT 'Only in staging', d.*
FROM (SELECT * FROM products_staging EXCEPT SELECT * FROM products) AS d
ORDER BY product_id, side;
```

Read the result by key:

| Pattern for a `product_id` | Meaning |
|---|---|
| a row on both sides | the product exists in both but a column changed (product 1: price) |
| only "Only in products" | deleted in staging (product 46) |
| only "Only in staging" | new in staging (product 47) |
| no rows at all | the tables are identical |

An empty result is the proof you want before a load. Running only one direction is a classic mistake: it can
report "no differences" while the other side has extra rows.

## Quick control totals

Before row-level comparison, analysts check control totals: row counts and sums from each source, stacked side by
side. They are cheap and catch most load problems:

```sql Row-count checks across related tables
SELECT 'orders' AS check_name, COUNT(*) AS value FROM orders
UNION ALL
SELECT 'distinct orders in order_items', COUNT(DISTINCT order_id) FROM order_items
UNION ALL
SELECT 'returned orders', COUNT(*) FROM orders WHERE status = 'Returned'
UNION ALL
SELECT 'orders with a return record', COUNT(DISTINCT oi.order_id)
FROM returns AS r
JOIN order_items AS oi ON oi.order_item_id = r.order_item_id;
```

Every order has items (2,957 on both lines). But 106 orders have status Returned, and only 88 orders have a return
record. That gap is a finding: either the status is wrong or return records are missing. The next step is to list the
18 orders with `EXCEPT`, which is your first practice exercise below.

## Practice

```exercise
title: Returned orders without a return record
ordered: false
Return the `order_id` of every order whose `status` is `'Returned'` but which has **no** row in `returns` for any of
its order lines. (`returns` links to `order_items` through `order_item_id`, and `order_items` has the `order_id`.)
One row per order.
--- hint
Returned orders EXCEPT the order_ids reached by joining `returns` to `order_items`.
--- solution
SELECT order_id
FROM orders
WHERE status = 'Returned'
EXCEPT
SELECT oi.order_id
FROM returns AS r
JOIN order_items AS oi ON oi.order_item_id = r.order_item_id;
--- explain
These 18 orders are the gap found by the control totals. The reverse direction (return records on orders not marked Returned) is empty in this data, which you can confirm by swapping the two queries.
```

```exercise
title: Product revenue by cost center with a total
ordered: false
Using `gl_transactions` for account **4000** (Product Revenue) and postings dated in **2025**, return one row per
`cost_center` plus one extra row whose `cost_center` is the text `Total`. Return two columns: `cost_center` and
`revenue` (sum of `amount`, rounded to 2 decimals).
--- hint
A grouped query UNION ALL an ungrouped query with the constant 'Total'. Keep the WHERE identical in both branches.
--- solution
SELECT cost_center, ROUND(SUM(amount), 2) AS revenue
FROM gl_transactions
WHERE account_id = 4000
  AND txn_date >= '2025-01-01' AND txn_date < '2026-01-01'
GROUP BY cost_center
UNION ALL
SELECT 'Total', ROUND(SUM(amount), 2)
FROM gl_transactions
WHERE account_id = 4000
  AND txn_date >= '2025-01-01' AND txn_date < '2026-01-01';
--- explain
The total branch has no GROUP BY, so it returns exactly one row. Identical filters make the total equal the sum of the cost-center rows.
```

```exercise
title: Budget vs actual for membership revenue
ordered: true
For account **4100** (Membership Revenue) in **2025**, return one row per month with four columns: `month`
(`YYYY-MM`), `actual` (sum of `gl_transactions.amount`), `budget` (sum of `budgets.budget_amount`) and `variance`
(actual minus budget). Round the three amounts to 2 decimals and sort by `month`.
--- hint
Stack actual rows and budget rows with a source label using UNION ALL, then GROUP BY month with SUM(CASE WHEN source = ... THEN amount ELSE 0 END).
--- solution
SELECT month,
       ROUND(SUM(CASE WHEN source = 'Actual' THEN amount ELSE 0 END), 2) AS actual,
       ROUND(SUM(CASE WHEN source = 'Budget' THEN amount ELSE 0 END), 2) AS budget,
       ROUND(SUM(CASE WHEN source = 'Actual' THEN amount ELSE -amount END), 2) AS variance
FROM (
    SELECT strftime('%Y-%m', txn_date) AS month, 'Actual' AS source, amount
    FROM gl_transactions
    WHERE account_id = 4100
      AND txn_date >= '2025-01-01' AND txn_date < '2026-01-01'
    UNION ALL
    SELECT budget_month, 'Budget', budget_amount
    FROM budgets
    WHERE account_id = 4100
      AND budget_month >= '2025-01' AND budget_month <= '2025-12'
) AS combined
GROUP BY month
ORDER BY month;
--- explain
UNION ALL keeps every posting, even two with the same month and amount. Pivoting by source turns the long stack into actual and budget columns.
```

## Check your understanding

```check
You stack regional revenue rows with a `'Total'` row and sort with `ORDER BY revenue DESC`. Where does the total row appear?
- [ ] At the bottom, because it was added last
- [x] At the top, because it has the largest revenue
- [ ] It is removed, because it duplicates the other rows
- [ ] Anywhere; the order is random
> ORDER BY sorts the combined result by value, and the total is the largest value. Add a sort key (1 for detail rows, 2 for the total) and sort by it first.
```

```check
`A EXCEPT B` returns no rows. What can you conclude?
- [ ] A and B are identical
- [x] Every row of A is also in B, but B may have extra rows
- [ ] B is empty
- [ ] A and B have no rows in common
> EXCEPT only looks one way. To prove two tables match, B EXCEPT A must also be empty (and, if duplicates matter, compare row counts too).
```

```check
Why is the budget-vs-actual report built with UNION ALL and conditional aggregation rather than UNION?
- [ ] UNION cannot combine two different tables
- [ ] UNION does not allow a GROUP BY afterwards
- [x] UNION would merge identical posting rows and understate the totals
- [ ] UNION ALL sorts the rows by month automatically
> Two postings with the same month and amount look identical once only those columns are selected. UNION keeps one of them; UNION ALL keeps both, so the sums are right.
```

## Key takeaways

- Add a total row with `UNION ALL` and a sort key; wrap the stack in a subquery to sort by columns you do not show.
- Stack KPIs in a long `metric, value` shape, with one type for `value` and a label that says the period.
- "Stack, then pivot" combines sources at different grains without losing months that exist on one side only.
- Reconcile with `EXCEPT` in both directions; start with control totals to find where to look.
