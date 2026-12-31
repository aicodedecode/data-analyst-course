---
title: "Module quiz: Time-based analysis"
---

```check
A daily orders chart built with `GROUP BY date(order_date)` shows 358 points for a 365-day year. What is the right fix?
- [ ] Use `COUNT(*)` instead of `COUNT(order_id)`
- [ ] Add `ORDER BY date(order_date)` so the missing days appear
- [x] Generate a 365-row date spine and LEFT JOIN the daily counts onto it, using COALESCE to show 0
- [ ] Switch to `GROUP BY strftime('%Y-%m', order_date)`
> GROUP BY only creates groups for days that have rows. A spine supplies every day, and COALESCE turns the missing counts into 0. Grouping by month hides the problem instead of solving it.
```

```check
What is wrong with this query, intended to show store 10's orders for every month of 2025?

    WITH RECURSIVE months(m) AS (
      SELECT '2025-01-01' UNION ALL
      SELECT date(m, '+1 month') FROM months WHERE m < '2025-12-01')
    SELECT months.m, COUNT(o.order_id) AS orders
    FROM months
    LEFT JOIN orders AS o ON date(o.order_date, 'start of month') = months.m
    WHERE o.store_id = 10
    GROUP BY months.m;

- [ ] The recursive CTE never stops
- [x] The WHERE on `o.store_id` removes the months with no matching orders, turning the LEFT JOIN into an inner join
- [ ] `COUNT(o.order_id)` returns 1 for empty months
- [ ] `date(..., 'start of month')` returns a different format from the spine
> Unmatched spine rows have `o.store_id = NULL`, and the WHERE condition is not true for NULL, so they disappear. Move the condition into the ON clause or into a pre-aggregated CTE. COUNT(o.order_id) would correctly return 0 for unmatched months if they survived.
```

```check
Monthly revenue was 4,00,000 in March and 5,00,000 in April. Which expression gives April's MoM growth in percent and is safe if March were 0?
- [ ] `100 * (500000 - 400000) / 400000`
- [ ] `100.0 * (400000 - 500000) / NULLIF(500000, 0)`
- [x] `100.0 * (500000 - 400000) / NULLIF(400000, 0)`
- [ ] `100.0 * 500000 / NULLIF(400000, 0)`
> Growth is (current - previous) / previous: 25%. NULLIF protects against a zero denominator. The last option returns 125, the ratio rather than the growth.
```

```check
Why do analysts often prefer a self join on `date(month_start, '-12 months')` over `LAG(revenue, 12)` for year-over-year?
- [ ] LAG is not supported in SQLite
- [ ] The self join is always faster
- [x] LAG counts rows, so any missing month shifts the comparison; the self join matches on the actual date
- [ ] LAG cannot be combined with ROUND
> On a complete series both give the same result. When a month might be missing, only the date-based join is guaranteed to compare a month with the same month a year earlier.
```

```check
You need year-to-date revenue for each month of 2024 and 2025. Which window expression is correct, given one row per month in a CTE?
- [ ] `SUM(revenue) OVER (ORDER BY month_start)`
- [x] `SUM(revenue) OVER (PARTITION BY strftime('%Y', month_start) ORDER BY month_start)`
- [ ] `SUM(revenue) OVER (PARTITION BY month_start)`
- [ ] `SUM(revenue) OVER (PARTITION BY strftime('%Y', month_start))`
> YTD restarts each year (PARTITION BY year) and accumulates in date order (ORDER BY). Without ORDER BY you get the full-year total on every row; without PARTITION BY the total never resets.
```

```check
An analyst defines each customer's cohort with `MIN(order_date)` but puts `WHERE order_date >= '2025-01-01'` in the same query. What happens?
- [ ] Nothing; the cohort is unchanged
- [ ] Customers with no 2025 orders are assigned to January 2025
- [x] Returning customers from earlier years are assigned to a 2025 cohort as if they were new
- [ ] The query fails because MIN cannot be used with WHERE
> WHERE runs before MIN, so MIN finds the first order inside 2025. Compute the true first order over all history, then filter cohorts. On Brightcart data this mistake inflates 2025 new customers from 211 to 462.
```

```check
In a cohort retention matrix, which cell value is correct for a cohort whose month-6 period is after the last date in the data?
- [ ] 0%
- [x] NULL (blank), because the period cannot be observed yet
- [ ] 100%
- [ ] The cohort's average across other months
> Showing 0% claims everyone left, which is false. Unobservable cells should be blank, and readers should see where each cohort's data ends.
```

```check
At the start of October there were 103 active subscriptions with MRR of 34,000. During October, 16 of them cancelled, and their fees totaled 7,000. What are logo churn and revenue churn?
- [ ] Logo 16%, revenue 16%
- [x] Logo about 15.5%, revenue about 20.6%
- [ ] Logo about 20.6%, revenue about 15.5%
- [ ] Logo 16 subscriptions, revenue 7,000, so no rate can be computed
> Logo churn = 16 / 103. Revenue churn = 7,000 / 34,000. Revenue churn is higher because the members who left paid more than average.
```

```check
The `app_logins` data ends on 31 December. Which users belong in the denominator of day-14 retention?
- [ ] All users
- [x] Users whose first login is on or before 17 December
- [ ] Users who logged in on day 14
- [ ] Users whose first login is in December
> Day 14 must be on or before the last date: first_day + 14 <= 31 December, so first_day <= 17 December. Including later users counts them as lost before they had the chance to return.
```

```check
A funnel shows 2,819 product_view events and 302 purchase events, so someone reports conversion as 10.7%. What is the main problem?
- [x] The rate divides event counts; a funnel should divide distinct visitors at each step
- [ ] Purchases should be divided by add_to_cart events
- [ ] The rate should be multiplied by 2 for mobile traffic
- [ ] There is no problem
> Visitors can repeat a step, so event counts mix people and repetitions. On Brightcart data, 300 of 2,320 product-viewing visitors purchased: 12.9%.
```

```check
Which approach builds an **ordered** funnel, where checkout only counts if it happens after add-to-cart?
- [ ] `COUNT(DISTINCT CASE WHEN event_type = 'checkout' THEN anonymous_id END)`
- [ ] Grouping by `event_type` and sorting by the count
- [x] Joining each visitor's first add-to-cart time to their checkout events with `checkout.event_time > cart_time`
- [ ] Using first-touch attribution on `utm_source`
> The conditional count ignores order. Only a join or condition that compares timestamps enforces sequence. Attribution decides segments, not order.
```

```check
In sessionization, which expression assigns a session number to each event, given an `is_new_session` 1/0 column?
- [ ] `ROW_NUMBER() OVER (PARTITION BY anonymous_id ORDER BY event_time)`
- [ ] `COUNT(*) OVER (PARTITION BY anonymous_id)`
- [x] `SUM(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`
- [ ] `LAG(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time)`
> The running total increases by 1 at each session start and stays the same within a session. ROW_NUMBER numbers events, not sessions, and COUNT(*) without ORDER BY returns the visitor's total on every row.
```
