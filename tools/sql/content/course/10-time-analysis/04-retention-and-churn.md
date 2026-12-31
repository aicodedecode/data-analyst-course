---
title: Retention and churn
minutes: 40
job: Subscription and app teams track churn rate and day-N retention every month, and they will ask you to explain why this month's number moved.
objectives:
  - Count subscriptions active at a point in time and per month from start and end dates
  - Calculate monthly churn rate with the correct starting-base denominator
  - Distinguish logo churn from revenue churn
  - Calculate day-N retention from daily activity, excluding users who cannot be measured yet
review: Churn rate = subscriptions active at the start of the period that ended during it, divided by subscriptions active at the start; day-N retention only counts users whose day N has already happened.
---

Brightcart Plus is a paid membership. The membership manager asks: "What share of our members cancel each month,
and are we losing our cheap Basic members or our expensive Family members?" Separately, the app team wants to know
how many people come back to the app a week after first opening it. Both are questions about who stays and who
leaves, and both have precise definitions that trip people up.

## Active at a point in time

A subscription with `start_date` and `end_date` (NULL while active) is active on day D when it started on or before
D and has not ended before D:

```sql Subscriptions active on 1 July 2025
SELECT COUNT(*) AS active_subscriptions,
       SUM(monthly_fee) AS mrr
FROM subscriptions
WHERE start_date <= '2025-07-01'
  AND (end_date IS NULL OR end_date >= '2025-07-01');
```

`mrr` is monthly recurring revenue: the sum of fees of everything active. The parentheses around the `OR` matter:
without them, `AND` binds first and every subscription with a NULL `end_date` is counted, whatever its start date.

## Active subscriptions per month

To get a series, CROSS JOIN a monthly [date spine](01-date-spines.html) to the subscriptions and count, per month,
those active on the first day. This is a **periodic snapshot**: the same measurement taken at regular intervals.

```sql Active subscriptions at the start of each month, 2025
WITH RECURSIVE months(month_start) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
)
SELECT m.month_start,
       COUNT(s.subscription_id) AS active_at_start,
       SUM(s.monthly_fee)       AS mrr_at_start
FROM months AS m
LEFT JOIN subscriptions AS s
       ON s.start_date <= m.month_start
      AND (s.end_date IS NULL OR s.end_date >= m.month_start)
GROUP BY m.month_start
ORDER BY m.month_start;
```

The join condition is a range, not an equality: each subscription matches every month it spans. It is the
point-in-time test from the previous query with D set to each month start, so a subscription that starts on
1 March counts in March's starting base and one that starts on 2 March counts from April. The churn queries below
use exactly the same starting base.

## Monthly churn rate

Churn rate answers: "Of the members we had at the start of the month, what share left during it?"

- **Denominator**: active at the start of the month.
- **Numerator**: those same subscriptions whose `end_date` falls inside the month.

A subscription that starts after the first day of the month is not in that month's starting base, so if it also
ends within the month it is not in the numerator either.

```sql Monthly churn rate, 2025
WITH RECURSIVE months(month_start) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
),
base AS (
  SELECT m.month_start,
         s.subscription_id,
         s.monthly_fee,
         CASE WHEN s.end_date < date(m.month_start, '+1 month') THEN 1 ELSE 0 END AS churned
  FROM months AS m
  JOIN subscriptions AS s
    ON s.start_date <= m.month_start
   AND (s.end_date IS NULL OR s.end_date >= m.month_start)
)
SELECT strftime('%Y-%m', month_start) AS month,
       COUNT(*)     AS active_at_start,
       SUM(churned) AS churned,
       ROUND(100.0 * SUM(churned) / COUNT(*), 1) AS churn_rate_pct
FROM base
GROUP BY month_start
ORDER BY month_start;
```

The `base` CTE has one row per subscription per month it was active at the start of. `churned` is 1 when the
subscription ends before the next month begins. A NULL `end_date` makes the comparison NULL, and the CASE falls
through to 0. Churn runs between about 5% and 16% a month, highest in September and October.

> [!mistake] Using the wrong denominator
> Dividing churned subscriptions by "everyone active at any time during the month" (start base plus new sign-ups)
> or by the end-of-month count makes churn look lower in months with many sign-ups and higher in months with few.
> The standard monthly churn rate divides by the base at the **start** of the month. Whatever you choose, write the
> definition next to the number.

## Logo churn vs revenue churn

**Logo churn** counts subscriptions (or customers) lost. **Revenue churn** measures the recurring revenue lost:
fees of churned subscriptions divided by MRR at the start. When expensive plans churn faster than cheap ones,
revenue churn is higher than logo churn, and that difference is often the headline.

```sql Logo churn vs revenue churn, 2025
WITH RECURSIVE months(month_start) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
),
base AS (
  SELECT m.month_start,
         s.monthly_fee,
         CASE WHEN s.end_date < date(m.month_start, '+1 month') THEN 1 ELSE 0 END AS churned
  FROM months AS m
  JOIN subscriptions AS s
    ON s.start_date <= m.month_start
   AND (s.end_date IS NULL OR s.end_date >= m.month_start)
)
SELECT strftime('%Y-%m', month_start) AS month,
       ROUND(100.0 * SUM(churned) / COUNT(*), 1) AS logo_churn_pct,
       SUM(monthly_fee) AS mrr_at_start,
       SUM(churned * monthly_fee) AS mrr_lost,
       ROUND(100.0 * SUM(churned * monthly_fee) / SUM(monthly_fee), 1) AS revenue_churn_pct
FROM base
GROUP BY month_start
ORDER BY month_start;
```

In October 2025, logo churn is about 15.5% but revenue churn is about 20.8%: the members who left paid more than
average. `churned * monthly_fee` is the fee when the subscription churned and 0 otherwise, a compact form of
conditional aggregation.

> [!note] Subscriptions vs customers
> A Brightcart customer can cancel and later re-subscribe, which creates a new row. These queries measure
> subscription churn. For customer churn, first collapse to one row per customer per month (active if any of their
> subscriptions is active), then apply the same logic. Real subscription data also has upgrades and downgrades;
> revenue lost through downgrades ("contraction") is part of gross revenue churn.

## Day-N retention from app activity

Apps measure retention in days since a user's first visit. `app_logins` has one row per customer per day they
opened the app. Day-N retention is the share of users who were active exactly N days after their first day.

```sql Day 1, day 7 and day 30 retention
WITH first_login AS (
  SELECT customer_id, MIN(login_date) AS first_day
  FROM app_logins
  GROUP BY customer_id
),
flags AS (
  SELECT f.customer_id,
         f.first_day,
         MAX(CASE WHEN a.login_date = date(f.first_day, '+1 day')   THEN 1 ELSE 0 END) AS d1,
         MAX(CASE WHEN a.login_date = date(f.first_day, '+7 days')  THEN 1 ELSE 0 END) AS d7,
         MAX(CASE WHEN a.login_date = date(f.first_day, '+30 days') THEN 1 ELSE 0 END) AS d30
  FROM first_login AS f
  JOIN app_logins AS a ON a.customer_id = f.customer_id
  GROUP BY f.customer_id, f.first_day
)
SELECT COUNT(*) AS users,
       ROUND(100.0 * AVG(d1), 1)  AS d1_retention_pct,
       ROUND(100.0 * AVG(d7), 1)  AS d7_retention_pct,
       ROUND(100.0 * AVG(d30), 1) AS d30_retention_pct
FROM flags;
```

`flags` has one row per user with a 1/0 flag per day. The average of a 1/0 column is the share of 1s, so
`100.0 * AVG(d7)` is the percentage retained on day 7.

Two definitions are common, and they give very different numbers:

| Definition | Condition | Answers |
|---|---|---|
| Exact (classic) day-N | active on day N | "Is the app part of their routine?" |
| Within N days ("bracket") | active on any day from 1 to N | "Did they come back at all in the first week?" |

```sql Exact day-7 vs returned within 7 days
WITH first_login AS (
  SELECT customer_id, MIN(login_date) AS first_day
  FROM app_logins
  GROUP BY customer_id
),
flags AS (
  SELECT f.customer_id,
         MAX(CASE WHEN a.login_date = date(f.first_day, '+7 days') THEN 1 ELSE 0 END) AS d7_exact,
         MAX(CASE WHEN a.login_date >  f.first_day
                   AND a.login_date <= date(f.first_day, '+7 days') THEN 1 ELSE 0 END) AS within_7
  FROM first_login AS f
  JOIN app_logins AS a ON a.customer_id = f.customer_id
  WHERE f.first_day <= '2025-12-24'
  GROUP BY f.customer_id
)
SELECT COUNT(*) AS users,
       ROUND(100.0 * AVG(d7_exact), 1) AS d7_exact_pct,
       ROUND(100.0 * AVG(within_7), 1) AS returned_within_7_pct
FROM flags;
```

Exact day-7 retention is about 33%, while about 89% came back at least once within a week. Always say which one
you report.

> [!warning] Users who cannot be measured yet
> The data ends on 31 December 2025. A user whose first day is 28 December cannot have a day-7 login in the data,
> so counting them as "not retained" pushes the rate down. Keep only users whose day N is on or before the last
> date: `first_day <= date('2025-12-31', '-7 days')`, which is the `'2025-12-24'` filter above. In this dataset
> every first login falls in October, so the filter changes nothing here, but in a live table it always matters.
> The table also starts on 1 October 2025, so "first login" means first login **in the data**: a user who used the
> app before October looks new.

> [!dialect] Date arithmetic for retention
> The logic is identical in other databases; only "add N days" changes.

```postgres
-- login_date and first_day are DATE columns
WHERE a.login_date = f.first_day + 7
```

```tsql
WHERE a.login_date = DATEADD(day, 7, f.first_day)
```

```mysql
WHERE a.login_date = f.first_day + INTERVAL 7 DAY
```

## Practice

```exercise
title: Members on the first of December
ordered: true
Count the subscriptions active on **1 December 2025** for each plan. A subscription is active on a day if it
started on or before that day and its `end_date` is NULL or on or after that day. Return `plan`,
`active_subscriptions` and `mrr` (sum of `monthly_fee`). One row per plan, sorted by `mrr` descending.
--- hint
`WHERE start_date <= '2025-12-01' AND (end_date IS NULL OR end_date >= '2025-12-01')`, then group by plan. Keep the
parentheses.
--- starter
SELECT plan, COUNT(*) AS active_subscriptions, SUM(monthly_fee) AS mrr
FROM subscriptions
WHERE end_date IS NULL
GROUP BY plan;
--- solution
SELECT plan,
       COUNT(*) AS active_subscriptions,
       SUM(monthly_fee) AS mrr
FROM subscriptions
WHERE start_date <= '2025-12-01'
  AND (end_date IS NULL OR end_date >= '2025-12-01')
GROUP BY plan
ORDER BY mrr DESC;
--- explain
The starter counts subscriptions active today, which excludes members who were active on 1 December and cancelled
later in the month. Point-in-time questions need both the start and end conditions.
```

```exercise
title: Churn by plan in 2025
ordered: true
For each plan, calculate churn across all twelve months of **2025** combined. For every month, the base is
subscriptions active on the first day of the month (`start_date` on or before the month start and `end_date` NULL
or on or after it), and a churn is a base subscription whose `end_date` falls inside that month. Return `plan`,
`subscription_months` (total base rows across the 12 months), `churned` and `churn_rate_pct` (churned divided by
subscription_months, in percent, rounded to 2 decimals). One row per plan, sorted by `plan`.
--- hint
Reuse the monthly spine and the `base` CTE from the lesson, add `s.plan` to it, then group by plan instead of month.
--- solution
WITH RECURSIVE months(month_start) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
),
base AS (
  SELECT s.plan,
         CASE WHEN s.end_date < date(m.month_start, '+1 month') THEN 1 ELSE 0 END AS churned
  FROM months AS m
  JOIN subscriptions AS s
    ON s.start_date <= m.month_start
   AND (s.end_date IS NULL OR s.end_date >= m.month_start)
)
SELECT plan,
       COUNT(*) AS subscription_months,
       SUM(churned) AS churned,
       ROUND(100.0 * SUM(churned) / COUNT(*), 2) AS churn_rate_pct
FROM base
GROUP BY plan
ORDER BY plan;
--- explain
Pooling the monthly bases gives an average monthly churn rate per plan, weighted by how many members each month
had. It is the right way to compare plans whose sizes differ.
```

```exercise
title: Day-3 retention by first-login week
ordered: true
Group app users by the week of their first login, using `strftime('%W', first_day)` as `first_week` (week number
as text). For each week, return `first_week`, `users` and `d3_retention_pct`: the percentage of those users who
logged in exactly **3 days** after their first day, rounded to 1 decimal. One row per week, sorted by `first_week`.
--- hint
Build `first_login`, then a per-user flag `MAX(CASE WHEN a.login_date = date(f.first_day, '+3 days') THEN 1 ELSE 0
END)`, then group the flags by week and take `100.0 * AVG(flag)`.
--- solution
WITH first_login AS (
  SELECT customer_id, MIN(login_date) AS first_day
  FROM app_logins
  GROUP BY customer_id
),
flags AS (
  SELECT f.customer_id,
         strftime('%W', f.first_day) AS first_week,
         MAX(CASE WHEN a.login_date = date(f.first_day, '+3 days') THEN 1 ELSE 0 END) AS d3
  FROM first_login AS f
  JOIN app_logins AS a ON a.customer_id = f.customer_id
  GROUP BY f.customer_id, f.first_day
)
SELECT first_week,
       COUNT(*) AS users,
       ROUND(100.0 * AVG(d3), 1) AS d3_retention_pct
FROM flags
GROUP BY first_week
ORDER BY first_week;
--- explain
This is a cohort table in miniature: the cohort is the first-login week and the measure is day-3 retention. All
first logins fall in October, so every user's day 3 is inside the data.
```

## Check your understanding

```check
At the start of May there were 95 active subscriptions. During May, 16 new ones started, 9 of the starting 95 ended, and 2 of the new ones also ended in May. What is May's churn rate under the standard definition?
- [x] 9 / 95
- [ ] 11 / 95
- [ ] 11 / 111
- [ ] 9 / 111
> The standard monthly churn rate uses the base at the start of the month as the denominator and counts only those subscriptions in the numerator. New subscriptions that ended within the month were never in the base.
```

```check
Logo churn is 6% and revenue churn is 9% for the same month. What does that tell you?
- [ ] The calculation must be wrong, since both should be equal
- [x] The subscriptions that churned paid above-average fees
- [ ] More cheap plans than expensive plans were cancelled, by revenue
- [ ] New subscriptions brought in more revenue than was lost
> Revenue churn weights each lost subscription by its fee. When it exceeds logo churn, higher-priced subscriptions are leaving faster than the average.
```

```check
The data ends on 31 December. Why exclude users whose first login is after 24 December from day-7 retention?
- [ ] They are duplicates
- [ ] Day-7 retention only applies to users who joined in October
- [x] Their day 7 is after the last date in the data, so they would be counted as not retained even if they come back
- [ ] Users who join in the holidays behave differently
> You can only judge retention on a day that has happened. Including unmeasurable users biases the rate downward.
```

## Key takeaways

- Active on day D: `start_date <= D AND (end_date IS NULL OR end_date >= D)`.
- Churn rate = churned from the starting base / starting base; state the definition with the number.
- Logo churn counts subscriptions; revenue churn weights them by fee.
- Day-N retention: exact day N or within N days, only for users whose day N is in the data.
