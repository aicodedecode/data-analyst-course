---
title: "Module quiz: Aggregation and grouping"
---

Twelve questions on aggregates, grouping, conditional aggregation, ratios and evaluation order. Each explanation
says why the right answer is right and why the tempting wrong one is wrong.

```check
`customers` has 600 rows. The `state` column is NULL for 21 customers outside India, and there are 13 different states. What does `SELECT COUNT(*), COUNT(state), COUNT(DISTINCT state) FROM customers;` return?
- [ ] 600, 600, 13
- [x] 600, 579, 13
- [ ] 600, 579, 14
- [ ] 579, 579, 13
> COUNT(*) counts all rows (600). COUNT(state) skips the 21 NULLs (579). COUNT(DISTINCT state) also ignores NULL, so it counts only the 13 real states, not 14.
```

```check
A `rating` column holds 4, 2, NULL and NULL. What do `SUM(rating)` and `AVG(rating)` return?
- [ ] 6 and 1.5
- [x] 6 and 3
- [ ] NULL and NULL
- [ ] 6 and NULL
> Both skip NULLs. SUM adds 4 + 2 = 6; AVG divides by the two non-NULL values, giving 3. Treating NULL as 0 (giving 1.5) is the tempting mistake.
```

```check
Which query returns 0 rather than NULL when no order lines match?
- [ ] `SELECT SUM(quantity) FROM order_items WHERE discount > 0.9;`
- [ ] `SELECT MAX(quantity) FROM order_items WHERE discount > 0.9;`
- [x] `SELECT COALESCE(SUM(quantity), 0) FROM order_items WHERE discount > 0.9;`
- [ ] `SELECT AVG(COALESCE(quantity, 0)) FROM order_items WHERE discount > 0.9;`
> On an empty input, SUM, MAX and AVG return NULL. COALESCE around the aggregate turns that NULL into 0. COALESCE inside AVG only replaces NULL values in rows that exist, and here there are no rows.
```

```check
Spot the bug. The query should show the latest order date for each customer.

    SELECT customer_id, order_date, COUNT(*) AS orders
    FROM orders
    GROUP BY customer_id;

- [ ] COUNT(*) cannot be combined with GROUP BY
- [x] `order_date` is neither grouped nor aggregated; it should be `MAX(order_date)`
- [ ] `customer_id` must be aggregated
- [ ] The query needs a HAVING clause
> Every SELECT column must be grouped or aggregated. SQLite runs this query and shows an arbitrary date, PostgreSQL and SQL Server reject it, and MySQL rejects it under ONLY_FULL_GROUP_BY. MAX(order_date) states which date you want.
```

```check
You need customers with at least 3 orders in 2025. Which query is correct?
- [ ] `SELECT customer_id FROM orders WHERE COUNT(*) >= 3 AND order_date >= '2025-01-01' AND order_date < '2026-01-01' GROUP BY customer_id;`
- [x] `SELECT customer_id FROM orders WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01' GROUP BY customer_id HAVING COUNT(*) >= 3;`
- [ ] `SELECT customer_id FROM orders GROUP BY customer_id HAVING COUNT(*) >= 3 AND order_date >= '2025-01-01';`
- [ ] `SELECT customer_id, COUNT(*) >= 3 FROM orders GROUP BY customer_id;`
> The date is a row condition (WHERE), the count is a group condition (HAVING). Aggregates are not allowed in WHERE, and `order_date` in HAVING is neither grouped nor aggregated.
```

```check
What does `COUNT(CASE WHEN status = 'Returned' THEN 1 ELSE 0 END)` return over the 2,957 orders, of which 106 are Returned?
- [ ] 106
- [x] 2957
- [ ] 0
- [ ] 2851
> COUNT counts non-NULL values, and 0 is a value. Every row is counted. Use SUM with ELSE 0, or COUNT with no ELSE, to get 106.
```

```check
Your team runs MySQL 8.0. Which expression counts cancelled orders per group and runs there?
- [ ] `COUNT(*) FILTER (WHERE status = 'Cancelled')`
- [x] `SUM(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END)`
- [ ] `COUNTIF(status = 'Cancelled')`
- [ ] `SUM(status = 'Cancelled')::int`
> MySQL does not support FILTER, COUNTIF is a spreadsheet and BigQuery function, and `::` is PostgreSQL cast syntax. SUM(CASE ...) works everywhere. (MySQL would also accept `SUM(status = 'Cancelled')` without the cast.)
```

```check
`purchasers` is 133 and `visitors` is 725, both integers. In SQLite, what does `ROUND(purchasers / visitors * 100, 2)` return?
- [ ] 18.34
- [x] 0
- [ ] 18
- [ ] NULL
> `133 / 725` is integer division and gives 0 before the multiplication, so the result is 0. Write `100.0 * purchasers / visitors` to get 18.34.
```

```check
Unique customers per channel are Marketplace 227, Online 448 and Store 334, summing to 1,009. Only 534 different customers have ever ordered. Why the difference?
- [ ] COUNT(DISTINCT) is unreliable on large tables
- [x] A customer can order through several channels and is counted once in each, so distinct counts per group overlap
- [ ] Some channels include cancelled orders
- [ ] The channel numbers must be wrong, because distinct counts always add up
> Distinct counts are not additive across groups. The overall unique count needs its own COUNT(DISTINCT customer_id) over all rows.
```

```check
You want each segment's share of customers. Which expression is correct inside `SELECT segment, ... FROM customers GROUP BY segment`?
- [ ] `100.0 * COUNT(*) / COUNT(*)`
- [x] `100.0 * COUNT(*) / (SELECT COUNT(*) FROM customers)`
- [ ] `100.0 * COUNT(*) / SUM(customer_id)`
- [ ] `100 * COUNT(*) / 600`
> Inside a group, COUNT(*) sees only that group, so dividing by it gives 100 for every row. The scalar subquery returns the overall count. Hardcoding 600 breaks when data changes, and `100 * COUNT(*) / 600` is also integer division.
```

```check
This query runs in SQLite. What does it return?

    SELECT product_name, unit_price * 2 AS unit_price
    FROM products
    WHERE unit_price > 20000;

- [ ] Products whose doubled price is above 20,000
- [x] Products whose original price is above 20,000, showing the doubled price
- [ ] An error in SQLite, because aliases cannot be used in WHERE
- [ ] All products
> SQLite resolves a real column before an alias, so WHERE tests the table's `unit_price`. Other databases would also use the column, since WHERE runs before SELECT. Giving an alias the name of an existing column invites exactly this confusion.
```

```check
In which clause is a window function such as `ROW_NUMBER() OVER (...)` evaluated, and what follows from that?
- [ ] In WHERE, so you can filter on it directly
- [ ] In GROUP BY, so it replaces grouping
- [x] In SELECT, after WHERE and HAVING, so filtering on it needs an outer query
- [ ] In ORDER BY, so it can only be used for sorting
> Window functions are computed with the other SELECT expressions, after WHERE, GROUP BY and HAVING. To keep "rank <= 3", compute the rank in an inner query and filter outside.
```
