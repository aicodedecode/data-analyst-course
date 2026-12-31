---
title: "Module quiz: Window functions"
---

Questions on OVER and PARTITION BY, ranking, frames and running totals, LAG and LEAD, moving averages and
distribution functions.

```check
`orders` has 2,957 rows. How many rows does this query return?

    SELECT region, COUNT(*) OVER (PARTITION BY region) AS region_orders
    FROM orders;

- [ ] 5, one per region
- [x] 2,957
- [ ] 1
- [ ] It fails, because `region` is not in a GROUP BY
> A window function keeps every row, so all 2,957 orders come back, each showing its region's count. Only GROUP BY collapses rows, and window functions do not need one.
```

```check
Which query returns each employee next to the share of their department's total salary they earn?
- [ ] `SELECT employee_id, salary / SUM(salary) FROM employees GROUP BY department_id;`
- [x] `SELECT employee_id, 1.0 * salary / SUM(salary) OVER (PARTITION BY department_id) FROM employees;`
- [ ] `SELECT employee_id, 1.0 * salary / SUM(salary) OVER () FROM employees;`
- [ ] `SELECT employee_id, 1.0 * salary / SUM(salary) OVER (ORDER BY department_id) FROM employees;`
> PARTITION BY department_id gives each row its department's total. OVER () divides by the company total, and OVER (ORDER BY department_id) is a running total, so each department's share would be divided by a growing sum.
```

```check
What is wrong with this query?

    SELECT customer_id, order_id,
           ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date DESC) AS rn
    FROM orders
    WHERE rn = 1;

- [ ] ROW_NUMBER needs a number inside the brackets
- [ ] PARTITION BY cannot be combined with ORDER BY
- [x] `rn` does not exist yet when WHERE runs; the ranking must be computed in a subquery or CTE and filtered outside
- [ ] Nothing; it returns each customer's latest order
> WHERE is evaluated before window functions and before SELECT aliases. Wrap the ranking in a CTE and filter `WHERE rn = 1` in the outer query, or use QUALIFY in Snowflake, BigQuery or Databricks.
```

```check
Scores are 95, 90, 90, 85. Which function returns 1, 2, 2, 3?
- [ ] ROW_NUMBER()
- [ ] RANK()
- [x] DENSE_RANK()
- [ ] NTILE(3)
> DENSE_RANK gives ties the same number and continues without a gap. RANK would return 1, 2, 2, 4, ROW_NUMBER 1, 2, 3, 4, and NTILE(3) splits four rows into buckets 1, 1, 2, 3.
```

```check
A product leaderboard must show **exactly** three products per category, even when two products tie for third.
Which function do you filter on with `<= 3`?
- [x] ROW_NUMBER() with a tie-breaker in its ORDER BY
- [ ] RANK()
- [ ] DENSE_RANK()
- [ ] CUME_DIST()
> Only ROW_NUMBER gives unique positions, so `<= 3` keeps exactly three rows. The tie-breaker (such as product_name) decides who takes third place repeatably. RANK and DENSE_RANK both let ties through.
```

```check
`gl_transactions` has many rows per `txn_date`. A finance user says the "running balance after each transaction"
below shows the same balance for every transaction on a day. Why?

    SUM(amount) OVER (ORDER BY txn_date) AS running_balance

- [ ] SUM cannot be used as a window function
- [x] The default frame is RANGE UNBOUNDED PRECEDING to CURRENT ROW, which includes all rows with the same date
- [ ] The default frame is the whole table
- [ ] ORDER BY inside OVER sorts the output and does not affect the sum
> With ORDER BY and no frame, peers (rows with the same txn_date) are all in the frame. Use `ORDER BY txn_date, txn_id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` for a row-by-row balance.
```

```check
Monthly revenue rows exist for every month. What does `ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month)) / NULLIF(LAG(revenue) OVER (ORDER BY month), 0), 1)` return on the first month?
- [ ] 0
- [ ] 100
- [x] NULL
- [ ] An error, because of division by zero
> LAG returns NULL on the first row, and any arithmetic with NULL is NULL. NULLIF only protects against a previous month of exactly zero, which would otherwise cause a division error (or NULL in SQLite).
```

```check
Daily sales rows are missing for days with no orders. Which statement about `AVG(revenue) OVER (ORDER BY day ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)` is true?
- [ ] It always averages exactly 7 calendar days
- [x] It averages the last 7 rows, which can span more than 7 days and ignores the zero days
- [ ] It fails when dates are missing
- [ ] It treats missing days as zero automatically
> ROWS counts rows that exist. Fill the gaps with a date spine and COALESCE(revenue, 0), or use a value-based RANGE frame on a day number, to get a true 7-day average.
```

```check
Which query returns the **lowest** salary in each department on every employee row?
- [ ] `LAST_VALUE(salary) OVER (PARTITION BY department_id ORDER BY salary DESC)`
- [x] `FIRST_VALUE(salary) OVER (PARTITION BY department_id ORDER BY salary)`
- [ ] `NTH_VALUE(salary, 1) OVER (PARTITION BY department_id ORDER BY salary DESC)`
- [ ] `FIRST_VALUE(salary) OVER (ORDER BY salary)`
> FIRST_VALUE with ascending order takes the first row of the frame, the lowest salary. The LAST_VALUE version has the default frame ending at the current row, so it returns each row's own salary. NTH_VALUE(..., 1) with DESC gives the highest, and the last option ignores departments.
```

```check
In a partition of 5 rows with distinct values, what is `PERCENT_RANK()` of the second-lowest row (ascending order)?
- [ ] 0.2
- [x] 0.25
- [ ] 0.4
- [ ] 0.5
> PERCENT_RANK = (rank - 1) / (rows - 1) = (2 - 1) / (5 - 1) = 0.25. CUME_DIST for the same row would be 2 / 5 = 0.4.
```

```check
You need the median salary per department in PostgreSQL. Which is valid PostgreSQL?
- [ ] `SELECT department_id, MEDIAN(salary) FROM employees GROUP BY department_id;`
- [x] `SELECT department_id, PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY salary) FROM employees GROUP BY department_id;`
- [ ] `SELECT department_id, PERCENTILE_CONT(salary, 0.5) FROM employees GROUP BY department_id;`
- [ ] `SELECT department_id, PERCENTILE_CONT(0.5) OVER (PARTITION BY department_id ORDER BY salary) FROM employees;`
> PostgreSQL has no MEDIAN; PERCENTILE_CONT is an ordered-set aggregate written with WITHIN GROUP and used with GROUP BY. The two-argument form is BigQuery syntax, and PostgreSQL does not allow PERCENTILE_CONT as a window function.
```

```check
A query uses `WINDOW w AS (PARTITION BY category ORDER BY unit_price DESC)` and four functions `OVER w`. What is the main benefit?
- [ ] It makes the functions run in parallel
- [x] The window is defined once, so the four functions cannot drift apart when someone edits one of them
- [ ] It allows window functions in WHERE
- [ ] It changes the default frame to the whole partition
> The WINDOW clause is about readability and consistency. It does not change frames, performance guarantees or where window functions are allowed.
```
