---
title: Subqueries in FROM and IN
minutes: 35
job: Metrics like "average order value" or "customers by number of orders" need two levels of aggregation, and filters like "customers who bought Books" need a list computed on the fly; derived tables and IN subqueries handle both.
objectives:
  - Use a subquery in FROM (a derived table) to aggregate in two steps
  - Name derived tables and their computed columns, and know which databases require the alias
  - Filter with IN and a subquery that returns a list, including multi-column IN
  - Choose the right grain before averaging
review: A subquery in FROM is a temporary table you build, aggregate or filter in steps; give it an alias, and use IN (subquery) to filter by a list the database computes.
---

Finance asks: "What is our average order value?" Revenue is stored per order **line**, not per order, so
`AVG(quantity * unit_price * (1 - discount))` would give the average line (about 3,647 for non-cancelled orders),
which is not what they asked for. You first need one row per order with its total, and then the average of those totals. That is two
aggregations stacked on top of each other, and a subquery in `FROM` lets you write exactly that.

## A subquery in FROM is a table you build

Any `SELECT` returns a table. Put it in parentheses in the `FROM` clause, give it a name, and the outer query can
read it like any other table. This is called a **derived table** (some tools say "inline view").

```sql Step 1 on its own: one row per order with its value
SELECT o.order_id,
       SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY o.order_id
LIMIT 5;
```

Now wrap it and aggregate again:

```sql Average order value, in two steps
SELECT ROUND(AVG(order_value), 2) AS avg_order_value,
       COUNT(*) AS orders
FROM (
  SELECT o.order_id,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.order_id
) AS order_totals;
```

The average order value is 6,382.76 across 2,746 non-cancelled orders. The inner query runs first and produces one
row per order; the outer query sees only `order_totals`, with its two columns `order_id` and `order_value`.

Two naming rules make derived tables work:

- **The derived table gets an alias** (`order_totals`). The outer query uses it to qualify columns, and several
  databases refuse a derived table without one.
- **Computed columns get aliases** (`order_value`). Without one, the outer query would have to refer to a column
  named something like `SUM(oi.quantity * ...)`, and different databases name it differently.

> [!dialect] Is the derived-table alias required?
> MySQL ("Every derived table must have its own alias") and SQL Server require it. PostgreSQL required it until
> version 16, which made it optional. SQLite and Oracle accept a derived table without an alias. Always write one:
> it is portable and makes the outer query readable. Oracle does not accept `AS` before the alias.

```mysql
SELECT AVG(order_value)
FROM (SELECT order_id, SUM(quantity * unit_price * (1 - discount)) AS order_value
      FROM order_items
      GROUP BY order_id) AS order_totals;   -- MySQL errors without "AS order_totals"
```

## Grouping a derived table

The outer query can group too. Average order value by channel:

```sql Average order value by channel
SELECT channel,
       COUNT(*) AS orders,
       ROUND(AVG(order_value), 2) AS avg_order_value
FROM (
  SELECT o.order_id,
         o.channel,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.order_id, o.channel
) AS t
GROUP BY channel
ORDER BY avg_order_value DESC;
```

Any column the outer query needs (`channel`) must be passed through the inner `SELECT`. `o.channel` is in the
inner `GROUP BY` as well; since each order has one channel, it does not split any order.

### A distribution: customers by number of orders

"How many customers ordered once, twice, three times?" First count orders per customer, then count customers per
order count:

```sql How many customers placed 1, 2, 3 ... orders
SELECT orders_placed,
       COUNT(*) AS customers
FROM (
  SELECT customer_id, COUNT(*) AS orders_placed
  FROM orders
  WHERE status <> 'Cancelled'
  GROUP BY customer_id
) AS per_customer
GROUP BY orders_placed
ORDER BY orders_placed
LIMIT 10;
```

118 customers bought once and 107 twice. Customers with zero orders are not here, because the inner query only
sees customers who have orders; joining the summary to `customers` with a `LEFT JOIN` would add them.

## Joining a derived table

A derived table can be joined like any table. This is the standard fix for fan-out from
[Join pitfalls](../05-joins/07-join-pitfalls.html): aggregate first, then join the small summary.

```sql Each customer with lifetime revenue and order count
SELECT c.customer_id,
       c.first_name,
       c.segment,
       s.orders,
       ROUND(s.revenue, 2) AS revenue
FROM customers c
JOIN (
  SELECT o.customer_id,
         COUNT(DISTINCT o.order_id) AS orders,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.customer_id
) AS s ON s.customer_id = c.customer_id
ORDER BY s.revenue DESC
LIMIT 10;
```

`s` has one row per customer, so the join to `customers` is one-to-one. Inside, `COUNT(DISTINCT o.order_id)` is
needed because the inner rows are order lines.

> [!mistake] Averaging at the wrong grain
> `AVG(line_revenue)` is the average order **line**, not the average order. Before you average, ask what one row
> represents and what the stakeholder means by "average X". If the grain is wrong, build the right one in a derived
> table first.

## IN with a subquery: filter by a computed list

`IN (subquery)` keeps rows whose value appears in the list the subquery returns. The subquery must return
**one column**, and it may return any number of rows.

```sql Customers who have bought at least one book
SELECT customer_id,
       first_name,
       last_name
FROM customers
WHERE customer_id IN (
  SELECT o.customer_id
  FROM orders o
  JOIN order_items oi ON oi.order_id   = o.order_id
  JOIN products    p  ON p.product_id  = oi.product_id
  WHERE p.category = 'Books'
)
ORDER BY customer_id
LIMIT 10;
```

318 customers. The subquery returns a customer id for every Books line, with many repeats, but `IN` only asks
"is this value in the list", so each customer appears once. This is a semi join, as in
[Semi joins and anti joins](../05-joins/05-semi-and-anti-joins.html). For the negative version, prefer `NOT EXISTS`:
`NOT IN` returns nothing if the list contains a NULL.

### Multi-column IN

SQLite, PostgreSQL, MySQL and Oracle let you compare several columns at once with a row value. A classic use is
"the latest row per key": each employee's most recent salary record.

```sql Each employee's latest salary record
SELECT employee_id, effective_date, salary
FROM salary_history
WHERE (employee_id, effective_date) IN (
  SELECT employee_id, MAX(effective_date)
  FROM salary_history
  GROUP BY employee_id
)
ORDER BY employee_id
LIMIT 10;
```

The subquery returns one `(employee_id, latest date)` pair per employee, and the outer query keeps the matching
rows: 220 rows, one per employee.

> [!dialect] Row-value IN in SQL Server
> SQL Server does not support `(a, b) IN (SELECT ...)`. Use a join to the derived table instead, which works
> everywhere:

```tsql
SELECT h.employee_id, h.effective_date, h.salary
FROM salary_history AS h
JOIN (SELECT employee_id, MAX(effective_date) AS latest
      FROM salary_history
      GROUP BY employee_id) AS m
  ON m.employee_id = h.employee_id
 AND m.latest      = h.effective_date;
```

## Practice

```exercise
title: Book buyers
ordered: false
Return the `customer_id`, `first_name` and `last_name` of every customer who has at least one order line for a
product in the **Books** category (any order status). One row per customer.
--- hint
`WHERE customer_id IN (SELECT o.customer_id FROM orders o JOIN order_items oi ... JOIN products p ... WHERE p.category = 'Books')`.
--- starter
SELECT customer_id, first_name, last_name
FROM customers
--- solution
SELECT customer_id, first_name, last_name
FROM customers
WHERE customer_id IN (
  SELECT o.customer_id
  FROM orders o
  JOIN order_items oi ON oi.order_id  = o.order_id
  JOIN products    p  ON p.product_id = oi.product_id
  WHERE p.category = 'Books'
);
--- explain
`IN` ignores repeats in the list, so each customer appears once even if they bought many books. Joining customers
directly to the order lines would repeat them.
```

```exercise
title: Average order value by channel
ordered: true
For **non-cancelled** orders, return each `channel` with `avg_order_value`: the average of each order's total line
revenue (`quantity * unit_price * (1 - discount)` summed per order), rounded to 2 decimals. One row per channel,
highest average first.
--- hint
Inner query: one row per order with `channel` and `SUM(...) AS order_value`. Outer query: `AVG(order_value)` grouped
by channel.
--- starter
SELECT o.channel,
       ROUND(AVG(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS avg_order_value
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY o.channel
--- solution
SELECT channel,
       ROUND(AVG(order_value), 2) AS avg_order_value
FROM (
  SELECT o.order_id,
         o.channel,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.order_id, o.channel
) AS t
GROUP BY channel
ORDER BY avg_order_value DESC;
--- explain
The starter averages lines, which understates order value because many orders have several lines. The derived
table moves the data to one row per order before averaging.
```

```exercise
title: Repeat-purchase distribution
ordered: true
Count how many customers placed each number of **non-cancelled** orders. Return `orders_placed` and `customers`,
one row per distinct order count (customers with no orders are not included), sorted by `orders_placed` ascending.
--- hint
Inner query: `customer_id, COUNT(*) AS orders_placed ... GROUP BY customer_id`. Outer query: group by
`orders_placed` and count rows.
--- solution
SELECT orders_placed,
       COUNT(*) AS customers
FROM (
  SELECT customer_id, COUNT(*) AS orders_placed
  FROM orders
  WHERE status <> 'Cancelled'
  GROUP BY customer_id
) AS per_customer
GROUP BY orders_placed
ORDER BY orders_placed;
--- explain
Two levels of GROUP BY: first per customer, then per order count. A single query cannot group by the result of its
own aggregate, so the derived table is required.
```

## Check your understanding

```check
Why does `SELECT AVG(quantity * unit_price * (1 - discount)) FROM order_items` not give the average order value?
- [ ] AVG ignores discounts
- [x] Each row is an order line, so it averages lines; orders with several lines are split into smaller values
- [ ] It includes NULL prices
- [ ] AVG cannot be used on expressions
> Average order value needs one row per order. Sum lines per order in a derived table, then average those totals.
```

```check
Which query runs in MySQL?
- [ ] `SELECT AVG(n) FROM (SELECT customer_id, COUNT(*) AS n FROM orders GROUP BY customer_id);`
- [x] `SELECT AVG(n) FROM (SELECT customer_id, COUNT(*) AS n FROM orders GROUP BY customer_id) AS t;`
- [ ] `SELECT AVG(COUNT(*)) FROM orders GROUP BY customer_id;`
- [ ] `SELECT AVG(n) FROM orders GROUP BY customer_id HAVING n = COUNT(*);`
> MySQL requires every derived table to have an alias. Nesting `AVG(COUNT(*))` is not allowed in standard SQL;
> the two aggregations need two query levels.
```

```check
What must the subquery in `WHERE customer_id IN (subquery)` return?
- [ ] Exactly one row
- [x] One column, with any number of rows
- [ ] The same number of rows as the outer table
- [ ] A column named `customer_id`
> IN compares one value against a list, so the subquery returns a single column. The column name does not matter,
> and repeated values in it are harmless.
```

## Key takeaways

- A subquery in `FROM` is a derived table: build a result in one step, then query it in the next.
- Alias every derived table and every computed column inside it.
- Two-level metrics (average order value, customers per order count) need a derived table at the right grain.
- `IN (subquery)` filters by a computed one-column list; prefer `NOT EXISTS` over `NOT IN`.
- Row-value `(a, b) IN (...)` works in SQLite, PostgreSQL, MySQL and Oracle, not SQL Server.
