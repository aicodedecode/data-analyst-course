---
title: Distinct counts, ratios and percentages
minutes: 35
job: Conversion rates, cancellation rates, share of revenue and "unique customers" are the numbers stakeholders quote in meetings, so getting their denominators and division right is part of being trusted.
objectives:
  - Count unique entities per group, including conditional distinct counts
  - Explain why distinct counts per group cannot be added up
  - Compute rates and percentages without integer division or divide-by-zero errors
  - Calculate each group's share of the total with a subquery or a window function
review: Multiply by 1.0 before dividing, guard denominators with NULLIF, and never add up distinct counts across groups.
---

The growth team asks: "What share of website visitors made a purchase, by device?" That question has three parts:
count **unique** visitors (not events), count unique visitors who purchased, and divide one by the other without
SQL quietly rounding the answer to zero. This lesson covers all three, and then the related question every
report needs: "What share of the total does each group make up?"

## COUNT(DISTINCT ...) per group

`COUNT(DISTINCT col)` counts different values inside each group. Orders and customers per year are different
measures:

```sql Orders and unique customers per year
SELECT strftime('%Y', order_date)  AS order_year,
       COUNT(*)                    AS orders,
       COUNT(DISTINCT customer_id) AS customers
FROM orders
GROUP BY strftime('%Y', order_date)
ORDER BY order_year;
```

In 2025, 471 customers placed 1,692 orders. Which one you report depends on the question: "how busy were we" is
orders; "how many people bought" is customers.

## Distinct counts do not add up

The three yearly customer counts sum to 148 + 297 + 471 = 916. But Brightcart has only 534 different customers
who ever ordered:

```sql Unique customers over all years
SELECT COUNT(DISTINCT customer_id) AS customers_all_time
FROM orders;
```

A customer who ordered in 2023, 2024 and 2025 is counted once in each year, so three times in the sum. The same
applies to any grouping: unique visitors per device add up to more than total unique visitors, because some people
use both a phone and a laptop.

> [!mistake] Summing distinct counts
> Never get "total unique customers" by adding the per-month or per-region unique counts, in SQL or in a BI tool's
> total row. Compute the distinct count over the whole set in its own query. Plain counts and sums can be added
> across groups; distinct counts cannot.

## Conditional distinct counts

Combine `COUNT(DISTINCT ...)` with a `CASE` that returns the id only for matching rows. Other rows become NULL,
which `COUNT` ignores:

```sql Visitors and purchasers per device
SELECT device,
       COUNT(DISTINCT anonymous_id) AS visitors,
       COUNT(DISTINCT CASE WHEN event_type = 'purchase' THEN anonymous_id END) AS purchasers
FROM web_events
GROUP BY device;
```

`purchasers` counts each visitor once even if they bought twice. Writing `SUM(CASE WHEN event_type = 'purchase'
THEN 1 ELSE 0 END)` would count purchase **events** instead, which is a different metric. Know which one the
stakeholder asked for.

> [!dialect] Distinct over several columns
> MySQL accepts `COUNT(DISTINCT customer_id, channel)`. SQLite, PostgreSQL and SQL Server do not. PostgreSQL
> accepts a row value, `COUNT(DISTINCT (customer_id, channel))`. The portable approach is to count the rows of a
> `SELECT DISTINCT customer_id, channel` subquery, which you will learn in the subqueries module.

## Ratios: watch the integer division

A rate is one count divided by another. Both counts are integers, and in SQLite, PostgreSQL and SQL Server an
integer divided by an integer is an integer, truncated toward zero:

```sql A rate that comes out as 0
SELECT channel,
       COUNT(*)                                     AS orders,
       COUNT(discount_code)                         AS with_code,
       COUNT(discount_code) / COUNT(*)              AS rate_wrong,
       1.0 * COUNT(discount_code) / COUNT(*)        AS rate_right,
       ROUND(100.0 * COUNT(discount_code) / COUNT(*), 1) AS pct_with_code
FROM orders
GROUP BY channel;
```

`rate_wrong` is 0 in every row: 80 / 456 truncates to 0. Multiplying by `1.0` (or `100.0` for a percentage)
**before** dividing turns the arithmetic decimal. Order matters: `100.0 * a / b` is decimal, but `100 * (a / b)`
divides integers first and returns 0.

> [!dialect] Division in other databases
> PostgreSQL and SQL Server truncate `integer / integer` like SQLite, so `1.0 *` or a cast is needed
> (`CAST(a AS DECIMAL(12, 4)) / b`, or `a::numeric / b` in PostgreSQL). MySQL's `/` always returns a decimal
> (`80 / 456` is `0.1754`), and its `DIV` operator does integer division. Write `1.0 *` anyway: it is harmless in
> MySQL and makes the query portable.

A neat shortcut for rates: the average of a 1/0 flag is the share of 1s.

```sql Cancellation rate per region
SELECT region,
       COUNT(*) AS orders,
       ROUND(100.0 * AVG(CASE WHEN status = 'Cancelled' THEN 1 ELSE 0 END), 2) AS cancel_pct
FROM orders
GROUP BY region
ORDER BY cancel_pct DESC;
```

`AVG` returns a decimal in SQLite, so this form avoids integer division (in SQL Server, write `THEN 1.0 ELSE 0`,
because there `AVG` of integers is an integer).

## Dividing by zero

If the denominator can be zero, the query needs a guard. SQLite returns NULL for `x / 0`; PostgreSQL and SQL Server
stop with a "division by zero" error, which can break a scheduled report at 6 a.m. `NULLIF(denominator, 0)` returns
NULL when the denominator is 0, and anything divided by NULL is NULL:

```sql Safe division
SELECT 10 / 0                AS sqlite_returns_null,
       1.0 * 10 / NULLIF(0, 0) AS guarded,
       1.0 * 10 / NULLIF(4, 0) AS normal_case;
```

Use `1.0 * numerator / NULLIF(denominator, 0)` as your default pattern for every rate. Wrap it in
`COALESCE(..., 0)` only if the business agrees that "no visitors" should display as a 0% rate rather than blank.

## Average of ratios vs ratio of totals

Per-device conversion rates are about 18.3%, 10.0% and 12.6%. Their simple average is 13.7%, but the overall rate
is 300 purchasers / 2,320 visitors = 12.9%. Mobile has the most visitors and the lowest rate, and a simple average
ignores that weight. For an overall rate, divide the totals; do not average the group rates.

## Share of total

"What share of customers is in each segment?" needs each group's count divided by the overall count. Inside a
`GROUP BY` query, `COUNT(*)` only sees its own group, so the total must come from somewhere else.

**Option 1: a scalar subquery.** A query in parentheses that returns one value can be used like a number:

```sql Share of customers per segment, with a subquery
SELECT segment,
       COUNT(*) AS customers,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM customers), 2) AS pct_of_customers
FROM customers
GROUP BY segment;
```

The subquery counts all 600 customers once. Its `WHERE` must match the outer query's `WHERE`, or the shares will not
add up to 100. You will learn subqueries properly in module 6.

**Option 2: a window function (preview).** `SUM(COUNT(*)) OVER ()` adds up the group counts across all result rows,
so the total always matches the outer filter automatically:

```sql Share of refunds per reason, with a window total
SELECT reason,
       ROUND(SUM(refund_amount), 2) AS refunds,
       ROUND(100.0 * SUM(refund_amount) / SUM(SUM(refund_amount)) OVER (), 1) AS pct_of_refunds
FROM returns
GROUP BY reason
ORDER BY refunds DESC;
```

The inner `SUM` is the group total; the outer `SUM(...) OVER ()` sums those group totals over the whole result.
Window functions get a full module later. For now, recognize the pattern: aggregate first, then `OVER ()` for the
grand total.

> [!tip] Check that shares add up
> Percentages rounded to one decimal can add up to 99.9 or 100.1. That is rounding, not a bug. A total of 80 or
> 120 is a bug, usually a subquery with a different filter from the main query.

## Practice

```exercise
title: Discount code usage by channel
ordered: false
Return one row per `channel` with: `channel`, `orders` (all orders), `orders_with_code` (orders whose
`discount_code` is not NULL) and `pct_with_code` (orders_with_code as a percentage of orders, rounded to 1 decimal).
--- hint
COUNT(discount_code) counts non-NULL codes. Multiply by 100.0 before dividing by COUNT(*).
--- starter
SELECT channel,
       COUNT(*)             AS orders,
       COUNT(discount_code) AS orders_with_code
FROM orders
GROUP BY channel
--- solution
SELECT channel,
       COUNT(*)             AS orders,
       COUNT(discount_code) AS orders_with_code,
       ROUND(100.0 * COUNT(discount_code) / COUNT(*), 1) AS pct_with_code
FROM orders
GROUP BY channel;
--- explain
Putting 100.0 first makes the division decimal; without it the integer division returns 0 for every channel.
```

```exercise
title: Visitor conversion by device
ordered: true
Using `web_events`, return one row per `device` with: `device`, `visitors` (distinct `anonymous_id`),
`purchasers` (distinct `anonymous_id` with at least one `purchase` event) and `conversion_pct` (purchasers as a
percentage of visitors, rounded to 2 decimals). Sort by `conversion_pct` descending.
--- hint
Use COUNT(DISTINCT CASE WHEN event_type = 'purchase' THEN anonymous_id END) for purchasers, and 100.0 * ... / ... for the percentage.
--- solution
SELECT device,
       COUNT(DISTINCT anonymous_id) AS visitors,
       COUNT(DISTINCT CASE WHEN event_type = 'purchase' THEN anonymous_id END) AS purchasers,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN event_type = 'purchase' THEN anonymous_id END)
             / COUNT(DISTINCT anonymous_id), 2) AS conversion_pct
FROM web_events
GROUP BY device
ORDER BY conversion_pct DESC;
--- explain
Both counts are distinct visitors, so the rate is "share of visitors who bought". Desktop converts best, mobile worst.
```

```exercise
title: Each department's share of active payroll
ordered: true
For active employees only (`termination_date IS NULL`), return one row per `department_id` with:
`department_id`, `payroll` (sum of `salary`) and `pct_of_payroll` (that department's payroll as a percentage of
the total active payroll, rounded to 2 decimals). Sort by `payroll` descending.
--- hint
Either divide by a subquery that sums salary for active employees, or use SUM(SUM(salary)) OVER (). The subquery needs the same WHERE.
--- solution
SELECT department_id,
       SUM(salary) AS payroll,
       ROUND(100.0 * SUM(salary) / SUM(SUM(salary)) OVER (), 2) AS pct_of_payroll
FROM employees
WHERE termination_date IS NULL
GROUP BY department_id
ORDER BY payroll DESC;
--- explain
The window total only sees rows that survived WHERE, so it is the active payroll. A subquery works too, as long as it repeats `WHERE termination_date IS NULL`.
```

## Check your understanding

```check
Monthly unique customers for January, February and March are 120, 130 and 110. What can you say about unique customers for the quarter?
- [ ] It is exactly 360
- [x] It is between 130 and 360, and needs its own COUNT(DISTINCT) over the quarter
- [ ] It is the average, 120
- [ ] It is at least 360
> Customers who bought in more than one month are counted in each month. The quarter's unique count is at least the largest month (130) and at most the sum (360). Only a distinct count over the whole quarter gives the exact number.
```

```check
`cancelled` and `orders` are integer counts, 211 and 2957. Which expression returns about 7.14 in SQLite, PostgreSQL and SQL Server?
- [ ] `100 * (cancelled / orders)`
- [ ] `cancelled / orders * 100`
- [x] `100.0 * cancelled / orders`
- [ ] `ROUND(cancelled / orders, 4) * 100`
> Only the third makes the arithmetic decimal before dividing. In the others, `cancelled / orders` is integer division and gives 0 first.
```

```check
Why use `NULLIF(visitors, 0)` in `1.0 * purchasers / NULLIF(visitors, 0)`?
- [ ] It turns NULL visitors into 0
- [x] It returns NULL instead of dividing by zero, which errors in PostgreSQL and SQL Server
- [ ] It rounds the result
- [ ] It removes groups with zero visitors from the result
> NULLIF(x, 0) is NULL when x is 0, and division by NULL gives NULL instead of an error. The row stays in the result with a NULL rate.
```

## Key takeaways

- `COUNT(DISTINCT ...)` counts entities; add a `CASE` to count entities that did something.
- Distinct counts per group never add up to the overall distinct count.
- Write rates as `1.0 * numerator / NULLIF(denominator, 0)`; put `100.0` first for percentages.
- For share of total, divide by a scalar subquery with the same filter, or by `SUM(...) OVER ()`.
