---
title: COUNT, SUM, AVG, MIN and MAX
minutes: 30
job: Every KPI you report, from order counts to average salary to the latest signup date, is an aggregate function applied to a set of rows.
objectives:
  - Choose correctly between COUNT(*), COUNT(column) and COUNT(DISTINCT column)
  - Explain how SUM, AVG, MIN and MAX treat NULL values and empty inputs
  - Avoid the integer-average and integer-division traps across dialects
  - Use MIN and MAX on numbers, text and ISO dates
review: COUNT(*) counts rows, COUNT(col) counts non-NULL values, COUNT(DISTINCT col) counts unique non-NULL values, and every other aggregate silently skips NULLs.
---

The head of customer success asks three quick questions: "How many customers do we have? How many of them gave
us an email address? And in how many different cities do they live?" Each answer is a single number computed
from many rows. Functions that turn a set of rows into one value are called **aggregate functions**, and the five
you will use every day are `COUNT`, `SUM`, `AVG`, `MIN` and `MAX`.

## Aggregates collapse rows into one

Without `GROUP BY` (next lesson), an aggregate treats the whole filtered table as one group and returns exactly
one row.

```sql Three answers in one row
SELECT COUNT(*)             AS customers,
       COUNT(email)         AS with_email,
       COUNT(DISTINCT city) AS cities
FROM customers;
```

The result is one row: 600 customers, 574 with an email and 17 cities. Each of the three `COUNT` forms answers a
different question:

| Form | Counts | Here |
|---|---|---|
| `COUNT(*)` | rows, whatever they contain | 600 |
| `COUNT(email)` | rows where `email` is not NULL | 574 |
| `COUNT(DISTINCT city)` | different non-NULL values of `city` | 17 |

So "customers without an email" is `COUNT(*) - COUNT(email)`, which is 26. You do not need a `WHERE email IS NULL`
query for it.

`WHERE` runs before the aggregate, so it changes which rows are counted:

```sql Orders placed in 2025
SELECT COUNT(*)                    AS orders_2025,
       COUNT(DISTINCT customer_id) AS customers_2025,
       COUNT(discount_code)        AS orders_with_code
FROM orders
WHERE order_date >= '2025-01-01'
  AND order_date <  '2026-01-01';
```

`COUNT(DISTINCT customer_id)` is the number of different customers who ordered, which is far smaller than the
number of orders, because many customers ordered more than once.

> [!note] COUNT(1) is the same as COUNT(*)
> You will see `COUNT(1)` in other people's code. The `1` is never NULL, so it counts every row, exactly like
> `COUNT(*)`. Modern databases run both the same way; `COUNT(*)` states the intent more clearly.

## SUM and AVG ignore NULLs

`SUM`, `AVG`, `MIN` and `MAX` skip NULL values. They do not treat them as zero. That matters for averages.
In `employees`, `performance_rating` is NULL for 17 people who were hired too recently to be rated.

```sql Average rating, two ways
SELECT COUNT(*)                                  AS employees,
       COUNT(performance_rating)                 AS rated,
       AVG(performance_rating)                   AS avg_of_rated,
       1.0 * SUM(performance_rating) / COUNT(*)  AS avg_if_null_were_zero
FROM employees;
```

`AVG` divides the sum by the 203 rated employees and returns about 3.28. Dividing by all 220 rows treats the
unrated people as if they scored 0 and gives about 3.02, which is wrong. `AVG(x)` is always `SUM(x) / COUNT(x)`,
never `SUM(x) / COUNT(*)`.

If a NULL really should count as zero (for example, a missing bonus that means "no bonus"), say so explicitly
with `AVG(COALESCE(bonus, 0))`. Decide that from the business meaning, not by default.

## Empty inputs: COUNT returns 0, the others return NULL

When no rows survive the `WHERE`, `COUNT` returns 0 but `SUM`, `AVG`, `MIN` and `MAX` return NULL:

```sql No order lines have a 90% discount
SELECT COUNT(*)                 AS lines,
       SUM(quantity)            AS units,
       COALESCE(SUM(quantity), 0) AS units_or_zero
FROM order_items
WHERE discount >= 0.90;
```

A dashboard tile that shows a blank instead of 0 usually comes from this. Wrap the sum in `COALESCE(..., 0)` when
the report should show zero.

## Money totals with SUM

`SUM` works on any numeric expression, not only a bare column. Line revenue is
`quantity * unit_price * (1 - discount)`, so you can total it directly:

```sql Units and gross line value of all order lines
SELECT COUNT(*)                                            AS order_lines,
       SUM(quantity)                                       AS units,
       ROUND(SUM(quantity * unit_price * (1 - discount)), 2) AS line_value
FROM order_items;
```

This total includes the lines of cancelled orders, because `order_items` has no status column. Excluding them
needs a join to `orders`, which you will learn in the joins module. Always know which rows your total includes.

## Averages of integers

In SQLite, `AVG` always returns a decimal (REAL) number, even when the column holds integers. Other databases
differ, and one of them is a classic trap:

> [!dialect] AVG of an integer column
> PostgreSQL returns a `numeric` with the fraction (3.2758...). MySQL returns a `DECIMAL` (3.2759). **SQL Server
> returns an integer**: `AVG(performance_rating)` gives 3, silently dropping the fraction. Cast first in T-SQL.

```tsql
SELECT AVG(performance_rating)                  AS truncated,  -- 3
       AVG(CAST(performance_rating AS DECIMAL(10, 2))) AS correct     -- 3.275862
FROM employees;
```

The same trap appears when you compute an average yourself. `SUM(x) / COUNT(x)` on integer columns is integer
division in SQLite, PostgreSQL and SQL Server:

```sql Integer division truncates
SELECT SUM(performance_rating) / COUNT(performance_rating)       AS integer_division,
       1.0 * SUM(performance_rating) / COUNT(performance_rating) AS decimal_division
FROM employees;
```

The first column is 3, the second about 3.28. Multiplying by `1.0` (or using `CAST(... AS REAL)`) makes the
division decimal. MySQL is the exception: its `/` operator always returns a decimal, and `DIV` does integer division.

## MIN and MAX on numbers, text and dates

`MIN` and `MAX` work on any type that can be sorted.

```sql Ranges of price, name and launch date
SELECT MIN(unit_price)   AS cheapest,
       MAX(unit_price)   AS most_expensive,
       MIN(product_name) AS first_name_alphabetically,
       MIN(launch_date)  AS oldest_launch,
       MAX(launch_date)  AS newest_launch
FROM products;
```

- On **text**, `MIN` and `MAX` compare alphabetically, using the column's collation. SQLite's default compares
  character codes, so every uppercase letter sorts before every lowercase one: `'Banana' < 'apple'`. PostgreSQL,
  SQL Server and MySQL usually use language-aware or case-insensitive collations, so the same data can give a
  different `MIN` there.
- On **dates stored as ISO text** (`YYYY-MM-DD`), alphabetical order is time order, so `MIN` is the earliest date
  and `MAX` the latest. That only works because the format is ISO. Dates stored as `'02-May-2025'` would sort
  by day number, which is meaningless; you will fix those in the data-cleaning module.

> [!mistake] Using COUNT(column) when you mean "how many rows"
> `COUNT(email)` is not "how many customers"; it is "how many customers have an email". If the column contains
> NULLs, the two differ (574 vs 600 here). Use `COUNT(*)` for rows, `COUNT(col)` only when "has a value" is the
> question, and `COUNT(DISTINCT col)` for "how many different".

> [!warning] Aggregates and plain columns do not mix without GROUP BY
> `SELECT city, COUNT(*) FROM customers` is an error in PostgreSQL and SQL Server, because it asks for one row
> and many cities at once. SQLite runs it and shows one arbitrary city, which looks like an answer but is not.
> The next lesson, [GROUP BY](02-group-by.html), shows the correct way.

## Practice

```exercise
title: Active employee salary summary
ordered: false
For employees who are still employed (`termination_date IS NULL`), return one row with five columns:
`headcount` (number of employees), `total_salary`, `avg_salary` rounded to 2 decimals, `min_salary` and `max_salary`.
--- hint
Filter with `WHERE termination_date IS NULL`, then use COUNT(*), SUM, AVG, MIN and MAX on `salary`. Wrap AVG in ROUND(..., 2).
--- starter
SELECT COUNT(*) AS headcount
FROM employees
--- solution
SELECT COUNT(*)              AS headcount,
       SUM(salary)           AS total_salary,
       ROUND(AVG(salary), 2) AS avg_salary,
       MIN(salary)           AS min_salary,
       MAX(salary)           AS max_salary
FROM employees
WHERE termination_date IS NULL;
--- explain
WHERE removes former employees before any aggregate runs, so all five numbers describe the same 191 people.
```

```exercise
title: Contact coverage
ordered: false
Return one row describing the `customers` table with four columns: `customers` (all rows), `with_email`
(customers whose email is not NULL), `without_email` (customers whose email is NULL) and `without_phone`
(customers whose phone is NULL).
--- hint
COUNT(*) counts every row and COUNT(email) only non-NULL emails. The difference is the number of NULLs.
--- solution
SELECT COUNT(*)                AS customers,
       COUNT(email)            AS with_email,
       COUNT(*) - COUNT(email) AS without_email,
       COUNT(*) - COUNT(phone) AS without_phone
FROM customers;
--- explain
Subtracting COUNT(col) from COUNT(*) gives the number of NULLs in that column in a single pass over the table,
which is a standard data-profiling trick.
```

```exercise
title: The 2024 order window
ordered: false
For orders placed in calendar year **2024**, return one row with: `first_order` (the earliest `order_date`),
`last_order` (the latest `order_date`), `orders` (number of orders), `customers` (number of different customers)
and `codes_used` (number of different discount codes used, ignoring NULL).
--- hint
Use a half-open date range on `order_date`. MIN and MAX work on ISO text dates. COUNT(DISTINCT col) ignores NULLs.
--- solution
SELECT MIN(order_date)               AS first_order,
       MAX(order_date)               AS last_order,
       COUNT(*)                      AS orders,
       COUNT(DISTINCT customer_id)   AS customers,
       COUNT(DISTINCT discount_code) AS codes_used
FROM orders
WHERE order_date >= '2024-01-01'
  AND order_date <  '2025-01-01';
--- explain
ISO timestamps sort in time order, so MIN and MAX return the first and last order. COUNT(DISTINCT discount_code)
skips the NULLs of orders without a code, so it returns the number of real codes.
```

## Check your understanding

```check
The `email` column has 600 rows and 26 NULLs. What does `SELECT COUNT(email) FROM customers` return?
- [ ] 600
- [x] 574
- [ ] 26
- [ ] NULL
> COUNT(column) counts only non-NULL values: 600 - 26 = 574. COUNT(*) would return 600.
```

```check
A `bonus` column holds 100, NULL and 200 in three rows. What does `AVG(bonus)` return?
- [ ] 100, because NULL counts as 0
- [x] 150, because the NULL row is skipped
- [ ] NULL, because one value is NULL
- [ ] An error
> Aggregates skip NULLs: (100 + 200) / 2 = 150. To treat the NULL as 0 you would write AVG(COALESCE(bonus, 0)), which gives 100.
```

```check
In SQL Server, `rating` is an INT column holding 3, 3 and 4. What does `AVG(rating)` return?
- [ ] 3.33
- [x] 3
- [ ] 4
- [ ] 3.5
> SQL Server returns an integer average for an integer column, truncating 3.33 to 3. Cast the column to DECIMAL first. PostgreSQL, MySQL and SQLite would return 3.33.
```

## Key takeaways

- `COUNT(*)` counts rows; `COUNT(col)` counts non-NULL values; `COUNT(DISTINCT col)` counts unique non-NULL values.
- `SUM`, `AVG`, `MIN` and `MAX` skip NULLs; on zero rows they return NULL while `COUNT` returns 0.
- Integer averages and integer division lose the fraction in some engines; multiply by `1.0` or cast.
- `MIN`/`MAX` on text depend on collation; on ISO date text they give the earliest and latest date.
