---
title: Subscription retention and MRR review
summary: Brightcart Plus, the paid membership that gives free delivery, has run for two years. The CFO wants to know whether it is a healthy recurring business before approving next year's marketing budget for it. You will measure active subscribers and monthly recurring revenue (MRR) at each month end, compute monthly churn, follow start-quarter cohorts at months 1, 3 and 6, size the group of members who come back, break MRR down by plan, and test the claim that members order more. The deliverable is a one-page retention memo with ten supporting queries.
tables: [subscriptions, customers, orders]
skills: [date logic, CTEs, recursive CTEs, conditional aggregation, window functions, cohort analysis]
level: Advanced
---

## The brief

**Stakeholder:** Liam Pillai, Chief Financial Officer, with the product manager who runs Brightcart Plus.

**The question:** "Brightcart Plus has been live since January 2024. I need to know four things before I sign off
next year's budget for it. How much recurring revenue do we have now, and is it growing? How many members do we
lose each month? How long do new members stay? And is it true that members order more than everyone else, which is
the reason we sell the membership at all?"

**Deadline:** a one-page memo for the budget meeting on Friday.

**Definitions agreed with Finance** (write these at the top of your memo, because every number depends on them):

- A subscription is **active on a date D** when `start_date <= D` and (`end_date IS NULL` or `end_date > D`).
  `end_date` is the first day without membership, so a subscription that ends on 1 March is not active on 1 March.
  At the end of the data (31 December 2025) this is the same as `end_date IS NULL`.
- **Active subscribers at month end** = subscriptions active on the last day of the month. Each customer has at
  most one subscription at a time in this data, so subscriptions and subscribers are the same count.
- **MRR at month end** = the sum of `monthly_fee` over subscriptions active on the last day of the month.
- **Monthly churn rate** = subscriptions active at the start of the month (that is, active on the last day of the
  previous month) whose `end_date` falls in the month, divided by the subscriptions active at the start of the
  month, * 100. A subscription that starts and ends within the same month is not in the starting count, so it is
  not counted as churn either.
- **Churn for a year** pools the months: churned subscriptions summed over the twelve months / starting
  subscriptions summed over the twelve months (subscriber-months) * 100. It is a monthly rate, averaged with each
  month weighted by its size.
- **Retained at month N**: a subscription is still active on the date N months after its `start_date`, that is
  `end_date IS NULL OR end_date > date(start_date, '+N months')`. A **cohort** is all subscriptions that started
  in the same calendar quarter.
- A **resubscriber** is a customer who started a new subscription after an earlier one of theirs had ended. The
  **gap** is the days from the earlier `end_date` to the new `start_date`.
- A **subscriber**, for the ordering comparison, is a customer with at least one subscription at any time.
  Orders exclude cancelled orders (`status <> 'Cancelled'`).

## The data

| Table | Grain | Used for |
|---|---|---|
| [subscriptions.csv](../data/subscriptions.csv) | one row per subscription | plan, monthly fee, start and end dates |
| [customers.csv](../data/customers.csv) | one row per customer | every customer, including those with no subscription |
| [orders.csv](../data/orders.csv) | one row per order | order counts per customer |

The whole database is also available as one SQLite file: [course.sqlite](../assets/db/course.sqlite).

There are three plans: Basic (199 per month), Plus (399) and Family (699). `status` is `'Active'` when `end_date`
is NULL and `'Cancelled'` otherwise; task 1 checks that this holds before you rely on either column. Dates are
plain `YYYY-MM-DD` text with no time part, so text comparisons such as `end_date > '2025-12-31'` work.

Most tasks need one row per month. SQLite has no `generate_series` by default, so you build the months with a
recursive CTE and pair every month with every subscription. Read this block once; you will reuse the pattern.

```sql Month list with each month's first and last day
WITH RECURSIVE months(month_start) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
)
SELECT month_start,
       date(month_start, '-1 day') AS previous_month_end,
       date(month_start, '+1 month', '-1 day') AS month_end
FROM months;
```

The result has one row per month of 2025. `date(month_start, '+1 month', '-1 day')` is the reliable way to get a
month's last day in SQLite, because it handles 28, 30 and 31-day months for you.

## Tasks

```exercise
title: 1. Check the data before you measure
ordered: false
Return one row with `subscriptions` (all rows), `customers` (distinct customers with a subscription), `active`
(rows with `end_date IS NULL`), `status_mismatches` (rows where `status = 'Active'` does not agree with
`end_date IS NULL`), `first_start` (earliest `start_date`), `last_start` (latest `start_date`) and `last_end`
(latest `end_date`).
--- hint
Everything is one aggregate query over `subscriptions`. A mismatch is a row that is `'Active'` with an end date, or
not `'Active'` without one: `SUM(CASE WHEN (status = 'Active' AND end_date IS NOT NULL) OR (status <> 'Active'
AND end_date IS NULL) THEN 1 ELSE 0 END)`.
--- starter
SELECT COUNT(*) AS subscriptions
FROM subscriptions;
--- solution
SELECT COUNT(*) AS subscriptions,
       COUNT(DISTINCT customer_id) AS customers,
       SUM(CASE WHEN end_date IS NULL THEN 1 ELSE 0 END) AS active,
       SUM(CASE WHEN (status = 'Active' AND end_date IS NOT NULL)
                  OR (status <> 'Active' AND end_date IS NULL) THEN 1 ELSE 0 END) AS status_mismatches,
       MIN(start_date) AS first_start,
       MAX(start_date) AS last_start,
       MAX(end_date) AS last_end
FROM subscriptions;
--- explain
302 subscriptions belong to 264 customers, so some customers have had more than one. Status and end date agree on
every row, and 99 are active. Note `last_start`: no subscription starts after 30 November 2025, so December 2025
has no new members. Ask the product team whether December sign-ups are missing from the extract before you report
December as a decline; this caveat goes in the memo.
```

```exercise
title: 2. Active subscribers and MRR at each month end
ordered: true
For each month from December 2024 to December 2025, return `month` (`'YYYY-MM'`), `active_subscribers`
(subscriptions active on the last day of the month, as defined in the brief) and `mrr` (sum of `monthly_fee` of
those subscriptions). Sort by `month`.
--- hint
Build the month list with a recursive CTE starting at `'2024-12-01'`, compute `month_end` as
`date(month_start, '+1 month', '-1 day')`, then `CROSS JOIN subscriptions` and use conditional aggregation:
`start_date <= month_end AND (end_date IS NULL OR end_date > month_end)`.
--- starter
WITH RECURSIVE months(month_start) AS (
  SELECT '2024-12-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
)
SELECT month_start FROM months;
--- solution
WITH RECURSIVE months(month_start) AS (
  SELECT '2024-12-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
),
bounds AS (
  SELECT month_start, date(month_start, '+1 month', '-1 day') AS month_end
  FROM months
)
SELECT strftime('%Y-%m', b.month_start) AS month,
       SUM(CASE WHEN s.start_date <= b.month_end
                 AND (s.end_date IS NULL OR s.end_date > b.month_end) THEN 1 ELSE 0 END) AS active_subscribers,
       SUM(CASE WHEN s.start_date <= b.month_end
                 AND (s.end_date IS NULL OR s.end_date > b.month_end) THEN s.monthly_fee ELSE 0 END) AS mrr
FROM bounds AS b
CROSS JOIN subscriptions AS s
GROUP BY b.month_start
ORDER BY b.month_start;
--- explain
The CROSS JOIN pairs 13 months with 302 subscriptions, and the CASE decides which pairs count. MRR rose from
23,826 (74 members) at the end of 2024 to a peak of 34,496 in August 2025, then fell back to 30,801 (99 members)
in December, partly because December has no new starts (task 1). Always use the same "active on a date" rule for
MRR and for churn, or the two numbers will not reconcile.
```

```exercise
title: 3. Monthly churn in 2025
ordered: true
For each month of 2025, return `month` (`'YYYY-MM'`), `start_active` (subscriptions active on the last day of the
previous month), `churned` (those of them whose `end_date` falls in the month) and `churn_pct` (churned /
start_active * 100, rounded to 2 decimals). Sort by `month`.
--- hint
Join each month to the subscriptions active at its start: `s.start_date < month_start AND (s.end_date IS NULL OR
s.end_date >= month_start)`. Then count the rows whose `end_date` is on or after `month_start` and before
`date(month_start, '+1 month')`.
--- solution
WITH RECURSIVE months(month_start) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
),
at_start AS (
  SELECT m.month_start,
         CASE WHEN s.end_date >= m.month_start
               AND s.end_date < date(m.month_start, '+1 month') THEN 1 ELSE 0 END AS churned
  FROM months AS m
  JOIN subscriptions AS s
    ON s.start_date < m.month_start
   AND (s.end_date IS NULL OR s.end_date >= m.month_start)
)
SELECT strftime('%Y-%m', month_start) AS month,
       COUNT(*) AS start_active,
       SUM(churned) AS churned,
       ROUND(100.0 * SUM(churned) / COUNT(*), 2) AS churn_pct
FROM at_start
GROUP BY month_start
ORDER BY month_start;
--- explain
"Active on the last day of the previous month" (`start_date <= previous_month_end AND end_date > previous_month_end`)
is the same as `start_date < month_start AND end_date >= month_start`, which is shorter to write. Churn ran from
4.05% in January to 13.86% in October. Monthly figures on about 100 members move a lot from one month to the next,
so report the pooled rate from task 4 as the headline.
```

```exercise
title: 4. Pooled monthly churn, 2024 against 2025
ordered: true
For 2024 and 2025, return `year` (text), `subscriber_months` (the sum over the year's twelve months of
subscriptions active at the start of each month), `churned` (the sum of churned subscriptions, as in task 3) and
`monthly_churn_pct` (churned / subscriber_months * 100, rounded to 2 decimals). Sort by `year`.
--- hint
Reuse task 3 with the month list starting at `'2024-01-01'`, and group by `strftime('%Y', month_start)` instead of
by month. Summing the rows of the join gives subscriber-months directly.
--- solution
WITH RECURSIVE months(month_start) AS (
  SELECT '2024-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
),
at_start AS (
  SELECT m.month_start,
         CASE WHEN s.end_date >= m.month_start
               AND s.end_date < date(m.month_start, '+1 month') THEN 1 ELSE 0 END AS churned
  FROM months AS m
  JOIN subscriptions AS s
    ON s.start_date < m.month_start
   AND (s.end_date IS NULL OR s.end_date >= m.month_start)
)
SELECT strftime('%Y', month_start) AS year,
       COUNT(*) AS subscriber_months,
       SUM(churned) AS churned,
       ROUND(100.0 * SUM(churned) / COUNT(*), 2) AS monthly_churn_pct
FROM at_start
GROUP BY year
ORDER BY year;
--- explain
Churn improved from 13.41% a month in 2024 to 10.30% in 2025 (119 of 1,155 subscriber-months). The pooled rate is
not the simple average of twelve monthly percentages: big months weigh more, which is what Finance wants. Dividing
all 123 subscriptions that ended in 2025 by 1,155 would give 10.65%, but 4 of those started and ended inside the
same month and were never in the starting count, so including them mixes two populations.
```

```exercise
title: 5. Retention by start-quarter cohort
ordered: true
Group subscriptions by the calendar quarter of `start_date`. Return one row per cohort with `cohort` (text such as
`'2024-Q1'`), `subscriptions`, and `retained_m1_pct`, `retained_m3_pct` and `retained_m6_pct` (the percentage of
the cohort still active 1, 3 and 6 months after their own `start_date`, as defined in the brief, each rounded to
1 decimal). A cohort is fully observed at month N only when its latest `start_date` plus N months is on or before
`'2025-12-31'`; return NULL for that column otherwise. Sort by `cohort`.
--- hint
The quarter number is `(CAST(strftime('%m', start_date) AS INTEGER) + 2) / 3` (integer division). For each
column, `AVG(CASE WHEN end_date IS NULL OR end_date > date(start_date, '+1 month') THEN 1.0 ELSE 0 END)` gives the
retained share; wrap it in `CASE WHEN date(MAX(start_date), '+1 month') <= '2025-12-31' THEN ... END`.
--- solution
WITH c AS (
  SELECT strftime('%Y', start_date) || '-Q' ||
         ((CAST(strftime('%m', start_date) AS INTEGER) + 2) / 3) AS cohort,
         start_date, end_date
  FROM subscriptions
)
SELECT cohort,
       COUNT(*) AS subscriptions,
       CASE WHEN date(MAX(start_date), '+1 month') <= '2025-12-31' THEN
         ROUND(100.0 * AVG(CASE WHEN end_date IS NULL OR end_date > date(start_date, '+1 month') THEN 1.0 ELSE 0 END), 1)
       END AS retained_m1_pct,
       CASE WHEN date(MAX(start_date), '+3 months') <= '2025-12-31' THEN
         ROUND(100.0 * AVG(CASE WHEN end_date IS NULL OR end_date > date(start_date, '+3 months') THEN 1.0 ELSE 0 END), 1)
       END AS retained_m3_pct,
       CASE WHEN date(MAX(start_date), '+6 months') <= '2025-12-31' THEN
         ROUND(100.0 * AVG(CASE WHEN end_date IS NULL OR end_date > date(start_date, '+6 months') THEN 1.0 ELSE 0 END), 1)
       END AS retained_m6_pct
FROM c
GROUP BY cohort
ORDER BY cohort;
--- explain
Measuring from each subscription's own start date makes cohorts comparable, and the NULLs stop you from reporting
a young cohort's month-6 figure before six months have passed for all its members. About 82% to 94% are still
active after one month, 58% to 74% after three and 40% to 56% after six. The 2025 cohorts are not better than
the 2024 ones at month 6 (40.0% and 41.5% against 44.2% to 55.9%), so the lower 2025 churn in task 4 comes from a
larger base of long-standing members, not from new members staying longer. One SQLite detail: `date('2024-01-31',
'+1 month')` overflows to `'2024-03-02'`; other engines clamp to the month's last day, which can shift a member
by a day or two.
```

```exercise
title: 6. Members who come back
ordered: false
Return one row describing resubscriptions (subscriptions that start after the same customer's previous
subscription ended), with `resubscribers` (number of such subscriptions), `same_plan` (how many are on the same
plan as the previous subscription), `avg_gap_days` (average days from the previous `end_date` to the new
`start_date`, rounded to 1 decimal), `min_gap_days`, `max_gap_days` and `still_active` (how many of them have
`end_date IS NULL`).
--- hint
Use `LAG(plan)` and `LAG(end_date)` over `PARTITION BY customer_id ORDER BY start_date, subscription_id`. A row is
a resubscription when the previous end date is not NULL. Days between two dates: `julianday(a) - julianday(b)`.
--- solution
WITH s AS (
  SELECT customer_id, plan, start_date, end_date,
         LAG(plan) OVER (PARTITION BY customer_id ORDER BY start_date, subscription_id) AS previous_plan,
         LAG(end_date) OVER (PARTITION BY customer_id ORDER BY start_date, subscription_id) AS previous_end
  FROM subscriptions
)
SELECT COUNT(*) AS resubscribers,
       SUM(CASE WHEN plan = previous_plan THEN 1 ELSE 0 END) AS same_plan,
       ROUND(AVG(julianday(start_date) - julianday(previous_end)), 1) AS avg_gap_days,
       MIN(julianday(start_date) - julianday(previous_end)) AS min_gap_days,
       MAX(julianday(start_date) - julianday(previous_end)) AS max_gap_days,
       SUM(CASE WHEN end_date IS NULL THEN 1 ELSE 0 END) AS still_active
FROM s
WHERE previous_end IS NOT NULL;
--- explain
38 customers came back, all on the plan they had before, after 65.3 days on average (20 to 120). All 38 are still
active, so returning members make up 38 of the 99 current subscribers. A win-back offer in the first two to four
months after cancellation targets the window in which people actually return.
```

```exercise
title: 7. Plan mix of current MRR
ordered: true
For subscriptions active at the end of the data (`end_date IS NULL`), return one row per `plan` with `plan`,
`active_subscribers`, `mrr` (sum of `monthly_fee`) and `mrr_share_pct` (the plan's MRR as a percentage of total
active MRR, rounded to 1 decimal). Sort by `mrr` descending.
--- hint
Group active rows by plan. `SUM(SUM(monthly_fee)) OVER ()` puts the grand total on every row.
--- starter
SELECT plan, COUNT(*) AS active_subscribers
FROM subscriptions
WHERE end_date IS NULL
GROUP BY plan;
--- solution
SELECT plan,
       COUNT(*) AS active_subscribers,
       SUM(monthly_fee) AS mrr,
       ROUND(100.0 * SUM(monthly_fee) / SUM(SUM(monthly_fee)) OVER (), 1) AS mrr_share_pct
FROM subscriptions
WHERE end_date IS NULL
GROUP BY plan
ORDER BY mrr DESC;
--- explain
Basic has 60 of the 99 members but only 38.8% of MRR; Plus brings 36.3% with 28 members, and Family 25.0% with
11. Moving members up a plan is worth more than adding Basic members: one Basic-to-Plus upgrade adds 200 a month.
```

```exercise
title: 8. Churn by plan in 2025
ordered: true
For 2025, return one row per `plan` with `plan`, `subscriber_months` (subscriptions of that plan active at the
start of each month, summed over the twelve months), `churned` (as in task 3) and `monthly_churn_pct` (churned /
subscriber_months * 100, rounded to 2 decimals). Sort by `plan`.
--- hint
Take task 4, keep only the 2025 months, carry `s.plan` through the CTE, and group by plan.
--- solution
WITH RECURSIVE months(month_start) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
),
at_start AS (
  SELECT s.plan,
         CASE WHEN s.end_date >= m.month_start
               AND s.end_date < date(m.month_start, '+1 month') THEN 1 ELSE 0 END AS churned
  FROM months AS m
  JOIN subscriptions AS s
    ON s.start_date < m.month_start
   AND (s.end_date IS NULL OR s.end_date >= m.month_start)
)
SELECT plan,
       COUNT(*) AS subscriber_months,
       SUM(churned) AS churned,
       ROUND(100.0 * SUM(churned) / COUNT(*), 2) AS monthly_churn_pct
FROM at_start
GROUP BY plan
ORDER BY plan;
--- explain
The plans churn at similar rates: Basic 10.60%, Plus 9.97%, Family 9.63%. Family rests on only 13 cancellations,
so the differences are too small to call. Price does not seem to drive cancellations, which supports upselling.
```

```exercise
title: 9. Find accounts that would distort an average
ordered: true
Averages are sensitive to extreme values, so look before you compare. Return the 5 customers with the most
non-cancelled orders, with `customer_id`, `segment` (from `customers`), `orders` (non-cancelled orders) and
`is_subscriber` (1 if the customer has ever had a subscription, otherwise 0). Sort by `orders` descending, then
`customer_id`.
--- hint
Count non-cancelled orders per customer, join `customers` for the segment, and use `EXISTS (SELECT 1 FROM
subscriptions AS s WHERE s.customer_id = c.customer_id)` for the flag. `CASE WHEN EXISTS (...) THEN 1 ELSE 0 END`
returns 1 or 0 in every engine.
--- solution
SELECT c.customer_id,
       c.segment,
       COUNT(*) AS orders,
       CASE WHEN EXISTS (SELECT 1 FROM subscriptions AS s WHERE s.customer_id = c.customer_id)
            THEN 1 ELSE 0 END AS is_subscriber
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
WHERE o.status <> 'Cancelled'
GROUP BY c.customer_id, c.segment
ORDER BY orders DESC, c.customer_id
LIMIT 5;
--- explain
Customer 126, a Consumer account that is not a subscriber, has 240 non-cancelled orders, more than twice the next
account (101) and over 40 times the company average of about 5 per ordering customer. That pattern looks like a
reseller or a shared account. Do not delete it silently: report results with and without it and ask the sales team
what it is.
```

```exercise
title: 10. Do subscribers order more?
ordered: true
Return one row per group, `'Subscriber'` or `'Non-subscriber'` (as defined in the brief), with `customer_group`,
`customers` (all customers in the group, including those with no orders), `orders` (non-cancelled orders),
`orders_per_customer` (orders / customers, rounded to 2 decimals) and `orders_per_customer_excl_126` (the same
ratio with customer 126 removed from both the orders and the customers, rounded to 2 decimals). Sort by
`customer_group`.
--- hint
Start from `customers` and LEFT JOIN a CTE of non-cancelled order counts per customer, so customers with no orders
count with `COALESCE(n, 0)`. Label the group with `CASE WHEN EXISTS (...)`. For the last column, use
`SUM(CASE WHEN customer_id <> 126 THEN orders END)` over `SUM(CASE WHEN customer_id <> 126 THEN 1 END)`.
--- solution
WITH order_counts AS (
  SELECT customer_id, COUNT(*) AS n
  FROM orders
  WHERE status <> 'Cancelled'
  GROUP BY customer_id
),
per_customer AS (
  SELECT c.customer_id,
         CASE WHEN EXISTS (SELECT 1 FROM subscriptions AS s WHERE s.customer_id = c.customer_id)
              THEN 'Subscriber' ELSE 'Non-subscriber' END AS customer_group,
         COALESCE(oc.n, 0) AS orders
  FROM customers AS c
  LEFT JOIN order_counts AS oc ON oc.customer_id = c.customer_id
)
SELECT customer_group,
       COUNT(*) AS customers,
       SUM(orders) AS orders,
       ROUND(1.0 * SUM(orders) / COUNT(*), 2) AS orders_per_customer,
       ROUND(1.0 * SUM(CASE WHEN customer_id <> 126 THEN orders END)
                 / SUM(CASE WHEN customer_id <> 126 THEN 1 END), 2) AS orders_per_customer_excl_126
FROM per_customer
GROUP BY customer_group
ORDER BY customer_group;
--- explain
Subscribers place 3.79 orders per customer against 5.19 for everyone else; without customer 126 the other group
drops to 4.49, still higher. The data does not support "members order more". It does not prove the membership
lowers ordering either: this compares different people over 2023 to 2025, while the membership only started in
2024. A fair test compares the same customers' order rate before and after they join, which is the next analysis
to propose.
```

## Findings to write up

1. **MRR is 30,801 from 99 members, up 29% in a year.** At the end of 2024 Brightcart Plus had 74 members and MRR
   of 23,826; it peaked at 34,496 (104 members) in August 2025 and ended December 2025 at 30,801. No subscription
   starts after 30 November 2025, so confirm December sign-ups are not missing from the data before calling the
   last quarter a decline.
2. **Churn is improving but high.** Pooled monthly churn fell from 13.41% in 2024 to 10.30% in 2025 (119 of 1,155
   subscriber-months). At about 10% a month, the average member stays roughly ten months, and the base has to
   replace about one member in ten every month just to stand still. Single months ranged from 4.05% (January) to
   13.86% (October) in 2025.
3. **The first months decide.** Across start-quarter cohorts, 81.8% to 94.1% of members are still active after one
   month, 57.6% to 73.5% after three and 40.0% to 55.9% after six. The 2025 cohorts retain no better at month 6
   (40.0% and 41.5%) than the 2024 cohorts (44.2% to 55.9%).
4. **Members come back.** 38 customers resubscribed, all to the same plan, after 65.3 days on average (20 to 120).
   All 38 are active, 38 of the 99 current members. A win-back offer two to four months after cancellation
   matches when people return.
5. **Plan mix.** Basic has 60 members and 38.8% of MRR, Plus 28 members and 36.3%, Family 11 members and 25.0%.
   Churn in 2025 is similar across plans (Basic 10.60%, Plus 9.97%, Family 9.63%), so upgrades add revenue without
   an obvious retention cost.
6. **Members do not order more.** Subscribers placed 3.79 non-cancelled orders per customer against 5.19 for
   non-subscribers, or 4.49 after removing one Consumer account with 240 orders. This is a comparison between
   different customers, not a causal test.
7. **Recommendations.** Keep funding the membership but tie the budget to retention: an onboarding push in the
   first three months, a win-back offer at 60 days after cancellation, and a Basic-to-Plus upgrade campaign.
   Before claiming the membership increases ordering, run a before-and-after comparison on the same customers.

## Portfolio README template

```text
# Subscription retention and MRR review (SQL)

## Business question
Brightcart's CFO needed to know whether the Brightcart Plus membership is a healthy
recurring business: current MRR and its trend, monthly churn, how long new members stay,
whether members come back, and whether members order more than other customers.

## Data
Brightcart tables (SQLite): subscriptions (302 rows, 264 customers, Jan 2024 to Dec 2025),
customers (600), orders (2,957).

## Definitions
- Active on date D: start_date <= D and (end_date is NULL or end_date > D)
- MRR: sum of monthly_fee of subscriptions active at month end
- Monthly churn: subscriptions active at the start of the month that end during it,
  divided by subscriptions active at the start of the month; pooled over a year
- Retention at month N: still active N months after the subscription's own start date

## Approach
- Month list with a recursive CTE, cross joined to subscriptions for month-end counts and MRR
- Monthly and pooled annual churn; churn by plan
- Start-quarter cohorts at months 1, 3 and 6, with NULL where a cohort is not fully observed
- Resubscription gaps with LAG; plan mix with a window total
- Outlier check, then orders per customer for subscribers vs non-subscribers

## Key findings
- MRR 30,801 from 99 members at Dec 2025, up from 23,826 (74) a year earlier
- Monthly churn fell from 13.41% (2024) to 10.30% (2025)
- Month-6 retention 40-56% by cohort; 2025 cohorts no better than 2024
- 38 members came back after 65 days on average, all to the same plan
- Subscribers order less (3.79 vs 5.19, or 4.49 without one outlier account)

## Recommendations
1. Onboarding for the first three months of membership
2. Win-back offer about 60 days after cancellation
3. Basic-to-Plus upgrade campaign
4. Before-and-after test of ordering for customers who join

## Files
- queries.sql: one section per task
- memo.md: the one-page CFO memo
```
