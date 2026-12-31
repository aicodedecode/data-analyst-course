---
title: "Coding problems: hard"
summary: Sixteen problems at the level of senior analyst rounds and take-home tests, covering gaps and islands, sessionization, ordered funnels, cohort retention, budget variance, point-in-time joins, Pareto cutoffs, interval overlap, medians, recursive hierarchies, attribution and messy-data deduplication.
---

Hard problems are rarely about obscure syntax. They test whether you can break a business question into a chain of
small, checkable steps, and whether you know the handful of patterns that keep recurring: gaps and islands,
sessionization, "as of" lookups, cumulative shares, interval overlap and recursive walks. Write one CTE per step,
run each step on its own, and check its row count before you build the next one. In an interview, saying "let me
check the grain here" is a strength, not a delay.

Unless a problem says otherwise, revenue is `quantity * unit_price * (1 - discount)` from `order_items`, and
cancelled orders are excluded. A current employee has `termination_date IS NULL`.

```exercise
title: Longest login streak
level: Hard
topic: Gaps and islands
company: Consumer apps
ordered: true
Using `app_logins` (one row per customer per day), find each customer's **longest run of consecutive login days**.
If a customer has two runs of the same length, keep the earlier one. Return the 10 customers with the longest
streaks: `customer_id`, `streak_start`, `streak_end` (dates as `YYYY-MM-DD`) and `streak_days`, sorted by
`streak_days` descending, then `customer_id`.
--- hint
Within a customer, `julianday(login_date) - ROW_NUMBER()` is constant across consecutive days. Group by that value
to get one row per streak.
--- solution
WITH numbered AS (
  SELECT customer_id, login_date,
         julianday(login_date)
           - ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY login_date) AS island
  FROM app_logins
),
streaks AS (
  SELECT customer_id,
         MIN(login_date) AS streak_start,
         MAX(login_date) AS streak_end,
         COUNT(*) AS streak_days
  FROM numbered
  GROUP BY customer_id, island
),
best AS (
  SELECT *,
         ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY streak_days DESC, streak_start) AS rn
  FROM streaks
)
SELECT customer_id, streak_start, streak_end, streak_days
FROM best
WHERE rn = 1
ORDER BY streak_days DESC, customer_id
LIMIT 10;
--- explain
This is the gaps-and-islands pattern. Dates rise by one per day and row numbers rise by one per row, so their
difference stays the same while the days are consecutive and jumps after a gap. Each distinct difference is one
island (streak). In PostgreSQL you would write `login_date - ROW_NUMBER() OVER (...) * INTERVAL '1 day'`; in SQL
Server, `DATEADD(day, -ROW_NUMBER() OVER (...), login_date)`.

Common wrong answers: using `RANK()` with duplicate dates (deduplicate first if the table allows duplicates),
returning every customer's streaks instead of the longest one, and taking `MAX(streak_days)` per customer without
a way to report which dates it covered.
```

```exercise
title: Sessionize the clickstream
level: Hard
topic: Sessionization
company: E-commerce
ordered: true
`web_events` has no session id. Define a session per `anonymous_id`: a new session starts at a visitor's first event
and whenever more than **30 minutes** pass since that visitor's previous event (order events by `event_time`, then
`event_id`). A session's device is the device of its first event. Return, per `device`: `sessions`,
`avg_events_per_session` and `avg_session_minutes` (last event time minus first event time, in minutes), both
averages rounded to 2 decimals. Sort by `sessions` descending.
--- hint
Flag each event that starts a session (no previous event, or a gap over 30 minutes), turn the flags into a session
number with a running `SUM`, then aggregate per visitor and session number.
--- solution
WITH ordered AS (
  SELECT anonymous_id, event_id, event_time, device,
         LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS prev_time
  FROM web_events
),
flagged AS (
  SELECT *,
         CASE WHEN prev_time IS NULL
                OR unixepoch(event_time) - unixepoch(prev_time) > 30 * 60
              THEN 1 ELSE 0 END AS is_new_session
  FROM ordered
),
numbered AS (
  SELECT *,
         SUM(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id
                                   ROWS UNBOUNDED PRECEDING) AS session_no
  FROM flagged
),
with_device AS (
  SELECT n.*,
         FIRST_VALUE(device) OVER (PARTITION BY anonymous_id, session_no ORDER BY event_time, event_id) AS session_device
  FROM numbered AS n
),
sessions AS (
  SELECT anonymous_id, session_no,
         MIN(session_device) AS device,
         COUNT(*) AS events,
         (unixepoch(MAX(event_time)) - unixepoch(MIN(event_time))) / 60.0 AS minutes
  FROM with_device
  GROUP BY anonymous_id, session_no
)
SELECT device,
       COUNT(*) AS sessions,
       ROUND(AVG(events), 2) AS avg_events_per_session,
       ROUND(AVG(minutes), 2) AS avg_session_minutes
FROM sessions
GROUP BY device
ORDER BY sessions DESC;
--- explain
Sessionization is "flag the boundaries, then running-sum the flags". The running `SUM` of the 1/0 flag numbers the
sessions 1, 2, 3 within each visitor. `FIRST_VALUE` over the session partition gives every row its session's first
device, so `MIN(session_device)` simply picks that one value.

Wrong answers: partitioning by `customer_id` (NULL for logged-out visitors, so they merge into one giant visitor),
using `>=` instead of `>` for the 30-minute rule, computing minutes as `julianday` differences without multiplying by
1440, and grouping sessions by the device of each event, which counts a session twice when the device changes.
```

```exercise
title: Ordered checkout funnel
level: Hard
topic: Funnels
company: E-commerce
ordered: true
Build a funnel of visitors (`anonymous_id`) in `web_events` where each step must happen **strictly after** the
previous step: first `product_view`; then an `add_to_cart` later than that first product view; then a `checkout`
later than that first qualifying add-to-cart; then a `purchase` later than that first qualifying checkout. Return
`step_order` (1 to 4), `step` (the event type), `visitors` and `pct_of_previous` (visitors as a percentage of the
previous step, rounded to 2 decimals; NULL for step 1). Sort by `step_order`.
--- hint
One CTE per step: the first time each visitor did the step after their time for the previous step. Join each step
to the previous step's CTE on `anonymous_id` and `event_time >` the earlier time.
--- solution
WITH s1 AS (
  SELECT anonymous_id, MIN(event_time) AS t
  FROM web_events
  WHERE event_type = 'product_view'
  GROUP BY anonymous_id
),
s2 AS (
  SELECT w.anonymous_id, MIN(w.event_time) AS t
  FROM web_events AS w
  JOIN s1 ON s1.anonymous_id = w.anonymous_id AND w.event_time > s1.t
  WHERE w.event_type = 'add_to_cart'
  GROUP BY w.anonymous_id
),
s3 AS (
  SELECT w.anonymous_id, MIN(w.event_time) AS t
  FROM web_events AS w
  JOIN s2 ON s2.anonymous_id = w.anonymous_id AND w.event_time > s2.t
  WHERE w.event_type = 'checkout'
  GROUP BY w.anonymous_id
),
s4 AS (
  SELECT w.anonymous_id, MIN(w.event_time) AS t
  FROM web_events AS w
  JOIN s3 ON s3.anonymous_id = w.anonymous_id AND w.event_time > s3.t
  WHERE w.event_type = 'purchase'
  GROUP BY w.anonymous_id
),
steps AS (
  SELECT 1 AS step_order, 'product_view' AS step, COUNT(*) AS visitors FROM s1
  UNION ALL SELECT 2, 'add_to_cart', COUNT(*) FROM s2
  UNION ALL SELECT 3, 'checkout', COUNT(*) FROM s3
  UNION ALL SELECT 4, 'purchase', COUNT(*) FROM s4
)
SELECT step_order, step, visitors,
       ROUND(100.0 * visitors / LAG(visitors) OVER (ORDER BY step_order), 2) AS pct_of_previous
FROM steps
ORDER BY step_order;
--- explain
Chaining each step to the previous step's time enforces the sequence. Taking the first qualifying time at each step
(the `MIN`) gives every visitor the best chance to complete the next step, which is the usual funnel convention.

The tempting shortcut, `COUNT(DISTINCT CASE WHEN event_type = 'checkout' THEN anonymous_id END)` per step, counts
visitors who did the step in any order, so a checkout before any add-to-cart still counts. Funnels built that way
can even show a later step larger than an earlier one. Also decide the unit (visitor, session or customer) before
writing code: it changes every number.
```

```exercise
title: Cohort retention, months 1 to 3
level: Hard
topic: Cohorts
company: E-commerce
ordered: true
Assign each customer to a **cohort**: the calendar month of their first non-cancelled order. For the cohorts from
**2024-01 to 2024-12**, return `cohort_month` (`YYYY-MM`), `cohort_size`, and `m1_pct`, `m2_pct`, `m3_pct`: the
percentage of the cohort with at least one non-cancelled order in the 1st, 2nd and 3rd calendar month after the
cohort month (rounded to 1 decimal). Sort by `cohort_month`.
--- hint
Turn each month into a number (`year * 12 + month`) so "months since cohort" is a subtraction. Then count distinct
customers per offset with conditional aggregation.
--- solution
WITH activity AS (
  SELECT DISTINCT customer_id,
         CAST(strftime('%Y', order_date) AS INTEGER) * 12
           + CAST(strftime('%m', order_date) AS INTEGER) AS month_index
  FROM orders
  WHERE status <> 'Cancelled'
),
cohorts AS (
  SELECT customer_id, MIN(month_index) AS cohort_index
  FROM activity
  GROUP BY customer_id
),
joined AS (
  SELECT c.customer_id, c.cohort_index, a.month_index - c.cohort_index AS offset
  FROM cohorts AS c
  JOIN activity AS a ON a.customer_id = c.customer_id
)
SELECT printf('%04d-%02d', (cohort_index - 1) / 12, (cohort_index - 1) % 12 + 1) AS cohort_month,
       COUNT(DISTINCT customer_id) AS cohort_size,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN offset = 1 THEN customer_id END) / COUNT(DISTINCT customer_id), 1) AS m1_pct,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN offset = 2 THEN customer_id END) / COUNT(DISTINCT customer_id), 1) AS m2_pct,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN offset = 3 THEN customer_id END) / COUNT(DISTINCT customer_id), 1) AS m3_pct
FROM joined
WHERE cohort_index BETWEEN 2024 * 12 + 1 AND 2024 * 12 + 12
GROUP BY cohort_index
ORDER BY cohort_month;
--- explain
The month index turns calendar arithmetic into integer arithmetic, so December to January is +1 like any other
month. Converting back uses `(index - 1) / 12` for the year and `(index - 1) % 12 + 1` for the month. Every
customer has an offset-0 row (their first month), so `COUNT(DISTINCT customer_id)` over the joined rows is the
cohort size.

Wrong answers: defining the cohort by `signup_date` when the question says first order; using 30-day windows
instead of calendar months (a different, also valid, definition, so state yours); and dividing by the number of
active customers in the later month instead of the cohort size. Cohorts late in the data need enough months of
follow-up, which is why this question stops at 2024-12.
```

```exercise
title: Budget versus actual, 2025
level: Hard
topic: Finance
company: Fintech
ordered: true
Compare 2025 actuals to budget for every general-ledger account (all cost centers combined). `gl_transactions`
stores revenue as positive and costs as negative amounts; `budgets` stores every account as a positive number.
Express actuals on the budget's sign convention (revenue as is, COGS and Expense flipped to positive). Return
`account_name`, `account_type`, `budget`, `actual`, `variance` (actual minus budget), all rounded to 2 decimals,
`variance_pct` (variance as a percentage of budget, rounded to 2 decimals), `assessment` (`Favorable` when revenue is
at or above budget or a cost is at or below budget, otherwise `Unfavorable`) and `variance_rank` (1 = largest
absolute `variance_pct`, ranked on the unrounded value with `RANK()`). Sort by `variance_rank`, then `account_name`.
--- hint
Aggregate actuals and budgets separately to one row per account, then join the two summaries. Flip the sign with a
CASE on `account_type`.
--- solution
WITH actuals AS (
  SELECT t.account_id,
         SUM(CASE WHEN a.account_type = 'Revenue' THEN t.amount ELSE -t.amount END) AS actual
  FROM gl_transactions AS t
  JOIN gl_accounts AS a ON a.account_id = t.account_id
  WHERE t.txn_date >= '2025-01-01' AND t.txn_date < '2026-01-01'
  GROUP BY t.account_id
),
budget AS (
  SELECT account_id, SUM(budget_amount) AS budget
  FROM budgets
  WHERE budget_month BETWEEN '2025-01' AND '2025-12'
  GROUP BY account_id
),
combined AS (
  SELECT a.account_name, a.account_type, b.budget, ac.actual,
         ac.actual - b.budget AS variance,
         100.0 * (ac.actual - b.budget) / b.budget AS variance_pct
  FROM gl_accounts AS a
  JOIN budget AS b ON b.account_id = a.account_id
  JOIN actuals AS ac ON ac.account_id = a.account_id
)
SELECT account_name, account_type,
       ROUND(budget, 2) AS budget,
       ROUND(actual, 2) AS actual,
       ROUND(variance, 2) AS variance,
       ROUND(variance_pct, 2) AS variance_pct,
       CASE WHEN (account_type = 'Revenue' AND variance >= 0)
              OR (account_type <> 'Revenue' AND variance <= 0)
            THEN 'Favorable' ELSE 'Unfavorable' END AS assessment,
       RANK() OVER (ORDER BY ABS(variance_pct) DESC) AS variance_rank
FROM combined
ORDER BY variance_rank, account_name;
--- explain
The key step is aggregating each side to the account grain before joining. Joining raw transactions to monthly
budget rows first multiplies each budget row by the number of matching transactions and inflates the budget many
times over: the classic fan-out bug.

Sign conventions are the second trap. Without flipping, every cost account shows a huge negative "variance".
"Favorable" depends on the account type: spending less than budget is good, earning less than budget is bad.
```

```exercise
title: Longest gap without store orders
level: Hard
topic: Gaps and islands
company: Retail
ordered: true
For each store, look at the distinct days in **2025** on which it received at least one order (any status). Find
the **longest stretch of days with no orders** between two order days. If two stretches tie, keep the earlier one.
Return `store_name`, `gap_start` (first day with no orders), `gap_end` (last day with no orders), both as
`YYYY-MM-DD`, and `days_without_orders`. Sort by `days_without_orders` descending, then `store_name`.
--- hint
List order days per store, use `LEAD` to get the next order day, and the gap is the days strictly between them.
--- solution
WITH days AS (
  SELECT DISTINCT store_id, date(order_date) AS d
  FROM orders
  WHERE store_id IS NOT NULL
    AND order_date >= '2025-01-01' AND order_date < '2026-01-01'
),
gaps AS (
  SELECT store_id, d,
         LEAD(d) OVER (PARTITION BY store_id ORDER BY d) AS next_d
  FROM days
),
ranked AS (
  SELECT store_id,
         date(d, '+1 day') AS gap_start,
         date(next_d, '-1 day') AS gap_end,
         CAST(julianday(next_d) - julianday(d) - 1 AS INTEGER) AS days_without_orders,
         ROW_NUMBER() OVER (PARTITION BY store_id
                            ORDER BY julianday(next_d) - julianday(d) DESC, d) AS rn
  FROM gaps
  WHERE next_d IS NOT NULL
    AND julianday(next_d) - julianday(d) > 1
)
SELECT s.store_name, r.gap_start, r.gap_end, r.days_without_orders
FROM ranked AS r
JOIN stores AS s ON s.store_id = r.store_id
WHERE r.rn = 1
ORDER BY r.days_without_orders DESC, s.store_name;
--- explain
Gaps are the mirror image of islands: compare each order day to the next one, and any difference above one day is a
gap of `difference - 1` empty days. `DISTINCT` on the day first is essential, because several orders on one day
would otherwise create zero-length "gaps".

Common slips: forgetting `date()` on the timestamp (so `LEAD` compares times, not days), reporting the order days
themselves as the gap boundaries (off by one on both ends), and including the stretch before the first or after the
last order of the year, which the prompt excludes.
```

```exercise
title: Point-in-time payroll
level: Hard
topic: Slowly changing data
company: HR tech
ordered: true
Rebuild payroll **as of 30 June 2024**. An employee counts if `hire_date` is on or before `2024-06-30` and they had
not left by then (`termination_date` is NULL or later than `2024-06-30`). Their salary is the `salary_history` row
with the latest `effective_date` on or before `2024-06-30`. Return per department: `department_name`, `headcount`
and `payroll` (sum of those salaries, rounded to 0 decimals), sorted by `payroll` descending.
--- hint
Filter `salary_history` to rows effective on or before the date, then keep the latest row per employee with
`ROW_NUMBER()`. Join that to the employees employed on the date.
--- solution
WITH employed AS (
  SELECT employee_id, department_id
  FROM employees
  WHERE hire_date <= '2024-06-30'
    AND (termination_date IS NULL OR termination_date > '2024-06-30')
),
salary_then AS (
  SELECT employee_id, salary,
         ROW_NUMBER() OVER (PARTITION BY employee_id ORDER BY effective_date DESC) AS rn
  FROM salary_history
  WHERE effective_date <= '2024-06-30'
)
SELECT d.department_name,
       COUNT(*) AS headcount,
       ROUND(SUM(s.salary), 0) AS payroll
FROM employed AS e
JOIN salary_then AS s ON s.employee_id = e.employee_id AND s.rn = 1
JOIN departments AS d ON d.department_id = e.department_id
GROUP BY d.department_name
ORDER BY payroll DESC;
--- explain
`salary_history` is a type 2 slowly changing record: each row is valid from its `effective_date` until the next
row. An "as of" lookup filters to rows that had started by the date and keeps the newest. Using
`employees.salary` (today's value) is the most common wrong answer, followed by forgetting that people who have
since left were still on payroll on that date. This also assumes employees did not change department, since
`employees` keeps only the current department; say so in an interview.
```

```exercise
title: Pareto cutoff
level: Hard
topic: Window functions
company: Retail
ordered: true
Which products make up the first **80% of 2025 revenue**? Rank products by 2025 revenue (highest first, ties by
`product_id`) and return every product up to and including the one whose cumulative share first reaches or passes
80%. Return `product_name`, `revenue` and `cumulative_pct` (cumulative revenue as a percentage of total 2025
revenue), both rounded to 2 decimals, in that rank order.
--- hint
Compute a running SUM and the grand total with window functions. A product belongs in the list if the cumulative
revenue **before** it is still below 80% of the total.
--- solution
WITH product_revenue AS (
  SELECT p.product_id, p.product_name,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue
  FROM order_items AS oi
  JOIN orders AS o ON o.order_id = oi.order_id
  JOIN products AS p ON p.product_id = oi.product_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
  GROUP BY p.product_id, p.product_name
),
cumulative AS (
  SELECT product_id, product_name, revenue,
         SUM(revenue) OVER (ORDER BY revenue DESC, product_id ROWS UNBOUNDED PRECEDING) AS running,
         SUM(revenue) OVER () AS total
  FROM product_revenue
)
SELECT product_name,
       ROUND(revenue, 2) AS revenue,
       ROUND(100.0 * running / total, 2) AS cumulative_pct
FROM cumulative
WHERE running - revenue < 0.8 * total
ORDER BY revenue DESC, product_id;
--- explain
`running - revenue` is the cumulative total before the current product. Keeping rows where that is below 80%
includes the product that crosses the line, which is what "the products that make up 80%" means. Filtering on
`running <= 0.8 * total` stops one product short.

Use `ROWS` in the running sum: with the default `RANGE` frame, products with identical revenue would share one
cumulative value. Present the answer as "N of 46 products drive 80% of revenue", which is the sentence a
stakeholder remembers.
```

```exercise
title: Peak concurrent memberships
level: Hard
topic: Interval overlap
company: Subscription
ordered: false
A subscription is active from its `start_date` up to but **not including** its `end_date` (NULL means still active).
What is the highest number of subscriptions active at the same time, and on which date was that peak first reached?
Count the active subscriptions at the end of each date. Return one row with `peak_active` and `first_peak_date`.
--- hint
Turn every interval into events: +1 on `start_date`, -1 on `end_date`. Sum the events per date, then take a running
total in date order.
--- solution
WITH events AS (
  SELECT start_date AS d, 1 AS delta FROM subscriptions
  UNION ALL
  SELECT end_date, -1 FROM subscriptions WHERE end_date IS NOT NULL
),
per_day AS (
  SELECT d, SUM(delta) AS net FROM events GROUP BY d
),
running AS (
  SELECT d, SUM(net) OVER (ORDER BY d ROWS UNBOUNDED PRECEDING) AS active
  FROM per_day
)
SELECT active AS peak_active, MIN(d) AS first_peak_date
FROM running
WHERE active = (SELECT MAX(active) FROM running);
--- explain
The event (sweep-line) method answers overlap questions in one pass: each start adds one, each end removes one, and
the running total is the number of open intervals. Netting per date before the running sum means a subscription
ending and another starting on the same day are handled together, matching the "end date not included" rule.

The self-join alternative, counting pairs where `a.start_date < COALESCE(b.end_date, '9999-12-31') AND b.start_date <
COALESCE(a.end_date, '9999-12-31')`, finds which intervals overlap but not the peak, and it grows with the square of
the row count. The same overlap condition is how you check whether one customer has two memberships at once (in this
data, none do).
```

```exercise
title: Median order value by region
level: Hard
topic: Window functions
company: E-commerce
ordered: true
For non-cancelled orders placed in 2025, compute each order's value (sum of its line revenue). Return, per `region`,
`orders` and `median_order_value`, rounded to 2 decimals. Use the standard median: the middle value for an odd
count, the average of the two middle values for an even count. Do not use a MEDIAN or PERCENTILE function. Sort by
`median_order_value` descending.
--- hint
Number the orders within each region by value and count them. The middle positions are `(n + 1) / 2` and
`(n + 2) / 2` with integer division; for odd `n` both are the same row.
--- solution
WITH order_values AS (
  SELECT o.order_id, o.region,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS order_value
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
  GROUP BY o.order_id, o.region
),
positioned AS (
  SELECT region, order_value,
         ROW_NUMBER() OVER (PARTITION BY region ORDER BY order_value, order_id) AS rn,
         COUNT(*) OVER (PARTITION BY region) AS n
  FROM order_values
)
SELECT region,
       MAX(n) AS orders,
       ROUND(AVG(order_value), 2) AS median_order_value
FROM positioned
WHERE rn IN ((n + 1) / 2, (n + 2) / 2)
GROUP BY region
ORDER BY median_order_value DESC;
--- explain
With n = 7, both expressions give 4 (one middle row). With n = 8, they give 4 and 5, and AVG of those two rows is
the median. This relies on integer division, which SQLite, PostgreSQL and SQL Server use for integers; in MySQL `/`
returns a decimal, so write `DIV` or use `FLOOR`.

In PostgreSQL, SQL Server and Snowflake, `PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY order_value)` returns the same
result; it is an ordinary aggregate in PostgreSQL and a window function in SQL Server. Remember that the median is
computed per order, so building order values first (one row per order) is required: a median over order lines
answers a different question.
```

```exercise
title: Month-end subscribers and MRR
level: Hard
topic: Recursive CTEs
company: Subscription
ordered: true
For each month of **2025**, count the subscriptions active on the **last day of the month** (`start_date` on or
before that day, and `end_date` NULL or later than that day) and their total `monthly_fee`. Return `month`
(`YYYY-MM`), `active_subscriptions` and `mrr` (rounded to 2 decimals) for all 12 months, sorted by `month`.
--- hint
Generate the 12 months with a recursive CTE, compute each month's last day with `date(m, '+1 month', '-1 day')`, and
LEFT JOIN subscriptions on the "active on that day" condition.
--- solution
WITH RECURSIVE months(m) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(m, '+1 month') FROM months WHERE m < '2025-12-01'
),
month_ends AS (
  SELECT strftime('%Y-%m', m) AS month, date(m, '+1 month', '-1 day') AS month_end
  FROM months
)
SELECT me.month,
       COUNT(s.subscription_id) AS active_subscriptions,
       ROUND(COALESCE(SUM(s.monthly_fee), 0), 2) AS mrr
FROM month_ends AS me
LEFT JOIN subscriptions AS s
  ON s.start_date <= me.month_end
 AND (s.end_date IS NULL OR s.end_date > me.month_end)
GROUP BY me.month
ORDER BY me.month;
--- explain
A snapshot metric needs a calendar to drive it: you join each month-end to every interval that covers it (a range
join). Driving from `subscriptions` instead would skip any month in which nothing started or ended. `COUNT(s.
subscription_id)` and `COALESCE` keep months with no active subscriptions at 0 rather than dropping them.

Using `status = 'Active'` is wrong here: status reflects today, not each month-end. In PostgreSQL the calendar is
`generate_series('2025-01-01'::date, '2025-12-01', interval '1 month')`; SQL Server 2022 has `GENERATE_SERIES` for
integers, and older versions use a recursive CTE as here.
```

```exercise
title: Org size under each executive
level: Hard
topic: Recursive CTEs
company: HR tech
ordered: true
For each **current** employee who reports directly to the CEO (`employee_id = 1`), count everyone in their part of
the organization: themselves plus all current employees below them at any depth. Return `head_name` (first and last
name), `job_title`, `org_size` and `org_payroll` (sum of current salaries in that part of the organization, rounded
to 0 decimals). Sort by `org_size` descending, then `head_name`.
--- hint
Seed a recursive CTE with the CEO's direct reports, carrying their id as `root_id`. The recursive step adds current
employees whose `manager_id` is already in the tree, keeping the same `root_id`.
--- solution
WITH RECURSIVE tree(root_id, employee_id) AS (
  SELECT employee_id, employee_id
  FROM employees
  WHERE manager_id = 1 AND termination_date IS NULL
  UNION ALL
  SELECT t.root_id, e.employee_id
  FROM employees AS e
  JOIN tree AS t ON e.manager_id = t.employee_id
  WHERE e.termination_date IS NULL
)
SELECT h.first_name || ' ' || h.last_name AS head_name,
       h.job_title,
       COUNT(*) AS org_size,
       ROUND(SUM(e.salary), 0) AS org_payroll
FROM tree AS t
JOIN employees AS e ON e.employee_id = t.employee_id
JOIN employees AS h ON h.employee_id = t.root_id
GROUP BY t.root_id, h.first_name, h.last_name, h.job_title
ORDER BY org_size DESC, head_name;
--- explain
The anchor member picks the starting rows; the recursive member joins the table to the rows found so far, until no
new rows appear. Carrying `root_id` through every level is what lets you aggregate per executive at the end.

Counting `manager_id = root` gives direct reports only, a different number. Real hierarchies can contain cycles from
bad data; PostgreSQL 14+ has a `CYCLE` clause, and elsewhere you carry a path string or a depth limit. SQL Server
writes the same query without the `RECURSIVE` keyword and stops at 100 levels unless you set `OPTION (MAXRECURSION
n)`.
```

```exercise
title: Customer churn by segment
level: Hard
topic: Anti-joins
company: E-commerce
ordered: true
A customer is **active in 2024** if they placed at least one non-cancelled order in 2024. An active-2024 customer has
**churned** if they placed no non-cancelled order in 2025. Return per `segment`: `active_2024`, `churned` and
`churn_pct` (churned as a percentage of active_2024, rounded to 2 decimals), sorted by `churn_pct` descending.
--- hint
Build two sets of customer ids (2024 buyers, 2025 buyers), LEFT JOIN the first to the second, and count the
non-matches per segment.
--- solution
WITH buyers_2024 AS (
  SELECT DISTINCT customer_id
  FROM orders
  WHERE status <> 'Cancelled'
    AND order_date >= '2024-01-01' AND order_date < '2025-01-01'
),
buyers_2025 AS (
  SELECT DISTINCT customer_id
  FROM orders
  WHERE status <> 'Cancelled'
    AND order_date >= '2025-01-01' AND order_date < '2026-01-01'
)
SELECT c.segment,
       COUNT(*) AS active_2024,
       COUNT(*) - COUNT(b25.customer_id) AS churned,
       ROUND(100.0 * (COUNT(*) - COUNT(b25.customer_id)) / COUNT(*), 2) AS churn_pct
FROM buyers_2024 AS b24
JOIN customers AS c ON c.customer_id = b24.customer_id
LEFT JOIN buyers_2025 AS b25 ON b25.customer_id = b24.customer_id
GROUP BY c.segment
ORDER BY churn_pct DESC;
--- explain
Deduplicating each year to one row per customer before joining keeps the counts at the customer grain. Joining raw
orders to raw orders multiplies rows (every 2024 order times every 2025 order) and wrecks both counts.

The denominator is the 2024 base, not all customers. Interviewers often follow up with "what about customers who
first bought in 2025?": they are new, not retained, and belong in a separate acquisition metric.
```

```exercise
title: First-touch versus last-touch attribution
level: Hard
topic: Attribution
company: Marketing tech
ordered: true
For every visitor (`anonymous_id`) in `web_events` who made at least one purchase, find two sources: **first touch**,
the `utm_source` of the visitor's earliest event, and **last touch**, the `utm_source` on the visitor's first
`purchase` event (for both, order by `event_time`, then `event_id`; show NULL as `unknown`). Return one row per
source that appears in either model: `source`, `first_touch_purchasers` and `last_touch_purchasers`. Sort by
`first_touch_purchasers` descending, then `source`.
--- hint
Rank each visitor's events twice: once over all events, once over purchases only. Then stack the two results with
UNION ALL and count per source and model with conditional aggregation.
--- solution
WITH purchasers AS (
  SELECT DISTINCT anonymous_id FROM web_events WHERE event_type = 'purchase'
),
first_touch AS (
  SELECT anonymous_id, COALESCE(utm_source, 'unknown') AS source
  FROM (
    SELECT w.anonymous_id, w.utm_source,
           ROW_NUMBER() OVER (PARTITION BY w.anonymous_id ORDER BY w.event_time, w.event_id) AS rn
    FROM web_events AS w
    JOIN purchasers AS p ON p.anonymous_id = w.anonymous_id
  ) AS x
  WHERE rn = 1
),
last_touch AS (
  SELECT anonymous_id, COALESCE(utm_source, 'unknown') AS source
  FROM (
    SELECT anonymous_id, utm_source,
           ROW_NUMBER() OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS rn
    FROM web_events
    WHERE event_type = 'purchase'
  ) AS y
  WHERE rn = 1
),
stacked AS (
  SELECT source, 'first' AS model FROM first_touch
  UNION ALL
  SELECT source, 'last' FROM last_touch
)
SELECT source,
       SUM(CASE WHEN model = 'first' THEN 1 ELSE 0 END) AS first_touch_purchasers,
       SUM(CASE WHEN model = 'last' THEN 1 ELSE 0 END) AS last_touch_purchasers
FROM stacked
GROUP BY source
ORDER BY first_touch_purchasers DESC, source;
--- explain
Stacking with `UNION ALL` and pivoting with conditional aggregation guarantees every source appears once, even if it
shows up in only one model. Joining the two models on `source` would lose sources missing from one side unless you
used a FULL OUTER JOIN, and joining them per visitor and then grouping is easy to double count.

`UNION` instead of `UNION ALL` would collapse identical (source, model) rows and destroy the counts. Both columns
sum to the number of purchasing visitors; checking that is a quick sanity test.
```

```exercise
title: Same-store sales growth
level: Hard
topic: Window functions
company: Retail
ordered: true
Same-store sales compare only stores that traded for the whole of both periods. For stores opened **before
2024-01-01**, return `store_name`, `revenue_2024`, `revenue_2025` (rounded to 2 decimals), `growth_pct` (rounded to
2 decimals) and `growth_rank` (1 = highest growth, using `RANK()`). Count only non-cancelled orders with that
`store_id`. Sort by `growth_rank`, then `store_name`.
--- hint
Pivot revenue per store into two year columns with conditional aggregation, filter stores by `opened_date`, then
rank the growth.
--- solution
WITH store_rev AS (
  SELECT o.store_id,
         SUM(CASE WHEN o.order_date >= '2024-01-01' AND o.order_date < '2025-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END) AS r24,
         SUM(CASE WHEN o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
                  THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END) AS r25
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled' AND o.store_id IS NOT NULL
  GROUP BY o.store_id
),
growth AS (
  SELECT s.store_name, r.r24, r.r25,
         100.0 * (r.r25 - r.r24) / NULLIF(r.r24, 0) AS growth
  FROM store_rev AS r
  JOIN stores AS s ON s.store_id = r.store_id
  WHERE s.opened_date < '2024-01-01'
)
SELECT store_name,
       ROUND(r24, 2) AS revenue_2024,
       ROUND(r25, 2) AS revenue_2025,
       ROUND(growth, 2) AS growth_pct,
       RANK() OVER (ORDER BY growth DESC) AS growth_rank
FROM growth
ORDER BY growth_rank, store_name;
--- explain
The comparable-store filter is the point of the metric: a store that opened mid-2024 shows huge "growth" just from
trading a full year. All ten Brightcart stores opened before 2024, so none is excluded here, but the filter must be
in the query so the report stays right when a new store opens.

`NULLIF(r24, 0)` turns a zero base into NULL instead of a division error (SQL Server and PostgreSQL raise one;
SQLite and MySQL return NULL). Ranking on the unrounded growth avoids false ties.
```

```exercise
title: Deduplicate leads with messy dates
level: Hard
topic: Data cleaning
company: SaaS
ordered: false
In `raw_leads`, `created_at` arrives in four formats: `YYYY-MM-DD`, `YYYY/MM/DD`, `DD/MM/YYYY` and `DD-Mon-YYYY`
(for example `02-May-2025`). Normalize email as `LOWER(TRIM(email))`. For every normalized email that appears on
**more than one** lead, keep the single lead with the **latest** created date (if two share that date, keep the
higher `lead_id`). Return `lead_id`, `email` (normalized) and `created_date` (the parsed date as `YYYY-MM-DD`).
--- hint
Parse with a CASE on the pattern (`LIKE '____-__-__'`, `LIKE '____/__/__'`, `LIKE '__/__/____'`,
`LIKE '__-___-____'`) and rebuild each as `YYYY-MM-DD` with `substr`. For the month name, the position of the
three letters in `'JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC'` gives the month number.
--- solution
WITH parsed AS (
  SELECT lead_id,
         LOWER(TRIM(email)) AS email,
         CASE
           WHEN created_at LIKE '____-__-__' THEN created_at
           WHEN created_at LIKE '____/__/__' THEN replace(created_at, '/', '-')
           WHEN created_at LIKE '__/__/____'
             THEN substr(created_at, 7, 4) || '-' || substr(created_at, 4, 2) || '-' || substr(created_at, 1, 2)
           WHEN created_at LIKE '__-___-____'
             THEN substr(created_at, 8, 4) || '-'
                  || printf('%02d', (instr('JANFEBMARAPRMAYJUNJULAUGSEPOCTNOVDEC', upper(substr(created_at, 4, 3))) + 2) / 3)
                  || '-' || substr(created_at, 1, 2)
         END AS created_date
  FROM raw_leads
  WHERE email IS NOT NULL AND TRIM(email) <> ''
),
ranked AS (
  SELECT *,
         COUNT(*) OVER (PARTITION BY email) AS copies,
         ROW_NUMBER() OVER (PARTITION BY email ORDER BY created_date DESC, lead_id DESC) AS rn
  FROM parsed
)
SELECT lead_id, email, created_date
FROM ranked
WHERE copies > 1 AND rn = 1;
--- explain
Sorting by the raw `created_at` text is the trap: `'31/01/2025'` sorts after `'2025-12-01'` because `'3'` is greater
than `'2'`. Parse every format to ISO first; then text order is date order. `LIKE` patterns with `_` (exactly one
character) separate the formats by shape. The month lookup works because each abbreviation starts at position
1, 4, 7, ..., so `(position + 2) / 3` is the month number.

`DD/MM/YYYY` versus `MM/DD/YYYY` cannot be told apart from the data alone when the day is 12 or less; confirm the
source system's convention, as this prompt does. In PostgreSQL you would use `TO_DATE(created_at, 'DD-Mon-YYYY')`,
in SQL Server `TRY_CONVERT(date, created_at, 103)` for `DD/MM/YYYY`, and in MySQL `STR_TO_DATE`.
```
