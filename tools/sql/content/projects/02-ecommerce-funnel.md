---
title: E-commerce conversion funnel
summary: Brightcart's growth team sees steady website traffic but flat online sales and suspects the mobile checkout. Using three months of raw clickstream with no session id, you will build sessions yourself with the 30-minute inactivity rule, measure the funnel from product view to purchase, compare devices and traffic sources, quantify cart abandonment and time to purchase, and recommend where to focus the next sprint.
tables: [web_events]
skills: [window functions, sessionization, CTEs, conditional aggregation, funnels]
level: Advanced
---

## The brief

**Stakeholder:** Neha Malhotra, Head of Marketing, with the product manager for the website.

**The question:** "Traffic from September to November 2025 was healthy but online orders did not keep up. Where in
the funnel are we losing people? Is it a mobile problem, a traffic-quality problem, or both? Give me one place to
focus the next sprint."

**Deadline:** findings for the Monday product review.

**Definitions agreed with the product team:**

- A **visitor** is one `anonymous_id` (a browser cookie).
- A **session** is a run of events from one visitor in which no gap between consecutive events is longer than
  30 minutes. A visitor's first event, and any event more than 30 minutes after that visitor's previous event,
  starts a new session. Order events by `event_time`, then `event_id`.
- A session **reaches a step** if it contains at least one event of that type. The steps, in order, are
  `product_view`, `add_to_cart`, `checkout`, `purchase`.
- **Conversion rate** = sessions with a purchase / all sessions * 100.

## The data

| Table | Grain | Used for |
|---|---|---|
| [web_events.csv](../data/web_events.csv) | one row per tracked event | visitor, time, event type, device, traffic source |

The whole database is also available as one SQLite file: [course.sqlite](../assets/db/course.sqlite).

`web_events` covers 1 September to 30 November 2025. `customer_id` is filled only when the visitor was logged in,
and `utm_source` is NULL when the source is unknown. In this data each session uses a single device and a single
traffic source, so once sessions exist you can take `MIN(device)` and `MIN(utm_source)` per session (check that
assumption yourself in task 3).

Every task starts from the same sessionization step. Read it once now; you will reuse it in most tasks.

```sql Sessionization: number each visitor's sessions
WITH flagged AS (
  SELECT event_id, anonymous_id, event_time, event_type, device, utm_source,
         CASE
           WHEN (julianday(event_time)
                 - julianday(LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id))
                ) * 24 * 60 <= 30 THEN 0
           ELSE 1   -- first event (LAG is NULL) or a gap over 30 minutes
         END AS is_new_session
  FROM web_events
),
numbered AS (
  SELECT *,
         SUM(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS session_number
  FROM flagged
)
SELECT anonymous_id, session_number, event_time, event_type, device
FROM numbered
ORDER BY anonymous_id, event_time, event_id
LIMIT 15;
```

The `CASE` puts the NULL case (a visitor's first event) in `ELSE`, because a comparison with NULL is never true.
A running `SUM` of the new-session flags gives each event its session number within the visitor; the pair
`(anonymous_id, session_number)` identifies a session.

## Tasks

```exercise
title: 1. Profile the event stream
ordered: false
Return one row per `event_type` with `events` (number of events) and `visitors` (distinct `anonymous_id`s with at
least one event of that type).
--- hint
`GROUP BY event_type` with `COUNT(*)` and `COUNT(DISTINCT anonymous_id)`.
--- starter
SELECT event_type, COUNT(*) AS events
FROM web_events
GROUP BY event_type;
--- solution
SELECT event_type,
       COUNT(*) AS events,
       COUNT(DISTINCT anonymous_id) AS visitors
FROM web_events
GROUP BY event_type;
--- explain
The event counts already sketch a funnel: 2,819 product views, 882 add-to-cart events, 493 checkouts and 302
purchases. Event counts are not yet sessions, though; one session can contain several events of a type.
```

```exercise
title: 2. Count sessions
ordered: false
Apply the 30-minute rule and return one row with `visitors` (distinct `anonymous_id`s), `sessions` (number of
sessions) and `sessions_per_visitor` (sessions / visitors, rounded to 2 decimals).
--- hint
Flag new sessions with `LAG` as in the sessionization block. The number of sessions is simply the sum of the
flags, because each session starts with exactly one flagged event.
--- solution
WITH flagged AS (
  SELECT anonymous_id,
         CASE
           WHEN (julianday(event_time)
                 - julianday(LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id))
                ) * 24 * 60 <= 30 THEN 0
           ELSE 1
         END AS is_new_session
  FROM web_events
)
SELECT COUNT(DISTINCT anonymous_id) AS visitors,
       SUM(is_new_session) AS sessions,
       ROUND(1.0 * SUM(is_new_session) / COUNT(DISTINCT anonymous_id), 2) AS sessions_per_visitor
FROM flagged;
--- explain
You do not need session numbers to count sessions: every session begins with one flagged event. 2,320 visitors
produced 2,819 sessions, so most visitors came once in the three months.
```

```exercise
title: 3. Session summary by month
ordered: true
Build one row per session, then return one row per month of the session's first event with `month`
(`'YYYY-MM'`), `sessions`, `avg_events` (events per session, rounded to 2 decimals), `avg_minutes` (average
minutes from a session's first to last event, rounded to 1 decimal) and `multi_device_sessions` (sessions whose
events use more than one device; this checks the single-device assumption). Sort by `month`.
--- hint
After numbering sessions, `GROUP BY anonymous_id, session_number` to get `MIN(event_time)`, `MAX(event_time)`,
`COUNT(*)` and `COUNT(DISTINCT device)`. Then group those session rows by month.
--- solution
WITH flagged AS (
  SELECT anonymous_id, event_id, event_time, device,
         CASE
           WHEN (julianday(event_time)
                 - julianday(LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id))
                ) * 24 * 60 <= 30 THEN 0
           ELSE 1
         END AS is_new_session
  FROM web_events
),
numbered AS (
  SELECT *, SUM(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS session_number
  FROM flagged
),
sessions AS (
  SELECT anonymous_id, session_number,
         MIN(event_time) AS session_start,
         MAX(event_time) AS session_end,
         COUNT(*) AS events,
         COUNT(DISTINCT device) AS devices
  FROM numbered
  GROUP BY anonymous_id, session_number
)
SELECT strftime('%Y-%m', session_start) AS month,
       COUNT(*) AS sessions,
       ROUND(AVG(events), 2) AS avg_events,
       ROUND(AVG((julianday(session_end) - julianday(session_start)) * 24 * 60), 1) AS avg_minutes,
       SUM(CASE WHEN devices > 1 THEN 1 ELSE 0 END) AS multi_device_sessions
FROM sessions
GROUP BY month
ORDER BY month;
--- explain
This CTE chain (flag, number, collapse to one row per session) is the backbone of every later task. Sessions are
short, about 5 to 6 minutes and 2 to 3 events, and no session mixes devices, so `MIN(device)` per session is safe.
```

```exercise
title: 4. The overall funnel
ordered: true
Return one row per funnel step with `step_order` (1 = product_view, 2 = add_to_cart, 3 = checkout, 4 = purchase),
`step` (the event type), `sessions` (sessions reaching that step), `pct_of_sessions` (sessions reaching the step /
all sessions * 100, rounded to 1 decimal) and `pct_of_previous` (sessions reaching the step / sessions reaching
the previous step * 100, rounded to 1 decimal; NULL for step 1). Sort by `step_order`.
--- hint
Collapse to one row per session with flags such as `MAX(event_type = 'add_to_cart')`. Count each flag once, turn
the four counts into four rows with `UNION ALL`, then use `LAG(sessions) OVER (ORDER BY step_order)`.
--- solution
WITH flagged AS (
  SELECT anonymous_id, event_id, event_time, event_type,
         CASE
           WHEN (julianday(event_time)
                 - julianday(LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id))
                ) * 24 * 60 <= 30 THEN 0
           ELSE 1
         END AS is_new_session
  FROM web_events
),
numbered AS (
  SELECT *, SUM(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS session_number
  FROM flagged
),
sessions AS (
  SELECT anonymous_id, session_number,
         MAX(event_type = 'product_view') AS viewed,
         MAX(event_type = 'add_to_cart')  AS carted,
         MAX(event_type = 'checkout')     AS checked_out,
         MAX(event_type = 'purchase')     AS purchased
  FROM numbered
  GROUP BY anonymous_id, session_number
),
steps AS (
  SELECT 1 AS step_order, 'product_view' AS step, SUM(viewed) AS sessions FROM sessions
  UNION ALL SELECT 2, 'add_to_cart', SUM(carted) FROM sessions
  UNION ALL SELECT 3, 'checkout', SUM(checked_out) FROM sessions
  UNION ALL SELECT 4, 'purchase', SUM(purchased) FROM sessions
)
SELECT step_order, step, sessions,
       ROUND(100.0 * sessions / (SELECT COUNT(*) FROM sessions), 1) AS pct_of_sessions,
       ROUND(100.0 * sessions / LAG(sessions) OVER (ORDER BY step_order), 1) AS pct_of_previous
FROM steps
ORDER BY step_order;
--- explain
In SQLite a comparison returns 1 or 0, so `MAX(event_type = 'checkout')` is a per-session flag. In PostgreSQL write
`MAX(CASE WHEN event_type = 'checkout' THEN 1 ELSE 0 END)` or `BOOL_OR(...)`. Every session views a product; the
largest single loss is product view to cart (about 69% of sessions never add anything).
```

```exercise
title: 5. Funnel by device
ordered: false
Return one row per `device` with `sessions`, `view_to_cart_pct` (sessions with add_to_cart / sessions with
product_view * 100), `cart_to_checkout_pct` (checkout sessions / add_to_cart sessions * 100),
`checkout_to_purchase_pct` (purchase sessions / checkout sessions * 100) and `conversion_pct` (purchase sessions /
all sessions * 100). Round every percentage to 1 decimal.
--- hint
Add `MIN(device) AS device` to the one-row-per-session CTE, then group the sessions by device and divide the flag sums.
--- solution
WITH flagged AS (
  SELECT anonymous_id, event_id, event_time, event_type, device,
         CASE
           WHEN (julianday(event_time)
                 - julianday(LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id))
                ) * 24 * 60 <= 30 THEN 0
           ELSE 1
         END AS is_new_session
  FROM web_events
),
numbered AS (
  SELECT *, SUM(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS session_number
  FROM flagged
),
sessions AS (
  SELECT anonymous_id, session_number,
         MIN(device) AS device,
         MAX(event_type = 'product_view') AS viewed,
         MAX(event_type = 'add_to_cart')  AS carted,
         MAX(event_type = 'checkout')     AS checked_out,
         MAX(event_type = 'purchase')     AS purchased
  FROM numbered
  GROUP BY anonymous_id, session_number
)
SELECT device,
       COUNT(*) AS sessions,
       ROUND(100.0 * SUM(carted) / SUM(viewed), 1) AS view_to_cart_pct,
       ROUND(100.0 * SUM(checked_out) / SUM(carted), 1) AS cart_to_checkout_pct,
       ROUND(100.0 * SUM(purchased) / SUM(checked_out), 1) AS checkout_to_purchase_pct,
       ROUND(100.0 * SUM(purchased) / COUNT(*), 1) AS conversion_pct
FROM sessions
GROUP BY device;
--- explain
Step rates locate the leak: mobile is close to desktop at cart to checkout but far behind at checkout to purchase
(53.5% against 72.4%). That points at the payment step on mobile, not at product pages.
```

```exercise
title: 6. Conversion by traffic source
ordered: true
Return one row per traffic source with `source` (`utm_source`, with NULL shown as `'unknown'`), `sessions`,
`purchases` (sessions with a purchase) and `conversion_pct` (rounded to 2 decimals). Sort by `conversion_pct`
descending, then `source`.
--- hint
Take `COALESCE(MIN(utm_source), 'unknown')` per session. `MIN` ignores NULLs, so a session whose events all have a
NULL source gets NULL, which `COALESCE` replaces.
--- solution
WITH flagged AS (
  SELECT anonymous_id, event_id, event_time, event_type, utm_source,
         CASE
           WHEN (julianday(event_time)
                 - julianday(LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id))
                ) * 24 * 60 <= 30 THEN 0
           ELSE 1
         END AS is_new_session
  FROM web_events
),
numbered AS (
  SELECT *, SUM(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS session_number
  FROM flagged
),
sessions AS (
  SELECT anonymous_id, session_number,
         COALESCE(MIN(utm_source), 'unknown') AS source,
         MAX(event_type = 'purchase') AS purchased
  FROM numbered
  GROUP BY anonymous_id, session_number
)
SELECT source,
       COUNT(*) AS sessions,
       SUM(purchased) AS purchases,
       ROUND(100.0 * SUM(purchased) / COUNT(*), 2) AS conversion_pct
FROM sessions
GROUP BY source
ORDER BY conversion_pct DESC, source;
--- explain
Sources convert within a narrow band (about 10% to 13%), so traffic quality does not explain the shortfall. The
spread between devices in task 5 is far wider than the spread between sources.
```

```exercise
title: 7. Cart abandonment by device
ordered: false
A cart is abandoned when a session has an `add_to_cart` event but no `purchase`. Return one row per `device` with
`cart_sessions`, `abandoned_sessions` and `abandonment_pct` (abandoned / cart sessions * 100, rounded to 1 decimal).
--- hint
From the one-row-per-session CTE, keep sessions with `carted = 1`, then count those with `purchased = 0`.
--- solution
WITH flagged AS (
  SELECT anonymous_id, event_id, event_time, event_type, device,
         CASE
           WHEN (julianday(event_time)
                 - julianday(LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id))
                ) * 24 * 60 <= 30 THEN 0
           ELSE 1
         END AS is_new_session
  FROM web_events
),
numbered AS (
  SELECT *, SUM(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS session_number
  FROM flagged
),
sessions AS (
  SELECT anonymous_id, session_number,
         MIN(device) AS device,
         MAX(event_type = 'add_to_cart') AS carted,
         MAX(event_type = 'purchase')    AS purchased
  FROM numbered
  GROUP BY anonymous_id, session_number
)
SELECT device,
       COUNT(*) AS cart_sessions,
       SUM(CASE WHEN purchased = 0 THEN 1 ELSE 0 END) AS abandoned_sessions,
       ROUND(100.0 * SUM(CASE WHEN purchased = 0 THEN 1 ELSE 0 END) / COUNT(*), 1) AS abandonment_pct
FROM sessions
WHERE carted = 1
GROUP BY device;
--- explain
Filtering to cart sessions in WHERE makes `COUNT(*)` the denominator. Seven in ten mobile carts are abandoned,
against six in ten on desktop.
```

```exercise
title: 8. Time from session start to purchase
ordered: false
For sessions that end in a purchase, return one row per `device` with `purchases` (purchase sessions),
`avg_minutes` (average minutes from the session's first event to its purchase event, rounded to 1 decimal),
`min_minutes` and `max_minutes` (each rounded to 1 decimal).
--- hint
Per session, take `MIN(event_time)` and `MIN(CASE WHEN event_type = 'purchase' THEN event_time END)`. Convert the
difference of two `julianday` values to minutes by multiplying by 24 * 60.
--- solution
WITH flagged AS (
  SELECT anonymous_id, event_id, event_time, event_type, device,
         CASE
           WHEN (julianday(event_time)
                 - julianday(LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id))
                ) * 24 * 60 <= 30 THEN 0
           ELSE 1
         END AS is_new_session
  FROM web_events
),
numbered AS (
  SELECT *, SUM(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS session_number
  FROM flagged
),
sessions AS (
  SELECT anonymous_id, session_number,
         MIN(device) AS device,
         MIN(event_time) AS session_start,
         MIN(CASE WHEN event_type = 'purchase' THEN event_time END) AS purchase_time
  FROM numbered
  GROUP BY anonymous_id, session_number
),
timed AS (
  SELECT device, (julianday(purchase_time) - julianday(session_start)) * 24 * 60 AS minutes
  FROM sessions
  WHERE purchase_time IS NOT NULL
)
SELECT device,
       COUNT(*) AS purchases,
       ROUND(AVG(minutes), 1) AS avg_minutes,
       ROUND(MIN(minutes), 1) AS min_minutes,
       ROUND(MAX(minutes), 1) AS max_minutes
FROM timed
GROUP BY device;
--- explain
Buyers decide quickly: purchases happen around a quarter of an hour into the session on every device. Speed of
the path is not the problem; completion of the payment step is.
```

```exercise
title: 9. Days from first visit to first purchase
ordered: true
At visitor level (not session level), measure how long buyers take. For each visitor who ever purchased, compute
days from their first event to their first purchase. Return one row per bucket with `bucket` (`'Under 1 day'`,
`'1 to 6 days'`, `'7 days or more'`), `buyers` (visitors in the bucket) and `pct_of_buyers` (rounded to 1
decimal). Sort the rows in bucket order: `'Under 1 day'`, then `'1 to 6 days'`, then `'7 days or more'`.
--- hint
Group `web_events` by `anonymous_id` with `MIN(event_time)` and `MIN(CASE WHEN event_type = 'purchase' THEN
event_time END)`, keep visitors with a purchase, bucket the `julianday` difference with CASE, and sort by a CASE
that maps each bucket to 1, 2, 3.
--- solution
WITH visitors AS (
  SELECT anonymous_id,
         MIN(event_time) AS first_seen,
         MIN(CASE WHEN event_type = 'purchase' THEN event_time END) AS first_purchase
  FROM web_events
  GROUP BY anonymous_id
),
buyers AS (
  SELECT CASE
           WHEN julianday(first_purchase) - julianday(first_seen) < 1 THEN 'Under 1 day'
           WHEN julianday(first_purchase) - julianday(first_seen) < 7 THEN '1 to 6 days'
           ELSE '7 days or more'
         END AS bucket
  FROM visitors
  WHERE first_purchase IS NOT NULL
)
SELECT bucket,
       COUNT(*) AS buyers,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_buyers
FROM buyers
GROUP BY bucket
ORDER BY CASE bucket WHEN 'Under 1 day' THEN 1 WHEN '1 to 6 days' THEN 2 ELSE 3 END;
--- explain
Almost every buyer buys within a day of first arriving. A visitor who leaves without buying rarely comes back
to buy, so a lost mobile checkout is usually a lost sale, not a delayed one.
```

```exercise
title: 10. Logged-in versus anonymous sessions
ordered: false
Return one row per login state with `login_state` (`'Logged in'` when any event in the session has a
`customer_id`, otherwise `'Anonymous'`), `sessions`, `purchases` and `conversion_pct` (rounded to 2 decimals).
--- hint
`MAX(customer_id)` per session is NULL only when no event in the session was logged in.
--- solution
WITH flagged AS (
  SELECT anonymous_id, event_id, event_time, event_type, customer_id,
         CASE
           WHEN (julianday(event_time)
                 - julianday(LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id))
                ) * 24 * 60 <= 30 THEN 0
           ELSE 1
         END AS is_new_session
  FROM web_events
),
numbered AS (
  SELECT *, SUM(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS session_number
  FROM flagged
),
sessions AS (
  SELECT anonymous_id, session_number,
         CASE WHEN MAX(customer_id) IS NULL THEN 'Anonymous' ELSE 'Logged in' END AS login_state,
         MAX(event_type = 'purchase') AS purchased
  FROM numbered
  GROUP BY anonymous_id, session_number
)
SELECT login_state,
       COUNT(*) AS sessions,
       SUM(purchased) AS purchases,
       ROUND(100.0 * SUM(purchased) / COUNT(*), 2) AS conversion_pct
FROM sessions
GROUP BY login_state;
--- explain
Logged-in and anonymous sessions convert at almost the same rate, so forcing a login before checkout would add
friction without an obvious payoff. Guest checkout is not the issue.
```

## Findings to write up

1. **Traffic and sessions.** 2,320 visitors generated 7,315 events in 2,819 sessions (1.22 sessions per visitor).
   Sessions are short: 2.59 events and about 5.7 minutes on average. Monthly volume was flat (976, 920 and 923
   sessions in September, October and November).
2. **Overall funnel.** All 2,819 sessions viewed a product; 882 (31.3%) added to cart, 493 (55.9% of carts) reached
   checkout and 302 (61.3% of checkouts) purchased. Session conversion is 10.7%.
3. **Mobile checkout is the leak.** Mobile has 61% of sessions (1,721) but converts at 8.5%, against 15.0% on
   desktop and 10.7% on tablet. The gap is concentrated at the last step: checkout to purchase is 53.5% on mobile
   versus 72.4% on desktop, while cart to checkout is similar (55.3% versus 56.4%). If mobile matched desktop at
   that one step, the 273 mobile checkouts would yield about 198 purchases instead of 146, roughly 52 extra
   purchases (+17% overall) over three months.
4. **Traffic quality is not the problem.** Conversion by source ranges only from 10.19% (direct) to 12.94%
   (affiliate); google brings the most sessions (806) at 11.04%.
5. **Abandonment.** 580 of 882 cart sessions (65.8%) ended without a purchase; mobile abandons 70.4% of carts against
   59.1% on desktop.
6. **Buyers decide fast.** Purchases happen on average 14.5 minutes into the session (range about 3 to 24 minutes),
   and 293 of the 300 buyers (97.7%) bought within a day of their first visit, so a failed checkout is rarely
   recovered later.
7. **Login status does not matter.** Logged-in sessions convert at 10.56% and anonymous sessions at 11.06%.
8. **Recommendation.** Spend the next sprint on the mobile payment step (form length, payment options, error
   messages, page speed), and instrument it with step-level events (payment method selected, payment submitted,
   payment error) so the next analysis can pinpoint the exact failure.

## Portfolio README template

```text
# E-commerce conversion funnel analysis (SQL)

## Business question
Website traffic was steady from September to November 2025 but online orders lagged.
Where in the funnel do visitors drop off, and is it a device or a traffic-source problem?

## Data
Brightcart clickstream (web_events): 7,315 events from 2,320 visitors, no session id.

## Approach
- Built sessions from raw events with the 30-minute inactivity rule (LAG + running SUM)
- Collapsed events to one row per session with step flags
- Funnel step counts and step-to-step conversion; split by device, source and login state
- Cart abandonment, time from session start to purchase, days from first visit to purchase

## Key findings
- 2,819 sessions; 10.7% convert. Biggest volume loss: product view to cart (31.3% add to cart)
- Mobile converts at 8.5% vs 15.0% on desktop; the gap sits at checkout to purchase (53.5% vs 72.4%)
- Traffic sources convert within 10-13%: traffic quality is not the issue
- 97.7% of buyers buy within a day of first visiting, so failed checkouts are rarely recovered

## Recommendation
Fix the mobile payment step first; matching desktop's checkout completion would add about
52 purchases (+17%) per quarter. Add payment-step events to measure the fix.

## Files
- sessionize.sql: reusable sessionization CTE
- funnel.sql: one section per analysis task
```
