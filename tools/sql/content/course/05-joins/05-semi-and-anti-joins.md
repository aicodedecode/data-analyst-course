---
title: Semi joins and anti joins
minutes: 35
job: Lists such as customers who subscribed, products never returned and buyers who did not come back this year all filter one table by whether matching rows exist in another, a weekly analyst task.
objectives:
  - Filter rows by the existence of a match with EXISTS and IN (semi join)
  - Explain why a plain JOIN can duplicate rows when you only want to filter
  - Find rows with no match using NOT EXISTS and LEFT JOIN ... IS NULL (anti join)
  - Recognize and avoid the NOT IN NULL trap
review: Use EXISTS to keep rows that have a match and NOT EXISTS to keep rows that have none; avoid NOT IN on a column that can contain NULL, because one NULL makes it return nothing.
---

The membership team asks: "How many customers have ever had a Brightcart Plus subscription?" You do not need any
column from `subscriptions`. You only need to know, for each customer, whether at least one subscription row
exists. That kind of filter is a **semi join**, and its opposite, "customers with **no** subscription", is an
**anti join**.

## Why a plain JOIN is the wrong tool

The obvious attempt joins the two tables:

```sql A JOIN repeats customers who subscribed more than once
SELECT COUNT(*) AS rows_returned,
       COUNT(DISTINCT c.customer_id) AS customers
FROM customers c
JOIN subscriptions s
  ON s.customer_id = c.customer_id;
```

302 rows, but only 264 customers. A customer can cancel and subscribe again, and each subscription produces its
own join row. If you then summed something from `customers` (or counted rows), you would double count. You could
patch it with `DISTINCT`, but the honest way to say "where a match exists" is `EXISTS`.

## Semi join with EXISTS

```sql Customers who have ever subscribed
SELECT c.customer_id,
       c.first_name,
       c.last_name
FROM customers c
WHERE EXISTS (
  SELECT 1
  FROM subscriptions s
  WHERE s.customer_id = c.customer_id
)
ORDER BY c.customer_id
LIMIT 10;
```

`EXISTS (subquery)` is true when the subquery returns at least one row. The subquery refers to `c.customer_id`
from the outer query, so it is evaluated for each customer (a **correlated** subquery; see
[Correlated subqueries](../06-subqueries-ctes/03-correlated-subqueries.html)). Each customer appears at most once,
however many subscriptions they have: 264 rows in total.

What you select inside `EXISTS` does not matter, because only the existence of a row is tested. `SELECT 1` is the
common convention; `SELECT *` works the same.

You can put extra conditions inside the subquery. Customers with a subscription that is active right now:

```sql Customers with an active subscription
SELECT COUNT(*) AS active_subscribers
FROM customers c
WHERE EXISTS (
  SELECT 1
  FROM subscriptions s
  WHERE s.customer_id = c.customer_id
    AND s.end_date IS NULL
);
```

## Semi join with IN

`IN` with a subquery says the same thing when the link is a single column:

```sql Customers seen on the website while logged in
SELECT COUNT(*) AS customers_on_web
FROM customers c
WHERE c.customer_id IN (
  SELECT w.customer_id
  FROM web_events w
);
```

555 customers. `web_events.customer_id` contains many NULLs (anonymous visits), and that is harmless here: a NULL
in the list simply never equals anything. NULLs only become a problem with `NOT IN`, as you will see below.

Choose by readability. `IN` is compact for "id is in this list"; `EXISTS` handles multi-column links and extra
conditions naturally. Modern optimizers (PostgreSQL, SQL Server, MySQL 8, SQLite) usually run both as the same
semi-join plan.

## Anti join with NOT EXISTS

Flip `EXISTS` to keep rows that have **no** match. Which customers bought in 2024 but placed no order in 2025?
This is a lapsed-customer list for a win-back campaign.

```sql Bought in 2024, not in 2025
SELECT c.customer_id,
       c.first_name,
       c.last_name
FROM customers c
WHERE EXISTS (
        SELECT 1 FROM orders o
        WHERE o.customer_id = c.customer_id
          AND o.status <> 'Cancelled'
          AND o.order_date >= '2024-01-01'
          AND o.order_date <  '2025-01-01')
  AND NOT EXISTS (
        SELECT 1 FROM orders o
        WHERE o.customer_id = c.customer_id
          AND o.status <> 'Cancelled'
          AND o.order_date >= '2025-01-01')
ORDER BY c.customer_id
LIMIT 10;
```

64 customers in total. Each subquery reads like a sentence: "there exists a 2024 order for this customer" and
"there does not exist a 2025 order for this customer".

## Anti join with LEFT JOIN ... IS NULL

You met this pattern in [outer joins](02-outer-joins.html). It returns the same customers as `NOT EXISTS`:

```sql Customers with no subscription, two ways
SELECT
  (SELECT COUNT(*)
   FROM customers c
   WHERE NOT EXISTS (SELECT 1 FROM subscriptions s WHERE s.customer_id = c.customer_id)) AS via_not_exists,
  (SELECT COUNT(*)
   FROM customers c
   LEFT JOIN subscriptions s ON s.customer_id = c.customer_id
   WHERE s.subscription_id IS NULL) AS via_left_join;
```

Both give 336. (Each count is a scalar subquery, the subject of the next module.) `NOT EXISTS` states the intent
more directly and cannot go wrong if you pick a nullable column to test. `LEFT JOIN ... IS NULL` is useful when you
also want columns from other joined tables. Both are standard and fast.

## The NOT IN NULL trap

Question: "Which customers have never referred anyone?" `customers.referred_by` lists every referrer, so this
looks right:

```sql Looks right, returns nothing
SELECT COUNT(*) AS never_referred
FROM customers
WHERE customer_id NOT IN (SELECT referred_by FROM customers);
```

It returns 0. The correct answer is 498. Why? Most customers have `referred_by` NULL, so the list contains NULL.
`x NOT IN (a, b, NULL)` means `x <> a AND x <> b AND x <> NULL`. The last part is UNKNOWN, never true, so the whole
condition can never be true and every row is filtered out. Three-valued logic, from
[NULL and three-valued logic](../02-filtering/05-null-logic.html), strikes again.

```sql Two safe versions
SELECT
  (SELECT COUNT(*) FROM customers c
   WHERE NOT EXISTS (SELECT 1 FROM customers r WHERE r.referred_by = c.customer_id)) AS via_not_exists,
  (SELECT COUNT(*) FROM customers
   WHERE customer_id NOT IN (SELECT referred_by FROM customers
                             WHERE referred_by IS NOT NULL)) AS via_filtered_not_in;
```

Both return 498.

> [!mistake] NOT IN against a nullable column
> `NOT IN (subquery)` returns no rows at all if the subquery produces even one NULL, and gives no error or warning.
> Default to `NOT EXISTS` for anti joins. If you use `NOT IN`, make sure the subquery column is declared
> `NOT NULL` or add `WHERE col IS NOT NULL` inside it.

> [!dialect] Semi and anti joins across databases
> `EXISTS`, `NOT EXISTS`, `IN` and `NOT IN` behave the same in PostgreSQL, SQL Server, MySQL, Oracle and SQLite,
> including the NOT IN NULL trap, which is defined by the SQL standard. Some warehouses add shorthand: Spark SQL
> and Databricks have `LEFT SEMI JOIN` and `LEFT ANTI JOIN`. Others, such as Snowflake, rely on
> `EXISTS` and `NOT EXISTS`. The portable forms work everywhere.

```postgres
-- PostgreSQL: the same anti join
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
  SELECT 1 FROM subscriptions AS s WHERE s.customer_id = c.customer_id
);
```

## Choosing a pattern

| Goal | First choice | Also fine | Avoid |
|---|---|---|---|
| Keep rows that have a match | `EXISTS` | `IN (subquery)` | `JOIN` (duplicates rows) |
| Keep rows with no match | `NOT EXISTS` | `LEFT JOIN ... WHERE key IS NULL` | `NOT IN` on a nullable column |
| Need columns from the other table | `JOIN` | | `EXISTS` (returns no columns) |

## Practice

```exercise
title: Active subscribers
ordered: false
Return the `customer_id`, `first_name` and `last_name` of every customer who currently has an **active**
subscription (`end_date IS NULL`). One row per customer.
--- hint
`WHERE EXISTS (SELECT 1 FROM subscriptions s WHERE s.customer_id = c.customer_id AND s.end_date IS NULL)`.
--- starter
SELECT c.customer_id, c.first_name, c.last_name
FROM customers c
--- solution
SELECT c.customer_id, c.first_name, c.last_name
FROM customers c
WHERE EXISTS (
  SELECT 1
  FROM subscriptions s
  WHERE s.customer_id = c.customer_id
    AND s.end_date IS NULL
);
--- explain
The semi join keeps each customer at most once. The active condition goes inside the subquery because it describes
which subscriptions count.
```

```exercise
title: Lapsed buyers
ordered: false
Return the `customer_id`, `first_name` and `last_name` of customers who placed at least one **non-cancelled**
order in **2024** and **no non-cancelled order in 2025**. One row per customer.
--- hint
Combine `EXISTS` for the 2024 order with `NOT EXISTS` for any 2025 order. Both subqueries filter
`status <> 'Cancelled'`.
--- solution
SELECT c.customer_id, c.first_name, c.last_name
FROM customers c
WHERE EXISTS (
        SELECT 1 FROM orders o
        WHERE o.customer_id = c.customer_id
          AND o.status <> 'Cancelled'
          AND o.order_date >= '2024-01-01'
          AND o.order_date <  '2025-01-01')
  AND NOT EXISTS (
        SELECT 1 FROM orders o
        WHERE o.customer_id = c.customer_id
          AND o.status <> 'Cancelled'
          AND o.order_date >= '2025-01-01'
          AND o.order_date <  '2026-01-01');
--- explain
Each subquery is an independent yes/no test per customer. A join-based version would need two outer joins and
careful NULL handling; `EXISTS` and `NOT EXISTS` say it directly.
```

```exercise
title: Cart abandoners
ordered: false
Return the `customer_id`, `first_name` and `last_name` of customers who have at least one `add_to_cart` event in
`web_events` but **no** `purchase` event. One row per customer.
--- hint
`EXISTS` for an `add_to_cart` event and `NOT EXISTS` for a `purchase` event, both correlated on `customer_id`.
--- solution
SELECT c.customer_id, c.first_name, c.last_name
FROM customers c
WHERE EXISTS (
        SELECT 1 FROM web_events w
        WHERE w.customer_id = c.customer_id
          AND w.event_type = 'add_to_cart')
  AND NOT EXISTS (
        SELECT 1 FROM web_events w
        WHERE w.customer_id = c.customer_id
          AND w.event_type = 'purchase');
--- explain
`NOT IN (SELECT customer_id FROM web_events WHERE event_type = 'purchase')` returns no rows at all here: 96 purchase
events come from visitors who were not logged in, so the list contains NULL. `NOT EXISTS` is immune to that.
```

## Check your understanding

```check
`orders.customer_id` is never NULL. What does `SELECT COUNT(*) FROM customers WHERE customer_id NOT IN (SELECT customer_id FROM orders)` return?
- [x] The number of customers with no orders
- [ ] Always 0
- [ ] The number of customers with at least one order
- [ ] An error, because NOT IN needs a list of literals
> Without NULLs in the subquery, NOT IN behaves as expected. The trap only springs when the subquery can return
> NULL, as `customers.referred_by` can.
```

```check
A customer has three subscriptions. In `SELECT c.* FROM customers c WHERE EXISTS (SELECT 1 FROM subscriptions s WHERE s.customer_id = c.customer_id)`, how many times does that customer appear?
- [x] Once
- [ ] Three times
- [ ] Zero times
- [ ] Four times
> A semi join only tests whether a match exists, so each outer row appears once at most. A plain JOIN would
> return three rows for this customer.
```

```check
Which query correctly lists customers who never referred anyone?
- [ ] `SELECT * FROM customers WHERE customer_id NOT IN (SELECT referred_by FROM customers)`
- [x] `SELECT * FROM customers c WHERE NOT EXISTS (SELECT 1 FROM customers r WHERE r.referred_by = c.customer_id)`
- [ ] `SELECT * FROM customers WHERE referred_by IS NULL`
- [ ] `SELECT * FROM customers c JOIN customers r ON r.referred_by = c.customer_id`
> The first returns nothing because `referred_by` contains NULLs. The third lists customers who were not referred,
> a different question. The fourth lists referrers, once per referral.
```

## Key takeaways

- Semi join: `EXISTS` or `IN` keeps rows that have a match, each row once.
- Anti join: `NOT EXISTS` or `LEFT JOIN ... WHERE key IS NULL` keeps rows with no match.
- A plain `JOIN` used as a filter duplicates rows when the other side has several matches.
- `NOT IN` returns nothing if its subquery yields a NULL; prefer `NOT EXISTS`.
