---
title: Latest record per key
minutes: 35
job: History tables (salary changes, subscription periods, price changes, CRM updates) are everywhere, and "the current value per employee, customer or product" is one of the first things you will be asked to pull from them.
objectives:
  - Return the latest row per key with ROW_NUMBER ordered descending
  - Write the MAX-and-join and correlated-subquery alternatives, and know when they return duplicates
  - Answer point-in-time ("as of") questions by filtering before ranking
  - Remove duplicate records while keeping the newest copy
review: For the latest row per key, number rows with ROW_NUMBER() OVER (PARTITION BY key ORDER BY date DESC, unique_id DESC) and keep rn = 1; for "as of a date", filter the dates before ranking.
---

HR asks: "What is everyone's current salary according to the salary history?" `salary_history` has one row per change,
787 rows for 220 employees. You need exactly one row per employee, the most recent. The same question comes in many
forms: each customer's latest subscription, each product's current price, the newest version of each lead in a CRM
export. One pattern answers all of them, and two older patterns are worth recognizing.

## ROW_NUMBER, newest first

Number each employee's rows from newest to oldest and keep number 1:

```sql Current salary per employee from salary_history
WITH ranked AS (
  SELECT employee_id, effective_date, salary,
         ROW_NUMBER() OVER (PARTITION BY employee_id
                            ORDER BY effective_date DESC) AS rn
  FROM salary_history
)
SELECT employee_id, effective_date, salary
FROM ranked
WHERE rn = 1
ORDER BY employee_id
LIMIT 10;
```

One row per employee, 220 in total. Here `(employee_id, effective_date)` is the primary key, so two rows can never tie
and no tie-breaker is needed. When the date is not unique, add a unique column at the end of the window's `ORDER BY`
(such as `subscription_id DESC`), or the "latest" row can change from one run to the next.

A good habit is to check a derived value against an independent source. `employees.salary` claims to hold the current
salary, so the two should agree:

```sql Does the history agree with the employees table?
WITH ranked AS (
  SELECT employee_id, salary,
         ROW_NUMBER() OVER (PARTITION BY employee_id
                            ORDER BY effective_date DESC) AS rn
  FROM salary_history
)
SELECT COUNT(*) AS employees_checked,
       SUM(CASE WHEN r.salary <> e.salary THEN 1 ELSE 0 END) AS mismatches
FROM ranked r
JOIN employees e ON e.employee_id = r.employee_id
WHERE r.rn = 1;
```

220 checked, 0 mismatches. In real data this query is how you find the employees whose record was updated in one
system and not the other.

## The older patterns: MAX and join, correlated subquery

Before window functions, the latest row was found in two steps: get the latest date per key, then join back to fetch
the rest of that row.

```sql Latest date per employee, joined back to the full row
SELECT sh.employee_id, sh.effective_date, sh.salary
FROM salary_history sh
JOIN (
  SELECT employee_id, MAX(effective_date) AS max_date
  FROM salary_history
  GROUP BY employee_id
) latest
  ON  latest.employee_id = sh.employee_id
  AND latest.max_date    = sh.effective_date
ORDER BY sh.employee_id
LIMIT 10;
```

The correlated version says the same thing inside `WHERE`:

```sql Correlated subquery: keep rows whose date is the employee's latest
SELECT sh.employee_id, sh.effective_date, sh.salary
FROM salary_history sh
WHERE sh.effective_date = (SELECT MAX(s2.effective_date)
                           FROM salary_history s2
                           WHERE s2.employee_id = sh.employee_id)
ORDER BY sh.employee_id
LIMIT 10;
```

Both return the same rows as `ROW_NUMBER` here, and both work in any database, including MySQL 5.7, which has no
window functions. Their weakness is ties: if two rows share the latest date, both match the maximum and the key
appears **twice**. `ROW_NUMBER` with a tie-breaker always returns exactly one row. The MAX-and-join form is still
useful when you only need the date itself or when an index on `(employee_id, effective_date)` makes it very fast.

> [!mistake] Selecting other columns next to MAX
> `SELECT employee_id, MAX(effective_date), salary FROM salary_history GROUP BY employee_id` is rejected by
> PostgreSQL and SQL Server, because `salary` is neither grouped nor aggregated. MySQL with `ONLY_FULL_GROUP_BY`
> turned off returns a salary from an arbitrary row of the group. SQLite happens to return the salary from the row
> with the maximum date, a documented SQLite-only behavior. Never rely on it: the query breaks or lies as soon as it
> moves to another database, or when you add a second aggregate.

## Latest subscription per customer

A customer can cancel Brightcart Plus and subscribe again, so `subscriptions` has several rows for some customers.
Their current state is their latest subscription:

```sql Current membership status, based on each customer's latest subscription
WITH ranked AS (
  SELECT customer_id, plan, start_date, end_date, status,
         ROW_NUMBER() OVER (PARTITION BY customer_id
                            ORDER BY start_date DESC, subscription_id DESC) AS rn
  FROM subscriptions
)
SELECT status, COUNT(*) AS customers
FROM ranked
WHERE rn = 1
GROUP BY status;
```

264 customers have ever subscribed: 99 are active and 165 are lapsed. Counting `status = 'Cancelled'` on the raw table
would overstate churn, because customers who cancelled and came back would be counted as lost.

## As of a date: filter first, then rank

"What was each employee's salary on 31 December 2024?" is a point-in-time question. Throw away the rows that did not
exist yet, **then** take the latest of what is left:

```sql Salary in effect on 31 December 2024
WITH ranked AS (
  SELECT employee_id, effective_date, salary,
         ROW_NUMBER() OVER (PARTITION BY employee_id
                            ORDER BY effective_date DESC) AS rn
  FROM salary_history
  WHERE effective_date <= '2024-12-31'
)
SELECT employee_id, effective_date, salary AS salary_2024_12_31
FROM ranked
WHERE rn = 1
ORDER BY employee_id
LIMIT 10;
```

188 employees had a salary on that date; the 32 hired in 2025 have no row yet. Putting the date condition in the
outer query instead (`WHERE rn = 1 AND effective_date <= '2024-12-31'`) gives a different, wrong answer: it takes each
employee's newest row (April 2025 for most people) and then discards it, so almost everyone disappears.

## Latest and previous together

Because the rows are already ordered, `LAG` can bring the previous value onto the latest row. This answers "what was
each employee's most recent raise?":

```sql Most recent raise per employee
WITH with_prev AS (
  SELECT employee_id, effective_date, salary,
         LAG(salary) OVER (PARTITION BY employee_id ORDER BY effective_date) AS prev_salary,
         ROW_NUMBER() OVER (PARTITION BY employee_id ORDER BY effective_date DESC) AS rn
  FROM salary_history
)
SELECT employee_id, effective_date, prev_salary, salary,
       ROUND(100.0 * (salary - prev_salary) / prev_salary, 1) AS raise_pct
FROM with_prev
WHERE rn = 1 AND prev_salary IS NOT NULL
ORDER BY raise_pct DESC, employee_id
LIMIT 10;
```

The two windows use opposite orderings, which is allowed: each window function has its own `OVER`. Employees with a
single salary row have no previous salary and are filtered out.

## Deduplicating: keep the newest copy

The CRM export `raw_leads` contains the same person several times. Treat leads with the same email (ignoring case and
spaces) as duplicates and keep the newest copy, the one with the highest `lead_id`:

```sql One lead per email, newest copy kept
WITH ranked AS (
  SELECT lead_id, full_name, email, source,
         ROW_NUMBER() OVER (PARTITION BY lower(trim(email))
                            ORDER BY lead_id DESC) AS rn
  FROM raw_leads
  WHERE email IS NOT NULL
)
SELECT COUNT(*) AS leads_with_email,
       SUM(CASE WHEN rn = 1 THEN 1 ELSE 0 END) AS unique_emails,
       SUM(CASE WHEN rn > 1 THEN 1 ELSE 0 END) AS duplicates_to_drop
FROM ranked;
```

268 leads with an email, 216 unique addresses, 52 duplicates. To remove them from a table you own, delete every row
that is not the newest copy:

```sql Delete the older duplicates, then count what is left
DELETE FROM raw_leads
WHERE email IS NOT NULL
  AND lead_id NOT IN (SELECT MAX(lead_id)
                      FROM raw_leads
                      WHERE email IS NOT NULL
                      GROUP BY lower(trim(email)));

SELECT COUNT(*) AS remaining_leads FROM raw_leads;
```

296 rows become 244. Run the `SELECT` version first, and in a real database wrap the `DELETE` in a transaction so you
can roll back if the count is not what you expected. Leads without an email are left alone: NULL is not a duplicate
of NULL.

> [!dialect] Shortcuts for "first row per group"
> PostgreSQL's `DISTINCT ON` keeps the first row of each group according to `ORDER BY`. Snowflake, BigQuery and
> Databricks use `QUALIFY`. SQL Server can sort by the row number itself with `TOP (1) WITH TIES`, or fetch one row per
> key with `CROSS APPLY`.

```postgres
SELECT DISTINCT ON (employee_id) employee_id, effective_date, salary
FROM salary_history
ORDER BY employee_id, effective_date DESC;
```

```tsql
SELECT TOP (1) WITH TIES employee_id, effective_date, salary
FROM salary_history
ORDER BY ROW_NUMBER() OVER (PARTITION BY employee_id ORDER BY effective_date DESC);
```

```snowflake
SELECT employee_id, effective_date, salary
FROM salary_history
QUALIFY ROW_NUMBER() OVER (PARTITION BY employee_id ORDER BY effective_date DESC) = 1;
```

The SQL Server trick works because every employee's newest row has row number 1, so `TOP (1) WITH TIES` returns all
rows tied at 1. It is compact but harder to read than the CTE.

## Practice

```exercise
title: Latest subscription per customer
ordered: false
For every customer who has ever subscribed, return their **latest subscription** (the one with the latest
`start_date`; if two start on the same day, the higher `subscription_id`). Return `customer_id`, `plan`, `start_date`
and `status`, one row per customer.
--- hint
`ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY start_date DESC, subscription_id DESC)` in a CTE, then
`WHERE rn = 1`.
--- solution
WITH ranked AS (
  SELECT customer_id, plan, start_date, status,
         ROW_NUMBER() OVER (PARTITION BY customer_id
                            ORDER BY start_date DESC, subscription_id DESC) AS rn
  FROM subscriptions
)
SELECT customer_id, plan, start_date, status
FROM ranked
WHERE rn = 1;
--- explain
264 rows, one per customer. The `subscription_id DESC` tie-breaker guarantees a single row even if a customer had two
subscriptions starting on the same date.
```

```exercise
title: Salary at the end of 2023
ordered: false
For every employee with at least one `salary_history` row dated on or before **31 December 2023**, return
`employee_id` and `salary_2023`, the salary in effect on that date (from their latest row on or before it). Include
employees who later left the company.
--- hint
Filter `effective_date <= '2023-12-31'` inside the CTE, before ranking with `ORDER BY effective_date DESC`, then keep
`rn = 1`.
--- starter
WITH ranked AS (
  SELECT employee_id, effective_date, salary,
         ROW_NUMBER() OVER (PARTITION BY employee_id ORDER BY effective_date DESC) AS rn
  FROM salary_history
)
SELECT employee_id, salary AS salary_2023
FROM ranked
WHERE rn = 1 AND effective_date <= '2023-12-31';
--- solution
WITH ranked AS (
  SELECT employee_id, effective_date, salary,
         ROW_NUMBER() OVER (PARTITION BY employee_id
                            ORDER BY effective_date DESC) AS rn
  FROM salary_history
  WHERE effective_date <= '2023-12-31'
)
SELECT employee_id, salary AS salary_2023
FROM ranked
WHERE rn = 1;
--- explain
The starter ranks all rows first, so rank 1 is usually a 2025 row, and then the date filter throws it away: only
employees whose history stopped before 2024 survive. Filtering first makes rank 1 the latest row that existed on the
date.
```

```exercise
title: Lapsed members
ordered: false
Marketing wants to win back members who are **no longer subscribed**. Return the customers whose **latest**
subscription (latest `start_date`, ties broken by the higher `subscription_id`) has status `'Cancelled'`. Return
`customer_id`, `plan` and `end_date` of that latest subscription. Customers who cancelled once and later subscribed
again must not appear.
--- hint
Find each customer's latest subscription first, then filter its status in the outer query. Filtering `status =
'Cancelled'` before ranking would pick their latest cancelled subscription instead, even if a newer active one
exists.
--- solution
WITH ranked AS (
  SELECT customer_id, plan, end_date, status,
         ROW_NUMBER() OVER (PARTITION BY customer_id
                            ORDER BY start_date DESC, subscription_id DESC) AS rn
  FROM subscriptions
)
SELECT customer_id, plan, end_date
FROM ranked
WHERE rn = 1
  AND status = 'Cancelled';
--- explain
165 customers. This is the mirror image of the as-of exercise: there the filter defined which rows existed, so it went
before ranking; here the filter describes the latest row, so it goes after.
```

## Check your understanding

```check
Two rows for customer 42 share the latest `start_date`. Which approach still returns exactly one row for that
customer?
- [ ] Join back to `SELECT customer_id, MAX(start_date) ... GROUP BY customer_id`
- [ ] `WHERE start_date = (SELECT MAX(start_date) FROM subscriptions s2 WHERE s2.customer_id = s.customer_id)`
- [x] `ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY start_date DESC, subscription_id DESC)` and `rn = 1`
- [ ] `RANK() OVER (PARTITION BY customer_id ORDER BY start_date DESC)` and `rnk = 1`
> Both rows equal the maximum date, so the MAX join, the correlated subquery and RANK all return two rows. ROW_NUMBER
> always assigns distinct numbers, and the unique tie-breaker makes the choice repeatable.
```

```check
You need each employee's salary as of 30 June 2024. Where does `effective_date <= '2024-06-30'` belong?
- [x] Inside the CTE, before `ROW_NUMBER` is computed
- [ ] In the outer query, together with `rn = 1`
- [ ] In the window: `OVER (PARTITION BY employee_id ORDER BY effective_date DESC WHERE ...)`
- [ ] Either place gives the same result
> Rows dated after 30 June 2024 had not happened yet on that date, so they must be removed before deciding which row
> is the latest. Filtering afterwards discards everyone whose newest row is later than the date.
```

```check
`SELECT employee_id, MAX(effective_date), salary FROM salary_history GROUP BY employee_id` returns sensible salaries in
SQLite. What happens in PostgreSQL?
- [ ] It returns the same result
- [ ] It returns the salary from a random row
- [x] It fails, because `salary` must be in GROUP BY or inside an aggregate
- [ ] It returns the highest salary per employee
> PostgreSQL and SQL Server reject non-aggregated columns that are not grouped. Returning the row of the MAX is an
> SQLite-specific behavior, and MySQL without ONLY_FULL_GROUP_BY picks an arbitrary row. Use ROW_NUMBER for portable
> code.
```

## Key takeaways

- Latest row per key: `ROW_NUMBER() OVER (PARTITION BY key ORDER BY date DESC, unique_id DESC)`, keep `rn = 1`.
- MAX-and-join and correlated subqueries work everywhere but return duplicates when the latest date ties.
- Point-in-time questions: filter the dates before ranking. Questions about the latest state: rank, then filter.
- Dedup by numbering copies of the same normalized key and keeping one; preview with SELECT before you DELETE.
