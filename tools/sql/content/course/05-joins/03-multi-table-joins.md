---
title: Joining three or more tables
minutes: 35
job: Real questions cross several tables at once ("revenue by store region and product category for corporate customers"), so you chain joins along the keys of the data model.
objectives:
  - Chain several joins by following foreign keys from table to table
  - Read a data model to find the path between two tables
  - Explain when join order changes the result and when it does not
  - Keep outer joins intact through a chain of joins
review: Chain joins one key at a time along the data model; inner join order does not change the result, but an inner join after a left join can silently drop the rows the left join kept.
---

The head of retail asks: "In 2025, how much revenue did each store region make from each product category?"
Revenue lives on `order_items`, category on `products`, the order date and status on `orders`, and the store's
region on `stores`. No single pair of tables holds the answer. You need four tables in one query.

## Map the path first

Before writing SQL, trace the keys between the tables you need:

```text
customers   1 ──< many  orders        (orders.customer_id)
stores      1 ──< many  orders        (orders.store_id, NULL for online orders)
orders      1 ──< many  order_items   (order_items.order_id)
products    1 ──< many  order_items   (order_items.product_id)
order_items 1 ──< many  returns       (returns.order_item_id)
```

Read `1 ──< many` as "one row on the left relates to many rows on the right". Each `order_items` row points to
one order and one product. Each order points to one customer and at most one store. Each return points to one
order line.

To get from `order_items` to `stores`, you must go **through** `orders`: there is no direct key. The path is
`order_items -> orders -> stores`, plus `order_items -> products` for the category.

## Chaining joins

Each `JOIN` adds one table and needs its own `ON` condition linking it to a table already in the query.

```sql Order lines with order, product and store details
SELECT o.order_id,
       date(o.order_date) AS order_day,
       s.store_name,
       p.product_name,
       oi.quantity,
       oi.unit_price
FROM order_items oi
JOIN orders   o ON oi.order_id   = o.order_id
JOIN products p ON oi.product_id = p.product_id
JOIN stores   s ON o.store_id    = s.store_id
LIMIT 10;
```

The result has one row per order line, because every join here goes from the "many" side to the "one" side:
each line has one order, one product, and (for in-store orders) one store. Such joins add columns without adding
rows. Start from the table at the grain you want, here order lines, and join outward to its lookups.

Now aggregate to answer the question:

```sql 2025 revenue by store region and category
SELECT s.region,
       p.category,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
FROM order_items oi
JOIN orders   o ON oi.order_id   = o.order_id
JOIN products p ON oi.product_id = p.product_id
JOIN stores   s ON o.store_id    = s.store_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-01-01'
  AND o.order_date <  '2026-01-01'
GROUP BY s.region, p.category
ORDER BY s.region, revenue DESC;
```

One row per region and category, 20 rows. Electronics leads in every region. Remember what the join to
`stores` removed: online and marketplace orders, which have no store. For "revenue by the customer's region",
you would group by `o.region` and skip `stores` entirely.

> [!tip] Lay joins out the same way every time
> One `JOIN` per line, aliases aligned, and the `ON` condition written as `new_table.key = existing_table.key`
> or the reverse, consistently. When a five-table query returns odd numbers, a tidy layout lets you check
> each link in seconds.

## A five-table example

Adding `customers` follows the same pattern. Which customer segments buy the most in each category?

```sql Revenue by customer segment and category, all years
SELECT c.segment,
       p.category,
       COUNT(DISTINCT o.order_id) AS orders,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
FROM order_items oi
JOIN orders    o ON oi.order_id    = o.order_id
JOIN customers c ON o.customer_id  = c.customer_id
JOIN products  p ON oi.product_id  = p.product_id
WHERE o.status <> 'Cancelled'
GROUP BY c.segment, p.category
ORDER BY c.segment, revenue DESC;
```

`COUNT(DISTINCT o.order_id)` matters here: the rows are order lines, so `COUNT(*)` would count lines, and an
order with three Electronics lines would count three times.

## Does join order matter?

For **inner joins**, no. `A JOIN B JOIN C` returns the same rows as `C JOIN B JOIN A` with the same conditions.
The database's optimizer picks the physical order it thinks is fastest regardless of how you wrote it. Write the
joins in the order that reads best, usually starting from the table at your result's grain.

For **outer joins**, yes. A `LEFT JOIN` keeps rows with NULLs on the right; a later **inner** join on that right
table needs a real match and throws those rows away.

```sql A later INNER JOIN undoes the LEFT JOIN
SELECT COUNT(DISTINCT c.customer_id) AS customers_kept
FROM customers c
LEFT JOIN orders o       ON o.customer_id = c.customer_id
JOIN      order_items oi ON oi.order_id   = o.order_id;
```

534 customers, not 600. The 66 customers without orders have `o.order_id` NULL, so `oi.order_id = o.order_id`
can never be true for them, and the inner join drops them. Once you go left, keep going left for every table that
hangs off the optional side:

```sql Keep LEFT JOIN down the optional chain
SELECT COUNT(DISTINCT c.customer_id) AS customers_kept
FROM customers c
LEFT JOIN orders o       ON o.customer_id = c.customer_id
LEFT JOIN order_items oi ON oi.order_id   = o.order_id;
```

All 600 customers survive.

> [!mistake] Mixing LEFT and INNER joins without checking
> Adding one more `JOIN` to a working left-join query is the most common way analysts lose rows without noticing.
> Every time you add a table, rerun `COUNT(*)` and `COUNT(DISTINCT key)` for your grain and compare with the
> previous step.

> [!note] Joining to a lookup that applies to everyone
> An inner join to a table that hangs off the **preserved** side is safe. In
> `customers c LEFT JOIN orders o ... JOIN ...`, joining a table on `c.customer_id` would not drop customers
> who lack orders, as long as every customer has a match in that table. The danger is only for tables linked to
> the optional side.

## Following a chain of lookups

A join path does not have to pass through order lines. `stores` has a manager (an employee), and every employee
belongs to a department. To show each store with its manager's name and the manager's department, join `employees`
and then `departments`:

```sql Store managers and their departments
SELECT s.store_name,
       e.first_name || ' ' || e.last_name AS manager,
       d.department_name
FROM stores s
JOIN employees   e ON s.manager_employee_id = e.employee_id
JOIN departments d ON e.department_id       = d.department_id
ORDER BY s.store_id;
```

If a table appears twice in a query (for example, employees as staff and as managers), each copy needs its own
alias. That is the subject of the next lesson, [Self joins and hierarchies](04-self-joins.html).

> [!dialect] Join syntax is the same everywhere
> Chained `JOIN ... ON` works identically in PostgreSQL, SQL Server, MySQL and SQLite. Only string concatenation
> differs in the last example: `||` in PostgreSQL, SQLite and Oracle; `+` or `CONCAT()` in SQL Server (SQL Server
> 2025 and Azure SQL Database also accept `||`); `CONCAT()` in MySQL (where `||` means logical OR by default).

```tsql
SELECT s.store_name,
       CONCAT(e.first_name, ' ', e.last_name) AS manager,
       d.department_name
FROM stores AS s
JOIN employees AS e   ON s.manager_employee_id = e.employee_id
JOIN departments AS d ON e.department_id = d.department_id;
```

## Practice

```exercise
title: 2025 revenue per store
ordered: true
For **non-cancelled** orders placed in **2025**, return each store's `store_name` and its line `revenue`
(`quantity * unit_price * (1 - discount)` from `order_items`), rounded to 2 decimals. One row per store,
highest revenue first.
--- hint
Join `order_items` to `orders` on `order_id`, then `orders` to `stores` on `store_id`. Filter the status and a
half-open 2025 date range.
--- starter
SELECT s.store_name
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
--- solution
SELECT s.store_name,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
JOIN stores s ON o.store_id  = s.store_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-01-01'
  AND o.order_date <  '2026-01-01'
GROUP BY s.store_id, s.store_name
ORDER BY revenue DESC;
--- explain
`order_items` has no `store_id`, so the path runs through `orders`. Grouping by `s.store_id` as well as the name
protects you if two stores ever share a name.
```

```exercise
title: Refunds by product category
ordered: true
Return each product `category` with `returns` (the number of return records) and `total_refund` (sum of
`refund_amount`, rounded to 2 decimals). One row per category that has at least one return, highest
`total_refund` first.
--- hint
`returns` links to `order_items` through `order_item_id`, and `order_items` links to `products` through `product_id`.
--- solution
SELECT p.category,
       COUNT(*) AS returns,
       ROUND(SUM(r.refund_amount), 2) AS total_refund
FROM returns r
JOIN order_items oi ON r.order_item_id = oi.order_item_id
JOIN products    p  ON oi.product_id   = p.product_id
GROUP BY p.category
ORDER BY total_refund DESC;
--- explain
Each return points at exactly one order line and each line at one product, so the joins add columns without
adding rows and `COUNT(*)` still counts returns.
```

```exercise
title: Corporate revenue by category and channel
ordered: true
For **non-cancelled** orders from customers in the **Corporate** segment, return `category`, `channel` and
`revenue` (line revenue rounded to 2 decimals), one row per category and channel. Sort by `category` A to Z,
then `revenue` highest first.
--- hint
You need four tables: `order_items`, `orders` (status, channel), `customers` (segment) and `products` (category).
--- solution
SELECT p.category,
       o.channel,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
FROM order_items oi
JOIN orders    o ON oi.order_id   = o.order_id
JOIN customers c ON o.customer_id = c.customer_id
JOIN products  p ON oi.product_id = p.product_id
WHERE o.status <> 'Cancelled'
  AND c.segment = 'Corporate'
GROUP BY p.category, o.channel
ORDER BY p.category, revenue DESC;
--- explain
Every join goes from a line to its single order, customer or product, so the grain stays one row per order line
until `GROUP BY` collapses it. Within a category the three channel totals differ, so the sort is fully determined.
```

## Check your understanding

```check
You need product categories next to store names. Which join path is correct?
- [ ] `products JOIN stores ON products.product_id = stores.store_id`
- [x] `order_items -> products` on `product_id`, and `order_items -> orders -> stores` on `order_id` and `store_id`
- [ ] `products JOIN orders ON products.product_id = orders.order_id`, then `stores`
- [ ] `stores JOIN order_items ON stores.store_id = order_items.order_id`
> Products and stores are only connected through the order lines and their orders. Joining unrelated id columns
> runs without error and returns nonsense.
```

```check
What does this return?

    SELECT COUNT(DISTINCT c.customer_id)
    FROM customers c
    LEFT JOIN orders o ON o.customer_id = c.customer_id
    JOIN order_items oi ON oi.order_id = o.order_id;

- [ ] All 600 customers, because of the LEFT JOIN
- [x] Only customers with at least one order line, because the inner join drops rows where `o.order_id` is NULL
- [ ] An error, because LEFT and INNER joins cannot be mixed
- [ ] Only customers with no orders
> The inner join needs `oi.order_id = o.order_id` to be true. For customers without orders, `o.order_id` is NULL,
> so those rows are removed. Use `LEFT JOIN order_items` to keep them.
```

```check
You rewrite `orders JOIN customers ... JOIN products ...` with the inner joins in a different order but the same `ON` conditions. What changes?
- [ ] The number of rows
- [ ] Which rows are returned
- [x] Nothing in the result; the optimizer chooses its own execution order
- [ ] The query fails unless the largest table comes first
> Inner joins can be reordered freely without changing the result. Order matters only once outer joins are involved.
```

## Key takeaways

- Trace the key path through the data model before writing a multi-table join.
- Start from the table at your result's grain and join outward to lookups; many-to-one joins add columns, not rows.
- Inner join order does not change results. An inner join hanging off a left-joined table drops the unmatched rows.
- After each added join, check the row count and distinct keys at your grain.
