---
title: Aggregation and grouping
summary: Turn thousands of rows into the counts, totals, averages, rates and breakdowns that every report is made of, and learn the rules that keep those numbers correct in any database.
objectives:
  - Summarize data with COUNT, SUM, AVG, MIN and MAX, handling NULLs and empty inputs correctly
  - Build per-group breakdowns with GROUP BY and filter them with HAVING
  - Produce several metrics side by side with conditional aggregation and pivot-style columns
  - Calculate distinct counts, rates and shares of total without integer-division or double-counting errors
  - Explain the logical order of query evaluation and use it to debug alias and aggregate errors
---

Most questions a stakeholder asks are aggregations: how many orders, how much revenue, what share cancelled, which
customers bought most. In this module you go from single summary numbers to full report tables with one row per
month or region and a column per metric. Along the way you learn where SQLite is more lenient than PostgreSQL,
SQL Server and MySQL, so the habits you build here work on the database your employer uses.

The examples use the `orders`, `order_items`, `customers`, `employees`, `products`, `returns`, `web_events`,
`subscriptions` and `gl_transactions` tables. Every query in this module reads one table at a time; combining tables
comes in the joins module, so revenue figures here are labeled as line values where cancelled orders cannot yet be
excluded.
