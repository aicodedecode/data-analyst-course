---
title: Final exam
summary: Forty multiple-choice questions and ten auto-graded SQL tasks on the Brightcart database that test every module of the course.
pass_mark: 75
minutes: 90
---

This exam covers the whole course, from tables and keys to window functions, data modeling, performance and SQL
in the BI and Python stack. Part A has 40 multiple-choice questions worth 1 point each. Part B has 10 SQL tasks on
the Brightcart database worth 2 points each, graded on the rows your query returns. Read every task prompt closely:
it names the columns, filters, rounding and sort the grader expects. Line revenue is always
`quantity * unit_price * (1 - discount)`, and revenue excludes cancelled orders unless a task says otherwise.

## Part A: Multiple choice

```check
`orders.customer_id` is a foreign key that references `customers.customer_id`, and the database enforces it.
What does that guarantee?
- [ ] Every customer has at least one order
- [x] Every non-NULL `customer_id` in `orders` matches an existing row in `customers`
- [ ] Each `customer_id` appears only once in `orders`
- [ ] Orders are stored sorted by `customer_id`
> A foreign key protects referential integrity: the child table cannot point at a parent row that does not exist. It says nothing about how many orders a customer has (zero is allowed) and nothing about uniqueness or storage order. Uniqueness is what a primary key or UNIQUE constraint gives you.
```

```check
You move a query from SQLite to SQL Server. Which version returns the 10 earliest orders in SQL Server?
- [ ] `SELECT * FROM orders ORDER BY order_date LIMIT 10;`
- [x] `SELECT TOP 10 * FROM orders ORDER BY order_date;`
- [ ] `SELECT * FROM orders WHERE ROWNUM <= 10 ORDER BY order_date;`
- [ ] `SELECT * FROM orders ORDER BY order_date LIMIT 10 OFFSET 0;`
> T-SQL uses TOP (or `OFFSET 0 ROWS FETCH NEXT 10 ROWS ONLY` after ORDER BY). LIMIT works in SQLite, PostgreSQL and MySQL but is a syntax error in SQL Server. ROWNUM is Oracle, and in Oracle it is assigned before ORDER BY, so even there that query would not return the earliest orders.
```

```check
What does this query return?

    SELECT DISTINCT region, channel
    FROM orders;

- [ ] One row per region, with an arbitrary channel
- [x] One row per unique combination of region and channel
- [ ] An error, because DISTINCT can apply to only one column
- [ ] Every order, because `order_id` makes each row unique
> DISTINCT applies to the whole select list, so duplicates are judged on the pair (region, channel). It is not a function of the first column, and `order_id` plays no part because it is not selected.
```

```check
An analyst runs `SELECT order_id, order_date FROM orders LIMIT 5;` to get "the first five orders". What is the problem?
- [ ] LIMIT cannot be used without OFFSET
- [ ] It returns the five most recent orders
- [x] Without ORDER BY, the database may return any five rows, and the choice can change between runs
- [ ] Nothing; tables always return rows in primary key order
> A table is an unordered set. Without ORDER BY the engine returns rows in whatever order its plan produces, which often looks like insertion order on a small table but is not guaranteed. Write `ORDER BY order_date, order_id LIMIT 5` to make "first" mean something.
```

```check
The manager asked for **Store-channel orders from the West or North regions**. What does this query return instead?

    SELECT order_id
    FROM orders
    WHERE region = 'West' OR region = 'North' AND channel = 'Store';

- [x] Every West order on any channel, plus North orders from stores
- [ ] Exactly what the manager asked for
- [ ] Only Store orders from the North region
- [ ] An error, because AND and OR cannot be mixed without parentheses
> AND binds tighter than OR, so the condition reads `region = 'West' OR (region = 'North' AND channel = 'Store')`. Write `WHERE (region = 'West' OR region = 'North') AND channel = 'Store'`, or better, `WHERE region IN ('West', 'North') AND channel = 'Store'`.
```

```check
How many rows does this return?

    SELECT order_id
    FROM orders
    WHERE discount_code NOT IN ('SAVE10', NULL);

- [ ] Every order whose code is not SAVE10
- [ ] Every order, because NULL in a list is ignored
- [x] No rows
- [ ] Only the orders with no discount code
> `x NOT IN ('SAVE10', NULL)` means `x <> 'SAVE10' AND x <> NULL`. Any comparison with NULL is unknown, so the whole condition is never true and WHERE keeps nothing. The same trap fires with `NOT IN (subquery)` when the subquery returns a NULL; use NOT EXISTS instead.
```

```check
`order_date` holds values like `'2025-01-31 18:42:10'`. Why does this filter undercount January 2025?

    WHERE order_date BETWEEN '2025-01-01' AND '2025-01-31'

- [ ] BETWEEN excludes both end points
- [x] As text, `'2025-01-31 18:42:10'` sorts after `'2025-01-31'`, so orders placed during January 31 are left out
- [ ] BETWEEN does not work on text columns
- [ ] It counts December 31, 2024 by mistake
> BETWEEN is inclusive, but the upper bound `'2025-01-31'` is midnight at the start of the 31st. Every order later that day is greater than it. Use a half-open range: `order_date >= '2025-01-01' AND order_date < '2025-02-01'`. The same advice holds for timestamp columns in PostgreSQL, SQL Server and MySQL.
```

```check
What does SQLite return?

    SELECT 7 / 2 AS a, 7 / 2.0 AS b;

- [ ] 3.5 and 3.5
- [x] 3 and 3.5
- [ ] 4 and 3.5
- [ ] 3 and 3
> When both operands are integers, `/` performs integer division and truncates toward zero, so `7 / 2` is 3. One REAL operand makes the result REAL. PostgreSQL and SQL Server behave the same way; MySQL is the exception, where `/` always returns a decimal and `DIV` does integer division.
```

```check
What does `SELECT COALESCE(NULL, '', 'n/a');` return?
- [ ] NULL
- [x] An empty string
- [ ] `'n/a'`
- [ ] An error, because the arguments mix NULL and text
> COALESCE returns the first argument that is not NULL. An empty string is a real value, not NULL, so it wins. To treat blanks as missing, convert them first: `COALESCE(NULLIF(TRIM(phone), ''), 'n/a')`. (Oracle is the odd one out: it stores `''` as NULL.)
```

```check
An employee earns 30,00,000 (3,000,000). Which label does this expression give them?

    CASE
      WHEN salary > 1000000 THEN 'High'
      WHEN salary > 2000000 THEN 'Very high'
      ELSE 'Standard'
    END

- [x] `'High'`
- [ ] `'Very high'`
- [ ] `'Standard'`
- [ ] Both `'High'` and `'Very high'`
> CASE checks its WHEN branches from top to bottom and stops at the first true one. 3,000,000 is greater than 1,000,000, so the second branch is never reached. Put the narrowest condition first: `WHEN salary > 2000000` before `WHEN salary > 1000000`.
```

```check
`customers` has 600 rows, and 26 of them have a NULL `email`. What does this return?

    SELECT COUNT(*), COUNT(email)
    FROM customers;

- [ ] 600 and 600
- [x] 600 and 574
- [ ] 574 and 574
- [ ] 600 and 26
> `COUNT(*)` counts rows. `COUNT(column)` counts the rows where that column is not NULL, so it skips the 26 missing emails. This is the quickest completeness check when you profile a new table.
```

```check
Which query lists the regions with more than 500 non-cancelled orders?
- [ ] `SELECT region, COUNT(*) FROM orders WHERE COUNT(*) > 500 AND status <> 'Cancelled' GROUP BY region;`
- [x] `SELECT region, COUNT(*) FROM orders WHERE status <> 'Cancelled' GROUP BY region HAVING COUNT(*) > 500;`
- [ ] `SELECT region, COUNT(*) FROM orders GROUP BY region HAVING status <> 'Cancelled' AND COUNT(*) > 500;`
- [ ] `SELECT region, COUNT(*) FROM orders GROUP BY region HAVING COUNT(*) > 500;`
> Row conditions go in WHERE, which runs before grouping. Conditions on aggregates go in HAVING, which runs after. An aggregate in WHERE is an error, `status` in HAVING is not a grouped column, and the last option forgets to drop cancelled orders.
```

```check
Three employees have `performance_rating` values 4, 2 and NULL. What does `AVG(performance_rating)` return?
- [ ] 2
- [x] 3
- [ ] NULL
- [ ] 6
> Aggregate functions other than `COUNT(*)` ignore NULLs, so AVG divides 4 + 2 by 2, not by 3. If the business wants missing ratings to count as zero, say so and write `AVG(COALESCE(performance_rating, 0))`, which returns 2.
```

```check
This query should list every customer with their 2025 order count, including customers with zero orders. Why do the zero-order customers disappear?

    SELECT c.customer_id, COUNT(o.order_id) AS orders_2025
    FROM customers c
    LEFT JOIN orders o ON o.customer_id = c.customer_id
    WHERE o.order_date >= '2025-01-01'
    GROUP BY c.customer_id;

- [ ] COUNT(o.order_id) skips customers with no orders
- [x] The WHERE condition on `o.order_date` is false for the NULL rows the LEFT JOIN added, so it turns the join into an inner join
- [ ] LEFT JOIN keeps only rows that match in both tables
- [ ] GROUP BY drops customers whose count is zero
> A customer with no orders gets one row with NULLs on the orders side, and `NULL >= '2025-01-01'` is unknown, so WHERE removes it. Move the condition into the join: `LEFT JOIN orders o ON o.customer_id = c.customer_id AND o.order_date >= '2025-01-01'`. Then COUNT(o.order_id) correctly returns 0 for them.
```

```check
An analyst wants the number of orders per region and writes:

    SELECT o.region, COUNT(*) AS orders
    FROM orders o
    JOIN order_items oi ON oi.order_id = o.order_id
    GROUP BY o.region;

What is wrong?
- [ ] Nothing; the join does not change the count
- [x] The join produces one row per order line, so orders with several lines are counted several times
- [ ] COUNT(*) skips orders that have no lines, so the count is too high
- [ ] GROUP BY must list `o.order_id` as well
> Joining a one-row-per-order table to a one-row-per-line table fans out to the line grain. Use `COUNT(DISTINCT o.order_id)`, or count orders without the join. Fan-out is also why you should never SUM an order-level value after joining to lines.
```

```check
Which query returns the customers who have **never** placed an order?
- [x] `SELECT c.customer_id FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id WHERE o.order_id IS NULL;`
- [ ] `SELECT c.customer_id FROM customers c JOIN orders o ON o.customer_id = c.customer_id WHERE o.order_id IS NULL;`
- [ ] `SELECT c.customer_id FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id WHERE o.order_id IS NOT NULL;`
- [ ] `SELECT customer_id FROM orders WHERE customer_id IS NULL;`
> The anti-join pattern keeps every customer, then keeps only those where the orders side came back NULL. An inner join can never produce a NULL `order_id` here, IS NOT NULL returns the customers who did order (once per order), and `orders.customer_id` is never NULL. `WHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id)` is an equally good answer.
```

```check
Department 2 has many employees. What happens when you run this?

    SELECT first_name, salary
    FROM employees
    WHERE salary > (SELECT salary FROM employees WHERE department_id = 2);

- [ ] Every database compares each salary with all of department 2's salaries
- [x] PostgreSQL and SQL Server raise an error because the subquery returns more than one row; SQLite silently uses the first row it gets
- [ ] It returns employees paid more than department 2's average
- [ ] It returns employees paid more than everyone in department 2
> A subquery used as a single value must return at most one row. Decide what you mean and say it: `(SELECT MAX(salary) ...)` for "more than everyone", `(SELECT AVG(salary) ...)` for "more than the average", or `> ALL (subquery)` in databases that support it. Never rely on SQLite's first-row behavior.
```

```check
You need every employee who earns more than the average salary **of their own department**. Which approach is correct?
- [ ] `WHERE salary > (SELECT AVG(salary) FROM employees)`
- [x] `WHERE salary > (SELECT AVG(x.salary) FROM employees x WHERE x.department_id = e.department_id)`, with the outer table aliased `e`
- [ ] `WHERE salary > AVG(salary) GROUP BY department_id`
- [ ] `HAVING salary > AVG(salary)` without a GROUP BY
> The correlated subquery runs once per outer row and computes that row's department average. The first option compares with the company average, and aggregates are not allowed in WHERE. A CTE with `AVG(salary) OVER (PARTITION BY department_id)` is another correct way.
```

```check
When does this recursive CTE stop?

    WITH RECURSIVE chain AS (
      SELECT employee_id, 1 AS lvl FROM employees WHERE manager_id IS NULL
      UNION ALL
      SELECT e.employee_id, c.lvl + 1
      FROM employees e
      JOIN chain c ON e.manager_id = c.employee_id
    )
    SELECT * FROM chain;

- [ ] After a fixed 100 iterations
- [x] When an iteration of the recursive part adds no new rows, which happens once it reaches employees nobody reports to
- [ ] When `lvl` reaches the number of departments
- [ ] Never; it needs a `WHERE lvl < 10` to finish
> Each iteration joins only the rows found in the previous iteration. Once the newest level has no direct reports, the recursive member returns nothing and the CTE ends. A depth guard such as `WHERE c.lvl < 20` is still wise when the data could contain a cycle, which would otherwise loop forever.
```

```check
What does this return?

    SELECT city FROM stores
    UNION
    SELECT city FROM customers;

- [ ] Only the cities that have both a store and a customer
- [x] Each city that appears in either table, listed once
- [ ] Every store city followed by every customer city, duplicates included
- [ ] An error, because the two tables have different numbers of rows
> UNION stacks the two results and removes duplicate rows. UNION ALL would keep the duplicates, and INTERSECT would return only the cities in both. The inputs need the same number of compatible columns, not the same number of rows.
```

```check
Which query returns the customers who ordered in 2024 but not in 2025?
- [ ] `SELECT customer_id FROM orders WHERE order_date >= '2024-01-01' AND order_date < '2025-01-01' AND order_date >= '2025-01-01';`
- [x] `SELECT customer_id FROM orders WHERE order_date >= '2024-01-01' AND order_date < '2025-01-01' EXCEPT SELECT customer_id FROM orders WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01';`
- [ ] `SELECT customer_id FROM orders WHERE order_date >= '2024-01-01' AND order_date < '2025-01-01' INTERSECT SELECT customer_id FROM orders WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01';`
- [ ] `SELECT customer_id FROM orders WHERE order_date >= '2024-01-01' AND order_date < '2025-01-01' UNION SELECT customer_id FROM orders WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01';`
> EXCEPT keeps the rows of the first query that do not appear in the second, with duplicates removed. INTERSECT gives customers active in both years, UNION gives customers active in either, and the first option asks one row to be in two years at once, so it returns nothing. Oracle spells EXCEPT as MINUS (Oracle 21c accepts both).
```

```check
You write `SUM(amount) OVER (ORDER BY txn_date)` with no frame clause, and several rows share the same `txn_date`. What happens on those rows?
- [ ] The query fails until you add a frame
- [ ] The total grows one row at a time, exactly as with ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
- [x] They all show the same running total, which already includes every row of that date
- [ ] Only the first row of each date gets a value; the rest are NULL
> With ORDER BY and no frame, the default is `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, and RANGE treats rows with equal sort values as peers that enter the frame together. Write `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` with a unique tie-breaker in ORDER BY when you want the total to grow row by row.
```

```check
Monthly revenue is 100, 120 and 90 for January, February and March. What does this return for the three months, in order?

    revenue - LAG(revenue) OVER (ORDER BY month)

- [ ] 0, 20, -30
- [x] NULL, 20, -30
- [ ] 20, -30, NULL
- [ ] 100, 20, -30
> January has no previous row, so LAG returns NULL and the subtraction is NULL. `LEAD(revenue) - revenue` would look forward instead and return 20, -30, NULL. If the report needs a value in the first row, use `LAG(revenue, 1, 0)`, but think about whether "change from zero" is honest.
```

```check
Which expression is a 3-month moving average of monthly revenue (the current month and the two before it), with one row per month?
- [ ] `AVG(revenue) OVER (ORDER BY month ROWS BETWEEN 3 PRECEDING AND CURRENT ROW)`
- [x] `AVG(revenue) OVER (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)`
- [ ] `AVG(revenue) OVER (PARTITION BY month)`
- [ ] `AVG(revenue) OVER (ORDER BY month ROWS BETWEEN CURRENT ROW AND 2 FOLLOWING)`
> `2 PRECEDING AND CURRENT ROW` is three rows. `3 PRECEDING` is four, PARTITION BY month averages each month with itself, and `2 FOLLOWING` looks into the future. Make sure there is exactly one row per month (fill empty months with a date spine) so "two rows back" means two months back.
```

```check
`raw_leads` contains the same person several times, with emails such as `' Asha.Rao@Example.com'` and `'asha.rao@example.com'`. You want to keep one row per person. Which approach is right?
- [ ] `SELECT DISTINCT * FROM raw_leads`
- [ ] `GROUP BY email`
- [x] `ROW_NUMBER() OVER (PARTITION BY LOWER(TRIM(email)) ORDER BY lead_id)` in a CTE, then keep `rn = 1`
- [ ] `DELETE FROM raw_leads WHERE email IS NULL`
> Duplicates in messy data are rarely identical rows, so DISTINCT and GROUP BY on the raw column miss them. Normalize the key first (trim and lowercase), number the rows inside each key with a deterministic ORDER BY, and keep the first. Decide separately what to do with NULL emails, which would all land in one partition.
```

```check
Why does `SUM(CAST(deal_value AS REAL))` on `raw_leads` give a total that is far too low in SQLite?
- [ ] CAST to REAL rounds every value down to the nearest thousand
- [x] SQLite converts only the leading numeric part, so `'₹203,000'` becomes 0, `'150k'` becomes 150 and `'N/A'` becomes 0, all without an error
- [ ] SUM ignores values that came from a CAST
- [ ] REAL cannot store values above 1,00,000
> SQLite's CAST reads digits from the start of the string and stops at the first character it cannot use; if none are usable the result is 0. PostgreSQL and SQL Server would raise an error instead (or return NULL with `TRY_CAST`). Clean the text first: remove `₹` and commas, expand `k`, and turn `''` and `'N/A'` into NULL.
```

```check
Your monthly revenue report for a small store skips months with no orders, so the chart's x-axis jumps from March to May. What is the standard fix?
- [ ] Add `ORDER BY month` to the query
- [ ] Use `GROUP BY month WITH ROLLUP`
- [x] Generate one row per month (a recursive CTE or a calendar table), LEFT JOIN the monthly revenue to it and show `COALESCE(revenue, 0)`
- [ ] Change the INNER JOIN between orders and order_items to a FULL OUTER JOIN
> GROUP BY can only return groups that exist in the data. A date spine supplies the missing months, the LEFT JOIN keeps them, and COALESCE turns their NULL revenue into 0. Moving averages and month-over-month changes depend on this, since LAG counts rows, not months.
```

```check
In a cohort retention table, how should each customer's cohort be assigned?
- [ ] The month of each order, so a customer can belong to several cohorts
- [x] The month of the customer's first order, computed once with `MIN(order_date)` per customer
- [ ] The month of the customer's most recent order
- [ ] The month with the customer's highest spend
> A cohort is a fixed group defined by a start event, so each customer belongs to exactly one. Compute the first order per customer, then measure activity in the months after it (month 0, month 1, and so on). Assigning cohorts per order counts the same person in many cohorts and makes retention meaningless.
```

```check
An analyst computes conversion from product view to purchase as `COUNT(*)` of `purchase` events divided by `COUNT(*)` of `product_view` events in `web_events`. What is the main problem?
- [ ] COUNT(*) cannot be divided
- [x] It counts events, not visitors: someone who views ten products counts ten times in the denominator, so the rate describes clicks rather than people
- [ ] Purchases should be divided by checkouts, never by product views
- [ ] It must use `SUM` instead of `COUNT`
> Funnels usually measure people (or sessions) who reached each step: `COUNT(DISTINCT anonymous_id)` per step, ideally requiring that the later step happened after the earlier one. Event ratios are legitimate too, but they answer a different question, so name the unit in the report.
```

```check
In a star schema for Brightcart sales, which statement is correct?
- [ ] `products` is the fact table because it holds prices
- [x] `order_items` is a fact table at one row per order line, and `products`, `customers` and `stores` are dimensions it points to
- [ ] Dimension tables hold the numeric measures, and fact tables hold descriptive text
- [ ] A star schema keeps all data in one wide table with no keys
> Fact tables record events at a declared grain and hold the measures (quantity, price, discount) plus foreign keys. Dimensions describe the who, what and where, and are what you filter and group by. Power BI and most BI tools are designed around this shape.
```

```check
A customer moves from Pune to Delhi. The business wants 2024 sales to stay credited to Pune and later sales to Delhi. Which slowly changing dimension type does that require?
- [ ] Type 1: overwrite the city in place
- [x] Type 2: close the current customer row (set its end date) and insert a new row with Delhi, its own surrogate key and a new start date
- [ ] Type 0: keep the original city forever and ignore the move
- [ ] Delete the customer and recreate them
> Type 1 overwrites history, so every past sale would move to Delhi. Type 2 keeps one row per version with validity dates, and each fact row points to the version that was current when the sale happened.
```

```check
Money moves between two accounts with two UPDATE statements. How do you make sure either both changes are saved or neither is?
- [ ] Run the two statements in one line separated by a semicolon
- [x] Wrap them in a transaction: `BEGIN;` the two updates, then `COMMIT;`, or `ROLLBACK;` if anything fails
- [ ] Add an index on the account column
- [ ] Put the updates inside a view
> Atomicity is the A in ACID: a transaction is all or nothing. Statements on one line are still separate statements, and in autocommit mode the first one would be saved even if the second failed.
```

```check
The task is "raise the list price of Books by 10%". What does this statement do?

    UPDATE products
    SET unit_price = unit_price * 1.10;

- [ ] Raises only Books prices, because the WHERE clause is optional
- [x] Raises the price of every product in the table
- [ ] Fails, because UPDATE needs a WHERE clause
- [ ] Shows the new prices without saving them
> UPDATE and DELETE without WHERE touch every row. Add `WHERE category = 'Books'`, and build the habit of running the same WHERE in a SELECT first, inside a transaction you can roll back.
```

```check
What does a regular (non-materialized) view store?
- [ ] A copy of the result rows, refreshed every night
- [x] Only the query definition; the database runs it each time you select from the view
- [ ] An index that speeds up the base tables
- [ ] A backup of the base tables at the moment it was created
> A view is a saved query with a name, so it always reflects the current data and costs whatever the underlying query costs. A materialized view (PostgreSQL, Oracle; indexed views in SQL Server) stores the results and must be refreshed.
```

```check
`orders` has an index on `order_date`. Which filter lets the database use it to find 2025 orders?
- [ ] `WHERE strftime('%Y', order_date) = '2025'`
- [ ] `WHERE substr(order_date, 1, 4) = '2025'`
- [x] `WHERE order_date >= '2025-01-01' AND order_date < '2026-01-01'`
- [ ] `WHERE order_date LIKE '%2025%'`
> A filter is sargable when it compares the bare indexed column with a value or range. Wrapping the column in a function, or a LIKE pattern that starts with `%`, forces the engine to compute the expression for every row. The half-open range is index-friendly and correct for timestamps.
```

```check
In SQLite's `EXPLAIN QUERY PLAN` output, which line shows that the lookup uses an index instead of reading the whole table?
- [ ] `SCAN orders`
- [x] `SEARCH orders USING INDEX idx_orders_customer (customer_id=?)`
- [ ] `USE TEMP B-TREE FOR ORDER BY`
- [ ] `SCAN CONSTANT ROW`
> SEARCH with USING INDEX means the engine jumps to matching rows through the index. SCAN reads every row, and a temp B-tree means an extra sort step. In PostgreSQL the equivalents are Index Scan versus Seq Scan in `EXPLAIN` output.
```

```check
`salary_history` has one row per employee per salary change. Which query returns each employee's **current** salary?
- [x] Rank with `ROW_NUMBER() OVER (PARTITION BY employee_id ORDER BY effective_date DESC)` in a CTE and keep `rn = 1`
- [ ] Rank with `ROW_NUMBER() OVER (PARTITION BY employee_id ORDER BY effective_date)` in a CTE and keep `rn = 1`
- [ ] `SELECT employee_id, MAX(salary) FROM salary_history GROUP BY employee_id`
- [ ] `SELECT DISTINCT employee_id, salary FROM salary_history`
> Latest record per key means sorting each key's rows newest first and keeping the first. Ascending order returns the hiring salary, MAX(salary) returns the highest salary ever, which is not the latest if pay was ever cut, and DISTINCT returns every salary each person has had.
```

```check
A customer logged in on October 10, 11, 12, 15 and 16. You compute `julianday(login_date) - ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY login_date)` and group by that value. What do you get?
- [ ] One streak of 5 days
- [x] Two streaks: 3 days (10 to 12) and 2 days (15 to 16)
- [ ] Five streaks of 1 day each
- [ ] Two streaks: 2 days and 3 days, because ROW_NUMBER restarts after a gap
> Within a run of consecutive dates, the date and the row number both rise by 1, so their difference is constant. The gap after the 12th makes the date jump by 3 while the row number rises by 1, so the difference changes and a new island starts. That is the gaps-and-islands trick.
```

```check
A Power BI report shows monthly revenue by region, and the source `order_items` table has 50 million rows. What is the better design?
- [ ] Import all 50 million raw rows and build every calculation in DAX
- [x] Create a SQL view (or a query that folds to the database) at the grain the report needs, such as one row per month, region and category, and import that
- [ ] Export the table to Excel and connect Power BI to the file
- [ ] Use DirectQuery against the raw table with no aggregation
> Do heavy joins and aggregation where the data lives, then load only the grain the visuals need. The model stays small and refreshes quickly. Keep the grain fine enough for the slicers the report must support, or you will rebuild the view next week.
```

```check
In Python, which way of running a filtered query with pandas and `sqlite3` is safe from SQL injection?
- [ ] `pd.read_sql(f"SELECT * FROM orders WHERE region = '{region}'", con)`
- [ ] `pd.read_sql("SELECT * FROM orders WHERE region = '" + region + "'", con)`
- [x] `pd.read_sql("SELECT * FROM orders WHERE region = ?", con, params=(region,))`
- [ ] `pd.read_sql("SELECT * FROM orders WHERE region = %s" % region, con)`
> Parameters are sent separately from the SQL text, so a value such as `West' OR '1'='1` is treated as data, not code. sqlite3 uses `?` placeholders; psycopg (PostgreSQL) uses `%s` passed through `params`, which is different from Python's `%` string formatting in the last option.
```

## Part B: SQL tasks

```exercise
title: Active products by category
level: Easy
topic: aggregation
ordered: true
For each product category, count the **active** products (`is_active = 1`) and their average list price. Return
`category`, `active_products` and `avg_unit_price` (the average `unit_price` of the active products, rounded to 2
decimals). One row per category, sorted by `category` A to Z.
--- hint
Filter with WHERE before grouping, then `GROUP BY category` with `COUNT(*)` and `ROUND(AVG(unit_price), 2)`.
--- solution
SELECT category,
       COUNT(*) AS active_products,
       ROUND(AVG(unit_price), 2) AS avg_unit_price
FROM products
WHERE is_active = 1
GROUP BY category
ORDER BY category;
--- explain
WHERE removes discontinued products before grouping, so both the count and the average describe active products only.
Category names are unique, so sorting by `category` fully determines the order.
```

```exercise
title: Missing emails by segment
level: Easy
topic: NULL handling
ordered: true
Marketing wants to know how complete the email list is. For each customer `segment`, return `segment`, `customers`
(number of customers), `missing_email` (customers whose `email` is NULL) and `missing_email_pct` (missing_email as a
percentage of customers, rounded to 1 decimal, so 4.9 means 4.9%). One row per segment, sorted by `segment` A to Z.
--- hint
`COUNT(*) - COUNT(email)` counts the NULLs. Multiply by `100.0` before dividing to avoid integer division.
--- solution
SELECT segment,
       COUNT(*) AS customers,
       COUNT(*) - COUNT(email) AS missing_email,
       ROUND(100.0 * (COUNT(*) - COUNT(email)) / COUNT(*), 1) AS missing_email_pct
FROM customers
GROUP BY segment
ORDER BY segment;
--- explain
`COUNT(email)` skips NULLs, so the difference from `COUNT(*)` is the number of missing emails. `SUM(email IS NULL)` or
`SUM(CASE WHEN email IS NULL THEN 1 ELSE 0 END)` work too. Without `100.0`, SQLite would divide two integers and
return 0.
```

```exercise
title: 2025 sign-ups who never ordered
level: Medium
topic: anti join
ordered: false
Find customers who signed up in 2025 (`signup_date` from `2025-01-01` to `2025-12-31`) and have **no orders at all**
in `orders`, with any status. Return `customer_id`, `first_name`, `last_name` and `signup_date`, one row per customer.
Row order does not matter.
--- hint
Use `NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id)` or a LEFT JOIN that keeps rows where
the order side is NULL.
--- solution
SELECT c.customer_id, c.first_name, c.last_name, c.signup_date
FROM customers c
WHERE c.signup_date >= '2025-01-01'
  AND c.signup_date <  '2026-01-01'
  AND NOT EXISTS (
    SELECT 1
    FROM orders o
    WHERE o.customer_id = c.customer_id
  );
--- explain
NOT EXISTS stops at the first matching order and never trips over NULLs. The LEFT JOIN version is
`LEFT JOIN orders o ON o.customer_id = c.customer_id ... WHERE o.order_id IS NULL`; an INNER JOIN could never find
these customers.
```

```exercise
title: 2025 orders and revenue by channel
level: Medium
topic: joins
ordered: true
For orders placed in 2025 (`order_date` from `2025-01-01` up to but not including `2026-01-01`) that are not
cancelled (`status <> 'Cancelled'`), return `channel`, `orders` (the number of distinct orders) and `revenue` (the
sum of line revenue, rounded to 2 decimals). One row per channel, sorted by revenue from highest to lowest.
--- hint
Join `orders` to `order_items`. After the join there is one row per line, so count orders with
`COUNT(DISTINCT o.order_id)`.
--- solution
SELECT o.channel,
       COUNT(DISTINCT o.order_id) AS orders,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-01-01'
  AND o.order_date <  '2026-01-01'
GROUP BY o.channel
ORDER BY revenue DESC, o.channel;
--- explain
The join fans out to one row per order line, which is right for summing revenue and wrong for counting orders, hence
COUNT(DISTINCT). The three channel totals are all different, and `channel` is added as a tie-breaker anyway so the order
is fully determined.
```

```exercise
title: Return rate by category
level: Medium
topic: outer joins
ordered: true
For each product category, measure how often order lines come back. Consider only lines from orders that are not
cancelled. Return `category`, `order_lines` (number of such lines), `returned_lines` (how many of those lines have a
row in `returns`) and `return_rate_pct` (returned_lines as a percentage of order_lines, rounded to 2 decimals). One
row per category, sorted by `return_rate_pct` from highest to lowest, then by `category` A to Z.
--- hint
Join `order_items` to `orders` and `products`, then LEFT JOIN `returns` on `order_item_id`. `COUNT(r.return_id)`
counts only the matched returns. Each order line is returned at most once.
--- solution
SELECT p.category,
       COUNT(*) AS order_lines,
       COUNT(r.return_id) AS returned_lines,
       ROUND(100.0 * COUNT(r.return_id) / COUNT(*), 2) AS return_rate_pct
FROM order_items oi
JOIN orders o   ON o.order_id = oi.order_id
JOIN products p ON p.product_id = oi.product_id
LEFT JOIN returns r ON r.order_item_id = oi.order_item_id
WHERE o.status <> 'Cancelled'
GROUP BY p.category
ORDER BY return_rate_pct DESC, p.category;
--- explain
The LEFT JOIN keeps lines that were never returned, and COUNT on a column from `returns` counts only the matches. An
inner join to `returns` would make every category's rate 100%.
```

```exercise
title: Product revenue, actual versus budget
level: Medium
topic: join pitfalls
ordered: true
Finance wants 2025 product revenue (account `4000`) by cost center compared with budget. Actual revenue is the sum of
`gl_transactions.amount` for account 4000 with `txn_date` in 2025. Budget is the sum of `budgets.budget_amount` for
account 4000 with `budget_month` from `2025-01` to `2025-12`. Return `cost_center`, `actual` and `budget` (both
rounded to 2 decimals), `variance` (actual minus budget, rounded to 2 decimals) and `variance_pct` (variance as a
percentage of budget, rounded to 1 decimal). One row per cost center, sorted by `cost_center` A to Z.
--- hint
Aggregate each table to one row per cost center in its own CTE, then join the two CTEs. Joining the raw tables first
would repeat every transaction once per budget month.
--- solution
WITH actuals AS (
  SELECT cost_center, SUM(amount) AS actual
  FROM gl_transactions
  WHERE account_id = 4000
    AND txn_date >= '2025-01-01'
    AND txn_date <  '2026-01-01'
  GROUP BY cost_center
),
plan AS (
  SELECT cost_center, SUM(budget_amount) AS budget
  FROM budgets
  WHERE account_id = 4000
    AND budget_month BETWEEN '2025-01' AND '2025-12'
  GROUP BY cost_center
)
SELECT a.cost_center,
       ROUND(a.actual, 2) AS actual,
       ROUND(p.budget, 2) AS budget,
       ROUND(a.actual - p.budget, 2) AS variance,
       ROUND(100.0 * (a.actual - p.budget) / p.budget, 1) AS variance_pct
FROM actuals a
JOIN plan p ON p.cost_center = a.cost_center
ORDER BY a.cost_center;
--- explain
The two tables have different grains: transactions are daily postings, budgets are monthly. Aggregating each to the
same grain (one row per cost center) before joining avoids fan-out, which would otherwise multiply both sums. Revenue
is positive in the ledger, so a positive variance means revenue beat the plan.
```

```exercise
title: Month-over-month revenue in 2025
level: Hard
topic: window functions
ordered: true
Build a 2025 monthly revenue trend. For each month of 2025 (orders not cancelled, `order_date` in 2025), return
`month` as `YYYY-MM`, `revenue` (rounded to 2 decimals), `prev_revenue` (the previous month's revenue within 2025,
rounded to 2 decimals; NULL for 2025-01) and `mom_pct` (percentage change from the previous month, computed from the
unrounded revenues and rounded to 1 decimal; NULL for 2025-01). One row per month, sorted by `month` ascending.
--- hint
Aggregate to one row per month in a CTE with `strftime('%Y-%m', o.order_date)`, then use
`LAG(revenue) OVER (ORDER BY month)` in the outer query.
--- solution
WITH monthly AS (
  SELECT strftime('%Y-%m', o.order_date) AS month,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY strftime('%Y-%m', o.order_date)
),
with_prev AS (
  SELECT month, revenue,
         LAG(revenue) OVER (ORDER BY month) AS prev_revenue
  FROM monthly
)
SELECT month,
       ROUND(revenue, 2) AS revenue,
       ROUND(prev_revenue, 2) AS prev_revenue,
       ROUND(100.0 * (revenue - prev_revenue) / prev_revenue, 1) AS mom_pct
FROM with_prev
ORDER BY month;
--- explain
Because the WHERE clause keeps only 2025, LAG has nothing before January and returns NULL, which makes `mom_pct` NULL
too. Every month of 2025 has orders, so LAG's "previous row" really is the previous month; with gaps you would add a
date spine first.
```

```exercise
title: Top 3 products per category in 2025
level: Hard
topic: top N per group
ordered: true
For each category, find the **three products with the highest 2025 revenue** (orders not cancelled, `order_date` in
2025). Return `category`, `product_rank` (1 to 3), `product_name` and `revenue` (rounded to 2 decimals), exactly three
rows per category. If two products tie on revenue, the lower `product_id` ranks higher. Sort by `category` A to Z,
then by `product_rank`.
--- hint
Aggregate to one row per product, then number the products inside each category with
`ROW_NUMBER() OVER (PARTITION BY category ORDER BY revenue DESC, product_id)` and keep numbers 1 to 3.
--- solution
WITH product_rev AS (
  SELECT p.category, p.product_id, p.product_name,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  JOIN products p     ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY p.category, p.product_id, p.product_name
),
ranked AS (
  SELECT category, product_id, product_name, revenue,
         ROW_NUMBER() OVER (PARTITION BY category
                            ORDER BY revenue DESC, product_id) AS product_rank
  FROM product_rev
)
SELECT category, product_rank, product_name, ROUND(revenue, 2) AS revenue
FROM ranked
WHERE product_rank <= 3
ORDER BY category, product_rank;
--- explain
The ranking must happen in a CTE because WHERE runs before window functions. ROW_NUMBER with a tie-breaker guarantees
exactly three rows per category; RANK or DENSE_RANK could return more when products tie.
```

```exercise
title: Long app login streaks
level: Hard
topic: gaps and islands
ordered: true
The app team wants to study its most loyal users. A streak is a run of consecutive calendar days on which a customer
appears in `app_logins`. Return every streak of **14 days or longer**: `customer_id`, `streak_start` (first date),
`streak_end` (last date) and `streak_days` (number of days in the streak). A customer can have more than one such
streak. Sort by `streak_days` from longest to shortest, then by `customer_id`, then by `streak_start`.
--- hint
Within a streak, `julianday(login_date) - ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY login_date)` stays the
same. Group by `customer_id` and that value, then keep groups with `COUNT(*) >= 14`.
--- solution
WITH numbered AS (
  SELECT customer_id, login_date,
         julianday(login_date)
           - ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY login_date) AS grp
  FROM app_logins
)
SELECT customer_id,
       MIN(login_date) AS streak_start,
       MAX(login_date) AS streak_end,
       COUNT(*) AS streak_days
FROM numbered
GROUP BY customer_id, grp
HAVING COUNT(*) >= 14
ORDER BY streak_days DESC, customer_id, streak_start;
--- explain
`app_logins` has one row per customer per day (its primary key), so consecutive dates rise in step with the row number
and their difference identifies the island. HAVING filters islands after grouping. Customer 77 has two qualifying
streaks, so `customer_id` alone does not identify a row; `streak_start` makes the sort fully unique.
```

```exercise
title: 90-day repeat rate by 2024 cohort
level: Hard
topic: cohorts
ordered: true
Group customers into cohorts by the month of their **first non-cancelled order**, and keep the cohorts whose first
order was placed in 2024. A customer counts as a repeat buyer if they placed another non-cancelled order **after** their
first order and no more than 90 days later, comparing full timestamps: `order_date > first_order` and
`order_date <= datetime(first_order, '+90 days')`. Return `cohort_month` (`YYYY-MM`), `customers` (cohort size),
`repeat_customers` and `repeat_pct` (repeat_customers as a percentage of customers, rounded to 1 decimal). One row
per cohort month, sorted by `cohort_month` ascending.
--- hint
CTE 1: each customer's `MIN(order_date)` among non-cancelled orders. CTE 2: for each customer whose first order is in
2024, flag with `EXISTS` (or a join and `MAX`) whether a qualifying second order exists. Then group by cohort month.
--- solution
WITH valid AS (
  SELECT order_id, customer_id, order_date
  FROM orders
  WHERE status <> 'Cancelled'
),
firsts AS (
  SELECT customer_id, MIN(order_date) AS first_order
  FROM valid
  GROUP BY customer_id
),
flagged AS (
  SELECT f.customer_id,
         strftime('%Y-%m', f.first_order) AS cohort_month,
         EXISTS (
           SELECT 1
           FROM valid v
           WHERE v.customer_id = f.customer_id
             AND v.order_date > f.first_order
             AND v.order_date <= datetime(f.first_order, '+90 days')
         ) AS is_repeat
  FROM firsts f
  WHERE f.first_order >= '2024-01-01'
    AND f.first_order <  '2025-01-01'
)
SELECT cohort_month,
       COUNT(*) AS customers,
       SUM(is_repeat) AS repeat_customers,
       ROUND(100.0 * SUM(is_repeat) / COUNT(*), 1) AS repeat_pct
FROM flagged
GROUP BY cohort_month
ORDER BY cohort_month;
--- explain
The cohort is fixed by each customer's first order, so filter on that first order date, not on every order in 2024. In
SQLite EXISTS returns 1 or 0, which SUM can add up; in PostgreSQL write `CASE WHEN EXISTS (...) THEN 1 ELSE 0 END`.
The window is defined on timestamps because a day-based rule moves a few customers across the 90-day boundary.
```
