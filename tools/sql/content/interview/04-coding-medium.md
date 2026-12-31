---
title: "Coding problems: medium"
summary: Twenty problems at the level of a typical analyst technical round, built on window functions, CTEs, conditional aggregation and multi-step logic such as top-N per group, growth rates, streaks and percentiles.
---

Medium problems are where most analyst interviews are decided. Each one needs two or three steps, usually a CTE
that builds an intermediate table and a window function or conditional aggregate on top. Before you write code,
state the grain of each step ("one row per customer per month") and how you will handle ties and NULLs. That
narration is half of what the interviewer is scoring.

Unless a problem says otherwise, revenue is `quantity * unit_price * (1 - discount)` from `order_items`, and
cancelled orders are excluded. A current employee has `termination_date IS NULL`.

```exercise
title: Top three products per category
level: Medium
topic: Window functions
company: E-commerce
ordered: true
For 2025 (orders placed in 2025, cancelled excluded), find the **three highest-revenue products in each
category**. Return `category`, `product_name`, `revenue` (rounded to 2 decimals) and `rank_in_category` (1 =
highest). Use `ROW_NUMBER()` so each category has exactly three rows, breaking revenue ties by `product_id`.
Sort by `category`, then `rank_in_category`.
--- hint
Aggregate revenue per product in a CTE, number the products within each category, then keep numbers 1 to 3.
--- solution
WITH product_revenue AS (
  SELECT p.product_id, p.category, p.product_name,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM order_items AS oi
  JOIN orders AS o ON o.order_id = oi.order_id
  JOIN products AS p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY p.product_id, p.category, p.product_name
),
ranked AS (
  SELECT *,
         ROW_NUMBER() OVER (PARTITION BY category ORDER BY revenue DESC, product_id) AS rank_in_category
  FROM product_revenue
)
SELECT category, product_name, ROUND(revenue, 2) AS revenue, rank_in_category
FROM ranked
WHERE rank_in_category <= 3
ORDER BY category, rank_in_category;
--- explain
Top-N per group is always: aggregate, rank within a partition, filter the rank in an outer query. You cannot
filter a window function in the same SELECT's WHERE, because WHERE runs before window functions; hence the CTE.
(Snowflake, BigQuery and DuckDB offer `QUALIFY` for this; SQLite, PostgreSQL, SQL Server and MySQL do not.)

`RANK()` or `DENSE_RANK()` would return more than three rows when products tie, which is sometimes what the
business wants; say which you chose. `GROUP BY category ... LIMIT 3` returns three rows in total, not per category.
```

```exercise
title: Month-over-month revenue growth
level: Medium
topic: Window functions
company: E-commerce
ordered: true
For each month of **2025**, return `month` (`YYYY-MM`), `revenue`, `prev_revenue` (the previous month's revenue)
and `mom_growth_pct` (percentage change from the previous month). Round all money and percentages to 2 decimals.
January's `prev_revenue` and `mom_growth_pct` are NULL. Sort by `month`.
--- hint
Build monthly revenue in a CTE, then use `LAG(revenue) OVER (ORDER BY month)`.
--- solution
WITH monthly AS (
  SELECT strftime('%Y-%m', o.order_date) AS month,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY strftime('%Y-%m', o.order_date)
)
SELECT month,
       ROUND(revenue, 2) AS revenue,
       ROUND(LAG(revenue) OVER (ORDER BY month), 2) AS prev_revenue,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month))
             / LAG(revenue) OVER (ORDER BY month), 2) AS mom_growth_pct
FROM monthly
ORDER BY month;
--- explain
`LAG` reads the previous row in the window order, so growth is `(current - previous) / previous`. Round only at
the end: computing growth from already-rounded values introduces small errors.

Two traps: if a month had no sales it would be missing, and `LAG` would silently compare to two months back (fill
a calendar first when gaps are possible); and filtering the CTE to 2025 makes January's previous value NULL even
though December 2024 exists. That is what this prompt asks for, but in a real report you would compute over
2024-2025 and filter afterwards.
```

```exercise
title: Ten days in a row
level: Medium
topic: Window functions
company: Consumer apps
ordered: false
`app_logins` has one row per customer per day they opened the app. Return the `customer_id` of every customer who
logged in on **at least ten consecutive days** at some point. Each customer appears once.
--- hint
Within each customer's dates in order, if the login nine rows ahead is exactly nine days later, the ten days from
here to there are all present (there is at most one row per day).
--- solution
WITH nxt AS (
  SELECT customer_id, login_date,
         LEAD(login_date, 9) OVER (PARTITION BY customer_id ORDER BY login_date) AS login_plus_9
  FROM app_logins
)
SELECT DISTINCT customer_id
FROM nxt
WHERE login_plus_9 = date(login_date, '+9 days');
--- explain
Because the primary key guarantees one row per customer per day, "nine rows later is nine days later" can only
happen if every day in between is also present. `LEAD(x, 9)` looks nine rows ahead within the partition. If
duplicates per day were possible, you would deduplicate first (`SELECT DISTINCT customer_id, login_date`).

Chaining self joins (`b.login_date = date(a.login_date, '+1 day')`, and so on) works for three days but not for
ten. Comparing `LEAD(login_date, 9)` to `login_date + 9` fails in SQLite because dates are text; use
`date(..., '+9 days')`.
For streaks of any length, use the gaps-and-islands technique from the hard set.
```

```exercise
title: Running revenue total
level: Medium
topic: Window functions
company: Fintech
ordered: true
For each month of **2025**, return `month` (`YYYY-MM`), `revenue` and `running_revenue` (cumulative revenue from
January through that month), both rounded to 2 decimals. Sort by `month`.
--- hint
`SUM(revenue) OVER (ORDER BY month)` over a monthly CTE.
--- solution
WITH monthly AS (
  SELECT strftime('%Y-%m', o.order_date) AS month,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY strftime('%Y-%m', o.order_date)
)
SELECT month,
       ROUND(revenue, 2) AS revenue,
       ROUND(SUM(revenue) OVER (ORDER BY month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS running_revenue
FROM monthly
ORDER BY month;
--- explain
With an `ORDER BY` and no frame, the default frame is `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, which
treats rows with equal sort values as peers and adds them all at once. Months are unique here so the result is
the same, but writing `ROWS` explicitly avoids surprises when the sort key has duplicates (for example, a running
total over order dates with several orders per day).
```

```exercise
title: Top two salaries in each department
level: Medium
topic: Window functions
company: HR tech
ordered: false
For **current** employees, return everyone whose salary is among the **two highest distinct salaries** in their
department. Return `department_name`, `first_name`, `last_name`, `salary` and `salary_rank` (1 = highest; people
with the same salary share a rank, and the next distinct salary gets the next number).
--- hint
That ranking rule is `DENSE_RANK()`. Partition by department, order by salary descending.
--- solution
WITH ranked AS (
  SELECT d.department_name, e.first_name, e.last_name, e.salary,
         DENSE_RANK() OVER (PARTITION BY e.department_id ORDER BY e.salary DESC) AS salary_rank
  FROM employees AS e
  JOIN departments AS d ON d.department_id = e.department_id
  WHERE e.termination_date IS NULL
)
SELECT department_name, first_name, last_name, salary, salary_rank
FROM ranked
WHERE salary_rank <= 2;
--- explain
`DENSE_RANK` gives 1, 1, 2 for salaries 50, 50, 40, so "top two distinct salaries" keeps all three people.
`RANK` would give 1, 1, 3 and drop the 40; `ROW_NUMBER` would keep only two people and pick one of the tied
pair arbitrarily. Departments with one current employee (Executive) return one row.
```

```exercise
title: Products bought together
level: Medium
topic: Self joins
company: E-commerce
ordered: true
Find pairs of different products that appear in the **same non-cancelled order** at least **7** times. Return
`product_a` and `product_b` (product names, where `product_a` is the product with the smaller `product_id`) and
`orders_together` (the number of orders containing both). Sort by `orders_together` descending, then
`product_a`, then `product_b`.
--- hint
Join `order_items` to itself on `order_id` with `a.product_id < b.product_id` so each pair is counted once.
--- solution
SELECT pa.product_name AS product_a,
       pb.product_name AS product_b,
       COUNT(DISTINCT a.order_id) AS orders_together
FROM order_items AS a
JOIN order_items AS b
  ON b.order_id = a.order_id
 AND a.product_id < b.product_id
JOIN orders AS o ON o.order_id = a.order_id
JOIN products AS pa ON pa.product_id = a.product_id
JOIN products AS pb ON pb.product_id = b.product_id
WHERE o.status <> 'Cancelled'
GROUP BY a.product_id, b.product_id, pa.product_name, pb.product_name
HAVING COUNT(DISTINCT a.order_id) >= 7
ORDER BY orders_together DESC, product_a, product_b;
--- explain
The `<` condition removes self-pairs (A, A) and mirror pairs (B, A), so each unordered pair is counted once.
With `<>` instead, every pair appears twice. `COUNT(DISTINCT order_id)` protects against an order that lists the
same product on two lines. This is the basis of market-basket analysis; the next step is support and lift
(pair count relative to each product's own order count).
```

```exercise
title: Repeat purchase rate
level: Medium
topic: CTEs
company: E-commerce
ordered: false
Among customers with at least one non-cancelled order, what share placed **two or more** non-cancelled orders?
Return one row with `customers_with_orders`, `repeat_customers` and `repeat_rate_pct` (rounded to 2 decimals).
--- hint
Count orders per customer in a CTE, then aggregate over that CTE with a conditional count.
--- solution
WITH per_customer AS (
  SELECT customer_id, COUNT(*) AS orders
  FROM orders
  WHERE status <> 'Cancelled'
  GROUP BY customer_id
)
SELECT COUNT(*) AS customers_with_orders,
       SUM(CASE WHEN orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
       ROUND(100.0 * SUM(CASE WHEN orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct
FROM per_customer;
--- explain
Two levels of aggregation need two steps: orders per customer, then customers by order count. Doing it in one
GROUP BY is not possible.

The denominator matters: this is "of customers who bought". Using all 600 customers (including those who never
ordered) gives a different metric; clarify which one the stakeholder means.
```

```exercise
title: Managers with five or more reports
level: Medium
topic: Self joins
company: HR tech
ordered: true
Return every manager with at least **5 current direct reports**. Return `manager_id`, `manager_name` (first and
last name separated by a space) and `direct_reports`, sorted by `direct_reports` descending, then `manager_id`.
--- hint
Group current employees by `manager_id`, keep groups of 5 or more, and join back to `employees` for the name.
--- solution
SELECT m.employee_id AS manager_id,
       m.first_name || ' ' || m.last_name AS manager_name,
       COUNT(*) AS direct_reports
FROM employees AS e
JOIN employees AS m ON m.employee_id = e.manager_id
WHERE e.termination_date IS NULL
GROUP BY m.employee_id, m.first_name, m.last_name
HAVING COUNT(*) >= 5
ORDER BY direct_reports DESC, m.employee_id;
--- explain
The filter applies to the reports (`e`), not the manager. "Direct" means one level down; counting the whole
subtree needs a recursive CTE (see the hard set).
```

```exercise
title: 90th percentile order value by channel
level: Medium
topic: Window functions
company: E-commerce
ordered: false
For non-cancelled orders placed in 2025, compute each order's value (sum of its line revenue). Then, for each
`channel`, return `p90_order_value`: the **smallest order value whose cumulative distribution within the channel is
at least 0.9** (the nearest-rank 90th percentile), rounded to 2 decimals. Return `channel` and `p90_order_value`.
--- hint
`CUME_DIST() OVER (PARTITION BY channel ORDER BY order_value)` gives the share of orders at or below each value.
Keep values with `cume_dist >= 0.9` and take the minimum per channel.
--- solution
WITH order_values AS (
  SELECT o.order_id, o.channel,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01'
    AND o.order_date <  '2026-01-01'
  GROUP BY o.order_id, o.channel
),
dist AS (
  SELECT channel, order_value,
         CUME_DIST() OVER (PARTITION BY channel ORDER BY order_value) AS cd
  FROM order_values
)
SELECT channel, ROUND(MIN(order_value), 2) AS p90_order_value
FROM dist
WHERE cd >= 0.9
GROUP BY channel;
--- explain
`CUME_DIST` is the fraction of rows with a value less than or equal to the current one, so the first value
reaching 0.9 is the nearest-rank percentile. `PERCENTILE_CONT(0.9)` (PostgreSQL, SQL Server, Snowflake) would
interpolate between neighbors and can return a value that is not an actual order; `PERCENTILE_DISC(0.9)` matches
this approach. MySQL and SQLite have neither, which is why interviewers ask for this pattern.

`NTILE(10)` is a common wrong answer: it splits rows into ten equal-count buckets, and the bucket boundary is not
the percentile when values tie or the row count does not divide by ten.
```

```exercise
title: Departments paid above the company average
level: Medium
topic: Subqueries
company: HR tech
ordered: false
Using **current** employees only, return the departments whose average salary is higher than the company-wide
average salary. Return `department_name`, `dept_avg_salary` and `company_avg_salary`, both rounded to 0 decimals.
--- hint
Compute the company average once (scalar subquery or CTE) and compare each department's average to it in HAVING.
--- solution
WITH current_staff AS (
  SELECT * FROM employees WHERE termination_date IS NULL
),
company AS (
  SELECT AVG(salary) AS company_avg FROM current_staff
)
SELECT d.department_name,
       ROUND(AVG(e.salary), 0) AS dept_avg_salary,
       ROUND((SELECT company_avg FROM company), 0) AS company_avg_salary
FROM current_staff AS e
JOIN departments AS d ON d.department_id = e.department_id
GROUP BY d.department_name
HAVING AVG(e.salary) > (SELECT company_avg FROM company);
--- explain
The company average is the average over employees, not the average of department averages; those differ when
departments have different sizes. Interviewers often ask which one you computed and why.
```

```exercise
title: First-order channel
level: Medium
topic: Window functions
company: E-commerce
ordered: true
For each customer's **first order** (earliest `order_date`, any status; break ties by the lower `order_id`), find
the channel it came through. Return `channel` and `customers` (how many customers placed their first order there),
sorted by `customers` descending.
--- hint
`ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date, order_id)` and keep row 1.
--- solution
WITH firsts AS (
  SELECT customer_id, channel,
         ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date, order_id) AS rn
  FROM orders
)
SELECT channel, COUNT(*) AS customers
FROM firsts
WHERE rn = 1
GROUP BY channel
ORDER BY customers DESC;
--- explain
`MIN(order_date)` per customer finds the first date but not the channel on that row; joining back on the date can
duplicate customers who placed two orders at the same moment. `ROW_NUMBER` with a tie-breaker picks exactly one
row per customer.
```

```exercise
title: Average gap between orders
level: Medium
topic: Window functions
company: E-commerce
ordered: true
For customers with **at least 5 non-cancelled orders**, compute the average number of days between consecutive
orders (using the full timestamps, so gaps can be fractional). Return the 10 customers with the **shortest**
average gap: `customer_id`, `orders` and `avg_days_between` (rounded to 1 decimal), sorted by the unrounded average
gap ascending, then `customer_id`.
--- hint
`julianday(order_date) - julianday(LAG(order_date) OVER (...))` gives the gap in days. AVG ignores the NULL on
each customer's first order.
--- solution
WITH gaps AS (
  SELECT customer_id,
         julianday(order_date)
           - julianday(LAG(order_date) OVER (PARTITION BY customer_id ORDER BY order_date, order_id)) AS gap_days
  FROM orders
  WHERE status <> 'Cancelled'
)
SELECT customer_id,
       COUNT(*) AS orders,
       ROUND(AVG(gap_days), 1) AS avg_days_between
FROM gaps
GROUP BY customer_id
HAVING COUNT(*) >= 5
ORDER BY AVG(gap_days), customer_id
LIMIT 10;
--- explain
`COUNT(*)` counts all orders (including the first, whose gap is NULL), while `AVG(gap_days)` skips that NULL, so
the average is over n - 1 gaps, as it should be. A shortcut gives the same number: (last order - first order) /
(orders - 1).

Filtering with `WHERE gap_days IS NOT NULL` before counting would make the order count one too low and change who
passes the "at least 5" rule.
```

```exercise
title: Category revenue, 2024 versus 2025
level: Medium
topic: Conditional aggregation
company: Retail
ordered: true
Return one row per product `category` with `revenue_2024`, `revenue_2025` (both rounded to 2 decimals) and
`yoy_growth_pct` (percentage change from 2024 to 2025, rounded to 2 decimals). Sort by `yoy_growth_pct` descending.
--- hint
Filter to 2024-2025 once, then use `SUM(CASE WHEN year = '2024' THEN line_revenue END)` and the same for 2025.
--- solution
WITH lines AS (
  SELECT p.category,
         strftime('%Y', o.order_date) AS yr,
         oi.quantity * oi.unit_price * (1 - oi.discount) AS line_revenue
  FROM order_items AS oi
  JOIN orders AS o ON o.order_id = oi.order_id
  JOIN products AS p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2024-01-01'
    AND o.order_date <  '2026-01-01'
),
pivoted AS (
  SELECT category,
         SUM(CASE WHEN yr = '2024' THEN line_revenue ELSE 0 END) AS r24,
         SUM(CASE WHEN yr = '2025' THEN line_revenue ELSE 0 END) AS r25
  FROM lines
  GROUP BY category
)
SELECT category,
       ROUND(r24, 2) AS revenue_2024,
       ROUND(r25, 2) AS revenue_2025,
       ROUND(100.0 * (r25 - r24) / r24, 2) AS yoy_growth_pct
FROM pivoted
ORDER BY yoy_growth_pct DESC;
--- explain
Conditional aggregation pivots years into columns in one pass. `strftime('%Y', ...)` returns text, so compare to
`'2024'`, not the number 2024: in SQLite, `'2024' = 2024` is false for a text expression. In PostgreSQL use
`EXTRACT(YEAR FROM order_date) = 2024` or `SUM(...) FILTER (WHERE ...)`.

Guard the division with `NULLIF(r24, 0)` when a category might be new in 2025.
```

```exercise
title: Return rate by category
level: Medium
topic: Joins and aggregation
company: E-commerce
ordered: true
For non-cancelled orders (all years), compute each category's return rate as returned order lines divided by order
lines sold. Return `category`, `lines_sold`, `lines_returned` and `return_rate_pct` (rounded to 2 decimals), sorted
by `return_rate_pct` descending.
--- hint
LEFT JOIN `returns` on `order_item_id` so lines without a return are kept, then count the matches.
--- solution
SELECT p.category,
       COUNT(*) AS lines_sold,
       COUNT(r.return_id) AS lines_returned,
       ROUND(100.0 * COUNT(r.return_id) / COUNT(*), 2) AS return_rate_pct
FROM order_items AS oi
JOIN orders AS o ON o.order_id = oi.order_id
JOIN products AS p ON p.product_id = oi.product_id
LEFT JOIN returns AS r ON r.order_item_id = oi.order_item_id
WHERE o.status <> 'Cancelled'
GROUP BY p.category
ORDER BY return_rate_pct DESC;
--- explain
`COUNT(r.return_id)` counts only lines with a matching return. An inner join to `returns` would leave only returned
lines, making every rate 100%. If a line could be returned twice, the LEFT JOIN would also inflate `lines_sold`; in
that case count `DISTINCT oi.order_item_id` for both. Each returned line appears once in this data.
```

```exercise
title: Rolling seven-day active users
level: Medium
topic: Window functions
company: Consumer apps
ordered: true
For each day in **December 2025**, return `login_date`, `dau` (distinct customers who logged in that day) and
`rolling_7d_avg`, the average of `dau` over that day and the six days before it, rounded to 2 decimals. The window
for 1 December must include the last six days of November. Every day from October to December has logins. Sort by
`login_date`.
--- hint
Compute daily counts over all the data, apply `AVG(dau) OVER (ORDER BY login_date ROWS BETWEEN 6 PRECEDING AND
CURRENT ROW)`, and only then filter to December.
--- solution
WITH daily AS (
  SELECT login_date, COUNT(DISTINCT customer_id) AS dau
  FROM app_logins
  GROUP BY login_date
),
rolled AS (
  SELECT login_date, dau,
         AVG(dau) OVER (ORDER BY login_date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW) AS rolling_7d_avg
  FROM daily
)
SELECT login_date, dau, ROUND(rolling_7d_avg, 2) AS rolling_7d_avg
FROM rolled
WHERE login_date >= '2025-12-01'
ORDER BY login_date;
--- explain
Window functions run after WHERE. Filtering to December inside `daily` would leave the first six December days
with shorter windows. Compute first, filter in the outer query.

`ROWS BETWEEN 6 PRECEDING` means six rows, which equals six days only because no day is missing. With gaps, build a
calendar (recursive CTE) and LEFT JOIN to it first, or use a `RANGE` frame on a numeric day value.
```

```exercise
title: Customers growing every year
level: Medium
topic: Conditional aggregation
company: E-commerce
ordered: true
Return customers whose revenue **strictly increased** each year: 2023 < 2024 < 2025, with revenue above zero in
2023. Return `customer_id`, `rev_2023`, `rev_2024` and `rev_2025` (rounded to 2 decimals), sorted by `rev_2025`
descending, then `customer_id`.
--- hint
Pivot revenue per customer into three columns, then compare them in the outer WHERE.
--- solution
WITH yearly AS (
  SELECT o.customer_id,
         SUM(CASE WHEN strftime('%Y', o.order_date) = '2023'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END) AS r23,
         SUM(CASE WHEN strftime('%Y', o.order_date) = '2024'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END) AS r24,
         SUM(CASE WHEN strftime('%Y', o.order_date) = '2025'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END) AS r25
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.customer_id
)
SELECT customer_id,
       ROUND(r23, 2) AS rev_2023,
       ROUND(r24, 2) AS rev_2024,
       ROUND(r25, 2) AS rev_2025
FROM yearly
WHERE r23 > 0 AND r24 > r23 AND r25 > r24
ORDER BY r25 DESC, customer_id;
--- explain
`ELSE 0` matters: without it a missing year is NULL, and `r24 > NULL` is unknown, which silently drops the row
(here that is the correct outcome, but only by luck). Making the zero explicit and requiring `r23 > 0` states the
rule out loud. Comparing unrounded values avoids two years that round to the same number.
```

```exercise
title: Channel share of revenue by year
level: Medium
topic: Window functions
company: E-commerce
ordered: true
For each year and `channel`, return `year` (`YYYY` text), `channel`, `revenue` (rounded to 2 decimals) and
`share_pct`, the channel's share of that year's total revenue (rounded to 2 decimals). Sort by `year`, then
`revenue` descending.
--- hint
Aggregate by year and channel, then divide by `SUM(revenue) OVER (PARTITION BY year)`.
--- solution
WITH yc AS (
  SELECT strftime('%Y', o.order_date) AS year,
         o.channel,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY strftime('%Y', o.order_date), o.channel
)
SELECT year, channel,
       ROUND(revenue, 2) AS revenue,
       ROUND(100.0 * revenue / SUM(revenue) OVER (PARTITION BY year), 2) AS share_pct
FROM yc
ORDER BY year, revenue DESC;
--- explain
A window aggregate over the grouped result adds the year total to every row without collapsing them. It runs after
GROUP BY, which is why `SUM(revenue) OVER (...)` can refer to the grouped column. The alternative is joining to a
yearly-totals CTE, which is longer and easier to get wrong.
```

```exercise
title: Paid above their department average
level: Medium
topic: Window functions
company: HR tech
ordered: false
Return **current** employees whose salary is above the average salary of current employees in their own
department. Return `employee_id`, `department_name`, `salary` and `dept_avg_salary` (rounded to 0 decimals).
--- hint
`AVG(salary) OVER (PARTITION BY department_id)` puts the department average on every row.
--- solution
WITH s AS (
  SELECT e.employee_id, d.department_name, e.salary,
         AVG(e.salary) OVER (PARTITION BY e.department_id) AS dept_avg
  FROM employees AS e
  JOIN departments AS d ON d.department_id = e.department_id
  WHERE e.termination_date IS NULL
)
SELECT employee_id, department_name, salary, ROUND(dept_avg, 0) AS dept_avg_salary
FROM s
WHERE salary > dept_avg;
--- explain
The window version reads the table once; a correlated subquery (`salary > (SELECT AVG(...) WHERE department_id =
e.department_id AND termination_date IS NULL)`) is also correct. Forgetting the current-staff filter inside the
subquery version is the usual bug: the average then includes people who have left.
```

```exercise
title: Customers who ordered every year
level: Medium
topic: GROUP BY and HAVING
company: E-commerce
ordered: false
Count, by customer `segment`, the customers who placed at least one non-cancelled order in **each** of 2023, 2024
and 2025. Return `segment` and `loyal_customers`.
--- hint
Per customer, count the distinct order years and keep those with 3. Then count those customers per segment.
--- solution
WITH loyal AS (
  SELECT customer_id
  FROM orders
  WHERE status <> 'Cancelled'
    AND order_date >= '2023-01-01'
    AND order_date <  '2026-01-01'
  GROUP BY customer_id
  HAVING COUNT(DISTINCT strftime('%Y', order_date)) = 3
)
SELECT c.segment, COUNT(*) AS loyal_customers
FROM loyal AS l
JOIN customers AS c ON c.customer_id = l.customer_id
GROUP BY c.segment;
--- explain
`COUNT(DISTINCT year) = 3`, with the date range fixed to the three years, is relational division again. Counting
orders (`COUNT(*) >= 3`) is the wrong answer: three orders in one year pass.
```

```exercise
title: Best month of each year
level: Medium
topic: Window functions
company: Retail
ordered: true
For each year, return the month with the highest revenue: `year` (`YYYY`), `month` (`YYYY-MM`) and `revenue`
(rounded to 2 decimals). Sort by `year`.
--- hint
Monthly revenue in a CTE, `ROW_NUMBER() OVER (PARTITION BY year ORDER BY revenue DESC)`, keep row 1.
--- solution
WITH monthly AS (
  SELECT strftime('%Y', o.order_date) AS year,
         strftime('%Y-%m', o.order_date) AS month,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY strftime('%Y', o.order_date), strftime('%Y-%m', o.order_date)
),
ranked AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY year ORDER BY revenue DESC, month) AS rn
  FROM monthly
)
SELECT year, month, ROUND(revenue, 2) AS revenue
FROM ranked
WHERE rn = 1
ORDER BY year;
--- explain
This is top-1 per group. `SELECT year, month, MAX(revenue) ... GROUP BY year` is invalid in PostgreSQL and SQL
Server and only works in SQLite through a special rule for bare columns with MAX; do not rely on it in an
interview. A ranking function states the intent clearly in every dialect.
```
