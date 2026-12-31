---
title: Recursive CTEs
minutes: 40
job: Org charts of any depth, referral chains, bill-of-materials trees and gap-free date series all come up in analyst work, and a recursive CTE is the standard SQL way to build them.
objectives:
  - Explain the anchor member, the recursive member and how the recursion stops
  - Generate a number or date series and use it to zero-fill a daily report
  - Walk a hierarchy of unknown depth, producing level and path columns
  - Guard a recursive query against infinite loops with depth limits and cycle checks
review: A recursive CTE is an anchor query UNION ALL a query that joins back to the CTE itself; it stops when a step adds no rows, so always give it a condition that guarantees that, such as a depth limit or a cycle check.
---

HR asks for the full org chart: everyone, with their level below the CEO and the chain of managers above them. With
self joins you can climb one level per join, as in [Self joins and hierarchies](../05-joins/04-self-joins.html),
but that only works if you know the depth in advance, and org charts change. You need a query that keeps joining
until there is nothing left to join. That is a **recursive CTE**.

## How recursion works

A recursive CTE has two parts joined by `UNION ALL`:

1. The **anchor member**: an ordinary query that produces the starting rows.
2. The **recursive member**: a query that refers to the CTE itself and produces the next rows from the previous ones.

The database runs the anchor once. It then runs the recursive member using only the rows produced in the previous
round, adds the new rows to the result, and repeats. When a round produces **no rows**, it stops.

The simplest example counts from 1 to 5:

```sql Counting from 1 to 5
WITH RECURSIVE numbers (n) AS (
  SELECT 1                 -- anchor: the first row
  UNION ALL
  SELECT n + 1             -- recursive member: next row from the previous one
  FROM numbers
  WHERE n < 5              -- stop condition
)
SELECT n FROM numbers;
```

Round 0 (anchor) gives 1. Round 1 reads 1 and gives 2. Round 4 reads 4 and gives 5. Round 5 reads 5, `5 < 5` is
false, no row is produced, and the recursion ends. Without `WHERE n < 5` it would never end.

## Generating a date series

Analysts use the same pattern to build a calendar. Here is every day of 2025, with the number of orders placed on
each day, zeros included:

```sql Every day of 2025 with its order count
WITH RECURSIVE days (day) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(day, '+1 day')
  FROM days
  WHERE day < '2025-12-31'
)
SELECT d.day,
       COUNT(o.order_id) AS orders
FROM days d
LEFT JOIN orders o
  ON date(o.order_date) = d.day
GROUP BY d.day
ORDER BY orders, d.day
LIMIT 10;
```

365 days in total. Sorting by the count shows the seven days of 2025 with no orders at all, such as 12 February,
rows that a plain `GROUP BY date(order_date)` would never show. This is the date spine from
[CROSS JOIN and generating combinations](../05-joins/06-cross-joins.html), built without any calendar table. You
will use it heavily in [Date spines and filling gaps](../10-time-analysis/01-date-spines.html).

The stop condition compares ISO date strings, which sort in date order, so `day < '2025-12-31'` works. The last row
produced is `'2025-12-31'`, generated from `'2025-12-30'`.

## Walking an org chart

For a hierarchy, the anchor selects the top (the CEO, whose `manager_id` is NULL), and the recursive member joins
`employees` to the rows found so far, finding each person's direct reports:

```sql Org chart with level and path
WITH RECURSIVE org (employee_id, name, job_title, level, path) AS (
  SELECT employee_id,
         first_name || ' ' || last_name,
         job_title,
         0,
         first_name || ' ' || last_name
  FROM employees
  WHERE manager_id IS NULL

  UNION ALL

  SELECT e.employee_id,
         e.first_name || ' ' || e.last_name,
         e.job_title,
         org.level + 1,
         org.path || ' > ' || e.first_name || ' ' || e.last_name
  FROM employees e
  JOIN org ON e.manager_id = org.employee_id
)
SELECT employee_id, name, job_title, level, path
FROM org
ORDER BY path
LIMIT 15;
```

- `level` starts at 0 and adds 1 per round, so it is the distance from the CEO.
- `path` starts with the CEO's name and appends each person, so it shows the whole chain of command.
- Ordering by `path` lists each manager directly above their team, like an indented org chart.

All 220 employees appear, at levels 0 to 3. The recursion stopped by itself: in round 4, nobody reported to any
level-3 employee, the join produced no rows, and the query finished.

To get one subtree, change the anchor. Everyone under the Head of Sales (employee 2), at any depth:

```sql Everyone in the Head of Sales' organization
WITH RECURSIVE team (employee_id, level) AS (
  SELECT employee_id, 0
  FROM employees
  WHERE employee_id = 2
  UNION ALL
  SELECT e.employee_id, team.level + 1
  FROM employees e
  JOIN team ON e.manager_id = team.employee_id
)
SELECT level, COUNT(*) AS people
FROM team
WHERE level > 0
GROUP BY level
ORDER BY level;
```

40 direct reports and 11 more one level down: 51 people, past and present.

## Referral chains

`customers.referred_by` forms the same kind of tree. Starting from organic customers (not referred by anyone), the
recursion follows referrals down, carrying the original referrer along as `root`:

```sql Referral chains from each organic customer
WITH RECURSIVE chain (customer_id, root_id, depth, path) AS (
  SELECT customer_id, customer_id, 0, CAST(customer_id AS TEXT)
  FROM customers
  WHERE referred_by IS NULL
  UNION ALL
  SELECT c.customer_id,
         chain.root_id,
         chain.depth + 1,
         chain.path || ' > ' || c.customer_id
  FROM customers c
  JOIN chain ON c.referred_by = chain.customer_id
)
SELECT customer_id, root_id, depth, path
FROM chain
WHERE depth >= 2
ORDER BY depth DESC, path
LIMIT 10;
```

The longest chains have depth 3, for example `4 > 32 > 80 > 348`: customer 4 referred 32, who referred 80, who
referred 348. Grouping by `root_id` gives the size of each referral network, which a self join could only
approximate one level at a time.

## Termination safety

A recursive CTE stops only when a round adds no rows. Two things can prevent that:

- **No stop condition** in a generator, such as `SELECT n + 1 FROM numbers` without `WHERE n < ...`.
- **A cycle in the data**: if A refers B, B refers C and C (by a data error) refers A, the walk goes round forever.

Real data has errors, so production recursive queries carry guards. The block below builds a three-row table with a
deliberate cycle and walks it safely:

```sql A cycle, stopped by a path check and a depth limit
CREATE TABLE refs (customer_id INTEGER, referred_by INTEGER);
INSERT INTO refs VALUES (1, 3), (2, 1), (3, 2);   -- 1 <- 2 <- 3 <- 1: a loop

WITH RECURSIVE walk (customer_id, depth, path) AS (
  SELECT customer_id, 0, ',' || customer_id || ','
  FROM refs
  WHERE customer_id = 1
  UNION ALL
  SELECT r.customer_id,
         w.depth + 1,
         w.path || r.customer_id || ','
  FROM refs r
  JOIN walk w ON r.referred_by = w.customer_id
  WHERE instr(w.path, ',' || r.customer_id || ',') = 0   -- cycle check: not visited yet
    AND w.depth < 20                                     -- hard depth limit
)
SELECT customer_id, depth, path FROM walk;
```

The walk visits 1, 2 and 3, then refuses to revisit 1 because `,1,` is already in the path. The commas around each id
stop `,1,` from matching inside `,11,`. The depth limit is a second safety net: set it comfortably above the deepest
level you expect.

> [!mistake] A recursive CTE with no way to stop
> Forgetting the stop condition, or running a hierarchy walk on data with a cycle, makes the query run until it hits a
> limit or exhausts memory. SQLite has no built-in recursion limit at all. Always include a stop condition, and for
> data-driven hierarchies add a depth limit and, where cycles are possible, a path check.

Other databases add their own guards and syntax:

| Database | Keyword | Built-in guard |
|---|---|---|
| PostgreSQL | `WITH RECURSIVE` | none by default; `CYCLE` clause (version 14+) detects loops |
| SQL Server | plain `WITH` | stops with an error after 100 levels; change with `OPTION (MAXRECURSION n)`, 0 = unlimited |
| MySQL 8 | `WITH RECURSIVE` | error after 1,000 levels (`cte_max_recursion_depth`) |
| Oracle | plain `WITH` (column list required) | `CYCLE` clause |
| SQLite | `WITH RECURSIVE` (keyword optional) | none; use `WHERE` limits or `LIMIT` |

> [!dialect] Recursive syntax in SQL Server and PostgreSQL
> SQL Server rejects the `RECURSIVE` keyword, and the anchor and recursive columns must have exactly the same types,
> so text paths need an explicit `CAST(... AS VARCHAR(MAX))` in the anchor. PostgreSQL also needs matching types:
> cast the anchor path to `text`. Neither allows aggregates such as `SUM` in the recursive member. `UNION` instead of
> `UNION ALL` also discards rows already produced, which can stop exact-duplicate loops, but rows that carry a level
> or path are never exact duplicates, so it is no substitute for a real guard.

```tsql
WITH org (employee_id, level, path) AS (
  SELECT employee_id, 0, CAST(first_name AS VARCHAR(MAX))
  FROM employees
  WHERE manager_id IS NULL
  UNION ALL
  SELECT e.employee_id, o.level + 1, o.path + ' > ' + e.first_name
  FROM employees AS e
  JOIN org AS o ON e.manager_id = o.employee_id
)
SELECT employee_id, level, path
FROM org
OPTION (MAXRECURSION 50);
```

```postgres
WITH RECURSIVE org (employee_id, manager_id, level) AS (
  SELECT employee_id, manager_id, 0 FROM employees WHERE manager_id IS NULL
  UNION ALL
  SELECT e.employee_id, e.manager_id, o.level + 1
  FROM employees AS e
  JOIN org AS o ON e.manager_id = o.employee_id
) CYCLE employee_id SET is_cycle USING visited
SELECT employee_id, level FROM org WHERE NOT is_cycle;
```

## Practice

```exercise
title: Orders per day in March 2025
ordered: true
Generate every date from **2025-03-01** to **2025-03-31** with a recursive CTE, and return `day` (text
`YYYY-MM-DD`) and `orders`, the number of orders of **any status** placed that day, with 0 for days without orders.
One row per day (31 rows), sorted by `day`.
--- hint
Anchor `SELECT '2025-03-01'`, recursive member `SELECT date(day, '+1 day') FROM days WHERE day < '2025-03-31'`,
then `LEFT JOIN orders ON date(o.order_date) = d.day` and count `o.order_id`.
--- starter
SELECT date(order_date) AS day, COUNT(*) AS orders
FROM orders
WHERE order_date >= '2025-03-01'
  AND order_date <  '2025-04-01'
GROUP BY day
ORDER BY day
--- solution
WITH RECURSIVE days (day) AS (
  SELECT '2025-03-01'
  UNION ALL
  SELECT date(day, '+1 day')
  FROM days
  WHERE day < '2025-03-31'
)
SELECT d.day,
       COUNT(o.order_id) AS orders
FROM days d
LEFT JOIN orders o ON date(o.order_date) = d.day
GROUP BY d.day
ORDER BY d.day;
--- explain
The generated calendar guarantees all 31 days; the LEFT JOIN and `COUNT(o.order_id)` turn days without orders
into 0. The starter misses 17 and 25 March, which had no orders.
```

```exercise
title: The Head of Sales' organization
ordered: true
Return everyone who reports to employee **2** (the Head of Sales) **directly or indirectly**, past and present.
Return `employee_id`, `first_name`, `job_title` and `level`, where direct reports have level 1, their reports level 2,
and so on. Do not include employee 2. Sort by `level`, then `employee_id`.
--- hint
Anchor on `employee_id = 2` with level 0, join `employees e ON e.manager_id = team.employee_id` in the recursive
member, and filter `level > 0` at the end. Carry `first_name` and `job_title` along, or join `employees` afterwards.
--- solution
WITH RECURSIVE team (employee_id, level) AS (
  SELECT employee_id, 0
  FROM employees
  WHERE employee_id = 2
  UNION ALL
  SELECT e.employee_id, team.level + 1
  FROM employees e
  JOIN team ON e.manager_id = team.employee_id
)
SELECT e.employee_id, e.first_name, e.job_title, t.level
FROM team t
JOIN employees e ON e.employee_id = t.employee_id
WHERE t.level > 0
ORDER BY t.level, e.employee_id;
--- explain
The recursion keeps only ids and levels, and the final join adds the descriptive columns. Starting from a different
anchor gives any manager's full organization.
```

```exercise
title: Largest referral networks
ordered: true
For each organic customer (`referred_by IS NULL`), count everyone in their referral network: customers they
referred directly or indirectly, at any depth (not counting themselves). Return `root_id` and `network_size` for
networks of **3 or more** customers, sorted by `network_size` highest first, then `root_id` ascending.
--- hint
Recursive CTE carrying `root_id` from the anchor (`customer_id AS root_id`) down every level. Then group by `root_id`
and count rows with depth above 0.
--- solution
WITH RECURSIVE chain (customer_id, root_id, depth) AS (
  SELECT customer_id, customer_id, 0
  FROM customers
  WHERE referred_by IS NULL
  UNION ALL
  SELECT c.customer_id, chain.root_id, chain.depth + 1
  FROM customers c
  JOIN chain ON c.referred_by = chain.customer_id
  WHERE chain.depth < 20
)
SELECT root_id,
       COUNT(*) AS network_size
FROM chain
WHERE depth > 0
GROUP BY root_id
HAVING COUNT(*) >= 3
ORDER BY network_size DESC, root_id;
--- explain
`root_id` is copied unchanged from parent to child, so every descendant remembers where its chain started. The depth
limit costs nothing on clean data and protects the query if a referral loop ever appears.
```

## Check your understanding

```check
When does a recursive CTE stop?
- [ ] After a fixed 100 rounds in every database
- [x] When a round of the recursive member produces no new rows
- [ ] When the anchor member returns NULL
- [ ] When the result reaches 1,000 rows
> Each round works on the previous round's rows; an empty round ends the recursion. Limits such as SQL Server's 100
> levels are safety errors, not the normal way to stop.
```

```check
In the org chart query, what does the anchor member select?
- [ ] Every employee
- [x] The starting point, here the CEO with `manager_id IS NULL`
- [ ] The deepest level of employees
- [ ] The employees with no direct reports
> The anchor runs once and seeds the recursion. Change it (for example to `employee_id = 2`) to walk a single subtree.
```

```check
A referral table contains a loop (A refers B, B refers A). Which guard makes the recursive walk finish correctly?
- [ ] Use `UNION` instead of `UNION ALL`, since rows carry a growing depth column
- [ ] Add `ORDER BY` inside the recursive member
- [x] Track the visited ids in a path column and stop when the next id is already in it, plus a depth limit
- [ ] Nothing; SQLite detects cycles automatically
> Rows with a depth or path column are never exact duplicates, so `UNION` cannot stop the loop. SQLite has no built-in
> limit. A path check prevents revisiting, and a depth limit is a backstop.
```

## Key takeaways

- Recursive CTE = anchor `UNION ALL` recursive member that joins back to the CTE.
- It stops when a round adds no rows, so every recursive query needs a condition that guarantees it.
- Generate number and date series for gap-free reports; walk hierarchies with `level` and `path` columns.
- Guard data-driven recursion with a depth limit and, where cycles are possible, a visited-path check.
- Syntax and limits differ: `WITH RECURSIVE` in PostgreSQL, MySQL and SQLite; plain `WITH` and `MAXRECURSION` in SQL Server.
