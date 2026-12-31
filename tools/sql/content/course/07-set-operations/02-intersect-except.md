---
title: INTERSECT and EXCEPT
minutes: 30
job: Retention questions ("who bought last year and again this year?"), gap checks ("which cities have customers but no store?") and data comparisons all reduce to "in both lists" or "in one list but not the other", which INTERSECT and EXCEPT answer directly.
objectives:
  - Find rows common to two queries with INTERSECT
  - Find rows in one query but not another with EXCEPT, in the right direction
  - Explain how set operations treat NULLs and duplicates, and when to prefer joins or IN
  - Write INTERSECT and EXCEPT in PostgreSQL, SQL Server, MySQL and Oracle (MINUS)
review: INTERSECT keeps distinct rows found in both queries, EXCEPT keeps distinct rows of the first query missing from the second; both compare whole rows and treat NULLs as equal.
---

The retention team asks two questions about customers who ordered in 2024: "How many came back and ordered again
in 2025?" and "Who did not?" Each is a comparison of two lists of customer ids: the 2024 buyers and the 2025 buyers.
"In both lists" is `INTERSECT`. "In the first list but not the second" is `EXCEPT`.

## INTERSECT: rows in both

`INTERSECT` returns the distinct rows that appear in the results of both queries.

```sql Customers who ordered in 2024 and in 2025
SELECT customer_id
FROM orders
WHERE order_date >= '2024-01-01' AND order_date < '2025-01-01'
INTERSECT
SELECT customer_id
FROM orders
WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01'
ORDER BY customer_id
LIMIT 10;
```

Each customer appears once, even though most of them have many orders in each year: `INTERSECT`, like `UNION`,
removes duplicates. To count them, wrap the set operation in a subquery:

```sql How many 2024 customers came back in 2025
SELECT COUNT(*) AS returning_customers
FROM (
    SELECT customer_id FROM orders
    WHERE order_date >= '2024-01-01' AND order_date < '2025-01-01'
    INTERSECT
    SELECT customer_id FROM orders
    WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01'
) AS both_years;
```

239 of the 297 customers who ordered in 2024 ordered again in 2025.

## EXCEPT: rows in the first but not the second

`EXCEPT` returns the distinct rows of the first query that do not appear in the second.

```sql 2024 customers who did not order in 2025
SELECT COUNT(*) AS lapsed_customers
FROM (
    SELECT customer_id FROM orders
    WHERE order_date >= '2024-01-01' AND order_date < '2025-01-01'
    EXCEPT
    SELECT customer_id FROM orders
    WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01'
) AS lapsed;
```

58 lapsed customers, and 239 + 58 = 297, which confirms the two answers fit together. Checks like this cost one
line of arithmetic and catch many mistakes.

**Order matters.** `A EXCEPT B` and `B EXCEPT A` are different questions. Swapping the two queries above gives the
2025 customers who had **not** ordered in 2024: new and reactivated customers.

> [!mistake] Running EXCEPT in the wrong direction
> "Customers with a membership who never ordered" is `subscribers EXCEPT buyers` (27 customers). Written the
> other way, `buyers EXCEPT subscribers`, it returns buyers without a membership, a much larger and different
> list. Before running an `EXCEPT`, say it as "rows of the **first** list that are missing from the second" and
> check that the first list is the population you are asking about.

```sql Members who never placed an order
SELECT customer_id FROM subscriptions
EXCEPT
SELECT customer_id FROM orders;
```

## Comparing several columns

Set operations compare entire rows, column by column, in position. With two columns, a row matches only if both
values match. This compares product lines (category and brand) between active and discontinued products:

```sql Brand-category pairs that exist only among discontinued products
SELECT category, brand FROM products WHERE is_active = 0
EXCEPT
SELECT category, brand FROM products WHERE is_active = 1;
```

The same column-count and type rules as `UNION` apply: same number of columns, matched by position, compatible types.

## NULLs are treated as equal

In a `WHERE` or a join condition, `NULL = NULL` is unknown, so rows with NULLs never match. Set operations treat two
NULLs as the same value:

```sql A row with a NULL still matches
SELECT city, state FROM customers WHERE country <> 'India'
INTERSECT
SELECT 'Dubai', NULL;
```

Dubai customers have `state` NULL, and the row still matches `('Dubai', NULL)`. This is why `EXCEPT` is a favorite
tool for comparing two versions of a table: a row whose optional columns are NULL in both versions counts as
unchanged, without writing `IS NULL` logic for every column. The next lesson uses this for reconciliation.

## Getting more than the compared columns

`INTERSECT` and `EXCEPT` return only the columns you compared. To show names next to the lapsed customer ids, use
the set operation as a list inside `IN`:

```sql Names of lapsed 2024 customers
SELECT customer_id, first_name, last_name, city
FROM customers
WHERE customer_id IN (
    SELECT customer_id FROM orders
    WHERE order_date >= '2024-01-01' AND order_date < '2025-01-01'
    EXCEPT
    SELECT customer_id FROM orders
    WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01'
)
ORDER BY customer_id
LIMIT 10;
```

## Set operations vs joins and IN

The same questions can be answered with `IN`/`NOT IN`, `EXISTS`/`NOT EXISTS` or joins (semi and anti joins).
Choose by what you need:

| Need | Good tool |
|---|---|
| Compare whole rows, possibly with NULLs, and get distinct results | `INTERSECT` / `EXCEPT` |
| Return other columns of the rows that match | `EXISTS`, `IN`, or a join |
| Keep duplicates (every order, not every customer) | `EXISTS` or a join |
| "Not in" when the other list may contain NULLs | `NOT EXISTS` (`NOT IN` returns no rows if the list holds a NULL) |

Many analysts reach for joins out of habit. When the question is literally "which values are in list A but not in
list B", `EXCEPT` states it most directly and handles NULLs correctly.

## Precedence: use subqueries to make the order explicit

In standard SQL, PostgreSQL, SQL Server and MySQL, `INTERSECT` binds more tightly than `UNION` and `EXCEPT`, the way
multiplication binds more tightly than addition. **SQLite evaluates all set operators left to right with equal
precedence**, and so does Oracle. The same text can give different answers:

```sql SQLite reads this as (1 UNION 2) INTERSECT 3
SELECT 1 AS x
UNION
SELECT 2
INTERSECT
SELECT 3;
```

SQLite returns no rows. PostgreSQL reads it as `1 UNION (2 INTERSECT 3)` and returns 1. When you mix operators,
make the grouping explicit. Other databases accept parentheses around branches; SQLite does not, so use aliased
subqueries, which also work in PostgreSQL, SQL Server and MySQL (Oracle additionally needs `FROM dual` on constant
SELECTs before version 23ai and no `AS` before a table alias):

```sql Explicit grouping with subqueries
SELECT x FROM (SELECT 1 AS x) AS a
UNION
SELECT x FROM (SELECT 2 AS x INTERSECT SELECT 3) AS b;
```

## Dialect notes

> [!dialect] EXCEPT, MINUS and the ALL variants
> **PostgreSQL** supports `INTERSECT`, `EXCEPT` and the duplicate-keeping `INTERSECT ALL` and `EXCEPT ALL`.
> **SQL Server** supports `INTERSECT` and `EXCEPT`, without `ALL`. **MySQL** added `INTERSECT` and `EXCEPT` (with
> `ALL`) in 8.0.31; on older versions you must use `IN`/`NOT EXISTS` or joins. **Oracle** calls `EXCEPT` **`MINUS`**;
> Oracle 21c and later also accept `EXCEPT`. **SQLite** supports `INTERSECT` and `EXCEPT` but not the `ALL` variants.

```oracle
SELECT customer_id FROM subscriptions
MINUS
SELECT customer_id FROM orders;
```

```postgres
-- Keeps duplicates: an id that appears m times in subscriptions and n times
-- in orders comes back max(m - n, 0) times
SELECT customer_id FROM subscriptions
EXCEPT ALL
SELECT customer_id FROM orders;
```

## Practice

```exercise
title: Members who also buy
ordered: false
Return the `customer_id` of every customer who has at least one row in `subscriptions` **and** at least one row in
`orders`. One row per customer.
--- hint
INTERSECT two single-column queries of customer_id.
--- starter
SELECT customer_id FROM subscriptions
--- solution
SELECT customer_id FROM subscriptions
INTERSECT
SELECT customer_id FROM orders;
--- explain
INTERSECT keeps ids present in both results and removes duplicates, so each customer appears once.
```

```exercise
title: Customer cities without a store
ordered: true
Return the cities that appear in `customers.city` but not in `stores.city`, as one column named `city`, sorted
alphabetically. These are candidate locations for new stores.
--- hint
customers first, stores second, with EXCEPT. One ORDER BY at the end.
--- solution
SELECT city FROM customers
EXCEPT
SELECT city FROM stores
ORDER BY city;
--- explain
The direction matters: customer cities minus store cities. The reverse would list store cities with no customers, which here is empty.
```

```exercise
title: Lapsed 2024 customers, by name
ordered: false
Return the `customer_id`, `first_name` and `last_name` of every customer who placed at least one order in **2024**
but **no** order in **2025**. One row per customer.
--- hint
Build the lapsed ids with EXCEPT (2024 buyers minus 2025 buyers), then use that query inside `WHERE customer_id IN (...)` on `customers`.
--- solution
SELECT customer_id, first_name, last_name
FROM customers
WHERE customer_id IN (
    SELECT customer_id FROM orders
    WHERE order_date >= '2024-01-01' AND order_date < '2025-01-01'
    EXCEPT
    SELECT customer_id FROM orders
    WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01'
);
--- explain
EXCEPT produces the 58 lapsed ids; IN looks up their names. Half-open date ranges keep the whole of 31 December in each year.
```

## Check your understanding

```check
List A is {1, 2, 2, 3} and list B is {2, 3, 4}. What does `A EXCEPT B` return?
- [x] {1}
- [ ] {1, 2}
- [ ] {4}
- [ ] {1, 4}
> EXCEPT keeps distinct rows of A that are not in B. 2 and 3 are in B, so only 1 remains. {4} would be `B EXCEPT A`.
```

```check
Two queries each return a row `('Dubai', NULL)`. What does INTERSECT do with them?
- [ ] Drops the row, because NULL is never equal to NULL
- [x] Returns `('Dubai', NULL)`, because set operations treat NULLs as equal
- [ ] Returns an error
- [ ] Returns the row twice
> Unlike WHERE and join conditions, set operations consider two NULLs to be the same value, so the rows match and one copy is returned.
```

```check
Your company uses Oracle 19c. How do you write "customers in A but not in B"?
- [ ] `A EXCEPT B`
- [x] `A MINUS B`
- [ ] `A EXCEPT ALL B`
- [ ] `A DIFFERENCE B`
> Oracle's keyword is MINUS. EXCEPT is accepted only from Oracle 21c onward.
```

## Key takeaways

- `INTERSECT` keeps distinct rows found in both queries; `EXCEPT` keeps distinct rows of the first missing from the second.
- `EXCEPT` is directional: name the population first.
- Set operations compare whole rows and treat NULLs as equal, which makes them ideal for comparisons.
- Mix operators only with explicit grouping; SQLite gives every operator the same precedence. Oracle uses `MINUS`.
