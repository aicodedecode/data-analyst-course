---
title: Grain, and why it matters
minutes: 35
job: Most wrong numbers in reports come from mixing tables at different levels of detail, so stating and checking the grain of every table you use is a habit that protects your credibility.
objectives:
  - Declare the grain of a table and verify it with a uniqueness check
  - Explain how joining tables at different grains causes double counting, and fix it by aggregating first
  - Distinguish transaction, periodic snapshot and accumulating snapshot fact tables
  - Identify additive and semi-additive measures
review: The grain is what one row represents; before joining or summing, bring every table to the same grain (aggregate the finer one first), and never sum a snapshot measure across time.
---

Finance asks for "budget vs actual product revenue for 2025". You join `budgets` to `gl_transactions` on month,
account and cost center, sum both columns, and report a budget of about 51 crore against actuals of about 15 crore.
The real 2025 budget is about 15 crore. The data is fine; the query mixed two **grains**. This lesson is about the
single most important sentence in any data model: what does one row mean?

## Declaring the grain

The **grain** of a table is a precise statement of what one row represents:

| Table | Grain |
|---|---|
| `orders` | one row per order |
| `order_items` | one row per order line (an order and a product) |
| `gl_transactions` | one row per general-ledger posting |
| `budgets` | one row per month, account and cost center |
| `app_logins` | one row per customer per day they opened the app |
| `salary_history` | one row per employee per salary change |

In dimensional modeling, declaring the grain comes **before** choosing dimensions or measures, because everything
else follows from it. A grain is verified by checking that the columns that express it are unique:

```sql Verify the grain of budgets
SELECT COUNT(*) AS total_rows,
       COUNT(*) - (SELECT COUNT(*) FROM (SELECT DISTINCT budget_month, account_id, cost_center FROM budgets))
         AS duplicate_rows
FROM budgets;
```

Zero duplicates: the declared grain holds. Run this kind of check on every table you are about to join; it takes
seconds and catches the most expensive mistakes.

## Mixing grains double counts

Here is the budget query from the introduction. `budgets` has one row per month, account and cost center;
`gl_transactions` has many postings for each of those combinations.

```sql Budget vs actual at mixed grains (inflated budget)
SELECT ROUND(SUM(b.budget_amount), 2) AS budget,
       ROUND(SUM(t.amount), 2)        AS actual,
       COUNT(*)                       AS joined_rows
FROM budgets AS b
JOIN gl_transactions AS t
  ON t.account_id  = b.account_id
 AND t.cost_center = b.cost_center
 AND substr(t.txn_date, 1, 7) = b.budget_month
WHERE b.budget_month LIKE '2025-%'
  AND b.account_id = 4000;
```

There are 48 budget rows (12 months x 4 cost centers) but 161 joined rows: each budget row is repeated once per
matching transaction, so `SUM(b.budget_amount)` counts the same budget three or four times. The actuals happen to be
right only because transactions are the finer grain.

The fix is to bring the finer table up to the coarser grain **before** the join:

```sql Budget vs actual at the same grain
WITH actuals AS (
  SELECT substr(txn_date, 1, 7) AS budget_month,
         account_id,
         cost_center,
         SUM(amount) AS actual
  FROM gl_transactions
  GROUP BY substr(txn_date, 1, 7), account_id, cost_center
)
SELECT ROUND(SUM(b.budget_amount), 2) AS budget,
       ROUND(SUM(a.actual), 2)        AS actual,
       ROUND(100.0 * (SUM(a.actual) - SUM(b.budget_amount)) / SUM(b.budget_amount), 1) AS variance_pct,
       COUNT(*)                       AS joined_rows
FROM budgets AS b
LEFT JOIN actuals AS a
  ON a.budget_month = b.budget_month
 AND a.account_id   = b.account_id
 AND a.cost_center  = b.cost_center
WHERE b.budget_month LIKE '2025-%'
  AND b.account_id = 4000;
```

Now both sides have one row per month, account and cost center, the join is one-to-one, and 48 rows come back. The
budget is about 14.95 crore and actuals about 15.05 crore, roughly 0.7% above budget.

> [!mistake] Summing a coarse-grain column after joining to a finer grain
> Any column from the coarser table (a monthly budget, an order total, a customer's credit limit) is repeated once
> per matching row of the finer table. Summing it double counts. Before joining, ask "what is one row on each side?"
> If the grains differ, aggregate the finer side to the coarser grain in a CTE, then join.

The same trap appears inside one table when someone stores an order-level value on every order line:

```sql An order-level value stored at line grain
CREATE TABLE lines_with_order_total AS
SELECT oi.order_item_id,
       oi.order_id,
       oi.quantity * oi.unit_price * (1 - oi.discount) AS line_revenue,
       SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) OVER (PARTITION BY oi.order_id) AS order_total
FROM order_items AS oi;

SELECT ROUND(SUM(line_revenue), 2) AS correct_total,
       ROUND(SUM(order_total), 2)  AS inflated_total
FROM lines_with_order_total;
```

`order_total` describes the order, not the line, so every multi-line order contributes it two, three or four times.
A table should hold measures at its own grain only.

## Three types of fact table

Kimball's dimensional modeling names three common fact table types, distinguished by their grain.

| Type | One row per | Brightcart example | Rows change? |
|---|---|---|---|
| Transaction | event | order line, web event, GL posting | No, insert only |
| Periodic snapshot | entity per period | each plan's active members per month | No, a new set each period |
| Accumulating snapshot | process instance, with milestones | each order with order, ship and return dates | Yes, updated as milestones happen |

**Transaction facts** record events as they happen, like `order_items`. They are the most detailed and the most
common.

A **periodic snapshot** measures state at regular intervals. Subscriptions are easier to analyze as "active
members per plan at the start of each month" than as start and end dates:

```sql Build a monthly periodic snapshot of memberships
CREATE TABLE fact_membership_monthly AS
WITH RECURSIVE months(month_start) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
)
SELECT m.month_start,
       s.plan,
       COUNT(*)           AS active_members,
       SUM(s.monthly_fee) AS mrr
FROM months AS m
JOIN subscriptions AS s
  ON s.start_date <= m.month_start
 AND (s.end_date IS NULL OR s.end_date >= m.month_start)
GROUP BY m.month_start, s.plan;

SELECT month_start, plan, active_members, mrr
FROM fact_membership_monthly
WHERE month_start IN ('2025-01-01', '2025-12-01')
ORDER BY month_start, plan;
```

The grain is one row per month per plan. An **accumulating snapshot** has one row per process instance (here, per
order) with a column for each milestone date, filled in as the order moves along:

```sql Build an accumulating snapshot of order fulfillment
CREATE TABLE fact_order_fulfillment AS
SELECT o.order_id,
       date(o.order_date) AS ordered_on,
       o.ship_date        AS shipped_on,
       (SELECT MIN(r.return_date)
        FROM order_items AS oi
        JOIN returns AS r ON r.order_item_id = oi.order_item_id
        WHERE oi.order_id = o.order_id) AS first_return_on,
       CAST(julianday(o.ship_date) - julianday(date(o.order_date)) AS INTEGER) AS days_to_ship,
       o.status
FROM orders AS o;

SELECT status,
       COUNT(*) AS orders,
       COUNT(shipped_on) AS shipped,
       ROUND(AVG(days_to_ship), 1) AS avg_days_to_ship,
       COUNT(first_return_on) AS with_return
FROM fact_order_fulfillment
GROUP BY status
ORDER BY orders DESC;
```

Cancelled and processing orders have no ship date yet, so their milestone columns are NULL and `AVG` ignores
them. In a warehouse this row would be updated when the order ships or a return arrives. 18 of the 106 orders with
status `Returned` have no row in `returns`, a data-quality question worth raising.

## Additive and semi-additive measures

Grain also decides how a measure may be summed.

- **Additive** measures can be summed across every dimension: revenue, quantity, cost. They live in transaction
  facts.
- **Semi-additive** measures can be summed across some dimensions but not across time: active members, account
  balances, stock on hand. They live in snapshots.
- **Non-additive** measures cannot be summed at all: ratios and percentages such as margin %. Recompute them from
  additive parts (`SUM(profit) / SUM(revenue)`).

```sql Summing a snapshot across time is meaningless
WITH RECURSIVE months(month_start) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
),
snap AS (
  SELECT m.month_start, COUNT(*) AS active_members
  FROM months AS m
  JOIN subscriptions AS s
    ON s.start_date <= m.month_start
   AND (s.end_date IS NULL OR s.end_date >= m.month_start)
  GROUP BY m.month_start
)
SELECT SUM(active_members)            AS summed_over_months,
       ROUND(AVG(active_members), 1)  AS average_members,
       (SELECT active_members FROM snap WHERE month_start = '2025-12-01') AS members_at_last_snapshot
FROM snap;
```

Summing twelve monthly counts gives over 1,000 "members", though Brightcart never had more than about 110 at once.
For a year figure, report the average or the closing value. Across plans within one month, summing is fine.

> [!dialect] Semi-additive measures in Power BI
> Power BI sums by default. For a snapshot measure, write a DAX measure that takes the last date in the filter
> context, so a yearly total shows the closing value.

```dax
Active members :=
CALCULATE (
    SUM ( fact_membership_monthly[active_members] ),
    LASTDATE ( dim_date[full_date] )
)
```

## Practice

```exercise
title: Monthly budget vs actual for one cost center
ordered: true
For account **4000** (Product Revenue) and cost center **Online**, compare budget with actuals for each month of
**2025**. Return `budget_month`, `budget`, `actual` (sum of `gl_transactions.amount`, rounded to 2 decimals) and
`variance` (actual minus budget, rounded to 2 decimals). One row per month, sorted by `budget_month`.
--- hint
Aggregate `gl_transactions` to month, account and cost center in a CTE using `substr(txn_date, 1, 7)`, then LEFT JOIN
it to `budgets` on all three columns.
--- starter
SELECT b.budget_month, b.budget_amount AS budget, SUM(t.amount) AS actual
FROM budgets AS b
JOIN gl_transactions AS t
  ON t.account_id = b.account_id AND t.cost_center = b.cost_center
 AND substr(t.txn_date, 1, 7) = b.budget_month
WHERE b.account_id = 4000 AND b.cost_center = 'Online' AND b.budget_month LIKE '2025-%'
GROUP BY b.budget_month;
--- solution
WITH actuals AS (
  SELECT substr(txn_date, 1, 7) AS budget_month, account_id, cost_center,
         SUM(amount) AS actual
  FROM gl_transactions
  GROUP BY substr(txn_date, 1, 7), account_id, cost_center
)
SELECT b.budget_month,
       b.budget_amount AS budget,
       ROUND(a.actual, 2) AS actual,
       ROUND(a.actual - b.budget_amount, 2) AS variance
FROM budgets AS b
LEFT JOIN actuals AS a
  ON a.budget_month = b.budget_month
 AND a.account_id   = b.account_id
 AND a.cost_center  = b.cost_center
WHERE b.account_id = 4000
  AND b.cost_center = 'Online'
  AND b.budget_month LIKE '2025-%'
ORDER BY b.budget_month;
--- explain
The starter joins at mixed grains. It shows the right budget only because it never sums the budget column, its
actuals are unrounded and it has no variance. Aggregating the postings to the budget's grain first makes every
later SUM safe.
```

```exercise
title: Orders and revenue without an order-level trap
ordered: true
For each `channel`, return `orders` (distinct non-cancelled orders), `revenue` (sum of line revenue
`quantity * unit_price * (1 - discount)`, rounded to 2 decimals) and `avg_order_value` (revenue divided by orders,
rounded to 2 decimals). One row per channel, sorted by `channel`.
--- hint
After joining `orders` to `order_items`, the grain is the order line, so count orders with `COUNT(DISTINCT
o.order_id)` and compute the average from the two totals rather than with AVG over lines.
--- starter
SELECT o.channel,
       COUNT(*) AS orders,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue,
       ROUND(AVG(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS avg_order_value
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY o.channel
ORDER BY o.channel;
--- solution
SELECT o.channel,
       COUNT(DISTINCT o.order_id) AS orders,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS revenue,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)) / COUNT(DISTINCT o.order_id), 2) AS avg_order_value
FROM orders AS o
JOIN order_items AS oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'
GROUP BY o.channel
ORDER BY o.channel;
--- explain
The starter counts lines as orders and averages line values, which is average line value, not average order value.
Knowing the grain after a join (order line) tells you which counts need DISTINCT.
```

```exercise
title: Closing and average membership by plan
ordered: true
Build a monthly snapshot of active subscriptions per plan for 2025 (active on the first day of each month:
`start_date` on or before the month start and `end_date` NULL or on or after it). For each plan, return `plan`,
`avg_active_members` (average of the 12 monthly counts, rounded to 1 decimal) and `closing_members` (the count on
1 December 2025). One row per plan, sorted by `plan`.
--- hint
Create the snapshot in a CTE grouped by month and plan, then aggregate it by plan with `AVG(active_members)` and
`SUM(CASE WHEN month_start = '2025-12-01' THEN active_members END)`.
--- solution
WITH RECURSIVE months(month_start) AS (
  SELECT '2025-01-01'
  UNION ALL
  SELECT date(month_start, '+1 month') FROM months WHERE month_start < '2025-12-01'
),
snap AS (
  SELECT m.month_start, s.plan, COUNT(*) AS active_members
  FROM months AS m
  JOIN subscriptions AS s
    ON s.start_date <= m.month_start
   AND (s.end_date IS NULL OR s.end_date >= m.month_start)
  GROUP BY m.month_start, s.plan
)
SELECT plan,
       ROUND(AVG(active_members), 1) AS avg_active_members,
       SUM(CASE WHEN month_start = '2025-12-01' THEN active_members END) AS closing_members
FROM snap
GROUP BY plan
ORDER BY plan;
--- explain
Active members is semi-additive: summing it over months is meaningless, but the average and the closing value are
both valid yearly figures. Each plan has members in every month here, so AVG divides by 12; with gaps you would
build a full month x plan grid first.
```

## Check your understanding

```check
What is the grain of a table?
- [ ] The number of rows it has
- [ ] Its primary key data type
- [x] A precise statement of what one row represents, such as "one row per order line"
- [ ] The most detailed date column it contains
> Grain is the meaning of a row. It decides which joins are safe, which counts need DISTINCT, and which measures can be summed.
```

```check
`budgets` is one row per month, account and cost center; `gl_transactions` is one row per posting. You join them and `SUM(budget_amount)`. What happens?
- [ ] The budget is correct because the join keys match
- [x] Each budget row repeats once per matching posting, so the budget is overstated
- [ ] The actuals are overstated, but the budget is correct
- [ ] The database rejects joins between tables at different grains
> The coarser table's values are duplicated by the finer table's rows. Aggregate the postings to month, account and cost center first, then join one-to-one.
```

```check
Which measure is semi-additive?
- [ ] Revenue from order lines
- [ ] Quantity sold
- [x] Active subscriptions at the start of each month
- [ ] Refund amount on returns
> Snapshot counts and balances add up across plans or regions within one period, but not across periods. Revenue, quantity and refunds are fully additive.
```

## Key takeaways

- Declare the grain of every table and verify it with a uniqueness check.
- Never sum a coarser table's column after joining it to a finer table; aggregate to a common grain first.
- Transaction facts record events, periodic snapshots record state each period, accumulating snapshots track one
  process through its milestones.
- Additive measures sum everywhere, semi-additive ones not across time, non-additive ones never.
