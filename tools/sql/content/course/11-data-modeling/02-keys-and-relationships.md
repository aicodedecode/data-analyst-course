---
title: Keys, relationships and ER diagrams
minutes: 35
job: Before you join two tables at work, you need to know which columns uniquely identify a row and whether the relationship is one-to-one, one-to-many or many-to-many, or your totals will be wrong.
objectives:
  - Distinguish primary, natural, surrogate, composite and foreign keys
  - Verify that a candidate key is unique and that foreign keys have no orphans
  - Identify one-to-one, one-to-many and many-to-many relationships and their optionality
  - Read and sketch a text ER diagram for a set of tables
review: A key uniquely identifies a row; check it with GROUP BY ... HAVING COUNT(*) > 1, and know each relationship's cardinality before joining, because joining to the "many" side multiplies rows.
---

You join `orders` to `subscriptions` on `customer_id` to see whether members order more, and the order count jumps
from 1,078 to 1,276. Nothing is wrong with the data; the join is wrong, because a customer can have more than one
subscription. Knowing the **keys** of each table and the **cardinality** of each relationship tells you, before
you run anything, whether a join keeps, multiplies or loses rows.

## Primary keys

A **primary key** is a column, or set of columns, whose value is unique for every row and never NULL. It is the
table's answer to "which row?". In the Brightcart schema, `orders.order_id`, `customers.customer_id` and
`products.product_id` are primary keys.

Never assume a column is unique because of its name. Check it:

```sql Is order_id unique in orders? Is customer_id?
SELECT COUNT(*)                    AS order_rows,
       COUNT(DISTINCT order_id)    AS distinct_order_ids,
       COUNT(DISTINCT customer_id) AS distinct_customer_ids
FROM orders;
```

`order_id` has one value per row, so it can be the key. `customer_id` repeats, because a customer places many
orders. To see the offending values themselves, group and keep counts above 1:

```sql Values that repeat
SELECT customer_id, COUNT(*) AS orders
FROM orders
GROUP BY customer_id
HAVING COUNT(*) > 1
ORDER BY orders DESC
LIMIT 5;
```

## Natural keys vs surrogate keys

A **natural key** is a real-world attribute that identifies something: an email address, a PAN number, a product
SKU. A **surrogate key** is an artificial identifier with no business meaning, usually an auto-incrementing
integer such as `customer_id`.

Email looks like a natural key for customers. Check whether it qualifies:

```sql Could email be the customer key?
SELECT COUNT(*)              AS customers,
       COUNT(email)          AS with_email,
       COUNT(DISTINCT email) AS distinct_emails
FROM customers;
```

26 customers have no email, and a primary key cannot be NULL. Emails also change, and every table that refers to
the old value would need updating. That is why most systems use surrogate keys for joins and keep natural keys as
ordinary columns, often with a `UNIQUE` constraint.

| Aspect | Natural key | Surrogate key |
|---|---|---|
| Example | email, SKU, PAN | `customer_id` 1, 2, 3 |
| Meaning | Business meaning | None |
| Can change | Yes (people change emails) | No |
| Can be missing | Sometimes | Never |
| Good for | Matching records across systems | Joins inside a database |

## Composite keys

Sometimes no single column is unique, but a combination is. That is a **composite key**. `salary_history` has one
row per employee per salary change, so neither `employee_id` nor `effective_date` alone identifies a row, but the
pair does.

```sql Checking a composite key
SELECT COUNT(*) AS rows,
       COUNT(DISTINCT employee_id) AS distinct_employees,
       COUNT(DISTINCT effective_date) AS distinct_dates,
       (SELECT COUNT(*) FROM (SELECT DISTINCT employee_id, effective_date FROM salary_history)) AS distinct_pairs
FROM salary_history;
```

787 rows and 787 distinct pairs: the pair is unique. `app_logins` (`customer_id`, `login_date`) and `budgets`
(`budget_month`, `account_id`, `cost_center`) are also keyed by combinations. When you join to a table with a
composite key, join on **all** its columns, or one row on your side matches several on theirs.

Keys are declared when a table is created, and the database then rejects duplicates:

```sql error A duplicate primary key is rejected
CREATE TABLE plan_prices (
  plan       TEXT NOT NULL,
  valid_from TEXT NOT NULL,
  monthly_fee REAL NOT NULL,
  PRIMARY KEY (plan, valid_from)
);
INSERT INTO plan_prices VALUES ('Basic', '2024-01-01', 199);
INSERT INTO plan_prices VALUES ('Basic', '2024-01-01', 249);
```

The second insert fails with a `UNIQUE constraint failed` error, because the pair already exists.

## Foreign keys and orphans

A **foreign key** is a column that refers to another table's primary key: `orders.customer_id` refers to
`customers.customer_id`. Every non-NULL value should exist in the referenced table. A value that does not is an
**orphan**, and an inner join silently drops it. Check with an anti join:

```sql Order lines whose product does not exist
SELECT COUNT(*) AS orphan_lines
FROM order_items AS oi
LEFT JOIN products AS p ON p.product_id = oi.product_id
WHERE p.product_id IS NULL;
```

Zero is the answer you want. Many analytics warehouses do not enforce foreign keys (and SQLite only enforces them
after `PRAGMA foreign_keys = ON`), so orphan checks are part of routine data-quality work.

## Cardinality: how many on each side

**Cardinality** describes how many rows on one side of a relationship can match a row on the other side.

| Relationship | Meaning | Brightcart example |
|---|---|---|
| One-to-one (1:1) | each row matches at most one row on the other side | a store and its manager (`stores.manager_employee_id`) |
| One-to-many (1:N) | one row matches many rows on the other side | a customer and their orders |
| Many-to-many (M:N) | many match many, through a bridge table | orders and products, through `order_items` |
| Self-referencing | a table refers to itself | `employees.manager_id`, `customers.referred_by` |

Relationships also have **optionality**: whether a match is required. Every order must have a customer, but a
customer may have no orders, and an order has a `store_id` only when `channel = 'Store'`. Optionality decides
whether you need an inner or a left join.

Measure cardinality instead of guessing:

```sql How many on each side?
SELECT (SELECT MAX(n) FROM (SELECT customer_id, COUNT(*) AS n FROM orders GROUP BY customer_id)) AS max_orders_per_customer,
       (SELECT COUNT(*) FROM customers c
         WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id)) AS customers_without_orders,
       (SELECT MAX(n) FROM (SELECT order_id, COUNT(*) AS n FROM order_items GROUP BY order_id)) AS max_lines_per_order,
       (SELECT COUNT(*) - COUNT(DISTINCT manager_employee_id) FROM stores) AS managers_with_two_stores;
```

One customer has many orders (1:N), 66 customers have none (optional on the order side), an order has up to four
lines, and no employee manages two stores (1:1 in the current data).

> [!mistake] Joining to the many side and summing the one side
> `orders` joined to `subscriptions` on `customer_id` repeats each order once per subscription the customer has
> held. Summing order revenue or counting orders over that join double counts. Before joining, ask "can this key
> match more than one row over there?" If yes, aggregate the many side to one row per key first, or use `EXISTS`.

```sql Fan-out from a one-to-many join
SELECT COUNT(*)                   AS joined_rows,
       COUNT(DISTINCT o.order_id) AS distinct_orders
FROM orders AS o
JOIN subscriptions AS s ON s.customer_id = o.customer_id;
```

## ER diagrams

An **entity-relationship (ER) diagram** draws tables as boxes and relationships as lines, with symbols for
cardinality. Diagramming tools draw "crow's foot" notation; in documentation and README files, a text version such
as the Mermaid `erDiagram` syntax is common because it lives in version control.

```text
erDiagram
    CUSTOMERS  ||--o{ ORDERS        : places
    ORDERS     ||--|{ ORDER_ITEMS   : contains
    PRODUCTS   ||--o{ ORDER_ITEMS   : "appears in"
    STORES     |o--o{ ORDERS        : "takes (store orders only)"
    EMPLOYEES  |o--o| STORES        : manages
    CUSTOMERS  ||--o{ SUBSCRIPTIONS : holds
    EMPLOYEES  |o--o{ EMPLOYEES     : "manages (manager_id)"
```

The symbol at each end of a line says how many rows can sit on that end: `||` exactly one, `|o` zero or one,
`|{` one or more, `o{` zero or more.

Read each line from left to right: "one customer places zero or more orders; one order contains one or more order
lines". `ORDER_ITEMS` sits between `ORDERS` and `PRODUCTS` and turns their many-to-many relationship into two
one-to-many relationships; that is what a bridge (junction) table does.

> [!job] The first hour with a new database
> On a new job or project, sketch this diagram first: list each table's key, then each foreign key and its
> cardinality, verified with the queries in this lesson. It prevents most join mistakes before they happen, and it
> is the documentation your next teammate will thank you for.

> [!dialect] Declaring surrogate keys
> Each database has its own way to generate surrogate keys automatically.

```postgres
CREATE TABLE customers (
  customer_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  email       TEXT UNIQUE
);
```

```tsql
CREATE TABLE customers (
  customer_id INT IDENTITY(1,1) PRIMARY KEY,
  email       NVARCHAR(255) UNIQUE
);
```

```mysql
CREATE TABLE customers (
  customer_id INT AUTO_INCREMENT PRIMARY KEY,
  email       VARCHAR(255) UNIQUE
);
```

In SQLite, a column declared `INTEGER PRIMARY KEY` becomes an alias for the internal row id and is filled in
automatically.

## Practice

```exercise
title: Verify the budgets key
ordered: false
Check that `(budget_month, account_id, cost_center)` uniquely identifies rows in `budgets`. Return one row with
`total_rows` (rows in the table) and `distinct_keys` (number of distinct combinations of the three columns).
--- hint
Count the distinct combinations with a subquery: `SELECT COUNT(*) FROM (SELECT DISTINCT budget_month, account_id,
cost_center FROM budgets)`.
--- starter
SELECT COUNT(*) AS total_rows,
       COUNT(DISTINCT budget_month) AS distinct_keys
FROM budgets;
--- solution
SELECT COUNT(*) AS total_rows,
       (SELECT COUNT(*)
        FROM (SELECT DISTINCT budget_month, account_id, cost_center FROM budgets)) AS distinct_keys
FROM budgets;
--- explain
Both numbers are 960, so the three columns together form a valid composite key. The starter counts distinct months
only, which proves nothing about the combination.
```

```exercise
title: Optional side of customers and orders
ordered: true
For each customer `segment`, return `customers` (customers in the segment), `with_orders` (customers with at least
one order of any status) and `without_orders`. One row per segment, sorted by `segment`.
--- hint
LEFT JOIN `customers` to `orders`, then use `COUNT(DISTINCT c.customer_id)` and `COUNT(DISTINCT o.customer_id)`.
The second ignores the NULLs produced for customers without orders.
--- solution
SELECT c.segment,
       COUNT(DISTINCT c.customer_id) AS customers,
       COUNT(DISTINCT o.customer_id) AS with_orders,
       COUNT(DISTINCT c.customer_id) - COUNT(DISTINCT o.customer_id) AS without_orders
FROM customers AS c
LEFT JOIN orders AS o ON o.customer_id = c.customer_id
GROUP BY c.segment
ORDER BY c.segment;
--- explain
The LEFT JOIN keeps customers on the optional side of the relationship. `COUNT(*)` would count joined rows (one per
order), which is the fan-out the lesson warns about.
```

```exercise
title: Orders by membership without fan-out
ordered: true
Split orders into those placed by customers who have **ever held a subscription** and those who have not. Return
`is_member_customer` (1 or 0) and `orders` (number of orders, each counted once). One row per group, sorted by
`is_member_customer`.
--- hint
Use `CASE WHEN EXISTS (SELECT 1 FROM subscriptions s WHERE s.customer_id = o.customer_id) THEN 1 ELSE 0 END`, so
each order is evaluated once instead of being joined to every subscription.
--- starter
SELECT 1 AS is_member_customer, COUNT(*) AS orders
FROM orders AS o
JOIN subscriptions AS s ON s.customer_id = o.customer_id;
--- solution
SELECT CASE WHEN EXISTS (SELECT 1 FROM subscriptions AS s WHERE s.customer_id = o.customer_id)
            THEN 1 ELSE 0 END AS is_member_customer,
       COUNT(*) AS orders
FROM orders AS o
GROUP BY is_member_customer
ORDER BY is_member_customer;
--- explain
The starter counts 1,276 joined rows for members. EXISTS asks a yes/no question per order, so members have 1,078
orders and the two groups add up to the 2,957 orders in the table.
```

## Check your understanding

```check
Why is `customer_id` a better primary key for `customers` than `email`?
- [ ] Integers are always faster to type
- [x] Emails can be missing or change, while a surrogate key is always present and stable
- [ ] Emails cannot be compared with `=`
- [ ] A primary key must be a number
> A primary key must be unique, never NULL, and ideally never change. 26 customers have no email, and people do change addresses. Keys can be text in principle; stability is the issue.
```

```check
`app_logins` has the composite key `(customer_id, login_date)`. You join it to another table on `customer_id` only. What happens?
- [ ] The database raises an error
- [ ] Each row matches exactly one login
- [x] Each row matches every login day of that customer, multiplying rows
- [ ] Only the first login of each customer is used
> Joining on part of a composite key matches many rows. That is fine if you intend it, but any sum on the other table's side is now repeated once per login day.
```

```check
Orders and products have a many-to-many relationship. How is it stored?
- [ ] A comma-separated list of product ids in `orders`
- [ ] A comma-separated list of order ids in `products`
- [x] A bridge table, `order_items`, with one row per order and product, turning M:N into two 1:N relationships
- [ ] It cannot be stored in a relational database
> Bridge (junction) tables are the standard way to store many-to-many relationships. Lists in a cell break first normal form.
```

## Key takeaways

- A primary key is unique and never NULL; verify it with `COUNT(*)` vs `COUNT(DISTINCT ...)`.
- Surrogate keys are stable join keys; natural keys identify things in the real world and stay as columns.
- Join on all columns of a composite key, and check foreign keys for orphans with an anti join.
- Know each relationship's cardinality and optionality before joining; aggregate or use EXISTS to avoid fan-out.
