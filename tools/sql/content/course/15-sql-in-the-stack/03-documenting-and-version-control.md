---
title: Documenting, testing and versioning SQL
minutes: 40
job: Queries that feed dashboards and finance reports are code; analytics teams keep them in Git, review them, document their grain and assumptions, and run automated tests so a bad load is caught before a stakeholder sees it.
objectives:
  - Document a query with a header (purpose, grain, sources, assumptions) and structure it with CTEs
  - Write data tests as SQL queries that return failing rows (unique, not null, accepted values, relationships)
  - Explain the core dbt ideas (models, ref, sources, materializations and tests)
  - Keep SQL in Git with a README, small commits and reviews
review: Treat SQL like code, with a header that states the grain, CTEs that read top to bottom, tests that return failing rows, and every change committed to Git and reviewed.
---

Six months ago you wrote the query behind the regional revenue dashboard. Today the numbers look wrong, you are
on leave, and a colleague has to fix it. Can they tell what the query was meant to count, which rows it
excludes and why, and what changed last week? Documentation, tests and version control are what make that
possible. They are also what hiring managers look for in a take-home or portfolio.

## A query header and why-comments

Start every saved query with a short header. The most important line is the **grain**: what one row means.

```sql A documented query
/*
  Purpose : Monthly net revenue and order count by region, for the Regional Sales dashboard.
  Grain   : one row per region per month (YYYY-MM).
  Sources : orders, order_items.
  Rules   : revenue = quantity * unit_price * (1 - discount); cancelled orders excluded;
            returned orders are included (refunds are reported separately).
  Owner   : analytics team. Last change: 2026-01-05, added order_count.
*/
SELECT o.region,
       strftime('%Y-%m', o.order_date)                                AS month,
       COUNT(DISTINCT o.order_id)                                     AS order_count,
       ROUND(SUM(oi.quantity * oi.unit_price * (1 - oi.discount)), 2) AS net_revenue
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'Cancelled'                 -- finance counts cancellations as never sold
  AND o.order_date >= '2025-10-01'            -- dashboard shows the last quarter only
  AND o.order_date <  '2026-01-01'
GROUP BY o.region, strftime('%Y-%m', o.order_date)
ORDER BY month, o.region;
```

Inline comments explain **why**, not what: `-- finance counts cancellations as never sold` saves a debate;
`-- filter status` repeats the code. Write the business rule and its source, and date the decisions people will
question later.

## Structure long queries with CTEs

A query that nests three subqueries reads inside out. The same logic as a chain of named CTEs reads top to
bottom, and each step can be run and checked alone. A common convention (used by dbt projects) is:

1. **Import CTEs**: one per source table, selecting only the needed columns and rows.
2. **Logical CTEs**: one transformation each, named for what they produce.
3. **Final SELECT**: simple, often `SELECT * FROM final`.

```sql A model structured as import, logical and final CTEs
WITH orders_src AS (                      -- import
  SELECT order_id, customer_id, order_date
  FROM orders
  WHERE status <> 'Cancelled'
),
items_src AS (                            -- import
  SELECT order_id, quantity * unit_price * (1 - discount) AS line_revenue
  FROM order_items
),
order_revenue AS (                        -- logical: one row per order
  SELECT o.order_id, o.customer_id, o.order_date, SUM(i.line_revenue) AS revenue
  FROM orders_src o
  JOIN items_src i ON i.order_id = o.order_id
  GROUP BY o.order_id, o.customer_id, o.order_date
),
customer_summary AS (                     -- logical: one row per customer
  SELECT customer_id,
         COUNT(*)           AS orders,
         MIN(order_date)    AS first_order_at,
         ROUND(SUM(revenue), 2) AS lifetime_revenue
  FROM order_revenue
  GROUP BY customer_id
)
SELECT *                                  -- final
FROM customer_summary
ORDER BY lifetime_revenue DESC
LIMIT 10;
```

Each CTE has one job and one grain. When a number looks wrong, replace the final `SELECT` with
`SELECT * FROM order_revenue` and inspect the step before it.

## Data tests are queries that return failing rows

A data test is a query that returns the rows breaking a rule; **zero rows means the test passes**. This is how
dbt, Great Expectations and most data teams test tables. The four generic tests dbt ships with are:

| Test | Rule | Query shape |
|---|---|---|
| `unique` | no duplicate values in a column | `GROUP BY col HAVING COUNT(*) > 1` |
| `not_null` | no NULLs in a column | `WHERE col IS NULL` |
| `accepted_values` | only listed values appear | `WHERE col NOT IN (...)` |
| `relationships` | every value exists in another table | anti-join to the parent table |

```sql Test: order_id is unique in orders (passes: no rows)
SELECT order_id, COUNT(*) AS copies
FROM orders
GROUP BY order_id
HAVING COUNT(*) > 1;
```

```sql Test: accepted values for raw_leads.source (fails)
SELECT source, COUNT(*) AS failing_rows
FROM raw_leads
WHERE source NOT IN ('Website', 'LinkedIn', 'Referral', 'Trade Show')
GROUP BY source;
```

The second test fails: `'website'` and `'linkedin '` (with a trailing space) are not accepted labels. Note that
NULL sources do not appear, because `NULL NOT IN (...)` is unknown, not true; dbt's `accepted_values` behaves the
same way, which is why you pair it with a `not_null` test when NULL is also wrong.

Beyond the generic four, write **singular tests** for business rules: refunds never exceed the line's revenue,
`ship_date` is never before `order_date`, budgets exist for every month. Run them all together as a summary:

```sql A test summary: one row per test
SELECT 'orders.order_id unique' AS test,
       (SELECT COUNT(*) FROM (SELECT order_id FROM orders
                              GROUP BY order_id HAVING COUNT(*) > 1)) AS failures
UNION ALL
SELECT 'orders.customer_id relationships',
       (SELECT COUNT(*) FROM orders o
        WHERE NOT EXISTS (SELECT 1 FROM customers c WHERE c.customer_id = o.customer_id))
UNION ALL
SELECT 'orders ship_date >= order_date',
       (SELECT COUNT(*) FROM orders WHERE ship_date < date(order_date))
UNION ALL
SELECT 'customers.email not_null',
       (SELECT COUNT(*) FROM customers WHERE email IS NULL);
```

The email test reports 26 failures. That is not necessarily a data problem: email is optional for Brightcart
customers. Decide per column whether a rule is a hard error, a warning, or not a rule at all, and write that
decision down.

> [!mistake] Testing only when something looks wrong
> A test you run by hand after a complaint is already too late. Tests belong in the pipeline, run after every
> load, with a failure stopping the refresh or alerting the owner. At minimum, keep a test file next to each
> important query and run it before you publish numbers.

## dbt in one page

**dbt** (data build tool) is the most common way analytics teams organize SQL transformations in a warehouse.
Its core ideas map directly onto what you have learned:

- A **model** is one `SELECT` statement in a `.sql` file. dbt wraps it in `CREATE VIEW` or `CREATE TABLE AS` for
  you; the choice is the model's **materialization** (`view`, `table`, `incremental`, `ephemeral`).
- `{{ ref('stg_orders') }}` refers to another model. dbt uses these references to build models in dependency
  order and to draw the lineage graph.
- `{{ source('shop', 'orders') }}` refers to a raw table loaded by another tool.
- **Tests** are declared in YAML and compiled to queries like the ones above. `dbt build` runs models and tests.
- **Docs**: descriptions in the same YAML become a browsable documentation site.

```text
models/
  staging/
    stg_orders.sql          -- one cleaned model per source table
    stg_order_items.sql
    _staging.yml            -- sources, descriptions, tests
  marts/
    fct_order_revenue.sql   -- business-level models for BI
    dim_customers.sql
    _marts.yml
```

```text
-- models/marts/fct_order_revenue.sql
{{ config(materialized='table') }}

with orders as (
    select * from {{ ref('stg_orders') }}
    where status <> 'Cancelled'
),
items as (
    select * from {{ ref('stg_order_items') }}
)
select
    o.order_id,
    o.customer_id,
    o.order_date,
    sum(i.quantity * i.unit_price * (1 - i.discount)) as revenue
from orders o
join items i on i.order_id = o.order_id
group by 1, 2, 3
```

```yaml
# models/marts/_marts.yml
version: 2
models:
  - name: fct_order_revenue
    description: "One row per non-cancelled order with its net revenue (INR)."
    columns:
      - name: order_id
        tests: [unique, not_null]
      - name: customer_id
        tests:
          - not_null
          - relationships:
              to: ref('dim_customers')
              field: customer_id
```

dbt is not required for a first analyst job, but recognizing models, `ref`, materializations and tests will make
you productive in teams that use it, and its conventions improve any SQL project.

## Version control with Git

Git records every change to your files, who made it and why, and lets a teammate review a change before it goes
live. For SQL that means you can answer "what changed in the revenue query last Tuesday?" in seconds.

```bash
git init brightcart-analytics && cd brightcart-analytics
git add queries/regional_revenue.sql tests/test_orders.sql README.md
git commit -m "Add regional revenue query and order tests"

git switch -c exclude-returns          # a branch for the change
# ...edit queries/regional_revenue.sql...
git diff                               # review exactly what changed
git commit -am "Exclude returned orders from net revenue (finance request, 2026-01-12)"
git push -u origin exclude-returns     # then open a pull request for review
```

Habits that make SQL easy to review:

- **One column per line** and consistent formatting, so a diff shows exactly which column or condition changed.
- **Small commits with messages that say why**: "Exclude returned orders (finance request)", not "update".
- **Never commit secrets or data**: passwords and connection strings go in environment variables, and a
  `.gitignore` excludes `.env`, extracts and `*.csv` outputs.
- **A README** at the top of the repository.

```text
# Brightcart regional reporting

Queries behind the Regional Sales dashboard (Power BI, refreshed daily at 06:00 IST).

## Contents
- queries/regional_revenue.sql   one row per region per month; net revenue excl. cancelled orders
- queries/customer_summary.sql   one row per customer; lifetime revenue and first order date
- tests/test_orders.sql          data tests; every test must return 0 failures

## Definitions
- Net revenue = quantity * unit_price * (1 - discount), cancelled orders excluded.

## How to run
1. Set BRIGHTCART_DB_URL in your environment (never in the code).
2. Run tests/test_orders.sql; stop if any test reports failures.
3. Refresh the dashboard.

## Owner
Analytics team (#analytics-help). Changes via pull request.
```

## Practice

```exercise
title: A test summary for raw_leads
ordered: true
Write one query that returns a row per test with columns `test` and `failures`, in this order:
`'lead_id unique'` (number of `lead_id` values appearing more than once), `'email not_null'` (rows with NULL
`email`) and `'source accepted_values'` (rows whose `source` is not one of `'Website'`, `'LinkedIn'`,
`'Referral'`, `'Trade Show'`; NULL sources do not count as failures). Order the rows as listed (use a
`test_order` column of 1, 2, 3 for sorting, but do not return it).
--- hint
Three SELECTs joined with UNION ALL, each returning a label, a scalar COUNT and a number for sorting. Wrap them in
a subquery or CTE and `ORDER BY test_order`, selecting only `test` and `failures`.
--- solution
WITH tests AS (
  SELECT 1 AS test_order, 'lead_id unique' AS test,
         (SELECT COUNT(*) FROM (SELECT lead_id FROM raw_leads
                                GROUP BY lead_id HAVING COUNT(*) > 1)) AS failures
  UNION ALL
  SELECT 2, 'email not_null',
         (SELECT COUNT(*) FROM raw_leads WHERE email IS NULL)
  UNION ALL
  SELECT 3, 'source accepted_values',
         (SELECT COUNT(*) FROM raw_leads
          WHERE source NOT IN ('Website', 'LinkedIn', 'Referral', 'Trade Show'))
)
SELECT test, failures
FROM tests
ORDER BY test_order;
--- explain
`lead_id` is the primary key, so its test passes with 0. Email and source fail: the export has missing emails and
inconsistent source labels, exactly what the data-cleaning module fixes. A summary like this is a quick health
report to run after each load.
```

```exercise
title: Refactor into CTEs
ordered: true
Rewrite this nested query as a chain of CTEs (an import CTE for 2025 non-cancelled orders, a logical CTE with one
row per customer, and a final SELECT):
`SELECT segment, COUNT(*) AS customers, ROUND(AVG(orders), 2) AS avg_orders FROM (SELECT c.segment, o.customer_id, COUNT(*) AS orders FROM (SELECT * FROM orders WHERE status <> 'Cancelled' AND order_date >= '2025-01-01' AND order_date < '2026-01-01') o JOIN customers c ON c.customer_id = o.customer_id GROUP BY c.segment, o.customer_id) t GROUP BY segment`.
Return `segment`, `customers` and `avg_orders`, one row per segment, ordered by `segment`.
--- hint
`WITH orders_2025 AS (...), customer_orders AS (... GROUP BY c.segment, o.customer_id) SELECT segment, ... FROM customer_orders GROUP BY segment ORDER BY segment;`
--- solution
WITH orders_2025 AS (
  SELECT order_id, customer_id
  FROM orders
  WHERE status <> 'Cancelled'
    AND order_date >= '2025-01-01'
    AND order_date <  '2026-01-01'
),
customer_orders AS (
  SELECT c.segment, o.customer_id, COUNT(*) AS orders
  FROM orders_2025 o
  JOIN customers c ON c.customer_id = o.customer_id
  GROUP BY c.segment, o.customer_id
)
SELECT segment,
       COUNT(*)               AS customers,
       ROUND(AVG(orders), 2)  AS avg_orders
FROM customer_orders
GROUP BY segment
ORDER BY segment;
--- explain
The result is identical, but each step now has a name and a grain: orders, then customers, then segments. The
import CTE also selects only the two columns needed instead of `SELECT *`.
```

```exercise
title: A singular test for stores
ordered: false
Write a singular test that returns the failing rows for this rule: every order with `channel = 'Store'` must have
a `store_id` that exists in `stores`, and every order with another channel must have a NULL `store_id`. To show the
test's shape, return one row with `failures`, the number of orders breaking either part of the rule.
--- hint
Count orders where `(channel = 'Store' AND NOT EXISTS (matching store))` OR `(channel <> 'Store' AND store_id IS NOT NULL)`.
A Store order with a NULL `store_id` also fails the first part, because no store matches NULL.
--- solution
SELECT COUNT(*) AS failures
FROM orders o
WHERE (o.channel = 'Store'
       AND NOT EXISTS (SELECT 1 FROM stores s WHERE s.store_id = o.store_id))
   OR (o.channel <> 'Store' AND o.store_id IS NOT NULL);
--- explain
The test returns 0: the data follows the rule. In a test file you would return the failing orders themselves
(`SELECT o.*`) so whoever investigates sees them directly; the count form fits a summary like the one above.
```

## Check your understanding

```check
What is the most important line in a query's header comment?
- [ ] The author's name
- [x] The grain: what one row of the result represents
- [ ] The date the database was installed
- [ ] The number of lines in the query
> Knowing the grain tells a reader how to aggregate and join the result safely. Owner and change history help
> too, but a misunderstood grain causes wrong numbers.
```

```check
A dbt `not_null` test on `orders.customer_id` passes. What did the compiled test query return?
- [ ] One row saying "passed"
- [x] Zero rows
- [ ] Every order
- [ ] The number of customers
> Data tests are queries that return failing rows. No rows means no NULLs were found.
```

```check
Which commit message is most useful to a teammate reviewing history six months later?
- [ ] "fix"
- [ ] "updated query"
- [x] "Exclude returned orders from net revenue (finance request, 2026-01-12)"
- [ ] "changes from Friday"
> A good message says what changed and why, so a reviewer can connect a change in the numbers to a decision.
```

## Key takeaways

- Every saved query gets a header with purpose, grain, sources and rules; comments explain why.
- Structure long queries as import CTEs, logical CTEs and a simple final SELECT.
- Data tests are queries that return failing rows: unique, not null, accepted values, relationships, plus business rules.
- dbt models are SELECT statements connected with `ref`, materialized as views or tables and tested from YAML.
- Keep SQL in Git with a README, small explained commits, reviews and no secrets.
