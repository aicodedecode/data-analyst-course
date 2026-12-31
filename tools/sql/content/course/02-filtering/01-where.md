---
title: Filtering with WHERE
minutes: 25
job: Almost every request you get starts with a filter, such as "only last quarter", "only Mumbai" or "only cancelled orders", and WHERE is how you apply it.
objectives:
  - Filter rows with the comparison operators =, <>, <, <=, > and >=
  - Write text and date conditions with correct quoting
  - Predict how many rows a filter keeps before you run it
review: WHERE keeps only the rows for which the condition is true; text and dates go in single quotes, numbers do not.
---

Your manager asks: "How many orders did we cancel, and which ones were they?" The `orders` table holds every
order Brightcart ever took, almost 3,000 of them. You need a way to keep only the rows that answer the question.
That is the job of `WHERE`.

## The shape of a filtered query

`WHERE` goes after `FROM`. It takes a condition, and the database keeps each row for which that condition is true.

```sql Cancelled orders
SELECT order_id, customer_id, order_date, status
FROM orders
WHERE status = 'Cancelled'
LIMIT 10;
```

Every row in the result has `status = 'Cancelled'`. The other rows are still in the table: `WHERE` only changes
what this query returns, never the data itself.

## Comparison operators

| Operator | Meaning | Example |
|---|---|---|
| `=` | equal to | `region = 'South'` |
| `<>` or `!=` | not equal to | `status <> 'Delivered'` |
| `<` and `<=` | less than (or equal) | `unit_price < 500` |
| `>` and `>=` | greater than (or equal) | `salary >= 2000000` |

Numbers are written without quotes. This finds products that cost at least ₹10,000:

```sql
SELECT product_name, category, unit_price
FROM products
WHERE unit_price >= 10000
ORDER BY unit_price DESC;
```

`<>` is the standard way to write "not equal". Most databases also accept `!=`.

```sql Everything that was not delivered
SELECT status, channel, order_date
FROM orders
WHERE status <> 'Delivered'
LIMIT 10;
```

## Text values need single quotes

Text (strings) goes inside single quotes: `'Pune'`. Without quotes, the database thinks `Pune` is a column name
and stops with an error:

```sql error
SELECT first_name, city
FROM customers
WHERE city = Pune;
```

Double quotes are for identifiers (column and table names) in standard SQL, so use single quotes for values.
Text comparison is exact: `'pune'` and `'Pune '` (with a trailing space) are different values from `'Pune'` in most databases.

## Filtering dates

Brightcart stores dates as text in ISO format, `YYYY-MM-DD`, and order timestamps as `YYYY-MM-DD HH:MM:SS`.
ISO dates sort in the same order as time, so `<` and `>` work as you would expect:

```sql Customers who signed up in 2025
SELECT customer_id, first_name, signup_date
FROM customers
WHERE signup_date >= '2025-01-01'
ORDER BY signup_date
LIMIT 10;
```

> [!mistake] Missing the last day because of the time part
> `order_date <= '2025-12-31'` misses every order placed *during* 31 December, because `'2025-12-31 14:05:00'`
> is greater than `'2025-12-31'`. Use a strict upper bound on the next day instead: `order_date < '2026-01-01'`.

```sql Every order placed in 2025 (both bounds)
SELECT COUNT(*) AS orders_2025
FROM orders
WHERE order_date >= '2025-01-01'
  AND order_date <  '2026-01-01';
```

You will combine conditions with `AND` properly in the next lesson; here it simply means "both must be true".

> [!dialect] Date literals in other databases
> PostgreSQL, SQL Server and MySQL have real `DATE` and `TIMESTAMP` types. The comparison looks the same, and the
> half-open range (`>=` start, `<` next start) is the safe habit everywhere.

```postgres
SELECT order_id, order_date
FROM orders
WHERE order_date >= DATE '2025-01-01'
  AND order_date <  DATE '2026-01-01';
```

```tsql
SELECT order_id, order_date
FROM orders
WHERE order_date >= '2025-01-01'
  AND order_date <  '2026-01-01';
```

## Filtering on a calculation

The condition can be any expression, including arithmetic on columns. This finds order lines where the
customer got more than 10% off:

```sql
SELECT order_item_id, order_id, quantity, unit_price, discount
FROM order_items
WHERE discount > 0.10
LIMIT 10;
```

> [!tip] Estimate before you run
> Before running a filter, guess roughly how many rows it should return. If you expect "a few hundred" and get
> 3 or 3,000, stop and look: a wrong quote, a typo in a value or a time part is usually the cause.

## Practice

```exercise
title: Corporate customers
ordered: false
Return the `customer_id`, `first_name` and `city` of every customer in the **Corporate** segment.
--- hint
The segment is in the `segment` column of `customers`. Text values need single quotes.
--- starter
SELECT customer_id, first_name, city
FROM customers
--- solution
SELECT customer_id, first_name, city
FROM customers
WHERE segment = 'Corporate';
--- explain
`WHERE segment = 'Corporate'` keeps only rows whose segment is exactly that text.
```

```exercise
title: High earners
ordered: true
List the `first_name`, `last_name` and `salary` of employees earning **more than ₹30,00,000** (3000000) a year,
highest salary first. Break ties by `employee_id`.
--- hint
Use `>` (strictly more than), no quotes around the number, then `ORDER BY salary DESC, employee_id`.
--- solution
SELECT first_name, last_name, salary
FROM employees
WHERE salary > 3000000
ORDER BY salary DESC, employee_id;
--- explain
Numbers are compared without quotes. Sorting by `employee_id` second makes the order fully defined when two
people earn the same.
```

```exercise
title: Orders shipped in November 2025
ordered: false
Return the `order_id` and `ship_date` of every order with a `ship_date` in **November 2025**.
--- hint
Use a half-open range: on or after `'2025-11-01'` and before `'2025-12-01'`.
--- solution
SELECT order_id, ship_date
FROM orders
WHERE ship_date >= '2025-11-01'
  AND ship_date <  '2025-12-01';
--- explain
A half-open range includes the whole first day and excludes the next month, and it keeps working if the column
later gains a time part.
```

## Check your understanding

```check
Which query returns products priced below ₹500?
- [ ] `SELECT * FROM products WHERE unit_price < '500 rupees';`
- [x] `SELECT * FROM products WHERE unit_price < 500;`
- [ ] `SELECT * FROM products WHERE "unit_price" < "500";`
- [ ] `SELECT * FROM products HAVING unit_price < 500;`
> Numbers are compared without quotes. Double quotes mark identifiers, not values, and HAVING is for filtering groups.
```

```check
`order_date` holds values like `2025-12-31 18:20:00`. Which filter returns **all** orders from 31 December 2025?
- [ ] `WHERE order_date = '2025-12-31'`
- [ ] `WHERE order_date <= '2025-12-31'`
- [x] `WHERE order_date >= '2025-12-31' AND order_date < '2026-01-01'`
- [ ] `WHERE order_date > '2025-12-30'`
> The time part makes every value on 31 December greater than `'2025-12-31'`, so `=` and `<=` miss them.
> The last option has no upper bound and also lets in orders from 30 December (`'2025-12-30 18:00:00'` is greater than `'2025-12-30'`). The half-open range is exact.
```

```check
What does `WHERE status <> 'Delivered'` do to the `orders` table?
- [ ] Deletes delivered orders
- [x] Returns only rows whose status is not Delivered, leaving the table unchanged
- [ ] Changes the status of every order to Delivered
- [ ] Returns an error, because `<>` is not valid SQL
> A SELECT with WHERE only filters what the query returns. `<>` is the standard not-equal operator.
```

## Key takeaways

- `WHERE` keeps the rows for which its condition is true.
- Numbers go without quotes; text and dates go in single quotes.
- For date ranges, use `>=` the first day and `<` the day after the last, so time parts never cut rows off.
