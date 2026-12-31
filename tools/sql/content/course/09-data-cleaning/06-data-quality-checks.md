---
title: Data quality checks
minutes: 35
job: Teams that run dashboards on SQL schedule data quality tests (uniqueness, completeness, valid values, relationships, reconciliations) so a broken load is caught by a failing check, not by an executive.
objectives:
  - Write checks that return zero rows when the data is healthy and the offending rows when it is not
  - Test uniqueness, completeness, accepted values, ranges and referential integrity
  - Reconcile a summary against its source and two tables that should agree
  - Combine individual checks into one summary query with UNION ALL
review: Write each data quality check as a query that returns the rows breaking a rule, so zero rows means healthy; cover uniqueness, completeness, accepted values, ranges, orphans and reconciliations.
---

Your monthly revenue dashboard is built on `orders`, `order_items` and `returns`. Last quarter a duplicated load
doubled one day's revenue and nobody noticed for two weeks. The fix is not more care; it is a set of queries that
run after every load and shout when a rule is broken. This lesson builds that set.

## The convention: a check returns the bad rows

Write each check as a `SELECT` that returns the rows violating a rule. Zero rows means the check passes. This is
the convention used by testing tools such as dbt, and it has two practical benefits: a scheduler can fail the job
whenever a check returns anything, and when it does, the output already shows you which rows to investigate.

```sql Check: every order line has a positive quantity (passes)
SELECT order_item_id, order_id, quantity
FROM order_items
WHERE quantity <= 0 OR quantity IS NULL;
```

No rows: the rule holds. Notice `OR quantity IS NULL`: a NULL fails neither `> 0` nor `<= 0`, so a check that
forgets NULL lets it through.

## Uniqueness

A key that should identify one row must appear once. The duplicate finder from the previous lesson is a uniqueness
check:

```sql Check: one row per (employee, effective date) in salary_history
SELECT employee_id, effective_date, COUNT(*) AS copies
FROM salary_history
GROUP BY employee_id, effective_date
HAVING COUNT(*) > 1;
```

Passes. The same check on the normalized email in `raw_leads` would return 40 rows, the duplicates you found
before. Test the business key, not only the technical id: `lead_id` is unique, yet leads are duplicated.

## Completeness

Some columns must never be missing. Others may be partly missing, but a sudden jump in the share of missing values
signals a broken feed. Test the first kind row by row, the second against a threshold.

```sql Check: shipped, delivered and returned orders have a ship_date (passes)
SELECT order_id, status, ship_date
FROM orders
WHERE status IN ('Shipped', 'Delivered', 'Returned')
  AND ship_date IS NULL;
```

```sql Check: no more than 10% of customers lack an email (threshold)
SELECT COUNT(*)                                    AS customers,
       COUNT(*) - COUNT(email)                     AS missing_email,
       ROUND(100.0 * (COUNT(*) - COUNT(email)) / COUNT(*), 1) AS pct_missing
FROM customers
HAVING 100.0 * (COUNT(*) - COUNT(email)) / COUNT(*) > 10;
```

The `HAVING` on an aggregate without `GROUP BY` turns the whole table into one group, and the single summary row
appears only when the rule is broken. About 4% of customers have no email, so the check returns nothing.

## Accepted values and ranges

Categorical columns should hold only known values, and numbers and dates should sit in a plausible range.

```sql Check: status is one of the known values (passes)
SELECT status, COUNT(*) AS orders
FROM orders
WHERE status NOT IN ('Delivered', 'Shipped', 'Processing', 'Cancelled', 'Returned')
   OR status IS NULL
GROUP BY status;
```

```sql Check: discounts between 0 and 100%, ship date not before order date (passes)
SELECT 'discount out of range' AS problem, order_item_id AS row_id
FROM order_items
WHERE discount < 0 OR discount >= 1
UNION ALL
SELECT 'shipped before ordered', order_id
FROM orders
WHERE ship_date < date(order_date);
```

Write the comparison so the time part cannot cause false alarms: `ship_date` is a date, `order_date` a timestamp,
so the check compares against `date(order_date)`.

> [!mistake] A check that always returns a row
> `SELECT COUNT(*) AS bad_rows FROM orders WHERE ship_date < date(order_date);` returns one row containing 0 when
> everything is fine. A scheduler that fails on "any rows returned" will fail every day, and people learn to ignore
> it. Return the offending rows themselves, or add `HAVING COUNT(*) > 0` to a summary so a healthy result is empty.

## Referential integrity: orphans

Every foreign key should point at an existing row. An `orders.customer_id` with no matching customer is an
**orphan**, and it silently disappears from any inner join to `customers`. Find orphans with a `LEFT JOIN` and
`IS NULL`, or `NOT EXISTS`:

```sql Check: every order line points to an existing order and product (passes)
SELECT oi.order_item_id, oi.order_id, oi.product_id
FROM order_items oi
LEFT JOIN orders o   ON o.order_id = oi.order_id
LEFT JOIN products p ON p.product_id = oi.product_id
WHERE o.order_id IS NULL
   OR p.product_id IS NULL;
```

SQLite does not enforce foreign keys unless a setting is switched on, and many warehouses (Snowflake, BigQuery,
Redshift) do not enforce them at all. Declared foreign keys are no guarantee; the check is.

## Consistency between related columns

Some rules span tables: an order line cannot be placed before its product was launched. This check fails:

```sql Check: no product sold before its launch_date (fails)
SELECT p.product_id, p.product_name, p.launch_date,
       COUNT(*)          AS lines_before_launch,
       MIN(o.order_date) AS earliest_order
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
WHERE date(o.order_date) < p.launch_date
GROUP BY p.product_id, p.product_name, p.launch_date
ORDER BY lines_before_launch DESC
LIMIT 10;
```

666 order lines across 28 products were sold before their recorded launch date. A failing check is a question, not
a verdict. The likely explanation is that `launch_date` holds the launch of the current version of a product, not
its first sale, but only the catalogue owner can confirm that. Until then, do not use `launch_date` for "sales since
launch" analysis, and write the finding down.

## Reconciliation

Reconciliation checks that two numbers which should agree actually do: a report against its source, or two
systems that record the same event.

A report's monthly figures must add up to the total computed directly from the source:

```sql Check: 2025 monthly revenue adds up to the direct yearly total (passes)
WITH monthly AS (
  SELECT strftime('%Y-%m', o.order_date) AS month,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY strftime('%Y-%m', o.order_date)
),
direct AS (
  SELECT SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
)
SELECT (SELECT SUM(revenue) FROM monthly) AS sum_of_months,
       (SELECT revenue FROM direct)       AS direct_total
WHERE abs((SELECT SUM(revenue) FROM monthly) - (SELECT revenue FROM direct)) > 0.01;
```

Compare money with a tolerance (`> 0.01`), never with `=`: floating-point sums of the same numbers in a different
order can differ in the last digits.

Two tables that record the same event should agree. An order with status `Returned` should have at least one row in
`returns`:

```sql Check: every Returned order has a return record (fails)
SELECT o.order_id, o.order_date, o.status
FROM orders o
WHERE o.status = 'Returned'
  AND NOT EXISTS (
        SELECT 1
        FROM order_items oi
        JOIN returns r ON r.order_item_id = oi.order_item_id
        WHERE oi.order_id = o.order_id
      )
ORDER BY o.order_id;
```

18 orders are marked Returned with no return or refund recorded. That matters for the business: either refunds are
missing from the returns table (so refund totals are understated) or the status is wrong. The reverse check, return
rows on orders that are not `Returned`, passes.

## A check suite in one query

Give each check a name and stack them with `UNION ALL`. One query then reports every rule that is broken and how
many rows break it.

```sql Data quality summary (only failing checks appear)
SELECT check_name, failing_rows
FROM (
  SELECT 'order_items.quantity > 0' AS check_name,
         (SELECT COUNT(*) FROM order_items WHERE quantity <= 0 OR quantity IS NULL) AS failing_rows
  UNION ALL
  SELECT 'salary_history key unique',
         (SELECT COUNT(*) FROM (SELECT 1 FROM salary_history
                                GROUP BY employee_id, effective_date HAVING COUNT(*) > 1))
  UNION ALL
  SELECT 'orders.customer_id has a customer',
         (SELECT COUNT(*) FROM orders o
          WHERE NOT EXISTS (SELECT 1 FROM customers c WHERE c.customer_id = o.customer_id))
  UNION ALL
  SELECT 'Returned orders have a return record',
         (SELECT COUNT(*) FROM orders o
          WHERE o.status = 'Returned'
            AND NOT EXISTS (SELECT 1 FROM order_items oi
                            JOIN returns r ON r.order_item_id = oi.order_item_id
                            WHERE oi.order_id = o.order_id))
  UNION ALL
  SELECT 'raw_leads email unique',
         (SELECT COUNT(*) FROM (SELECT 1 FROM raw_leads WHERE email IS NOT NULL
                                GROUP BY LOWER(TRIM(email)) HAVING COUNT(*) > 1))
) AS checks
WHERE failing_rows > 0
ORDER BY check_name;
```

Two checks fail: the 18 Returned orders and the 40 duplicated lead emails. Everything else is healthy and stays
out of the output.

> [!job] Where these checks live at work
> In a dbt project the same rules are declared as tests (`unique`, `not_null`, `accepted_values`, `relationships`)
> or written as SQL files that must return zero rows, and they run after every load. Without dbt, a scheduled query
> plus an alert does the job. Either way, every check you write by hand in an investigation is a candidate for the
> permanent suite.

> [!dialect] Same SQL, different enforcement
> These checks are standard SQL and run unchanged in PostgreSQL, SQL Server and MySQL. What differs is enforcement:
> PostgreSQL, SQL Server and MySQL (InnoDB) enforce declared primary keys, unique constraints and foreign keys, so
> some checks can never fail there. Snowflake and BigQuery accept primary and foreign key declarations but do not
> enforce them (Snowflake enforces only `NOT NULL`), so in a warehouse the checks are your only protection.

## Practice

```exercise
title: Orphaned returns
ordered: false
Finance wants one review list for `returns` with two rules: `'orphan'` (the `order_item_id` has no matching row in
`order_items`) and `'refund over 20000'` (refunds above ₹20,000, which finance approves by hand). Return
`return_id`, `order_item_id` and `problem` (the rule's label). A return that breaks both rules appears twice.
--- hint
`LEFT JOIN order_items` and `WHERE oi.order_item_id IS NULL` for orphans, `UNION ALL` a second SELECT with
`WHERE refund_amount > 20000`.
--- solution
SELECT r.return_id, r.order_item_id, 'orphan' AS problem
FROM returns r
LEFT JOIN order_items oi ON oi.order_item_id = r.order_item_id
WHERE oi.order_item_id IS NULL
UNION ALL
SELECT return_id, order_item_id, 'refund over 20000'
FROM returns
WHERE refund_amount > 20000;
--- explain
The orphan branch returns nothing because every return points at a real order line. The refund branch is a range
check; the eight large refunds it lists are all on electronics lines, so a threshold like this is a prompt to
review, not proof of an error.
```

```exercise
title: Refunds larger than the line
ordered: false
Write one check on `returns` that lists every return breaking any of three rules: the `refund_amount` exceeds the
revenue of its order line (quantity * unit_price * (1 - discount)) by more than 0.01; the `return_date` is before
the order's date (`date(order_date)`); or, by company policy, the reason is `'Damaged'` and the refund is under
1000 (these need a manual look). Return `return_id`, `refund_amount`, `line_revenue` rounded to 2 decimals and
`return_date`. One row per failing return.
--- hint
Join `returns` to `order_items` and `orders`. Combine the three conditions with OR in one WHERE, and compute
`line_revenue` in the SELECT.
--- solution
SELECT r.return_id, r.refund_amount,
       ROUND(oi.quantity * oi.unit_price * (1 - oi.discount), 2) AS line_revenue,
       r.return_date
FROM returns r
JOIN order_items oi ON oi.order_item_id = r.order_item_id
JOIN orders o       ON o.order_id = oi.order_id
WHERE r.refund_amount > oi.quantity * oi.unit_price * (1 - oi.discount) + 0.01
   OR r.return_date < date(o.order_date)
   OR (r.reason = 'Damaged' AND r.refund_amount < 1000);
--- explain
The first two rules hold for every return, so only the small damaged-item refunds come back. Money is compared
with a 0.01 tolerance, and the order timestamp is reduced to a date before comparing with `return_date`.
```

```exercise
title: Duplicate-free, complete leads summary
ordered: true
Write a summary check for `raw_leads` that returns one row per **failing** rule with `check_name` and
`failing_rows`, using these three rules: `'email unique'` (number of normalized emails, `LOWER(TRIM(email))`, that
appear more than once, ignoring NULL), `'phone present'` (rows where `phone` is NULL or `''`) and `'created_at
parseable'` (rows where `created_at` matches none of the four GLOB patterns from the parsing lesson). Rules with 0
failing rows must not appear. Sort by `check_name`.
--- hint
Three scalar subqueries combined with `UNION ALL` in a derived table, then `WHERE failing_rows > 0` outside. For the
date rule, count rows where `NOT (created_at GLOB ... OR created_at GLOB ... OR ...)`.
--- solution
SELECT check_name, failing_rows
FROM (
  SELECT 'email unique' AS check_name,
         (SELECT COUNT(*) FROM (SELECT 1 FROM raw_leads WHERE email IS NOT NULL
                                GROUP BY LOWER(TRIM(email)) HAVING COUNT(*) > 1)) AS failing_rows
  UNION ALL
  SELECT 'phone present',
         (SELECT COUNT(*) FROM raw_leads WHERE phone IS NULL OR phone = '')
  UNION ALL
  SELECT 'created_at parseable',
         (SELECT COUNT(*) FROM raw_leads
          WHERE created_at IS NULL
             OR NOT (created_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
                  OR created_at GLOB '[0-9][0-9][0-9][0-9]/[0-9][0-9]/[0-9][0-9]'
                  OR created_at GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]'
                  OR created_at GLOB '[0-9][0-9]-[A-Z][a-z][a-z]-[0-9][0-9][0-9][0-9]'))
) AS checks
WHERE failing_rows > 0
ORDER BY check_name;
--- explain
Email uniqueness fails (40 duplicated addresses) and phone completeness fails (32 empty phones). Every date matches
a known pattern, so that rule passes and is filtered out, which is exactly the behavior a scheduled suite needs.
```

## Check your understanding

```check
Which query is the best data quality check that "every order has at least one order line"?
- [ ] `SELECT COUNT(*) FROM orders o WHERE NOT EXISTS (SELECT 1 FROM order_items oi WHERE oi.order_id = o.order_id);`
- [x] `SELECT o.order_id FROM orders o WHERE NOT EXISTS (SELECT 1 FROM order_items oi WHERE oi.order_id = o.order_id);`
- [ ] `SELECT o.order_id FROM orders o JOIN order_items oi ON oi.order_id = o.order_id;`
- [ ] `SELECT COUNT(DISTINCT order_id) FROM order_items;`
> The second returns the offending orders and nothing when healthy. The first always returns one row (a count, possibly 0), the third lists healthy orders, and the last needs someone to compare it by eye.
```

```check
A check `WHERE discount < 0 OR discount > 1` returns no rows, but some rows have a NULL discount. Why did the check miss them?
- [ ] NULL counts as 0
- [x] Comparisons with NULL are unknown, not true, so WHERE drops those rows; the check needs `OR discount IS NULL`
- [ ] The check is correct; NULL discounts are always valid
- [ ] SQLite converts NULL to 1
> Three-valued logic: `NULL < 0` is NULL, so the row is not returned. Completeness has to be tested explicitly with IS NULL.
```

```check
Why do reconciliation checks on money compare with `abs(a - b) > 0.01` rather than `a <> b`?
- [ ] `<>` does not work on decimals in SQLite
- [x] Sums of floating-point values can differ in the last digits depending on the order of addition, which would raise false alarms
- [ ] To allow differences of up to one rupee per row
- [ ] Because ROUND cannot be used in WHERE
> REAL values are binary floating point, so the same numbers summed in a different order may not be exactly equal. A small tolerance catches real differences without false failures.
```

## Key takeaways

- A check returns the rows that break a rule; zero rows means healthy.
- Cover uniqueness, completeness (with IS NULL), accepted values, ranges, orphans and cross-table consistency.
- Reconcile summaries against the source and related tables against each other, with a tolerance for money.
- Stack named checks with `UNION ALL` and show only the failing ones.
