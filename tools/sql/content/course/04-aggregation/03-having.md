---
title: Filtering groups with HAVING
minutes: 25
job: Requests like "customers with 20 or more orders", "products that sold at least 150 units" or "departments averaging over ₹15 lakh" filter on an aggregate, which is what HAVING is for.
objectives:
  - Filter groups on an aggregate condition with HAVING
  - Decide whether a condition belongs in WHERE or in HAVING
  - Combine WHERE, GROUP BY and HAVING in one query
review: WHERE filters rows before grouping and cannot use aggregates; HAVING filters groups after grouping and usually tests an aggregate.
---

The loyalty team asks: "Which customers placed at least 20 non-cancelled orders in 2025?" Counting orders per
customer is a `GROUP BY`. But the condition "at least 20" applies to the **count**, which only exists after the
groups are formed. `WHERE` cannot see it. `HAVING` can.

## HAVING filters groups

`HAVING` comes after `GROUP BY` and keeps only the groups for which its condition is true.

```sql Customers with 20 or more orders (all time)
SELECT customer_id,
       COUNT(*) AS orders
FROM orders
GROUP BY customer_id
HAVING COUNT(*) >= 20
ORDER BY orders DESC, customer_id;
```

Each customer's orders were counted first; then every group with fewer than 20 orders was discarded. The result
shape is still "one row per customer", just fewer customers.

## Why WHERE cannot do it

`WHERE` looks at one row at a time, before any group exists. A single order row has no "count of orders", so an
aggregate in `WHERE` is an error in every database:

```sql error
SELECT customer_id, COUNT(*) AS orders
FROM orders
WHERE COUNT(*) >= 20
GROUP BY customer_id;
```

SQLite says `misuse of aggregate: COUNT()`. PostgreSQL says `aggregate functions are not allowed in WHERE`, and
SQL Server says an aggregate `may not appear in the WHERE clause unless it is in a subquery contained in a HAVING
clause or a select list`.

## WHERE and HAVING together

Most real questions need both: row conditions in `WHERE`, group conditions in `HAVING`. Here is the loyalty
team's full question:

```sql Non-cancelled 2025 orders, 20 or more per customer
SELECT customer_id,
       COUNT(*) AS orders
FROM orders
WHERE status <> 'Cancelled'           -- row filter: before grouping
  AND order_date >= '2025-01-01'
  AND order_date <  '2026-01-01'
GROUP BY customer_id
HAVING COUNT(*) >= 20                 -- group filter: after grouping
ORDER BY orders DESC, customer_id;
```

Read it in execution order: take orders, keep 2025 non-cancelled rows, group by customer, keep groups with 20 or
more rows, sort. Moving the status condition into `HAVING` would not even be valid here, because `status` is
neither grouped nor aggregated.

| Clause | Runs | Sees | Typical condition |
|---|---|---|---|
| `WHERE` | before `GROUP BY` | individual rows | `status <> 'Cancelled'`, date ranges |
| `HAVING` | after `GROUP BY` | groups and their aggregates | `COUNT(*) >= 20`, `SUM(amount) > 100000` |

## HAVING can use aggregates you do not display

The aggregate in `HAVING` does not have to appear in `SELECT`. This lists the departments whose active employees
average more than ₹15,00,000, showing headcount and average:

```sql High-paying departments
SELECT department_id,
       COUNT(*)              AS headcount,
       ROUND(AVG(salary), 0) AS avg_salary
FROM employees
WHERE termination_date IS NULL
GROUP BY department_id
HAVING AVG(salary) > 1500000
ORDER BY avg_salary DESC;
```

And this one filters on `MAX`, which is not shown at all: regions whose most recent order was before 31 December 2025.

```sql Regions with no order on the last day of 2025
SELECT region,
       COUNT(*) AS orders
FROM orders
GROUP BY region
HAVING MAX(order_date) < '2025-12-31';
```

`HAVING` can also combine conditions with `AND` and `OR`, exactly like `WHERE`:
`HAVING COUNT(*) >= 10 AND SUM(refund_amount) > 50000`.

> [!mistake] Putting row conditions in HAVING
> `HAVING region = 'West'` works when `region` is a grouping column, and returns the right answer. But it groups
> every region first and throws most groups away afterwards. Put conditions on plain columns in `WHERE`, so fewer
> rows are grouped and readers can see at a glance which filter applies to rows and which to groups. Keep `HAVING`
> for conditions on aggregates.

```sql Prefer this: filter rows before grouping
SELECT region, COUNT(*) AS orders
FROM orders
WHERE region = 'West'
GROUP BY region;
```

## A subtle difference: filtering before vs after changes the numbers

`WHERE` and `HAVING` are not interchangeable even when both are valid. Compare two questions about refunds:

- "For each reason, total refunds on refunds above ₹5,000" filters **rows** (`WHERE refund_amount > 5000`), then sums.
- "Reasons whose total refunds exceed ₹1,00,000" sums **all** refunds, then filters groups
  (`HAVING SUM(refund_amount) > 100000`).

```sql Reasons whose total refunds exceed 1,00,000
SELECT reason,
       COUNT(*)                      AS returns,
       ROUND(SUM(refund_amount), 2) AS total_refund
FROM returns
GROUP BY reason
HAVING SUM(refund_amount) > 100000;
```

Before you write the filter, say the question out loud and ask: is the condition about each row, or about the group?

> [!dialect] Aliases in HAVING
> SQLite and MySQL let you write `HAVING order_count >= 20` using the `SELECT` alias. PostgreSQL and SQL Server do not,
> because `HAVING` is evaluated before `SELECT` (see [How a query is evaluated](06-order-of-execution.html)).
> Repeat the aggregate, `HAVING COUNT(*) >= 20`, and your query runs everywhere.

```postgres
-- ERROR: column "order_count" does not exist
SELECT customer_id, COUNT(*) AS order_count
FROM orders
GROUP BY customer_id
HAVING order_count >= 20;
```

## Practice

```exercise
title: Common job titles
ordered: false
Return the job titles held by **at least 10** employees (current and former). Return two columns: `job_title` and
`headcount`, one row per qualifying title.
--- hint
GROUP BY job_title, then HAVING COUNT(*) >= 10.
--- starter
SELECT job_title, COUNT(*) AS headcount
FROM employees
GROUP BY job_title
--- solution
SELECT job_title,
       COUNT(*) AS headcount
FROM employees
GROUP BY job_title
HAVING COUNT(*) >= 10;
--- explain
The count only exists per group, so the condition goes in HAVING.
```

```exercise
title: Best-selling products by units
ordered: true
Using `order_items`, return each `product_id` whose total `quantity` sold is **at least 150** units. Return
`product_id` and `units` (the total quantity), sorted by `units` descending, then `product_id` ascending.
--- hint
SUM(quantity) per product_id, filter with HAVING SUM(quantity) >= 150, then ORDER BY units DESC, product_id.
--- solution
SELECT product_id,
       SUM(quantity) AS units
FROM order_items
GROUP BY product_id
HAVING SUM(quantity) >= 150
ORDER BY units DESC, product_id;
--- explain
Several products tie on units (three sell exactly 167), so `product_id` is needed as a tie-breaker to make the order fully defined.
```

```exercise
title: Months with many cancellations
ordered: true
Find the months in which **10 or more** orders were cancelled (`status = 'Cancelled'`). Return `order_month`
(format `YYYY-MM`) and `cancelled_orders`, sorted by `order_month`.
--- hint
The status condition is about rows, so it goes in WHERE. The "10 or more" condition is about groups, so it goes in HAVING.
--- solution
SELECT strftime('%Y-%m', order_date) AS order_month,
       COUNT(*)                      AS cancelled_orders
FROM orders
WHERE status = 'Cancelled'
GROUP BY strftime('%Y-%m', order_date)
HAVING COUNT(*) >= 10
ORDER BY order_month;
--- explain
WHERE keeps only cancelled orders, GROUP BY makes one row per month, and HAVING drops months with fewer than 10.
```

## Check your understanding

```check
You want customers who placed at least 5 orders through the Store channel. Where does `channel = 'Store'` go?
- [x] In WHERE, because it is a condition on each order row
- [ ] In HAVING, because the query has a GROUP BY
- [ ] In GROUP BY, next to `customer_id`
- [ ] In ORDER BY
> `channel = 'Store'` tests each row, so it belongs in WHERE. `COUNT(*) >= 5` tests each group, so it belongs in HAVING.
```

```check
What does this query return?

    SELECT region, COUNT(*) FROM orders
    GROUP BY region
    HAVING COUNT(*) > 700;

- [ ] Orders with more than 700 items
- [x] Regions that have more than 700 orders, with their counts
- [ ] The first 700 orders of each region
- [ ] An error, because the aggregate is not aliased
> HAVING keeps the groups (regions) whose row count exceeds 700. In this data that is South (997) and West (1,000).
```

```check
Which statement about `HAVING` is true?
- [ ] It can only use aggregates that also appear in SELECT
- [ ] It runs before WHERE
- [x] It can test an aggregate that is not in SELECT, such as `MAX(order_date)`
- [ ] It replaces WHERE whenever GROUP BY is present
> HAVING may use any aggregate of the group. It runs after WHERE and GROUP BY, and WHERE is still the place for row conditions.
```

## Key takeaways

- `HAVING` filters groups after `GROUP BY`; `WHERE` filters rows before it.
- Aggregates are not allowed in `WHERE`; conditions on plain columns belong there, not in `HAVING`.
- Repeat the aggregate in `HAVING` instead of using its alias, so the query runs in PostgreSQL and SQL Server.
