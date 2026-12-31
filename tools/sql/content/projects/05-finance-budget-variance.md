---
title: Finance budget variance review
summary: Brightcart's finance controller is closing the 2025 books and has to explain to the leadership team why the year ended where it did against budget. Working from the general ledger and the monthly budget, you will build a profit and loss statement by year and month, track gross margin, compare actuals to budget by account, month and cost center, follow the cumulative year-to-date gap, flag every line that overran its budget by more than 10%, and reconcile the whole result into a budget-to-actual bridge.
tables: [gl_accounts, gl_transactions, budgets]
skills: [conditional aggregation, CTEs, joins at a common grain, window functions, variance analysis]
level: Intermediate
---

## The brief

**Stakeholder:** Rahul Iyer, Financial Controller, preparing the year-end pack for the CFO.

**The question:** "We budgeted a 2025 operating loss of about 21 million and the ledger says we did better. I need
to explain why: which lines beat budget, which overran, when in the year the gap opened, and whether there is
anything the CFO should act on before we lock the 2026 budget."

**Deadline:** variance commentary for the year-end pack, due at the close meeting on Thursday.

**Definitions agreed with Finance** (use them in every task):

- In `gl_transactions`, revenue postings are positive and cost postings (COGS and expenses) are negative. So
  `SUM(amount)` over every account is operating profit, with no sign juggling.
- In `budgets`, `budget_amount` is **positive for every account type**. To compare a cost line with its budget,
  turn the actual into a positive spend: `-amount` for COGS and Expense accounts, `amount` for Revenue.
- Gross profit = revenue minus COGS. Gross margin % = gross profit / revenue * 100.
- Operating expenses (opex) = all `Expense` accounts. Operating profit = gross profit minus opex.
- Variance = actual minus budget, both as positive amounts. Variance % = variance / budget * 100.
- A variance is **favorable** when it helps profit: revenue above budget, or a cost below budget. Otherwise it is
  **unfavorable**.
- The ledger is posted by day (`txn_date` is `YYYY-MM-DD`); the budget is set by month (`budget_month` is `YYYY-MM`).

## The data

| Table | Grain | Used for |
|---|---|---|
| [gl_accounts.csv](../data/gl_accounts.csv) | one row per general-ledger account | account name and type (Revenue, COGS, Expense) |
| [gl_transactions.csv](../data/gl_transactions.csv) | one row per ledger posting | date, account, cost center, signed amount |
| [budgets.csv](../data/budgets.csv) | one row per month, account and cost center | the approved budget |

The whole database is also available as one SQLite file: [course.sqlite](../assets/db/course.sqlite).

There are ten accounts: two revenue accounts (4000 Product Revenue, 4100 Membership Revenue), one COGS account
(5000) and seven expense accounts (6000 to 6600). Every posting belongs to one of four cost centers: HQ, Retail,
Online and Warehouse. The ledger covers 2024 and 2025. It is Finance's view of the whole company, so it will not tie
to the order tables used in other case studies; do not try to reconcile the two.

The most important idea in this project is **grain**. The ledger has many postings per account per month; the
budget has exactly one row per month, account and cost center. If you join raw postings to budget rows, every budget
amount is repeated once per posting and the budget total explodes. Always aggregate the ledger to the budget's grain
first, then join.

```sql Actuals and budget at the same grain: one row per month, account and cost center
WITH actual AS (
  SELECT strftime('%Y-%m', t.txn_date) AS month,
         t.account_id,
         t.cost_center,
         SUM(CASE WHEN a.account_type = 'Revenue' THEN t.amount ELSE -t.amount END) AS actual
  FROM gl_transactions AS t
  JOIN gl_accounts AS a ON a.account_id = t.account_id
  GROUP BY month, t.account_id, t.cost_center
)
SELECT b.budget_month, a.account_name, b.cost_center,
       b.budget_amount,
       ROUND(COALESCE(x.actual, 0), 2) AS actual
FROM budgets AS b
JOIN gl_accounts AS a ON a.account_id = b.account_id
LEFT JOIN actual AS x
  ON x.month = b.budget_month
 AND x.account_id = b.account_id
 AND x.cost_center = b.cost_center
WHERE b.budget_month = '2025-11'
ORDER BY a.account_id, b.cost_center
LIMIT 12;
```

The LEFT JOIN from `budgets` keeps a budget line even in a month with no postings (its actual becomes 0 through
`COALESCE`). In this data every budget line has postings, but a real ledger often has quiet months, and an INNER
JOIN would silently drop those lines from the variance report.

> [!mistake] Joining postings straight to the budget
> `SELECT SUM(b.budget_amount) FROM gl_transactions t JOIN budgets b ON ...` adds each budget row once for every
> posting it matches, so a line with 30 postings counts its budget 30 times. Aggregate the ledger in a CTE to
> month, account and cost center (or coarser) before you join, and compare totals on both sides as a check.

## Tasks

Work through the tasks in order. Each one adds a section to the variance commentary.

```exercise
title: 1. Confirm the sign convention
ordered: false
Before you rely on `SUM(amount)` as operating profit, prove the signs. Return one row per `account_type` with
`postings` (number of ledger rows), `positive_postings` (rows with `amount > 0`) and `negative_postings` (rows with
`amount < 0`).
--- hint
Join `gl_transactions` to `gl_accounts` and group by `account_type`. Count conditionally with
`SUM(CASE WHEN t.amount > 0 THEN 1 ELSE 0 END)`.
--- starter
SELECT a.account_type, COUNT(*) AS postings
FROM gl_transactions AS t
JOIN gl_accounts AS a ON a.account_id = t.account_id
GROUP BY a.account_type;
--- solution
SELECT a.account_type,
       COUNT(*) AS postings,
       SUM(CASE WHEN t.amount > 0 THEN 1 ELSE 0 END) AS positive_postings,
       SUM(CASE WHEN t.amount < 0 THEN 1 ELSE 0 END) AS negative_postings
FROM gl_transactions AS t
JOIN gl_accounts AS a ON a.account_id = t.account_id
GROUP BY a.account_type;
--- explain
All 665 revenue postings are positive and all 348 COGS and 2,354 expense postings are negative, with no zeros. The
convention holds without exceptions, so you can sum amounts directly for profit. In a real ledger, reversals and
credit notes break this pattern; this check is how you find them before they distort a report.
```

```exercise
title: 2. Annual profit and loss
ordered: false
Return one row per calendar `year` (text such as `'2025'`) with `revenue`, `cogs` and `opex` (each as a positive
amount), `gross_profit`, `operating_profit` (negative means a loss), all rounded to 2 decimals, and
`gross_margin_pct` (rounded to 1 decimal).
--- hint
Use conditional aggregation on `account_type`: `SUM(CASE WHEN a.account_type = 'COGS' THEN -t.amount ELSE 0 END)`
turns COGS into a positive cost. Compute the totals in a CTE, then derive gross profit, margin and operating profit
in the outer query.
--- solution
WITH pnl AS (
  SELECT strftime('%Y', t.txn_date) AS year,
         SUM(CASE WHEN a.account_type = 'Revenue' THEN t.amount ELSE 0 END) AS revenue,
         SUM(CASE WHEN a.account_type = 'COGS' THEN -t.amount ELSE 0 END) AS cogs,
         SUM(CASE WHEN a.account_type = 'Expense' THEN -t.amount ELSE 0 END) AS opex
  FROM gl_transactions AS t
  JOIN gl_accounts AS a ON a.account_id = t.account_id
  GROUP BY year
)
SELECT year,
       ROUND(revenue, 2) AS revenue,
       ROUND(cogs, 2) AS cogs,
       ROUND(revenue - cogs, 2) AS gross_profit,
       ROUND(100.0 * (revenue - cogs) / revenue, 1) AS gross_margin_pct,
       ROUND(opex, 2) AS opex,
       ROUND(revenue - cogs - opex, 2) AS operating_profit
FROM pnl;
--- explain
Revenue grew from 137.0M to 157.4M (+14.9%) and gross margin improved from 37.2% to 39.6%. Opex grew almost as fast
as revenue (+14.5%), so the business still made an operating loss both years: 20.68M in 2024 and 19.61M in 2025.
Computing margin from the summed totals, not by averaging monthly margins, weights each month by its revenue.
```

```exercise
title: 3. Monthly P&L for 2025
ordered: true
Return one row per month of 2025 with `month` (`'YYYY-MM'`), `revenue` (rounded to 2 decimals), `gross_margin_pct`
(rounded to 1 decimal), `opex` (positive, rounded to 2 decimals) and `operating_profit` (rounded to 2 decimals).
Sort by `month`.
--- hint
Same conditional aggregation as task 2, grouped by `strftime('%Y-%m', t.txn_date)`. Filter with a half-open range:
`t.txn_date >= '2025-01-01' AND t.txn_date < '2026-01-01'`. Operating profit is simply `SUM(t.amount)`.
--- solution
WITH m AS (
  SELECT strftime('%Y-%m', t.txn_date) AS month,
         SUM(CASE WHEN a.account_type = 'Revenue' THEN t.amount ELSE 0 END) AS revenue,
         SUM(CASE WHEN a.account_type = 'COGS' THEN -t.amount ELSE 0 END) AS cogs,
         SUM(CASE WHEN a.account_type = 'Expense' THEN -t.amount ELSE 0 END) AS opex,
         SUM(t.amount) AS operating_profit
  FROM gl_transactions AS t
  JOIN gl_accounts AS a ON a.account_id = t.account_id
  WHERE t.txn_date >= '2025-01-01'
    AND t.txn_date <  '2026-01-01'
  GROUP BY month
)
SELECT month,
       ROUND(revenue, 2) AS revenue,
       ROUND(100.0 * (revenue - cogs) / revenue, 1) AS gross_margin_pct,
       ROUND(opex, 2) AS opex,
       ROUND(operating_profit, 2) AS operating_profit
FROM m
ORDER BY month;
--- explain
November is the only profitable month (+1.01M) and October is close to break-even, because festive-season revenue
(18.75M and 21.55M) is far above the 10.4M to 12.4M of a normal month while opex rises much less. Monthly gross margin
swings from 32.5% (May) to 45.0% (February) because cost of goods is not always posted in the same month as the
sale; read margin over the year, not month by month.
```

```exercise
title: 4. Cost growth by account, 2024 to 2025
ordered: true
Compare each cost line's growth with revenue growth (+14.9%). For every COGS and Expense account, return
`account_name`, `spend_2024` and `spend_2025` (positive amounts, rounded to 2 decimals) and `growth_pct` (rounded to
1 decimal). Sort by `growth_pct` descending, then `account_name`.
--- hint
Use conditional aggregation on the year: `SUM(CASE WHEN t.txn_date < '2025-01-01' THEN -t.amount END)`. Exclude
revenue accounts with `WHERE a.account_type <> 'Revenue'` and group by account.
--- solution
WITH spend AS (
  SELECT a.account_name,
         SUM(CASE WHEN t.txn_date <  '2025-01-01' THEN -t.amount END) AS spend_2024,
         SUM(CASE WHEN t.txn_date >= '2025-01-01' THEN -t.amount END) AS spend_2025
  FROM gl_transactions AS t
  JOIN gl_accounts AS a ON a.account_id = t.account_id
  WHERE a.account_type <> 'Revenue'
  GROUP BY a.account_id, a.account_name
)
SELECT account_name,
       ROUND(spend_2024, 2) AS spend_2024,
       ROUND(spend_2025, 2) AS spend_2025,
       ROUND(100.0 * (spend_2025 - spend_2024) / spend_2024, 1) AS growth_pct
FROM spend
ORDER BY growth_pct DESC, account_name;
--- explain
Marketing grew fastest (+19.8%, to 14.81M), ahead of revenue. COGS grew only +10.4%, which is where the margin
improvement in task 2 came from. Only Salaries (+12.8%) and Utilities (+6.5%) grew noticeably slower than revenue.
```

```exercise
title: 5. Full-year 2025 actual against budget by account
ordered: true
Return one row per account for 2025 with `account_id`, `account_name`, `account_type`, `budget` and `actual` (both
positive amounts, rounded to 2 decimals), `variance` (actual minus budget, rounded to 2 decimals), `variance_pct`
(variance / budget * 100, rounded to 1 decimal) and `status` (`'Favorable'` or `'Unfavorable'` as defined in the
brief). Sort by `account_id`.
--- hint
Build two CTEs, one for 2025 actuals per account and one for 2025 budget per account (`budget_month >= '2025-01' AND
budget_month <= '2025-12'`), and join them on `account_id`. For status, revenue is favorable when actual >= budget
and costs are favorable when actual <= budget.
--- solution
WITH actual AS (
  SELECT t.account_id,
         SUM(CASE WHEN a.account_type = 'Revenue' THEN t.amount ELSE -t.amount END) AS actual
  FROM gl_transactions AS t
  JOIN gl_accounts AS a ON a.account_id = t.account_id
  WHERE t.txn_date >= '2025-01-01'
    AND t.txn_date <  '2026-01-01'
  GROUP BY t.account_id
),
budget AS (
  SELECT account_id, SUM(budget_amount) AS budget
  FROM budgets
  WHERE budget_month >= '2025-01'
    AND budget_month <= '2025-12'
  GROUP BY account_id
)
SELECT a.account_id,
       a.account_name,
       a.account_type,
       ROUND(b.budget, 2) AS budget,
       ROUND(x.actual, 2) AS actual,
       ROUND(x.actual - b.budget, 2) AS variance,
       ROUND(100.0 * (x.actual - b.budget) / b.budget, 1) AS variance_pct,
       CASE
         WHEN a.account_type = 'Revenue' AND x.actual >= b.budget THEN 'Favorable'
         WHEN a.account_type <> 'Revenue' AND x.actual <= b.budget THEN 'Favorable'
         ELSE 'Unfavorable'
       END AS status
FROM gl_accounts AS a
JOIN budget AS b ON b.account_id = a.account_id
JOIN actual AS x ON x.account_id = a.account_id
ORDER BY a.account_id;
--- explain
Each side is aggregated to one row per account before the join, so nothing is double counted. Product Revenue beat
budget by 1.01M (+0.7%) and COGS came in 0.95M under budget (-1.0%). The largest unfavorable line is Marketing,
0.65M (+4.6%) over budget. A single "variance" column means opposite things for revenue and costs, which is why the
status column matters in a report for non-finance readers.
```

```exercise
title: 6. Flag account-months more than 10% over budget
ordered: true
Finance's rule is to explain any cost line that overruns its budget by more than 10% in a month. For 2025, return
one row per month and COGS or Expense account where actual spend is more than 10% above budget: `month`
(`'YYYY-MM'`), `account_name`, `budget` and `actual` (positive, rounded to 2 decimals) and `over_pct` ((actual -
budget) / budget * 100, rounded to 1 decimal). Aggregate across cost centers. Sort by `month`, then `account_name`.
--- hint
Aggregate actuals to month and account, aggregate budgets to month and account, LEFT JOIN actuals onto the budget,
then keep rows where `account_type <> 'Revenue'` and `actual > 1.1 * budget`.
--- solution
WITH actual AS (
  SELECT strftime('%Y-%m', t.txn_date) AS month,
         t.account_id,
         -SUM(t.amount) AS actual
  FROM gl_transactions AS t
  WHERE t.txn_date >= '2025-01-01'
    AND t.txn_date <  '2026-01-01'
  GROUP BY month, t.account_id
),
budget AS (
  SELECT budget_month AS month, account_id, SUM(budget_amount) AS budget
  FROM budgets
  WHERE budget_month >= '2025-01'
    AND budget_month <= '2025-12'
  GROUP BY budget_month, account_id
)
SELECT b.month,
       a.account_name,
       ROUND(b.budget, 2) AS budget,
       ROUND(COALESCE(x.actual, 0), 2) AS actual,
       ROUND(100.0 * (COALESCE(x.actual, 0) - b.budget) / b.budget, 1) AS over_pct
FROM budget AS b
JOIN gl_accounts AS a ON a.account_id = b.account_id
LEFT JOIN actual AS x ON x.month = b.month AND x.account_id = b.account_id
WHERE a.account_type <> 'Revenue'
  AND COALESCE(x.actual, 0) > 1.1 * b.budget
ORDER BY b.month, a.account_name;
--- explain
`-SUM(t.amount)` is safe here only because the final filter keeps cost accounts, whose postings are negative. Four
of the 96 cost account-months break the rule: Software & Cloud in March (+11.2%), Salaries in August (+10.9%), and
Marketing in October (+33.4%) and November (+29.0%). The two marketing months are far larger than the others and are
the real story.
```

```exercise
title: 7. Drill into festive-season marketing by cost center
ordered: true
Explain the marketing overrun. For account 6200 (Marketing) in October and November 2025 combined, return one row per
`cost_center` with `budget` and `actual` (positive, rounded to 2 decimals), `variance` (actual minus budget, rounded
to 2 decimals) and `over_pct` (rounded to 1 decimal). Sort by `variance` descending.
--- hint
Filter postings with `t.txn_date >= '2025-10-01' AND t.txn_date < '2025-12-01'` and budgets with
`budget_month IN ('2025-10', '2025-11')`. Aggregate each side by cost center, then join on `cost_center`.
--- solution
WITH actual AS (
  SELECT cost_center, -SUM(amount) AS actual
  FROM gl_transactions
  WHERE account_id = 6200
    AND txn_date >= '2025-10-01'
    AND txn_date <  '2025-12-01'
  GROUP BY cost_center
),
budget AS (
  SELECT cost_center, SUM(budget_amount) AS budget
  FROM budgets
  WHERE account_id = 6200
    AND budget_month IN ('2025-10', '2025-11')
  GROUP BY cost_center
)
SELECT b.cost_center,
       ROUND(b.budget, 2) AS budget,
       ROUND(x.actual, 2) AS actual,
       ROUND(x.actual - b.budget, 2) AS variance,
       ROUND(100.0 * (x.actual - b.budget) / b.budget, 1) AS over_pct
FROM budget AS b
JOIN actual AS x ON x.cost_center = b.cost_center
ORDER BY variance DESC;
--- explain
Over the two months marketing spent 4.49M against a 3.43M budget (+31.1%). Online overspent most in money (+453.6K)
and every cost center was at least 23.9% over budget, so this was a company-wide decision to push the festive campaign, not
one team losing control. Note the timing: the festive revenue it supported arrived in the same two months.
```

```exercise
title: 8. Operating expenses by cost center, 2025
ordered: true
Return one row per `cost_center` for 2025 Expense accounts only (exclude COGS) with `budget` and `actual` (positive,
rounded to 2 decimals), `variance` (actual minus budget, rounded to 2 decimals) and `variance_pct` (rounded to 1
decimal). Sort by `variance` descending.
--- hint
Same two-CTE pattern as task 5, but group by `cost_center` and keep only `account_type = 'Expense'` on both sides
(the budget side needs a join to `gl_accounts` too).
--- solution
WITH actual AS (
  SELECT t.cost_center, -SUM(t.amount) AS actual
  FROM gl_transactions AS t
  JOIN gl_accounts AS a ON a.account_id = t.account_id
  WHERE a.account_type = 'Expense'
    AND t.txn_date >= '2025-01-01'
    AND t.txn_date <  '2026-01-01'
  GROUP BY t.cost_center
),
budget AS (
  SELECT b.cost_center, SUM(b.budget_amount) AS budget
  FROM budgets AS b
  JOIN gl_accounts AS a ON a.account_id = b.account_id
  WHERE a.account_type = 'Expense'
    AND b.budget_month >= '2025-01'
    AND b.budget_month <= '2025-12'
  GROUP BY b.cost_center
)
SELECT b.cost_center,
       ROUND(b.budget, 2) AS budget,
       ROUND(x.actual, 2) AS actual,
       ROUND(x.actual - b.budget, 2) AS variance,
       ROUND(100.0 * (x.actual - b.budget) / b.budget, 1) AS variance_pct
FROM budget AS b
JOIN actual AS x ON x.cost_center = b.cost_center
ORDER BY variance DESC;
--- explain
Online is the only cost center over its opex budget (+958.8K, +2.9%); HQ, Retail and Warehouse all came in under.
That fits task 7: Online carried the largest share of the festive marketing push.
```

```exercise
title: 9. Cumulative year-to-date operating profit against budget
ordered: true
The CFO wants to see when in 2025 the company got ahead of or behind budget. Return one row per month of 2025 with
`month`, `actual_op` and `budget_op` (that month's operating profit, actual and budgeted), `ytd_actual` and
`ytd_budget` (running totals from January), and `ytd_variance` (ytd_actual minus ytd_budget), all rounded to 2
decimals. Budgeted operating profit is revenue budget minus all cost budgets. Sort by `month`.
--- hint
Monthly actual operating profit is `SUM(amount)`. Monthly budget operating profit is
`SUM(CASE WHEN account_type = 'Revenue' THEN budget_amount ELSE -budget_amount END)`. Join the two monthly CTEs on
month, then use `SUM(...) OVER (ORDER BY month)` for the running totals.
--- solution
WITH actual AS (
  SELECT strftime('%Y-%m', txn_date) AS month, SUM(amount) AS op
  FROM gl_transactions
  WHERE txn_date >= '2025-01-01'
    AND txn_date <  '2026-01-01'
  GROUP BY month
),
budget AS (
  SELECT b.budget_month AS month,
         SUM(CASE WHEN a.account_type = 'Revenue' THEN b.budget_amount ELSE -b.budget_amount END) AS op
  FROM budgets AS b
  JOIN gl_accounts AS a ON a.account_id = b.account_id
  WHERE b.budget_month >= '2025-01'
    AND b.budget_month <= '2025-12'
  GROUP BY b.budget_month
)
SELECT b.month,
       ROUND(x.op, 2) AS actual_op,
       ROUND(b.op, 2) AS budget_op,
       ROUND(SUM(x.op) OVER (ORDER BY b.month), 2) AS ytd_actual,
       ROUND(SUM(b.op) OVER (ORDER BY b.month), 2) AS ytd_budget,
       ROUND(SUM(x.op - b.op) OVER (ORDER BY b.month), 2) AS ytd_variance
FROM budget AS b
JOIN actual AS x ON x.month = b.month
ORDER BY b.month;
--- explain
With only ORDER BY in the window, the frame runs from the first row to the current row, which is exactly a running
total (months are unique, so ties are not an issue). The company was 2.13M ahead of budget after February, gave
almost all of it back by September (85.0K behind, the only month behind), then recovered to 1.42M ahead after a
profitable November and ended the year 1.36M ahead.
```

```exercise
title: 10. Budget-to-actual bridge
ordered: true
Close the commentary with a bridge from budgeted to actual 2025 operating profit. Return one row per `account_type`
with `budget_impact` (budgeted contribution to operating profit: positive for revenue, negative for costs),
`actual_impact` (actual contribution, which is `SUM(amount)`) and `profit_effect` (actual_impact minus
budget_impact, so a positive number helped profit), all rounded to 2 decimals. Sort by `account_type`.
--- hint
Give budget amounts the ledger's sign with `CASE WHEN account_type = 'Revenue' THEN budget_amount ELSE
-budget_amount END`. Aggregate budget and actual to `account_type` separately, then join.
--- solution
WITH budget AS (
  SELECT a.account_type,
         SUM(CASE WHEN a.account_type = 'Revenue' THEN b.budget_amount ELSE -b.budget_amount END) AS budget_impact
  FROM budgets AS b
  JOIN gl_accounts AS a ON a.account_id = b.account_id
  WHERE b.budget_month >= '2025-01'
    AND b.budget_month <= '2025-12'
  GROUP BY a.account_type
),
actual AS (
  SELECT a.account_type, SUM(t.amount) AS actual_impact
  FROM gl_transactions AS t
  JOIN gl_accounts AS a ON a.account_id = t.account_id
  WHERE t.txn_date >= '2025-01-01'
    AND t.txn_date <  '2026-01-01'
  GROUP BY a.account_type
)
SELECT b.account_type,
       ROUND(b.budget_impact, 2) AS budget_impact,
       ROUND(x.actual_impact, 2) AS actual_impact,
       ROUND(x.actual_impact - b.budget_impact, 2) AS profit_effect
FROM budget AS b
JOIN actual AS x ON x.account_type = b.account_type
ORDER BY b.account_type;
--- explain
Putting budget in the ledger's sign makes every effect read the same way: positive helps profit. Revenue added
838.7K and COGS savings added 945.7K, while opex overspend took away 427.8K. The three effects sum to +1,356,511.42,
exactly the gap between the actual loss (19.61M) and the budgeted loss (20.97M). A bridge that does not sum to the
headline gap means a filter or sign is wrong somewhere.
```

## Findings to write up

These are the numbers the queries above return. Write each finding as one sentence with its number, then say what
Finance should do about it.

1. **2025 beat budget by 1.36M, but it is still a loss.** The operating loss was 19,609,888.58 against a budgeted
   loss of 20,966,400.00, a favorable gap of 1,356,511.42. The 2024 loss was 20,680,808.37. Revenue grew 14.9% (to
   157,411,865.39) while opex grew 14.5% (to 81,977,848.03), so costs are still growing almost as fast as sales.
2. **Margin is the main reason for the beat.** Gross margin rose from 37.2% in 2024 to 39.6% in 2025, because COGS
   grew only 10.4%. Against budget, COGS was 945,694.06 under (-1.0%) and Product Revenue 1,013,206.21 over (+0.7%).
   Membership Revenue missed by 174,540.82 (-2.5%).
3. **Marketing is the one line to discuss with the CFO.** Full-year marketing was 14,808,826.46 against
   14,162,400.00 (+4.6%, 646,426.46 over), and it grew 19.8% on 2024, faster than any other line. The overrun sits
   in two months: October and November spent 4,493,167.74 against 3,427,200.00 (+31.1%), with every cost center at
   least 23.9% over and Online the largest in money. Outside those months marketing was about 419.5K under budget.
4. **Only four cost account-months broke the 10% rule in 2025.** Marketing in October (+33.4%) and November
   (+29.0%), Software & Cloud in March (+11.2%) and Salaries in August (+10.9%). The last two are small and worth a
   one-line explanation each from the budget owners.
5. **Online is the only cost center over its opex budget.** It spent 33,579,262.47 against 32,620,500.00 (+2.9%);
   HQ (-2.1%), Retail (-0.5%) and Warehouse (-1.6%) were under.
6. **The year-to-date gap moved a lot.** Brightcart was 2,127,890.65 ahead of budget after February, slipped to
   85,002.21 behind after September, and finished 1,356,511.42 ahead thanks to the festive quarter: November was the
   only profitable month of the year (+1,006,443.11).

Recommendations: budget the festive marketing push explicitly in 2026 instead of absorbing it as an overrun, and
ask whether the 31% overspend paid back in October and November revenue (the order data in the other case studies
can answer that); keep the margin gains by protecting the COGS terms that produced them; review Membership Revenue,
the only revenue line below budget.

## Portfolio README template

```text
# Budget variance review for a retailer (SQL)

## Business question
Brightcart's Financial Controller needed the 2025 year-end variance commentary:
why the operating result beat budget, which lines overran, when in the year the
gap opened, and what to change before the 2026 budget.

## Data
Brightcart sample finance data (SQLite): gl_accounts (10 accounts), gl_transactions
(3,367 postings, 2024-2025, revenue positive and costs negative) and budgets
(monthly budget per account and cost center).

## Approach
- Verified the ledger sign convention before summing amounts
- Built annual and monthly P&L with conditional aggregation
- Aggregated actuals to the budget grain before joining, to avoid fan-out
- Actual vs budget by account, month and cost center, with favorable/unfavorable status
- Flagged account-months more than 10% over budget
- Cumulative year-to-date variance with window functions
- Reconciled a budget-to-actual bridge that sums to the headline gap

## Key findings
- Operating loss of 19.61M vs a budgeted 20.97M: 1.36M favorable
- Gross margin rose from 37.2% to 39.6%; COGS 1.0% under budget
- Marketing 4.6% over budget for the year, 31.1% over in October-November
- Only four cost account-months broke the 10% overrun rule

## Recommendations
1. Budget the festive marketing campaign explicitly in 2026
2. Measure whether the October-November marketing overspend paid back in revenue
3. Review Membership Revenue, the only revenue line below budget

## Files
- queries.sql: all queries, one section per task
- variance_commentary.md: the written commentary for the year-end pack
```
