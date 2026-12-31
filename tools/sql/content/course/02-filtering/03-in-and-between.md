---
title: IN and BETWEEN
minutes: 30
job: Lists ("only these five stores") and ranges ("prices from 500 to 1,000", "orders in March") appear in nearly every report filter, and the NOT IN and BETWEEN-on-timestamps traps are favorite interview questions.
objectives:
  - Replace chains of OR with IN, and explain why NOT IN returns nothing when the list contains NULL
  - Filter inclusive ranges with BETWEEN and know when a half-open range is safer
  - Recognize how NOT IN and BETWEEN treat rows whose value is NULL
review: IN is a shortcut for a chain of ORs and BETWEEN includes both ends; never use NOT IN on a list that can contain NULL, and never use BETWEEN for a date range on a column with a time part.
---

The operations lead asks: "How many orders did stores 1, 3 and 5 take, and which products sit in our ₹500 to
₹1,000 price band?" You could write both with `OR`, `>=` and `<=`, but SQL has two shortcuts that read like the
question: `IN` for a list of values and `BETWEEN` for a range. Both are simple, and both have one trap you need to
know cold.

## IN: match any value in a list

`col IN (a, b, c)` is shorthand for `col = a OR col = b OR col = c`.

```sql Orders taken at stores 1, 3 and 5
SELECT order_id, store_id, order_date
FROM orders
WHERE store_id IN (1, 3, 5)
LIMIT 10;
```

Text values go in quotes as usual. `IN` also removes the need for parentheses when you combine it with `AND`,
because it is a single condition:

```sql Cancelled or returned orders in the South
SELECT COUNT(*) AS orders
FROM orders
WHERE region = 'South'
  AND status IN ('Cancelled', 'Returned');
```

This returns 109, the same as the parenthesized `OR` version from the previous lesson, with less room for error.

> [!tip] IN works with subqueries too
> The list can come from another query: `WHERE customer_id IN (SELECT customer_id FROM subscriptions)`. You will
> use that pattern in [Subqueries in FROM and IN](../06-subqueries-ctes/02-subqueries-in-from-and-in.html). The
> rules in this lesson apply to it unchanged.

## NOT IN: exclude a list

`NOT IN` keeps rows whose value matches **none** of the list:

```sql Customers outside the three largest metros
SELECT customer_id, first_name, city
FROM customers
WHERE city NOT IN ('Mumbai', 'Delhi', 'Bengaluru')
LIMIT 10;
```

Logically, `x NOT IN (a, b)` means `x <> a AND x <> b`. Keep that expansion in mind, because it explains both
traps below.

### Trap 1: rows where the column is NULL disappear

Online orders have no store, so their `store_id` is NULL. You might expect "orders not at stores 1 or 2" to
include them:

```sql NULL store_id is not kept by NOT IN
SELECT COUNT(*) AS orders
FROM orders
WHERE store_id NOT IN (1, 2);
```

It returns 651, only store orders. For an online order the test becomes `NULL <> 1 AND NULL <> 2`, and any
comparison with NULL is unknown, not true, so `WHERE` drops the row. If you want those orders, say so:
`WHERE store_id NOT IN (1, 2) OR store_id IS NULL`.

### Trap 2: a NULL inside the list returns nothing at all

Now put a NULL **in** the list:

```sql A NULL in the list empties the result
SELECT COUNT(*) AS orders
FROM orders
WHERE store_id NOT IN (1, 2, NULL);
```

Zero rows. For store 7 the test is `7 <> 1 AND 7 <> 2 AND 7 <> NULL`, which is `true AND true AND unknown`, which
is unknown. No row can ever be proven different from an unknown value.

Nobody types `NULL` into a list on purpose. It arrives through a subquery. "Customers who never referred anyone"
looks like this:

```sql Wrong: the subquery returns NULLs
SELECT COUNT(*) AS customers
FROM customers
WHERE customer_id NOT IN (SELECT referred_by FROM customers);
```

Most customers signed up on their own, so `referred_by` is NULL for them, the list contains NULL, and the answer
is 0. Remove the NULLs from the list and the real answer appears:

```sql Right: filter NULLs out of the list
SELECT COUNT(*) AS customers
FROM customers
WHERE customer_id NOT IN (
  SELECT referred_by FROM customers WHERE referred_by IS NOT NULL
);
```

498 customers never referred anyone.

> [!mistake] NOT IN with a list that can contain NULL
> If any value in a `NOT IN` list is NULL, the filter returns zero rows, with no error. Whenever the list comes
> from a column that allows NULL, add `WHERE col IS NOT NULL` inside the subquery, or use `NOT EXISTS`, which you
> will meet in [Semi joins and anti joins](../05-joins/05-semi-and-anti-joins.html). `IN` (without `NOT`) is not
> affected: a match is a match, and a NULL in the list simply never matches.

## BETWEEN: an inclusive range

`col BETWEEN low AND high` means `col >= low AND col <= high`. Both ends are **included**.

```sql Products priced from 500 to 1,000 inclusive
SELECT product_name, unit_price
FROM products
WHERE unit_price BETWEEN 500 AND 1000
ORDER BY unit_price;
```

A product priced exactly 500 or exactly 1000 would be in this result. The low value must come first:
`BETWEEN 1000 AND 500` means `>= 1000 AND <= 500`, which no number satisfies, so it returns nothing.

`NOT BETWEEN low AND high` means `col < low OR col > high`:

```sql Products outside the 500 to 5,000 band
SELECT product_name, unit_price
FROM products
WHERE unit_price NOT BETWEEN 500 AND 5000
ORDER BY unit_price;
```

## BETWEEN with dates and timestamps

On a column that holds only dates, `BETWEEN` works: `signup_date BETWEEN '2025-01-01' AND '2025-03-31'` keeps
the whole first quarter, both ends included.

On a column with a time part, it quietly loses the last day. Compare two ways of counting January 2025 orders:

```sql BETWEEN misses most of 31 January
SELECT COUNT(*) AS jan_orders
FROM orders
WHERE order_date BETWEEN '2025-01-01' AND '2025-01-31';
```

```sql Half-open range: complete
SELECT COUNT(*) AS jan_orders
FROM orders
WHERE order_date >= '2025-01-01'
  AND order_date <  '2025-02-01';
```

98 against 101. The upper bound `'2025-01-31'` means midnight at the start of 31 January, so the three orders
placed later that day (`'2025-01-31 13:28:49'` and so on) are greater than it and fall outside. Writing
`'2025-01-31 23:59:59'` patches it here, but breaks again if the column ever stores fractions of a second.

> [!warning] Use half-open ranges for time
> For any date-time column, prefer `>= first_day AND < day_after_last_day`. It is correct whatever precision the
> column stores, and consecutive periods never overlap or leave gaps.

## BETWEEN with text

`BETWEEN` also compares text, alphabetically. That is rarely what you want: `city BETWEEN 'A' AND 'C'` keeps
Ahmedabad, Bengaluru and Bhubaneswar but not Chennai, because `'Chennai'` sorts after `'C'`.

```sql Alphabetical ranges cut off at the boundary
SELECT DISTINCT city
FROM customers
WHERE city BETWEEN 'A' AND 'C'
ORDER BY city;
```

> [!dialect] BETWEEN and IN elsewhere
> `IN`, `NOT IN` and `BETWEEN` behave the same in PostgreSQL, SQL Server and MySQL, including the NULL rules.
> The time-part trap is just as real with `DATETIME`, `DATETIME2` and `TIMESTAMP` columns. PostgreSQL adds
> `BETWEEN SYMMETRIC`, which accepts the two bounds in either order.

```postgres
SELECT product_name, unit_price
FROM products
WHERE unit_price BETWEEN SYMMETRIC 1000 AND 500;
```

```tsql
-- Same half-open habit in SQL Server
SELECT COUNT(*) AS jan_orders
FROM orders
WHERE order_date >= '2025-01-01'
  AND order_date <  '2025-02-01';
```

## Practice

```exercise
title: Orders from three stores
ordered: false
Return the `order_id`, `store_id` and `status` of every order taken at store **2, 4 or 6**.
--- hint
Use `store_id IN (...)` with the three numbers, no quotes.
--- starter
SELECT order_id, store_id, status
FROM orders
--- solution
SELECT order_id, store_id, status
FROM orders
WHERE store_id IN (2, 4, 6);
--- explain
`IN (2, 4, 6)` is shorthand for three `=` tests joined by `OR`.
```

```exercise
title: March 2025 problem orders
ordered: false
Return the `order_id`, `order_date` and `status` of every order placed in **March 2025** whose status is
**Cancelled or Returned**. `order_date` includes a time of day, so make sure orders from 31 March are included.
--- hint
Use `status IN (...)` and a half-open range: `order_date >= '2025-03-01' AND order_date < '2025-04-01'`.
--- starter
SELECT order_id, order_date, status
FROM orders
WHERE order_date BETWEEN '2025-03-01' AND '2025-03-31'
--- solution
SELECT order_id, order_date, status
FROM orders
WHERE status IN ('Cancelled', 'Returned')
  AND order_date >= '2025-03-01'
  AND order_date <  '2025-04-01';
--- explain
`BETWEEN '2025-03-01' AND '2025-03-31'` would stop at midnight on 31 March. The half-open range keeps the whole day.
```

```exercise
title: Q1 2025 sign-ups outside the big three
ordered: false
Return the `customer_id`, `city` and `signup_date` of customers who signed up between **1 January and 31 March
2025** (both included; `signup_date` has no time part) and who do **not** live in Mumbai, Delhi or Bengaluru.
--- hint
`signup_date BETWEEN '2025-01-01' AND '2025-03-31'` is safe here because the column holds dates only. Add
`city NOT IN (...)`. `city` never contains NULL.
--- solution
SELECT customer_id, city, signup_date
FROM customers
WHERE signup_date BETWEEN '2025-01-01' AND '2025-03-31'
  AND city NOT IN ('Mumbai', 'Delhi', 'Bengaluru');
--- explain
`BETWEEN` includes both end dates, which is correct for a date-only column. `NOT IN` is safe because neither the
column nor the literal list contains NULL.
```

## Check your understanding

```check
`referred_by` is NULL for most customers. What does this return?

    SELECT COUNT(*) FROM customers
    WHERE customer_id NOT IN (SELECT referred_by FROM customers);

- [ ] The number of customers who never referred anyone
- [x] 0
- [ ] An error, because the subquery returns NULL
- [ ] All 600 customers
> The list contains NULL, so `customer_id <> NULL` is unknown for every row and the whole `NOT IN` can never be
> true. SQL raises no error. Filter NULLs out of the subquery (or use `NOT EXISTS`) to get the real count.
```

```check
`unit_price` is exactly 1000 for a product. Which filter **excludes** it?
- [ ] `WHERE unit_price BETWEEN 500 AND 1000`
- [ ] `WHERE unit_price IN (1000, 2000)`
- [x] `WHERE unit_price NOT BETWEEN 500 AND 1000`
- [ ] `WHERE unit_price >= 1000`
> `BETWEEN` includes both bounds, so 1000 is inside the range and `NOT BETWEEN` drops it.
```

```check
Which filter returns **every** order placed on 31 January 2025, given values like `2025-01-31 20:40:28`?
- [ ] `WHERE order_date BETWEEN '2025-01-01' AND '2025-01-31'`
- [ ] `WHERE order_date IN ('2025-01-31')`
- [x] `WHERE order_date >= '2025-01-31' AND order_date < '2025-02-01'`
- [ ] `WHERE order_date BETWEEN '2025-01-31' AND '2025-01-31'`
> Any time later than midnight makes the value greater than `'2025-01-31'`, so every option that stops at that
> bound misses it. The half-open range covers the whole day.
```

## Key takeaways

- `IN (a, b, c)` replaces a chain of `OR`s and needs no extra parentheses.
- `NOT IN` drops rows where the column is NULL, and returns nothing at all if the list contains NULL.
- `BETWEEN low AND high` includes both ends; the low bound comes first.
- For date-time columns, use `>= start AND < next_start` instead of `BETWEEN`.
