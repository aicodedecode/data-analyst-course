---
title: Normalization (1NF to 3NF)
minutes: 35
job: When you meet a new source system, normalization tells you why the data is split across so many tables, and when you build reporting tables it tells you what you give up by flattening them.
objectives:
  - Explain update, insert and delete anomalies using a denormalized table
  - Identify violations of first, second and third normal form
  - Test a suspected functional dependency with GROUP BY and COUNT(DISTINCT)
  - Decide when a denormalized table is the better choice for analysis
review: Normalization stores each fact once (atomic values in 1NF, no partial key dependencies in 2NF, no non-key-to-non-key dependencies in 3NF), which prevents anomalies in source systems; analytics tables often denormalize on purpose for simpler, faster reading.
---

A colleague sends you a spreadsheet export from the order system: one row per order line, with the customer's name
and city, the product's name and category, and the price, all side by side. It is easy to read, and easy to break.
Change one customer's city in one row and the export now disagrees with itself. **Normalization** is the set of
rules source databases follow to make that impossible. This lesson shows the rules on Brightcart data and explains
why analysts sometimes break them on purpose.

## A denormalized table and its problems

`CREATE TABLE ... AS SELECT` creates a new table from a query result. Here it builds a flat, "one big table"
version of order lines, repeating customer and product details on every line.

```sql A flat order-lines table
CREATE TABLE order_lines_flat AS
SELECT oi.order_item_id,
       o.order_id,
       o.order_date,
       c.customer_id,
       c.first_name || ' ' || c.last_name AS customer_name,
       c.city,
       c.state,
       p.product_id,
       p.product_name,
       p.category,
       oi.quantity,
       oi.unit_price
FROM order_items AS oi
JOIN orders    AS o ON o.order_id = oi.order_id
JOIN customers AS c ON c.customer_id = o.customer_id
JOIN products  AS p ON p.product_id = oi.product_id;

SELECT customer_id, customer_name, city, COUNT(*) AS copies_of_city
FROM order_lines_flat
GROUP BY customer_id, customer_name, city
ORDER BY copies_of_city DESC
LIMIT 5;
```

Customer 126, Hana Khan, appears on 458 order lines, so her city is stored 458 times. That repetition causes three
classic problems, called **anomalies**:

| Anomaly | What goes wrong in the flat table |
|---|---|
| Update | Changing a fact means changing every copy; miss one and the table contradicts itself. |
| Insert | You cannot record a new customer or product until they have an order line. |
| Delete | Deleting a customer's only order line also deletes everything you knew about that customer. |

The update anomaly is easy to demonstrate. Update the city on just one of Hana's rows:

```sql Update anomaly: one fact, two answers
CREATE TABLE order_lines_flat AS
SELECT oi.order_item_id, c.customer_id, c.city
FROM order_items AS oi
JOIN orders    AS o ON o.order_id = oi.order_id
JOIN customers AS c ON c.customer_id = o.customer_id;

UPDATE order_lines_flat
SET city = 'Navi Mumbai'
WHERE order_item_id = (SELECT MIN(order_item_id) FROM order_lines_flat WHERE customer_id = 126);

SELECT customer_id, city, COUNT(*) AS order_lines
FROM order_lines_flat
WHERE customer_id = 126
GROUP BY customer_id, city;
```

Customer 126 now "lives" in two cities. In the normalized design, the city is stored once in `customers`, so a
single `UPDATE customers ... WHERE customer_id = 126` changes it everywhere.

## First normal form: atomic values, no repeating groups

A table is in **first normal form (1NF)** when every column holds a single value (not a list), there are no
repeating column groups such as `phone1, phone2, phone3`, and each row can be identified by a key.

The query below builds the 1NF violation that spreadsheets love: a list of product ids crammed into one cell.

```sql A 1NF violation: lists in a cell
WITH baskets AS (
  SELECT order_id,
         group_concat(product_id, ',') AS product_ids
  FROM order_items
  GROUP BY order_id
)
SELECT order_id, product_ids
FROM baskets
WHERE order_id IN (10, 14, 18);
```

Now ask a simple question of that list: "How many orders contain product 4?"

```sql Searching inside a list gives the wrong answer
WITH baskets AS (
  SELECT order_id,
         group_concat(product_id, ',') AS product_ids
  FROM order_items
  GROUP BY order_id
)
SELECT (SELECT COUNT(*) FROM baskets WHERE product_ids LIKE '%4%') AS list_search,
       (SELECT COUNT(DISTINCT order_id) FROM order_items WHERE product_id = 4) AS correct_answer;
```

The `LIKE` search finds 1,086 orders because it also matches 14, 24, 34, 40 to 46 and so on. The 1NF table
`order_items`, with one row per order and product, answers correctly with 101 and can use an index. When you meet
lists in a cell, split them into one row per value before analysis.

## Second normal form: depend on the whole key

**Second normal form (2NF)** matters when a table's key has more than one column. Every non-key column must depend
on the **whole** key, not just part of it.

Imagine a table keyed by `(order_id, product_id)` that also stores `product_name` and `category`. Those depend
only on `product_id`, which is part of the key: that is a **partial dependency**, and every order of the same
product repeats the name. The fix is the design Brightcart already has: product attributes live in `products`,
and `order_items` keeps only what depends on the whole line, such as `quantity`, `unit_price` and `discount`.

```sql The price on the line is not a duplicate
SELECT p.category,
       COUNT(*) AS order_lines,
       SUM(CASE WHEN oi.unit_price <> p.unit_price THEN 1 ELSE 0 END) AS lines_priced_differently
FROM order_items AS oi
JOIN products AS p ON p.product_id = oi.product_id
GROUP BY p.category
ORDER BY p.category;
```

About 43% of order lines carry a price different from today's list price. `order_items.unit_price` is the price
actually charged on that line (it depends on the order and the product together), while `products.unit_price` is
the current list price. Two columns with the same name can hold two different facts.

> [!mistake] Treating every repeated-looking column as redundant
> Replacing `order_items.unit_price` with `products.unit_price` "to normalize" would rewrite history: past orders
> would show today's prices and revenue would be wrong. Before calling a column redundant, ask what it depends on.
> A snapshot of a value at the time of an event (price charged, address shipped to, salary paid) is a separate fact.

## Third normal form: nothing but the key

**Third normal form (3NF)** adds one more rule: a non-key column must not depend on another non-key column. Such
a chain (key -> A -> B) is a **transitive dependency**. The usual summary is that every non-key column depends on
"the key, the whole key, and nothing but the key".

In Brightcart, `orders.region` is the customer's region. It depends on the customer's city, not on the order
itself: `order_id -> customer_id -> city -> region`. You can test a suspected dependency with SQL: if city
determines region, every city has exactly one region.

```sql Does city determine region?
SELECT c.city,
       COUNT(DISTINCT o.region) AS regions,
       MIN(o.region) AS region
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
GROUP BY c.city
ORDER BY regions DESC, c.city;
```

Every city maps to one region, so the dependency holds in the data. A fully 3NF design would store `region` once
per city in a lookup table and derive it by joining. Similarly, `customers.state` depends on `city`. Production
systems often keep such columns anyway, for speed or because the value is a snapshot, and that is a deliberate
trade-off rather than an accident.

> [!tip] Functional dependency checks are data-quality checks
> `GROUP BY a HAVING COUNT(DISTINCT b) > 1` lists the values of `a` that map to more than one `b`. Run it whenever
> you assume one column determines another (product -> category, store -> city, employee -> department) before
> building a report on that assumption.

## Why analysts denormalize on purpose

Normalization serves systems that **write** data: each fact is stored once, so updates are cheap and consistent.
Analytics mostly **reads** data, and reads are simpler with fewer joins. Reporting models therefore denormalize
in a controlled way: product category is copied onto the product dimension, the date is broken into year, quarter
and month columns, and so on. The [star schema lesson](03-star-schema.html) shows the standard compromise.

| Aspect | Normalized (3NF) | Denormalized |
|---|---|---|
| Typical use | Source systems (orders app, HR system) | Reporting, BI models, extracts |
| Each fact stored | Once | Possibly many times |
| Writes | Safe and cheap | Risk of anomalies |
| Reads | Many joins | Few joins, simple queries |

> [!dialect] Creating a table from a query
> PostgreSQL and MySQL use `CREATE TABLE new_table AS SELECT ...`, like SQLite. SQL Server uses `SELECT ... INTO
> new_table FROM ...`. In all of them the new table copies column names and data, but not primary keys, foreign keys
> or indexes.

```tsql
SELECT oi.order_item_id, o.order_id, c.city
INTO order_lines_flat
FROM order_items AS oi
JOIN orders    AS o ON o.order_id = oi.order_id
JOIN customers AS c ON c.customer_id = o.customer_id;
```

## Practice

```exercise
title: Test product to category
ordered: true
Test whether `product_id` determines `category` within the flat order-lines data. Join `order_items` to `products`
and, for each category, return `category`, `products` (distinct products sold) and `order_lines` (number of order
lines). One row per category, sorted by `category`.
--- hint
Join on `product_id`, group by `p.category`, and use `COUNT(DISTINCT oi.product_id)` and `COUNT(*)`.
--- starter
SELECT p.category, COUNT(*) AS order_lines
FROM order_items AS oi
JOIN products AS p ON p.product_id = oi.product_id;
--- solution
SELECT p.category,
       COUNT(DISTINCT oi.product_id) AS products,
       COUNT(*) AS order_lines
FROM order_items AS oi
JOIN products AS p ON p.product_id = oi.product_id
GROUP BY p.category
ORDER BY p.category;
--- explain
In a flat table, the category would be copied onto every one of these order lines (5,167 copies for 46 products).
Storing it once per product is what 2NF asks for.
```

```exercise
title: Lines sold below today's list price
ordered: true
For each category, count the order lines whose charged `order_items.unit_price` is **lower** than the product's
current `products.unit_price`. Return `category`, `order_lines`, `below_list` and `below_list_pct` (below_list as a
percentage of order_lines, rounded to 1 decimal). One row per category, sorted by `below_list_pct` descending, then
`category`.
--- hint
Use `SUM(CASE WHEN oi.unit_price < p.unit_price THEN 1 ELSE 0 END)` and multiply by `100.0` before dividing.
--- solution
SELECT p.category,
       COUNT(*) AS order_lines,
       SUM(CASE WHEN oi.unit_price < p.unit_price THEN 1 ELSE 0 END) AS below_list,
       ROUND(100.0 * SUM(CASE WHEN oi.unit_price < p.unit_price THEN 1 ELSE 0 END) / COUNT(*), 1) AS below_list_pct
FROM order_items AS oi
JOIN products AS p ON p.product_id = oi.product_id
GROUP BY p.category
ORDER BY below_list_pct DESC, p.category;
--- explain
The charged price and the list price are different facts. If the line price were dropped as "redundant", this
question could not be answered at all.
```

```exercise
title: Customers with more than one region
ordered: true
Write a data-quality check that `orders.region` is determined by the customer. Return `customer_id` and `regions`
(the number of distinct regions on that customer's orders) for every customer with more than one region. Because an
empty result is easy to misread as a broken query, if no customer breaks the rule return a single row with
`customer_id` NULL and `regions` 1 instead. Sort by `customer_id`.
--- hint
Put the GROUP BY ... HAVING query in a CTE named `breaks`. Then `SELECT * FROM breaks UNION ALL SELECT NULL, 1
WHERE NOT EXISTS (SELECT 1 FROM breaks)`.
--- solution
WITH breaks AS (
  SELECT customer_id, COUNT(DISTINCT region) AS regions
  FROM orders
  GROUP BY customer_id
  HAVING COUNT(DISTINCT region) > 1
)
SELECT customer_id, regions FROM breaks
UNION ALL
SELECT NULL, 1
WHERE NOT EXISTS (SELECT 1 FROM breaks)
ORDER BY customer_id;
--- explain
No customer has orders in two regions, so the guard row comes back. Returning an explicit "passed" row is a common
pattern for data-quality checks that feed alerts: an empty result is easy to misread as a failed query.
```

## Check your understanding

```check
A table stores `customer_id`, `order_id` and `phone_numbers` with values like `'98450 11111, 98450 22222'`. Which normal form does it break?
- [x] First normal form, because a column holds a list instead of a single value
- [ ] Second normal form, because the key has two columns
- [ ] Third normal form, because phone depends on city
- [ ] None; lists are allowed if they are comma-separated
> 1NF requires atomic values. Lists in a cell force string searches, which match the wrong values and cannot use indexes.
```

```check
A table keyed by `(order_id, product_id)` also stores `product_name`. What is the problem?
- [ ] A transitive dependency (3NF violation)
- [x] A partial dependency: product_name depends on only part of the key (2NF violation)
- [ ] A repeating group (1NF violation)
- [ ] No problem; every column is related to the order
> product_name is determined by product_id alone. It will be repeated on every line of that product, and could become inconsistent. It belongs in a products table.
```

```check
Why do reporting models often store category, subcategory and brand together in one product table, even though that is less normalized?
- [ ] Normalization rules do not apply to text columns
- [x] Reporting mostly reads data, and fewer joins make queries simpler and faster, while writes are rare and controlled
- [ ] BI tools cannot join tables
- [ ] Denormalized tables use less storage
> Normalization protects write-heavy systems from anomalies. Analytics models trade some redundancy for simpler reading, and they reload data in controlled batches instead of taking ad hoc updates.
```

## Key takeaways

- Repeating the same fact on many rows causes update, insert and delete anomalies.
- 1NF: atomic values and no repeating groups. 2NF: no dependency on part of a composite key. 3NF: no dependency
  between non-key columns.
- Test a suspected dependency with `GROUP BY a HAVING COUNT(DISTINCT b) > 1`.
- Values captured at the time of an event are separate facts, not redundancy; reporting tables denormalize on
  purpose.
