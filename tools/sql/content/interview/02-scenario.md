---
title: Scenario and business questions
summary: Fifteen open-ended questions where the interviewer gives you a business situation instead of a schema, with structured model answers covering what to clarify, how to approach it, the SQL you would run and the traps to avoid.
---

Scenario questions test judgment more than syntax. The interviewer wants to see that you clarify before you query,
break a vague problem into checkable pieces, know which numbers can mislead, and finish with a recommendation. A
reliable structure is: **clarify** the question and the metric definition, outline the **approach**, write the key
**queries**, and name the **pitfalls**. Think out loud; a structured answer with one imperfect query beats a perfect
query aimed at the wrong question.

The queries below run on the Brightcart database. Revenue is `quantity * unit_price * (1 - discount)` and excludes
cancelled orders unless stated otherwise.

### Revenue dropped 20% last week. How do you investigate with SQL?

**Clarify.** Which revenue (gross, net of returns, booked or shipped), compared with what (the previous week, the
same week last year), and from which dashboard? Is the drop real or a data problem? Check first whether the latest
data is complete: a pipeline that loaded only part of the week looks exactly like a revenue drop.

**Approach.** Rule out data issues (row counts per day, late-loading tables, a changed filter). Then decompose:
revenue = orders × average order value, and orders = visitors × conversion. Slice the change by dimension (region,
channel, category, device, new versus returning customers) and find where the gap is concentrated. A drop spread
evenly across every slice suggests something global (tracking, pricing, a site outage, seasonality); a drop in one
slice points at that slice (a store closed, a marketplace listing went down, a payment method failed).

**Queries.** Compare two periods by dimension in one pass, and sort by the absolute change to see the biggest
contributors. Here, November against October 2025 by channel:

```sql
WITH lines AS (
  SELECT o.channel,
         CASE WHEN o.order_date >= '2025-11-01' THEN 'current' ELSE 'previous' END AS period,
         o.order_id,
         oi.quantity * oi.unit_price * (1 - oi.discount) AS revenue
  FROM orders AS o
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status <> 'Cancelled'
    AND o.order_date >= '2025-10-01' AND o.order_date < '2025-12-01'
)
SELECT channel,
       ROUND(SUM(CASE WHEN period = 'previous' THEN revenue ELSE 0 END), 2) AS rev_previous,
       ROUND(SUM(CASE WHEN period = 'current'  THEN revenue ELSE 0 END), 2) AS rev_current,
       COUNT(DISTINCT CASE WHEN period = 'previous' THEN order_id END) AS orders_previous,
       COUNT(DISTINCT CASE WHEN period = 'current'  THEN order_id END) AS orders_current,
       ROUND(SUM(CASE WHEN period = 'current' THEN revenue ELSE -revenue END), 2) AS change
FROM lines
GROUP BY channel
ORDER BY ABS(SUM(CASE WHEN period = 'current' THEN revenue ELSE -revenue END)) DESC;
```

**Pitfalls.** Comparing incomplete periods (a week still in progress, or a holiday week against a normal one);
forgetting that cancellations and returns arrive later, so recent weeks look different after a few days; and
reporting percentage changes on tiny slices. Finish with a sentence: "80% of the drop came from Marketplace orders
in the South, starting Tuesday."

### How would you define and compute an active user?

**Clarify.** Active doing what? Opening the app, viewing a product, placing an order? Over what window: day (DAU),
week (WAU) or 28/30 days (MAU)? Logged-in customers only, or anonymous visitors too? The definition should match the
behavior the business values; "opened the app" is easy to inflate, "placed an order" is strict.

**Approach.** Agree a definition, write it down, and compute it the same way everywhere. Report DAU, MAU and
stickiness (average DAU / MAU), which shows how often monthly users come back.

**Queries.** Using app opens as the activity:

```sql
WITH daily AS (
  SELECT strftime('%Y-%m', login_date) AS month, login_date,
         COUNT(DISTINCT customer_id) AS dau
  FROM app_logins
  GROUP BY login_date
),
monthly AS (
  SELECT strftime('%Y-%m', login_date) AS month, COUNT(DISTINCT customer_id) AS mau
  FROM app_logins
  GROUP BY strftime('%Y-%m', login_date)
)
SELECT m.month, m.mau,
       ROUND(AVG(d.dau), 1) AS avg_dau,
       ROUND(100.0 * AVG(d.dau) / m.mau, 1) AS stickiness_pct
FROM monthly AS m
JOIN daily AS d ON d.month = m.month
GROUP BY m.month, m.mau
ORDER BY m.month;
```

**Pitfalls.** Summing DAU over a month and calling it MAU (it counts the same person many times); calendar months of
different lengths (28-day windows compare more fairly); and counting bots, test accounts or employees.

### Your numbers don't match the finance dashboard. What do you do?

**Clarify.** Get the exact finance number, its period, and its definition: gross or net, before or after returns and
discounts, tax included, which currency, booked by order date or recognized by ship or delivery date, and which time
zone defines a day.

**Approach.** Reconcile step by step instead of guessing. Start from one shared total and walk the differences:
same date range and time zone, same status filter (cancelled, returned, still processing), same price basis (list
price or price charged, before or after discount), same source (orders table or general ledger). Narrow down to the
day, then the order, where the two sources differ, and read a few of those rows.

**Queries.** Build a reconciliation table that shows each adjustment as a separate column, so the gap is explained
line by line:

```sql
SELECT strftime('%Y-%m', o.order_date) AS month,
       ROUND(SUM(oi.quantity * oi.unit_price), 2) AS gross_list,
       ROUND(SUM(oi.quantity * oi.unit_price * oi.discount), 2) AS discounts,
       ROUND(SUM(CASE WHEN o.status = 'Cancelled'
                      THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END), 2) AS cancelled,
       ROUND(SUM(CASE WHEN o.status <> 'Cancelled'
                      THEN oi.quantity * oi.unit_price * (1 - oi.discount) ELSE 0 END), 2) AS net_sales
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.order_date >= '2025-10-01' AND o.order_date < '2026-01-01'
GROUP BY strftime('%Y-%m', o.order_date)
ORDER BY month;
```

Then compare `net_sales` with the ledger's Product Revenue for the same months (`gl_transactions`, account 4000) and
explain the remaining gap, such as returns refunded later or revenue booked on a different date.

**Pitfalls.** "Fixing" your query until the totals match without understanding why; matching totals that still hide
offsetting errors (check by month and by category, not only the grand total); and not documenting the agreed
definition, which guarantees the same argument next quarter.

### How would you compute conversion rate for the website funnel?

**Clarify.** Conversion of what unit (visitor, session, logged-in customer) from which step to which, within what
time window? "Purchases divided by visits" and "purchasing visitors divided by visitors" are different numbers.

**Approach.** Pick the unit, count units that reached each step, and divide. Report step-to-step rates as well as the
overall rate, and segment by device and traffic source, where the differences usually are.

**Queries.** Visitor-level conversion by device:

```sql
SELECT device,
       COUNT(DISTINCT anonymous_id) AS visitors,
       COUNT(DISTINCT CASE WHEN event_type = 'add_to_cart' THEN anonymous_id END) AS added_to_cart,
       COUNT(DISTINCT CASE WHEN event_type = 'purchase' THEN anonymous_id END) AS purchasers,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN event_type = 'purchase' THEN anonymous_id END)
             / COUNT(DISTINCT anonymous_id), 2) AS conversion_pct
FROM web_events
GROUP BY device
ORDER BY conversion_pct DESC;
```

**Pitfalls.** This version ignores order (an add-to-cart after the purchase still counts); for a strict funnel,
require each step to follow the previous one in time. Counting events instead of distinct visitors inflates rates
when people repeat a step. A visitor who switches devices is split between rows, so device totals do not add up to
the overall count.

### How would you read out an A/B test with SQL?

**Clarify.** What is the primary metric (conversion, revenue per visitor), the unit of randomization (visitor or
customer), the planned sample size and duration, and the guardrail metrics (refunds, page load time)? Has the test
run its full planned duration?

**Approach.** First check the experiment is healthy: the split matches the design (a sample ratio mismatch, such as
52/48 on a planned 50/50 with large samples, means the assignment or logging is broken and the result cannot be
trusted). Then compute the metric per variant, the absolute and relative lift, and a significance test or confidence
interval, often in Python or a stats tool using the counts from SQL.

**Queries.** Brightcart has no experiment table, so this example derives a stand-in assignment from the visitor id
to show the shape of the readout:

```sql
WITH assignments AS (          -- stand-in for a real experiment_assignments table
  SELECT DISTINCT anonymous_id,
         CASE WHEN CAST(substr(anonymous_id, 2) AS INTEGER) % 2 = 0 THEN 'control' ELSE 'treatment' END AS variant
  FROM web_events
),
outcomes AS (
  SELECT a.variant, a.anonymous_id,
         MAX(CASE WHEN w.event_type = 'purchase' THEN 1 ELSE 0 END) AS converted
  FROM assignments AS a
  JOIN web_events AS w ON w.anonymous_id = a.anonymous_id
  GROUP BY a.variant, a.anonymous_id
)
SELECT variant,
       COUNT(*) AS visitors,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_of_traffic_pct,
       SUM(converted) AS converters,
       ROUND(100.0 * AVG(converted), 2) AS conversion_pct
FROM outcomes
GROUP BY variant;
```

**Pitfalls.** Peeking daily and stopping when the result looks significant (inflates false positives); analyzing by
a unit different from the randomization unit; including visitors exposed before the test started; and reading many
segments until one looks significant. A real readout states the lift with its confidence interval, not only a
p-value.

### How would you validate a new table or pipeline before trusting it?

**Clarify.** What should the table contain (its grain and key), where does it come from, and which numbers must it
reconcile with?

**Approach.** Run a standard set of checks: row counts against the source; uniqueness of the declared key; NULLs in
columns that should be filled; referential integrity (every foreign key has a parent); value ranges and allowed
categories; date coverage with no missing days; and one or two totals reconciled with a trusted report.

**Queries.** Several checks in one result, each row should read 0:

```sql
SELECT 'duplicate order ids' AS check_name,
       COUNT(*) - COUNT(DISTINCT order_id) AS failures FROM orders
UNION ALL
SELECT 'orders without a customer', COUNT(*)
FROM orders AS o WHERE NOT EXISTS (SELECT 1 FROM customers AS c WHERE c.customer_id = o.customer_id)
UNION ALL
SELECT 'store orders without store_id', COUNT(*) FROM orders WHERE channel = 'Store' AND store_id IS NULL
UNION ALL
SELECT 'shipped before ordered', COUNT(*) FROM orders WHERE ship_date < date(order_date)
UNION ALL
SELECT 'discount outside 0-1', COUNT(*) FROM order_items WHERE discount < 0 OR discount >= 1
UNION ALL
SELECT 'unknown status', COUNT(*) FROM orders
WHERE status NOT IN ('Delivered', 'Shipped', 'Processing', 'Cancelled', 'Returned');
```

**Pitfalls.** Checking only that the pipeline ran, not that the data is right; testing once at launch and never
again (schedule these checks); and checks with no owner or threshold, which get ignored.

### How would you define and compute monthly churn for a subscription product?

**Clarify.** Customer churn (members lost) or revenue churn (MRR lost)? Does a cancel-and-resubscribe within days
count? Is churn measured against members at the start of the month?

**Approach.** Monthly customer churn = subscriptions cancelled during the month / subscriptions active at the start
of the month. Use the start-of-month base so that members who join and leave in the same month do not distort the
rate, or report them separately.

**Queries.**

```sql
WITH RECURSIVE months(m) AS (
  SELECT '2025-01-01' UNION ALL SELECT date(m, '+1 month') FROM months WHERE m < '2025-12-01'
)
SELECT strftime('%Y-%m', m) AS month,
       COUNT(CASE WHEN s.start_date < m AND (s.end_date IS NULL OR s.end_date >= m) THEN 1 END) AS active_at_start,
       COUNT(CASE WHEN s.start_date < m AND s.end_date >= m AND s.end_date < date(m, '+1 month') THEN 1 END) AS churned,
       ROUND(100.0 * COUNT(CASE WHEN s.start_date < m AND s.end_date >= m AND s.end_date < date(m, '+1 month') THEN 1 END)
             / COUNT(CASE WHEN s.start_date < m AND (s.end_date IS NULL OR s.end_date >= m) THEN 1 END), 2) AS churn_pct
FROM months
CROSS JOIN subscriptions AS s
GROUP BY m
ORDER BY m;
```

**Pitfalls.** Dividing by members at the end of the month (shrinks the base and overstates churn); using today's
`status` column for past months; and averaging monthly rates when you need an annual figure (annual retention is the
product of monthly retention rates, not twelve times the churn rate).

### Average order value went up, but revenue went down. How is that possible?

**Clarify.** Over which periods, and is the AOV calculated per order including cancellations?

**Approach.** Revenue = orders × AOV, so revenue falls when the order count falls faster than AOV rises. Common
causes: losing many small orders (a free-delivery threshold was raised, a cheap category went out of stock), or a mix
shift toward a high-value segment while the rest shrank. Decompose the change into a volume effect and a value
effect, then by segment.

**Queries.**

```sql
SELECT strftime('%Y', o.order_date) AS year,
       COUNT(DISTINCT o.order_id) AS orders,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) / COUNT(DISTINCT o.order_id), 2) AS aov
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY strftime('%Y', o.order_date)
ORDER BY year;
```

In Brightcart's data, 2025 shows the mirror image: revenue grew about 76% while AOV fell, because the number of
orders nearly doubled. The same decomposition explains both directions.

**Pitfalls.** `AVG(line_revenue)` is the average line value, not the average order value; compute total revenue
divided by distinct orders. Also watch Simpson's paradox: AOV can rise in every segment while the overall AOV falls,
purely from the mix changing.

### How do you find and remove duplicate records safely?

**Clarify.** What makes two rows the same entity: an identical row, the same business key (email, order number), or
fuzzy matches (name variants)? Which copy should survive: newest, most complete, first created?

**Approach.** Normalize the key (trim, lower-case, standardize formats), count duplicates per key to size the
problem, rank rows within each key by the survival rule, and inspect a sample before deleting. In production, prefer
building a clean table or view over deleting from the source, and add a unique constraint so duplicates cannot return.

**Queries.**

```sql
WITH ranked AS (
  SELECT lead_id, full_name, LOWER(TRIM(email)) AS email_key,
         ROW_NUMBER() OVER (PARTITION BY LOWER(TRIM(email)) ORDER BY lead_id DESC) AS rn,
         COUNT(*) OVER (PARTITION BY LOWER(TRIM(email))) AS copies
  FROM raw_leads
  WHERE email IS NOT NULL
)
SELECT email_key, lead_id, TRIM(full_name) AS full_name, rn
FROM ranked
WHERE copies > 1
ORDER BY email_key, rn
LIMIT 12;
```

To delete, you would remove the rows with `rn > 1`, for example `DELETE FROM raw_leads WHERE lead_id IN (SELECT
lead_id FROM ranked WHERE rn > 1)`, run inside a transaction after checking the count.

**Pitfalls.** `SELECT DISTINCT *` misses duplicates that differ in case, spacing or a timestamp; rows with a NULL key
are not duplicates of each other; and "latest" needs a reliable date, which in messy exports often has to be parsed
first.

### A stakeholder asks for "our top customers". What do you clarify, and how do you answer?

**Clarify.** Top by what: revenue, gross profit, order count, or recent activity? Over what period? Including
cancelled and returned orders? Should B2B accounts be ranked with consumers? How many: top 10, or the customers who
make up 80% of revenue? And what decision will the list drive (a loyalty offer, an account manager review)?

**Approach.** Propose a default that fits the decision, such as revenue net of returns over the last 12 months,
segmented by customer type, and show each customer's share of total so the list has context.

**Queries.**

```sql
WITH customer_rev AS (
  SELECT c.customer_id, c.first_name || ' ' || c.last_name AS customer, c.segment,
         SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) AS revenue,
         COUNT(DISTINCT o.order_id) AS orders
  FROM customers AS c
  JOIN orders AS o ON o.customer_id = c.customer_id
  JOIN order_items AS oi ON oi.order_id = o.order_id
  WHERE o.status NOT IN ('Cancelled', 'Returned')
    AND o.order_date >= '2025-01-01' AND o.order_date < '2026-01-01'
  GROUP BY c.customer_id, customer, c.segment
)
SELECT customer, segment, orders, ROUND(revenue, 2) AS revenue,
       ROUND(100.0 * revenue / SUM(revenue) OVER (), 2) AS share_pct
FROM customer_rev
ORDER BY revenue DESC
LIMIT 10;
```

**Pitfalls.** One outlier account (a reseller, a test account) dominating the list; mixing currencies or tax bases;
and a "lifetime" ranking that rewards customers who stopped buying years ago.

### How would you measure the impact of a discount campaign such as DIWALI10?

**Clarify.** What was the goal: more orders, new customers, higher basket size, clearing stock? What is the
campaign period, and was there a holdout group that did not receive the code?

**Approach.** Without a holdout, compare the campaign period against a baseline (the same weeks last year, or the
weeks before) and look at incrementality: did coupon orders add to sales or just discount orders that would have
happened anyway? Measure the discount cost against the extra gross profit, and check what happened after the
campaign (a dip means demand was pulled forward).

**Queries.** Code users versus others in the same period:

```sql
SELECT CASE WHEN o.discount_code = 'DIWALI10' THEN 'DIWALI10' ELSE 'no DIWALI10' END AS group_name,
       COUNT(DISTINCT o.order_id) AS orders,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) / COUNT(DISTINCT o.order_id), 2) AS aov,
       ROUND(SUM(oi.quantity * oi.unit_price * oi.discount), 2) AS discount_given,
       ROUND(SUM(oi.quantity * (oi.unit_price * (1 - oi.discount) - p.unit_cost)), 2) AS gross_profit
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
JOIN products AS p ON p.product_id = oi.product_id
WHERE o.status <> 'Cancelled'
  AND o.order_date >= '2025-10-01' AND o.order_date < '2025-12-01'
GROUP BY group_name;
```

**Pitfalls.** Treating every coupon order as incremental; comparing code users with non-users as if they were random
(people who hunt for codes behave differently); and ignoring the festival season itself, which lifts sales with or
without a discount.

### A query that used to run in seconds now times out. What do you do?

**Clarify.** What changed: data volume, the query, an index, the warehouse size, concurrent load? Does it time out
every time or only at peak hours?

**Approach.** Read the execution plan and compare it with the old one if available. Typical culprits: a table grew
past the point where a full scan is acceptable, a join started fanning out because a key stopped being unique,
statistics are stale so the optimizer picked a bad plan, a function on a filter column stopped an index from being
used, or a new filter is not sargable. Test each step of the query separately to find the slow one.

**Queries.** Check whether a join key is still unique, which is the cheapest test for silent fan-out:

```sql
SELECT order_id, COUNT(*) AS rows_per_order
FROM orders
GROUP BY order_id
HAVING COUNT(*) > 1;
```

```sql
EXPLAIN QUERY PLAN
SELECT c.segment, COUNT(*)
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
WHERE o.order_date >= '2025-01-01'
GROUP BY c.segment;
```

**Pitfalls.** Adding indexes blindly (each one slows writes); "fixing" fan-out with `DISTINCT`, which hides the bug
and adds a sort; and optimizing without checking that the faster version returns the same result.

### How do you handle time zones and late-arriving data in daily reporting?

**Clarify.** Which time zone defines the business day (IST for Brightcart, or the customer's local time for
international orders)? How late can data arrive (returns weeks later, marketplace orders a day later)?

**Approach.** Store timestamps in UTC with the zone known, convert to the reporting zone in one place (a view or the
model layer), and define "day" consistently. For late data, recompute a trailing window (for example, the last 7 or
30 days) on every run instead of only appending yesterday, and label recent periods as provisional.

**Queries.** Brightcart's timestamps are already local time. In PostgreSQL, converting from UTC to IST before
truncating to a day looks like this:

```postgres
SELECT DATE(order_ts AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata') AS order_day_ist,
       COUNT(*) AS orders
FROM orders
GROUP BY 1
ORDER BY 1;
```

```tsql
SELECT CAST(order_ts AT TIME ZONE 'UTC' AT TIME ZONE 'India Standard Time' AS date) AS order_day_ist,
       COUNT(*) AS orders
FROM orders
GROUP BY CAST(order_ts AT TIME ZONE 'UTC' AT TIME ZONE 'India Standard Time' AS date);
```

**Pitfalls.** Truncating to a day before converting the zone (orders between 00:00 and 05:30 IST land on the wrong
day); hard-coding offsets that change with daylight saving for international markets; and freezing a daily snapshot
that never picks up late returns.

### A join returned many more rows than expected. How do you diagnose it?

**Clarify.** What is the grain of each input, and what grain should the output have?

**Approach.** More rows than expected almost always means the join key is not unique on the side you assumed it was:
a many-to-many join, a dimension with duplicate keys, or a type 2 history table joined without a date condition.
Count rows per key on each side, find the keys with multiple matches, and decide whether to aggregate first, filter
to one row (the current version, the latest record), or join on an extra column.

**Queries.** Joining to a type 2 history table without a date condition is a classic case. Joining employees to
their full salary history multiplies every employee by their number of salary changes:

```sql
SELECT (SELECT COUNT(*) FROM employees) AS employees,
       COUNT(*) AS joined_rows,
       ROUND(COUNT(*) * 1.0 / (SELECT COUNT(*) FROM employees), 2) AS rows_per_employee
FROM employees AS e
JOIN salary_history AS s ON s.employee_id = e.employee_id;
```

**Pitfalls.** Adding `DISTINCT` until the count looks right, which hides the cause and can still leave sums inflated;
and checking only the row count, not the totals, after the fix.

### How would you calculate customer lifetime value (LTV)?

**Clarify.** Historical LTV (what customers have spent so far) or predicted LTV (what they will spend)? Revenue or
gross profit? Over what horizon (12 months, 36 months)? Per customer, or as an average per acquisition cohort?

**Approach.** A practical analyst answer: average cumulative gross profit per customer by acquisition cohort, at
fixed ages (after 3, 6, 12 months). This compares cohorts fairly, because every cohort is measured at the same age.
A simple formula for a quick estimate is average order value × purchase frequency × expected lifetime × margin, but
cohort curves are more honest.

**Queries.** 12-month gross profit per customer for 2024 cohorts:

```sql
WITH firsts AS (
  SELECT customer_id, MIN(order_date) AS first_order
  FROM orders WHERE status <> 'Cancelled'
  GROUP BY customer_id
),
profit AS (
  SELECT f.customer_id, strftime('%Y-%m', f.first_order) AS cohort,
         SUM(oi.quantity * (oi.unit_price * (1 - oi.discount) - p.unit_cost)) AS gp_12m
  FROM firsts AS f
  JOIN orders AS o ON o.customer_id = f.customer_id
                  AND o.status <> 'Cancelled'
                  AND o.order_date < datetime(f.first_order, '+12 months')
  JOIN order_items AS oi ON oi.order_id = o.order_id
  JOIN products AS p ON p.product_id = oi.product_id
  WHERE f.first_order >= '2024-01-01' AND f.first_order < '2025-01-01'
  GROUP BY f.customer_id, cohort
)
SELECT cohort, COUNT(*) AS customers, ROUND(AVG(gp_12m), 2) AS avg_12m_gross_profit
FROM profit
GROUP BY cohort
ORDER BY cohort;
```

**Pitfalls.** Comparing cohorts of different ages; using revenue when acquisition cost decisions need profit; using
today's `unit_cost` for old orders (acceptable as an approximation, but say so); and averages distorted by a few very
large customers, so report the median too.
