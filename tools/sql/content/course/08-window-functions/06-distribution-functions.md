---
title: Percentiles, FIRST_VALUE and distributions
minutes: 35
job: HR asks where each salary sits within its band, marketing wants the top 10% of customers, and product wants every customer's first and latest channel; distribution and value functions answer all three.
objectives:
  - Compute relative position with PERCENT_RANK and CUME_DIST and explain how they treat ties
  - Pick values from a window with FIRST_VALUE, LAST_VALUE and NTH_VALUE
  - Avoid the LAST_VALUE frame trap by writing the frame explicitly
  - Reuse a window definition with the WINDOW clause, and know where PERCENTILE_CONT exists
review: PERCENT_RANK is (rank - 1) / (rows - 1) and CUME_DIST is the share of rows at or below the current value; LAST_VALUE and NTH_VALUE need ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING or they only see up to the current row.
---

The compensation team asks: "For each analyst, what percentage of the team earns less, and how far are they from
the top salary in the department?" The first part is a relative position, the second is a value taken from
another row of the window. Both are window functions you have not met yet.

## PERCENT_RANK and CUME_DIST

Both return a number between 0 and 1 that places a row within its partition, based on the window's `ORDER BY`.

| Function | Formula | Lowest row | Highest row |
|---|---|---|---|
| `PERCENT_RANK()` | (rank - 1) / (rows in partition - 1) | 0 | 1 |
| `CUME_DIST()` | rows with a value <= the current one / rows in partition | 1 / n | 1 |

```sql Relative position of Grocery prices
SELECT product_name, unit_price,
       RANK() OVER (ORDER BY unit_price)                  AS rnk,
       ROUND(PERCENT_RANK() OVER (ORDER BY unit_price), 3) AS pct_rank,
       ROUND(CUME_DIST()    OVER (ORDER BY unit_price), 3) AS cume_dist
FROM products
WHERE category = 'Grocery'
ORDER BY unit_price, product_name;
```

Read the three ₹179 products. Their rank is 3 of 9, so `PERCENT_RANK` is (3 - 1) / (9 - 1) = 0.25: a quarter of the
other products are cheaper. `CUME_DIST` is 5 / 9 = 0.556, because five products cost ₹179 or less. Ties share the
same value in both functions. In words: `PERCENT_RANK` is "share of the others below me", `CUME_DIST` is "share of
everyone at or below me".

`CUME_DIST` is the natural tool for "top 10%": rows with `CUME_DIST() OVER (ORDER BY spend) > 0.9` are the
customers for whom more than 90% of all customers (themselves included) spend the same or less. As always, filter on it in an outer query.

## FIRST_VALUE: a value from the first row of the window

`FIRST_VALUE(expr)` returns `expr` from the first row of the frame. With `ORDER BY salary DESC`, that is the top
earner in the partition, available on every row.

```sql Each analyst against the department's top salary
SELECT employee_id, first_name, job_title, salary,
       FIRST_VALUE(salary) OVER (ORDER BY salary DESC) AS top_salary,
       FIRST_VALUE(salary) OVER (ORDER BY salary DESC) - salary AS gap_to_top,
       ROUND(PERCENT_RANK() OVER (ORDER BY salary), 2) AS pct_rank
FROM employees
WHERE department_id = 9
  AND termination_date IS NULL
ORDER BY salary DESC;
```

`FIRST_VALUE` can return a column other than the one you sort by, which `MAX` cannot do:
`FIRST_VALUE(first_name) OVER (ORDER BY salary DESC)` gives the top earner's name.

## The LAST_VALUE trap

You would expect `LAST_VALUE(salary) OVER (ORDER BY salary DESC)` to return the lowest salary. It does not:

```sql LAST_VALUE with the default frame
SELECT employee_id, salary,
       LAST_VALUE(salary) OVER (ORDER BY salary DESC) AS last_value_default,
       LAST_VALUE(salary) OVER (ORDER BY salary DESC
                                ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS last_value_full
FROM employees
WHERE department_id = 9
  AND termination_date IS NULL
ORDER BY salary DESC;
```

`last_value_default` simply repeats each row's own salary. With an `ORDER BY` and no frame, the frame is `RANGE
BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` (from the running totals lesson), so the last row of the frame is the
current row (or its last tied peer). `FIRST_VALUE` works by accident because the frame always starts at the top.

> [!mistake] LAST_VALUE without a full frame
> `LAST_VALUE(x) OVER (ORDER BY y)` returns the current row's value, not the partition's last value. Write
> `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING`, or flip the sort and use `FIRST_VALUE`:
> `FIRST_VALUE(x) OVER (ORDER BY y DESC)` gives the same answer with no frame to forget.

## NTH_VALUE: the value in position n

`NTH_VALUE(expr, n)` returns `expr` from the nth row of the frame, or NULL if the frame has fewer than n rows. It
has the same frame issue as `LAST_VALUE`: with the default frame, rows near the top see a frame too short to have
an nth row.

```sql Second most expensive product in each category
SELECT category, product_name, unit_price,
       NTH_VALUE(product_name, 2) OVER (PARTITION BY category ORDER BY unit_price DESC
                                        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS second_priciest
FROM products
ORDER BY category, unit_price DESC
LIMIT 12;
```

`NTH_VALUE` counts rows, not distinct values. With a tie for first place, the "second" row has the same price as
the first; use `DENSE_RANK() = 2` when you mean the second distinct value.

## Naming a window with WINDOW

When several functions share a window, repeating the full `OVER (...)` is noisy and error-prone. Define it once in a
`WINDOW` clause, placed after `HAVING` and before `ORDER BY`, and refer to it by name:

```sql One window definition, four functions
SELECT employee_id, department_id, salary,
       RANK()                   OVER w     AS salary_rank,
       ROUND(PERCENT_RANK()     OVER w, 2) AS pct_rank,
       ROUND(CUME_DIST()        OVER w, 2) AS cume_dist,
       FIRST_VALUE(employee_id) OVER w     AS lowest_paid_employee
FROM employees
WHERE termination_date IS NULL
WINDOW w AS (PARTITION BY department_id ORDER BY salary)
ORDER BY department_id, salary
LIMIT 15;
```

A named window can be extended in place, for example `OVER (w ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED
FOLLOWING)`, as long as `w` itself has no frame.

## Medians and PERCENTILE_CONT

The median is the 50th percentile: half the values are below it. Most warehouses have a function for it, but
SQLite (and MySQL) do not, so you cannot run it in this course's editor. `PERCENTILE_CONT(0.5)` interpolates between
the two middle values when the count is even; `PERCENTILE_DISC(0.5)` returns an actual value from the data.

```postgres
-- PostgreSQL: an ordered-set aggregate, used with GROUP BY (not as a window function)
SELECT department_id,
       PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY salary) AS median_salary
FROM employees
WHERE termination_date IS NULL
GROUP BY department_id;
```

```tsql
-- SQL Server: only available as a window function, so DISTINCT collapses the repeated rows
SELECT DISTINCT department_id,
       PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY salary)
         OVER (PARTITION BY department_id) AS median_salary
FROM employees
WHERE termination_date IS NULL;
```

```bigquery
SELECT DISTINCT department_id,
       PERCENTILE_CONT(salary, 0.5) OVER (PARTITION BY department_id) AS median_salary
FROM employees
WHERE termination_date IS NULL;
```

> [!dialect] Who supports what
> `PERCENT_RANK`, `CUME_DIST`, `FIRST_VALUE` and `LAST_VALUE` work in PostgreSQL, SQL Server 2012+, MySQL 8,
> Oracle, BigQuery and Snowflake. `NTH_VALUE` exists in PostgreSQL, MySQL 8, Oracle, BigQuery, Snowflake and
> SQLite, but not in SQL Server. The `WINDOW` clause is supported by PostgreSQL, MySQL 8, SQLite and SQL Server 2022,
> but not by older SQL Server versions. MySQL has no `PERCENTILE_CONT`; you compute a median there with
> `ROW_NUMBER` and `COUNT`, the technique in
> [Medians and percentiles without built-ins](../14-analytics-patterns/07-medians-and-percentiles.html).

## Practice

```exercise
title: Salary percent rank within department
ordered: false
For every **active** employee, return `employee_id`, `department_id`, `salary` and `pct_rank`: the
`PERCENT_RANK` of their salary within their department, lowest salary = 0, rounded to 3 decimals. One row per
active employee.
--- hint
`PERCENT_RANK() OVER (PARTITION BY department_id ORDER BY salary)`. A department with one person gets 0.
--- starter
SELECT employee_id, department_id, salary
FROM employees
WHERE termination_date IS NULL;
--- solution
SELECT employee_id, department_id, salary,
       ROUND(PERCENT_RANK() OVER (PARTITION BY department_id ORDER BY salary), 3) AS pct_rank
FROM employees
WHERE termination_date IS NULL;
--- explain
Ascending order puts the lowest salary at 0 and the highest at 1. The single Executive employee has a partition of
one row, and PERCENT_RANK defines that case as 0.
```

```exercise
title: First and latest channel per customer
ordered: false
For every customer with at least one order, return `customer_id`, `first_channel` (the `channel` of their earliest
order) and `latest_channel` (the `channel` of their most recent order). Order by `order_date`, then `order_id`, to
break ties. One row per customer.
--- hint
`FIRST_VALUE(channel) OVER (PARTITION BY customer_id ORDER BY order_date, order_id)` for the first; for the latest,
either `LAST_VALUE` with `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING`, or `FIRST_VALUE` with the order
reversed. Use `SELECT DISTINCT` to keep one row per customer.
--- solution
SELECT DISTINCT customer_id,
       FIRST_VALUE(channel) OVER (PARTITION BY customer_id ORDER BY order_date, order_id) AS first_channel,
       LAST_VALUE(channel)  OVER (PARTITION BY customer_id ORDER BY order_date, order_id
                                  ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING) AS latest_channel
FROM orders;
--- explain
Both values are the same on every row of a customer, so DISTINCT collapses them to one row. Without the full frame,
LAST_VALUE would return each order's own channel and DISTINCT would leave several rows for many customers.
```

```exercise
title: Top 10% of customers by spend
ordered: true
Using lifetime spend per customer (line revenue, excluding cancelled orders), return the customers whose
`CUME_DIST` over spend in ascending order is **greater than 0.9**. Return `customer_id` and `lifetime_spend`
rounded to 2 decimals, highest spend first, ties broken by `customer_id`.
--- hint
CTE 1: spend per customer. CTE 2: add `CUME_DIST() OVER (ORDER BY lifetime_spend)`. Outer query: filter
`> 0.9` and sort.
--- solution
WITH spend AS (
  SELECT o.customer_id,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS lifetime_spend
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.customer_id
),
dist AS (
  SELECT customer_id, lifetime_spend,
         CUME_DIST() OVER (ORDER BY lifetime_spend) AS cd
  FROM spend
)
SELECT customer_id, ROUND(lifetime_spend, 2) AS lifetime_spend
FROM dist
WHERE cd > 0.9
ORDER BY lifetime_spend DESC, customer_id;
--- explain
CUME_DIST is the share of customers spending the same or less. Above 0.9 means more than 90% of customers spend no
more than this one. The filter needs its own step because WHERE cannot see window results.
```

## Check your understanding

```check
Five rows have values 10, 20, 20, 30, 40. What does `CUME_DIST() OVER (ORDER BY value)` return for the rows with 20?
- [ ] 0.25
- [ ] 0.4
- [x] 0.6
- [ ] 0.5
> Three of the five rows have a value of 20 or less, so 3 / 5 = 0.6 for both tied rows. PERCENT_RANK for them would be (2 - 1) / (5 - 1) = 0.25.
```

```check
`LAST_VALUE(salary) OVER (PARTITION BY department_id ORDER BY hire_date)` is meant to show the salary of each
department's most recently hired employee. What does it actually return?
- [ ] The most recent hire's salary on every row
- [x] Each row's own salary (or that of its last same-day hire), because the default frame ends at the current row
- [ ] NULL on every row
- [ ] The highest salary in the department
> With ORDER BY and no frame, the frame is RANGE UNBOUNDED PRECEDING to CURRENT ROW. Add ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING, or use FIRST_VALUE with ORDER BY hire_date DESC.
```

```check
You need the median order value and you work in MySQL 8. What do you use?
- [ ] `PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY order_value)`
- [ ] `MEDIAN(order_value)`
- [x] A query that numbers the rows with `ROW_NUMBER()` and averages the middle one or two
- [ ] `NTH_VALUE(order_value, 0.5)`
> MySQL has neither PERCENTILE_CONT nor MEDIAN. NTH_VALUE takes a whole-number position, not a fraction. Numbering rows and picking the middle works in every database with window functions.
```

## Key takeaways

- `PERCENT_RANK` = (rank - 1) / (n - 1); `CUME_DIST` = share of rows at or below; ties share a value.
- `FIRST_VALUE` works with the default frame; `LAST_VALUE` and `NTH_VALUE` need a full `ROWS` frame.
- `WINDOW w AS (...)` defines a window once for several functions.
- `PERCENTILE_CONT` exists in PostgreSQL, SQL Server, Oracle, BigQuery and Snowflake, but not in MySQL or SQLite.
