---
title: Take-home tests and live SQL interviews
minutes: 45
job: Almost every data analyst hiring process includes a SQL screen, either live in a shared editor or as a take-home dataset; interviewers grade how you reason as much as whether the query runs.
objectives:
  - Use a repeatable method in SQL interviews (clarify, state assumptions, check the grain, build in steps, validate)
  - Find and handle the edge cases interviewers probe (NULLs, ties, duplicates, empty periods and division by zero)
  - Manage time in a live round and scope a take-home deliverable
  - Solve interview-style problems under realistic conditions
review: Clarify the question and the grain before writing SQL, build the answer in small checked CTEs, say your assumptions and edge cases out loud, and validate the result before you call it done.
---

The interviewer shares an editor with three tables and says: "Find our best customers last year." Ten minutes
later you have a query that runs, and the interviewer asks: "Best by what? Which year? What about cancelled
orders? What if two customers tie?" SQL interviews test whether you would get the right answer at work, where
questions are vague and data is messy. This lesson gives you a method for that, then three problems to practice
it on.

## The formats you will meet

| Format | Typical setup | What is graded |
|---|---|---|
| Live coding | 30 to 60 minutes, shared editor, 2 to 4 questions of rising difficulty | reasoning out loud, correctness, handling hints |
| Take-home | a dataset or database, a business brief, 24 hours to a week | correct numbers, clear assumptions, communication, code quality |
| Conceptual | questions without a computer: joins, NULLs, window functions, indexes | precise explanations with small examples |

Typical topics, in the order they appear: filtering and aggregation, joins (including LEFT JOIN traps), `GROUP BY`
with `HAVING`, window functions (ranking, `LAG`, running totals), date handling, and one problem combining them,
such as retention or top N per group.

## Step 1: Clarify the question

Before writing SQL, turn the vague request into a precise one. Ask about the things that change the answer:

- **The metric**: "best" by revenue, order count or margin? Gross or net of discounts and refunds?
- **The population**: all customers or only some segments? Include cancelled or returned orders?
- **The time window**: calendar year, last 12 months, order date or ship date?
- **The output**: how many rows, which columns, what to do with ties?

Then say your interpretation back: "I will rank customers by 2025 net revenue, excluding cancelled orders, return
the top 10, and include ties at 10th place. Does that work?" Interviewers often leave gaps deliberately; asking
is part of the test. In a take-home, where you cannot ask, write the assumption down.

## Step 2: Check the grain and the data

Before joining, find out what one row of each table means and whether the keys are really unique. A two-minute
check prevents the most common interview error: a join that silently duplicates rows.

```sql Is order_id unique in orders? Is it unique in order_items?
SELECT 'orders'      AS tbl, COUNT(*) AS row_count, COUNT(DISTINCT order_id) AS distinct_orders FROM orders
UNION ALL
SELECT 'order_items',        COUNT(*),              COUNT(DISTINCT order_id)                    FROM order_items;
```

`orders` has one row per order; `order_items` has several rows per order. Any revenue you compute after joining
them must be summed from `order_items`, and any per-order count must use `COUNT(DISTINCT order_id)`.

```sql Look at the values you will filter on
SELECT status, COUNT(*) AS orders, SUM(ship_date IS NULL) AS without_ship_date
FROM orders
GROUP BY status
ORDER BY orders DESC;
```

Now you know the exact status labels (case and spelling), and that cancelled and processing orders have no ship
date. Saying "let me check the distinct values first" in a live round shows exactly the habit interviewers want.

## Step 3: Build in small, checked steps

Write the answer as a chain of CTEs and run each one as you go. In a live round, outline the steps first in
comments; it shows your plan and earns credit even if time runs out.

```sql Top customers by 2025 net revenue, built step by step
-- 1. order lines in scope   2. revenue per customer   3. rank   4. top 10 with ties
WITH lines_2025 AS (
  SELECT o.customer_id,
         oi.quantity * oi.unit_price * (1 - oi.discount) AS line_revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
),
customer_revenue AS (
  SELECT customer_id, SUM(line_revenue) AS revenue
  FROM lines_2025
  GROUP BY customer_id
),
ranked AS (
  SELECT customer_id, revenue,
         RANK() OVER (ORDER BY revenue DESC) AS revenue_rank
  FROM customer_revenue
)
SELECT r.revenue_rank, r.customer_id, c.first_name, c.last_name, ROUND(r.revenue, 2) AS revenue
FROM ranked r
JOIN customers c ON c.customer_id = r.customer_id
WHERE r.revenue_rank <= 10
ORDER BY r.revenue_rank, r.customer_id;
```

## Step 4: Talk through the edge cases

Interviewers probe the same handful of edge cases. Name them before they ask:

- **Ties**: `ROW_NUMBER` picks one arbitrarily, `RANK` keeps ties and skips numbers, `DENSE_RANK` keeps ties
  without gaps. "Top 3" with ties can return more than 3 rows; say which you chose.
- **NULLs**: `COUNT(col)` and `AVG(col)` ignore NULLs; `NOT IN` with a NULL returns nothing; a `WHERE` on the
  right table of a `LEFT JOIN` turns it into an inner join.
- **Duplicates**: join fan-out, duplicate records in the source, `COUNT(*)` versus `COUNT(DISTINCT ...)`.
- **Empty periods**: months with no orders disappear from a `GROUP BY` unless you build a date spine.
- **Division**: integer division (`7/2 = 3` in SQLite, PostgreSQL and SQL Server) and division by zero
  (`NULLIF(denominator, 0)`).
- **Dates**: time parts at range boundaries, time zones, order date versus ship date.

The NULL case is worth a quick demonstration, because it changes averages:

```sql AVG ignores NULLs: two different "average ratings"
SELECT ROUND(AVG(performance_rating), 2)                   AS avg_of_rated,
       ROUND(1.0 * SUM(performance_rating) / COUNT(*), 2)  AS avg_counting_unrated_as_zero,
       COUNT(*) - COUNT(performance_rating)                AS unrated_employees
FROM employees;
```

Neither number is wrong; they answer different questions. Saying which one the business wants, and why, is the
kind of answer that distinguishes a strong candidate.

> [!mistake] Writing the full query in one go, then debugging it under pressure
> A 40-line query that returns a wrong number gives you nowhere to start. Build CTE by CTE, run each, and check
> its row count against what you expect ("about 600 customers", "12 months"). When something breaks, you know
> which step broke it.

## Step 5: Validate before you say "done"

Spend the last minutes checking, out loud:

- **Row count**: is it plausible? One row per customer means no customer appears twice.
- **Totals**: does the sum of your breakdown match a simple total computed separately?
- **Spot check**: take one customer or one month and verify the number by hand with a small query.
- **Extremes**: look at the largest and smallest values; a revenue of ₹0 or ₹10 crore usually means a bug.

```sql Reconcile: the regional breakdown must add up to the total
WITH by_region AS (
  SELECT o.region, SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
  GROUP BY o.region
)
SELECT ROUND((SELECT SUM(revenue) FROM by_region), 2) AS sum_of_regions,
       ROUND((SELECT SUM(oi.quantity * oi.unit_price * (1 - oi.discount))
              FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
              WHERE o.status <> 'Cancelled'), 2)      AS overall_total;
```

## Time management in a live round

- Spend the first 2 to 5 minutes clarifying and looking at the data. It feels slow; it is the best use of time.
- Get a **correct simple version** first (for example without tie handling), then improve it. A working answer
  plus "next I would handle ties with DENSE_RANK" beats an unfinished perfect one.
- If you are stuck for more than a couple of minutes, say what you are trying and ask for a hint. Using a hint
  well is a positive signal.
- If you forget syntax, say so and describe the intent ("I would take the month from the date here; in
  PostgreSQL that is `date_trunc`"). Dialect details matter far less than logic.
- Keep 5 minutes for validation and for stating the edge cases you did not get to.

## Scoping a take-home

A take-home is graded on correctness first, then clarity. A strong submission has:

1. A short **summary of findings** at the top, with the numbers, written for a business reader.
2. An **assumptions** list: definitions, exclusions, how you treated NULLs and duplicates, data issues found.
3. The **queries**, formatted, commented, structured as CTEs, each answering one question.
4. **Validation** notes: reconciliations and checks you ran.
5. Optional next steps: what you would investigate with more time or data.

Respect the suggested time. If the brief says "about 3 hours", a 20-hour submission signals poor prioritization
more than dedication. Never fabricate a result to fill a gap: write what you could not determine and why.

> [!job] What interviewers are listening for
> "Before I join these, let me check whether `order_id` is unique in both tables." "I am assuming cancelled orders
> do not count as revenue." "Two customers tie for third; I kept both with RANK." "Quick sanity check: the
> monthly totals add up to the yearly total." Each sentence shows a habit that prevents wrong numbers at work.

## Practice: interview-style problems

Time yourself: about 10 minutes for the first, 15 for the second, 20 for the third. Clarify for yourself what
each prompt defines before you write SQL.

```exercise
title: Second-highest salary in each department
ordered: true
level: Medium
topic: window functions
company: Retail
For each department, return the **active** employees (`termination_date` IS NULL) who earn the **second-highest
distinct salary** among that department's active employees. If several people share that salary, return all of
them. Return `department_name`, `first_name`, `last_name` and `salary`, ordered by `department_name`, then
`employee_id`.
--- hint
`DENSE_RANK() OVER (PARTITION BY department_id ORDER BY salary DESC)` gives the highest distinct salary rank 1 and
the next distinct salary rank 2, even when the top salary is shared. Filter on active employees before ranking.
--- solution
WITH ranked AS (
  SELECT e.employee_id, e.department_id, e.first_name, e.last_name, e.salary,
         DENSE_RANK() OVER (PARTITION BY e.department_id ORDER BY e.salary DESC) AS salary_rank
  FROM employees e
  WHERE e.termination_date IS NULL
)
SELECT d.department_name, r.first_name, r.last_name, r.salary
FROM ranked r
JOIN departments d ON d.department_id = r.department_id
WHERE r.salary_rank = 2
ORDER BY d.department_name, r.employee_id;
--- explain
DENSE_RANK answers "second-highest distinct salary" correctly when the top salary is shared: ROW_NUMBER would
return the second person, who might earn the same as the first, and RANK would skip rank 2 after a tie. Filtering
active employees inside the CTE matters: filtering after ranking would rank leavers too. The Executive department
has one active employee, so it has no second salary and no row; whether it should appear with NULLs is another
question to ask. Say these choices out loud in an interview.
```

```exercise
title: Month-over-month revenue change
ordered: true
level: Medium
topic: window functions, dates
company: E-commerce
For each month of **2025**, return `month` (`'YYYY-MM'`), `revenue` (net line revenue of non-cancelled orders,
rounded to 2 decimals), `prev_revenue` (the previous month's revenue, rounded to 2 decimals, NULL for January) and
`pct_change` (percentage change from the previous month, rounded to 1 decimal, NULL for January), ordered by
`month`.
--- hint
Aggregate revenue by month in a CTE, then use `LAG(revenue) OVER (ORDER BY month)`. Compute the percentage from
unrounded values: `100.0 * (revenue - prev) / prev`. LAG over 2025 only gives NULL for January, as required.
--- solution
WITH monthly AS (
  SELECT strftime('%Y-%m', o.order_date) AS month,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM orders o
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
  GROUP BY strftime('%Y-%m', o.order_date)
),
with_prev AS (
  SELECT month, revenue,
         LAG(revenue) OVER (ORDER BY month) AS prev_revenue
  FROM monthly
)
SELECT month,
       ROUND(revenue, 2)                                              AS revenue,
       ROUND(prev_revenue, 2)                                         AS prev_revenue,
       ROUND(100.0 * (revenue - prev_revenue) / NULLIF(prev_revenue, 0), 1) AS pct_change
FROM with_prev
ORDER BY month;
--- explain
Edge cases to mention: January has no previous month inside the filter (if the business wants December 2024 as
the base, compute LAG before filtering to 2025); `NULLIF` guards against a month with zero revenue; a month with
no orders at all would be missing entirely and need a date spine. Rounding happens only at the end, so the
percentage is computed from exact values.
```

```exercise
title: 90-day repeat purchase rate
ordered: false
level: Hard
topic: cohorts, subqueries
company: E-commerce
Consider customers whose **first non-cancelled order** was placed in **2024**. A customer counts as a repeat
customer if they placed **another non-cancelled order** after their first order and no more than **90 days** after
it (measured with `julianday` on the full timestamps). Return one row with `cohort_customers`, `repeat_customers`
and `repeat_rate_pct` (repeat customers as a percentage of the cohort, rounded to 1 decimal).
--- hint
CTE 1: each customer's first non-cancelled `order_date` (MIN). CTE 2: keep customers whose first order falls in
2024. Then, for each, use `EXISTS` to look for a non-cancelled order with `order_date > first_order_at` and
`julianday(order_date) - julianday(first_order_at) <= 90`.
--- solution
WITH first_orders AS (
  SELECT customer_id, MIN(order_date) AS first_order_at
  FROM orders
  WHERE status <> 'Cancelled'
  GROUP BY customer_id
),
cohort AS (
  SELECT customer_id, first_order_at
  FROM first_orders
  WHERE first_order_at >= '2024-01-01' AND first_order_at < '2025-01-01'
),
flags AS (
  SELECT c.customer_id,
         EXISTS (
           SELECT 1
           FROM orders o
           WHERE o.customer_id = c.customer_id
             AND o.status <> 'Cancelled'
             AND o.order_date > c.first_order_at
             AND julianday(o.order_date) - julianday(c.first_order_at) <= 90
         ) AS is_repeat
  FROM cohort c
)
SELECT COUNT(*)                                   AS cohort_customers,
       SUM(is_repeat)                             AS repeat_customers,
       ROUND(100.0 * SUM(is_repeat) / COUNT(*), 1) AS repeat_rate_pct
FROM flags;
--- explain
The cohort is defined by the first order across all time, not the first order in 2024: a customer who first bought
in 2023 is excluded. Clarifying questions worth asking: should cancelled orders define the first order (here they
do not), does a second order on the same day count (here yes, if it is later), and should the window be 90 days
or 3 calendar months? `100.0 *` avoids integer division.
```

## Check your understanding

```check
An interviewer asks, "Which product category grew the most?" What should you do first?
- [ ] Write a query comparing 2024 and 2025 revenue by category
- [x] Clarify the metric (revenue, units, margin), the periods compared, and absolute versus percentage growth
- [ ] Ask for the answer
- [ ] Start with SELECT * on every table
> "Grew the most" has several reasonable readings that give different answers. A short clarification, stated back
> as your interpretation, is what the interviewer is waiting for.
```

```check
Your top-customers query returns 1,180 rows, but there are only 600 customers. What is the most likely cause?
- [ ] The database has duplicate customers
- [x] A join to a one-to-many table (such as order_items) multiplied rows and the GROUP BY or DISTINCT is missing or wrong
- [ ] ROUND changed the row count
- [ ] ORDER BY added rows
> More rows than the grain allows is the signature of join fan-out. Checking grain and row counts at each CTE
> finds it quickly.
```

```check
"Return the top 3 products by revenue." Two products tie for third place. Which answer is best in an interview?
- [ ] Use LIMIT 3 and say nothing
- [ ] Return an error
- [x] Point out the tie, then choose explicitly: RANK or DENSE_RANK to include both, or ROW_NUMBER with a stated tie-breaker
- [ ] Remove both tied products
> Ties are a classic probe. Any choice can be right if you name it; silently letting LIMIT pick one is the weak
> answer because the result changes unpredictably.
```

## Key takeaways

- Clarify the metric, population, time window and output before writing SQL; state your interpretation.
- Check each table's grain and the values you filter on before joining.
- Build CTE by CTE, checking row counts; name ties, NULLs, duplicates, empty periods and division edge cases.
- Validate with totals, spot checks and extremes; leave time for it.
- In take-homes, lead with findings and list assumptions; respect the time box.
