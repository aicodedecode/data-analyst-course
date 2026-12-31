---
title: Sessionization
minutes: 35
job: Raw clickstream rarely comes with a trustworthy session id, so analysts rebuild sessions in SQL before they can report session length, pages per session or session conversion.
objectives:
  - Calculate the gap between consecutive events per visitor with LAG
  - Flag the start of a new session with a 30-minute inactivity rule
  - Assign session ids with a running SUM of the new-session flag
  - Aggregate events into sessions and report duration, events per session and session conversion
review: Sessionize by flagging an event as a new session when there is no previous event or the gap exceeds 30 minutes, then take a running SUM of that flag per visitor to number the sessions.
---

The growth team asks: "How long is a typical visit to the site, how many pages do people look at per visit, and
what share of visits end in a purchase?" `web_events` has no session column. Every event has a visitor
(`anonymous_id`) and a timestamp, so you have to decide where one visit ends and the next begins. That is
**sessionization**, and it is a classic SQL interview problem because it combines `LAG`, `CASE` and a running total.

## The rule: 30 minutes of inactivity

A session is a run of events by the same visitor with no gap longer than 30 minutes between consecutive events.
When a visitor is inactive for more than 30 minutes, the next event starts a new session. Thirty minutes is the
default session timeout in Google Analytics, which is why most teams use it, but it is a business choice: state
it in your report.

Look at one visitor's events first:

```sql One visitor's clickstream
SELECT event_id, event_time, event_type, page
FROM web_events
WHERE anonymous_id = 'a85416'
ORDER BY event_time;
```

Two runs of five events are visible by eye: one in the evening of 11 October, one in the early morning of
12 October. The SQL below finds such runs for every visitor.

## Step 1: the gap to the previous event

`LAG(event_time)` partitioned by visitor returns the previous event's time. `unixepoch()` converts a timestamp to
seconds since 1970, so subtracting two of them gives the gap in seconds.

```sql Gap since the previous event, in minutes
SELECT anonymous_id,
       event_time,
       event_type,
       LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS prev_time,
       ROUND((unixepoch(event_time)
              - unixepoch(LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id))) / 60.0, 1)
         AS gap_minutes
FROM web_events
WHERE anonymous_id IN ('a85416', 'a31685')
ORDER BY anonymous_id, event_time;
```

The first event of each visitor has no previous event, so `prev_time` and `gap_minutes` are `NULL`. The jump of
several hours in the middle of `a85416`'s events is where a new session begins.

> [!mistake] Forgetting PARTITION BY in LAG
> `LAG(event_time) OVER (ORDER BY event_time)` compares each event with the previous event of **any** visitor. Busy
> sites then have tiny gaps everywhere and almost no sessions break. The gap must be measured within one visitor:
> `PARTITION BY anonymous_id`. Add `event_id` to the `ORDER BY` as a tie-breaker so two events in the same second
> keep a fixed order.

## Step 2: flag the start of each session

An event starts a new session when it is the visitor's first event or when the gap exceeds 30 minutes
(1,800 seconds).

```sql New-session flag
WITH gaps AS (
  SELECT anonymous_id, event_id, event_time, event_type,
         LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS prev_time
  FROM web_events
)
SELECT anonymous_id, event_time, event_type,
       CASE WHEN prev_time IS NULL
              OR unixepoch(event_time) - unixepoch(prev_time) > 1800
            THEN 1 ELSE 0 END AS is_new_session
FROM gaps
WHERE anonymous_id = 'a85416'
ORDER BY event_time;
```

Exactly two rows have `is_new_session = 1`: the first event and the first event after the overnight gap. Using
`> 1800` means a gap of exactly 30 minutes stays in the same session; pick one convention and keep it.

## Step 3: a running SUM turns flags into session numbers

Here is the trick. A running total of the flag, per visitor, increases by 1 at every session start and stays flat
inside a session. That running total *is* the session number.

```sql Session number per event
WITH gaps AS (
  SELECT anonymous_id, event_id, event_time, event_type,
         LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS prev_time
  FROM web_events
),
flagged AS (
  SELECT *,
         CASE WHEN prev_time IS NULL
                OR unixepoch(event_time) - unixepoch(prev_time) > 1800
              THEN 1 ELSE 0 END AS is_new_session
  FROM gaps
)
SELECT anonymous_id, event_time, event_type, is_new_session,
       SUM(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id
                                 ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS session_number
FROM flagged
WHERE anonymous_id = 'a85416'
ORDER BY event_time;
```

The first five events get session 1 and the next five get session 2. A globally unique session id is the visitor
plus the number, for example `anonymous_id || '-' || session_number` (`a85416-2`). The explicit `ROWS` frame makes
the running total move one row at a time even if two events share a timestamp.

> [!note] You cannot nest window functions
> `SUM(CASE WHEN LAG(...) ... END) OVER (...)` is not allowed in SQLite, PostgreSQL, SQL Server or MySQL. Compute
> the LAG in one CTE, the flag from it, and the running SUM in the next step, as above.

## Step 4: one row per session

With a session id on every event, a `GROUP BY` produces session-level facts: start, end, duration, number of
events, and whether the session included a purchase.

```sql Sessions with duration, events and purchase flag
WITH gaps AS (
  SELECT anonymous_id, event_id, event_time, event_type, device,
         LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS prev_time
  FROM web_events
),
flagged AS (
  SELECT *,
         CASE WHEN prev_time IS NULL
                OR unixepoch(event_time) - unixepoch(prev_time) > 1800
              THEN 1 ELSE 0 END AS is_new_session
  FROM gaps
),
numbered AS (
  SELECT *,
         SUM(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id
                                   ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS session_number
  FROM flagged
)
SELECT anonymous_id || '-' || session_number AS session_id,
       MIN(event_time) AS session_start,
       MAX(event_time) AS session_end,
       ROUND((unixepoch(MAX(event_time)) - unixepoch(MIN(event_time))) / 60.0, 1) AS duration_minutes,
       COUNT(*) AS events,
       MAX(CASE WHEN event_type = 'purchase' THEN 1 ELSE 0 END) AS has_purchase
FROM numbered
GROUP BY anonymous_id, session_number
ORDER BY session_start
LIMIT 15;
```

Duration is the time from first to last event, so a single-event session has a duration of 0, even though the
person probably spent some time on the page. Analytics tools have the same blind spot. Report the share of
single-event sessions (bounces) alongside average duration so readers know how much of the average is zeros.
Brightcart's tracking always logs a page view followed by a product view, so every session here has at least two
events, but most real sites have many single-event sessions.

## Summary metrics

Wrap the session query in one more CTE and aggregate it:

```sql Overall session metrics
WITH gaps AS (
  SELECT anonymous_id, event_id, event_time, event_type,
         LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS prev_time
  FROM web_events
),
flagged AS (
  SELECT *,
         CASE WHEN prev_time IS NULL
                OR unixepoch(event_time) - unixepoch(prev_time) > 1800
              THEN 1 ELSE 0 END AS is_new_session
  FROM gaps
),
numbered AS (
  SELECT *,
         SUM(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id
                                   ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS session_number
  FROM flagged
),
sessions AS (
  SELECT anonymous_id, session_number,
         (unixepoch(MAX(event_time)) - unixepoch(MIN(event_time))) / 60.0 AS duration_minutes,
         COUNT(*) AS events,
         MAX(CASE WHEN event_type = 'purchase' THEN 1 ELSE 0 END) AS has_purchase
  FROM numbered
  GROUP BY anonymous_id, session_number
)
SELECT COUNT(*) AS sessions,
       COUNT(DISTINCT anonymous_id) AS visitors,
       ROUND(AVG(events), 2) AS avg_events_per_session,
       ROUND(AVG(duration_minutes), 1) AS avg_duration_minutes,
       ROUND(100.0 * AVG(has_purchase), 1) AS session_conversion_pct
FROM sessions;
```

2,320 visitors produced 2,819 sessions, about 2.6 events per session, and roughly 10.7% of sessions include a
purchase. Session conversion is lower than visitor conversion (12.9% in the [funnels lesson](05-funnels.html))
because some visitors need more than one visit to buy.

> [!tip] Test the threshold
> Rerun with 15 and 60 minutes. If the session count barely changes, sessions are well separated in the data and
> the choice does not drive your conclusions. In this dataset no gap between consecutive events falls between about
> 7 and 49 minutes, so any timeout in that range gives the same 2,819 sessions. Real clickstream is rarely this
> tidy.

> [!dialect] Timestamp differences in other databases
> Only the gap calculation changes. Avoid `DATEDIFF(minute, ...)` in SQL Server for this: it counts minute
> boundaries crossed, so 10:00:59 to 10:01:00 is "1 minute". Compare seconds instead.

```postgres
CASE WHEN prev_time IS NULL
       OR event_time - prev_time > INTERVAL '30 minutes'
     THEN 1 ELSE 0 END AS is_new_session
```

```tsql
CASE WHEN prev_time IS NULL
       OR DATEDIFF(second, prev_time, event_time) > 1800
     THEN 1 ELSE 0 END AS is_new_session
```

```mysql
CASE WHEN prev_time IS NULL
       OR TIMESTAMPDIFF(SECOND, prev_time, event_time) > 1800
     THEN 1 ELSE 0 END AS is_new_session
```

## Practice

```exercise
title: Sessions per month
ordered: true
Sessionize `web_events` with the 30-minute rule (a new session starts at a visitor's first event or after a gap of
more than 1,800 seconds). Count sessions by the month of their **first event**. Return `session_month` (text,
`YYYY-MM`) and `sessions`. One row per month, sorted by `session_month`.
--- hint
Because each session starts with a flagged event, you can count `is_new_session = 1` rows by month without
building session ids at all.
--- starter
SELECT strftime('%Y-%m', event_time) AS session_month,
       COUNT(DISTINCT anonymous_id) AS sessions
FROM web_events
GROUP BY session_month
ORDER BY session_month;
--- solution
WITH gaps AS (
  SELECT anonymous_id, event_id, event_time,
         LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS prev_time
  FROM web_events
)
SELECT strftime('%Y-%m', event_time) AS session_month,
       COUNT(*) AS sessions
FROM gaps
WHERE prev_time IS NULL
   OR unixepoch(event_time) - unixepoch(prev_time) > 1800
GROUP BY session_month
ORDER BY session_month;
--- explain
Every session has exactly one starting event, so counting session starts counts sessions. The WHERE runs after
the window function inside the CTE has already computed `prev_time`, which is why the filter is in the outer query.
```

```exercise
title: Distribution of events per session
ordered: true
Sessionize `web_events` with the 30-minute rule and count how many sessions had each number of events. Return
`events` (events in the session) and `sessions` (number of sessions with that many events). One row per event
count, sorted by `events`.
--- hint
Build gaps, flags and the running SUM, group by `anonymous_id, session_number` to get events per session, then
group that result by its event count.
--- solution
WITH gaps AS (
  SELECT anonymous_id, event_id, event_time,
         LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS prev_time
  FROM web_events
),
flagged AS (
  SELECT *,
         CASE WHEN prev_time IS NULL
                OR unixepoch(event_time) - unixepoch(prev_time) > 1800
              THEN 1 ELSE 0 END AS is_new_session
  FROM gaps
),
numbered AS (
  SELECT *,
         SUM(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id
                                   ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS session_number
  FROM flagged
),
sessions AS (
  SELECT anonymous_id, session_number, COUNT(*) AS events
  FROM numbered
  GROUP BY anonymous_id, session_number
)
SELECT events,
       COUNT(*) AS sessions
FROM sessions
GROUP BY events
ORDER BY events;
--- explain
Aggregating twice (events into sessions, then sessions into a distribution) is common in clickstream work.
Two-event sessions (a page view and a product view, then leaving) are by far the largest group, which explains
why the average duration is short.
```

```exercise
title: Session quality by device
ordered: true
Sessionize `web_events` with the 30-minute rule. Give each session the `device` of its **first event**. For each
device return `device`, `sessions`, `avg_events` (average events per session, rounded to 2 decimals),
`avg_duration_minutes` (average of last event time minus first event time, in minutes, rounded to 1 decimal) and
`purchase_session_pct` (share of sessions containing a `purchase` event, in percent, rounded to 1 decimal). One row
per device, sorted by `device`.
--- hint
Carry `device` through the CTEs. In the session-level CTE, take the device from the row where `is_new_session = 1`,
for example `MAX(CASE WHEN is_new_session = 1 THEN device END)`.
--- solution
WITH gaps AS (
  SELECT anonymous_id, event_id, event_time, event_type, device,
         LAG(event_time) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id) AS prev_time
  FROM web_events
),
flagged AS (
  SELECT *,
         CASE WHEN prev_time IS NULL
                OR unixepoch(event_time) - unixepoch(prev_time) > 1800
              THEN 1 ELSE 0 END AS is_new_session
  FROM gaps
),
numbered AS (
  SELECT *,
         SUM(is_new_session) OVER (PARTITION BY anonymous_id ORDER BY event_time, event_id
                                   ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS session_number
  FROM flagged
),
sessions AS (
  SELECT anonymous_id, session_number,
         MAX(CASE WHEN is_new_session = 1 THEN device END) AS device,
         COUNT(*) AS events,
         (unixepoch(MAX(event_time)) - unixepoch(MIN(event_time))) / 60.0 AS duration_minutes,
         MAX(CASE WHEN event_type = 'purchase' THEN 1 ELSE 0 END) AS has_purchase
  FROM numbered
  GROUP BY anonymous_id, session_number
)
SELECT device,
       COUNT(*) AS sessions,
       ROUND(AVG(events), 2) AS avg_events,
       ROUND(AVG(duration_minutes), 1) AS avg_duration_minutes,
       ROUND(100.0 * AVG(has_purchase), 1) AS purchase_session_pct
FROM sessions
GROUP BY device
ORDER BY device;
--- explain
Each session has exactly one row with `is_new_session = 1`, so the MAX(CASE ...) picks that row's device. Desktop
sessions are longer and convert more often than mobile sessions, consistent with the visitor-level funnel.
```

## Check your understanding

```check
Flags per event for one visitor are `1, 0, 0, 1, 0, 1`. What does the running SUM of the flag produce?
- [ ] 1, 0, 0, 1, 0, 1
- [x] 1, 1, 1, 2, 2, 3
- [ ] 1, 2, 3, 4, 5, 6
- [ ] 3, 3, 3, 3, 3, 3
> The running total increases at each 1 and stays flat at each 0, so events in the same session share a number. The last option is the total, not a running total.
```

```check
Why is LAG computed in a CTE before the running SUM instead of in one expression?
- [ ] CTEs make window functions faster
- [x] Window functions cannot be nested, so the LAG result must exist as a column before SUM() OVER can use it
- [ ] SUM() OVER cannot use PARTITION BY
- [ ] LAG only works inside a CTE
> `SUM(CASE WHEN LAG(...) ...) OVER (...)` is rejected by every major database. Computing LAG first and the running SUM in the next step is the standard pattern.
```

```check
A session has a single page_view event. What duration does "last event time minus first event time" give it?
- [ ] NULL
- [ ] 30 minutes, the session timeout
- [x] 0 minutes, even though the visitor probably spent some time on the page
- [ ] The time until the visitor's next session
> With one event, first and last are the same timestamp. That is why single-event sessions should be reported separately rather than averaged in silently.
```

## Key takeaways

- A session is a run of one visitor's events with no gap longer than the timeout (30 minutes by convention).
- LAG per visitor gives the gap; a CASE turns it into a new-session flag; a running SUM of the flag numbers the
  sessions.
- Group by visitor and session number for duration, events per session and session conversion.
- Measure gaps in seconds, break timestamp ties with an id, and state the timeout you used.
