---
title: Set operations
summary: Stack, intersect and subtract query results with UNION, UNION ALL, INTERSECT and EXCEPT, and use them to build report rows, KPI sheets, budget-vs-actual tables and reconciliations.
objectives:
  - Combine query results with UNION ALL and UNION, and choose between them on correctness and cost
  - Answer "in both" and "in one but not the other" questions with INTERSECT and EXCEPT
  - Apply the column-count, type, naming, ordering and precedence rules in SQLite, PostgreSQL, SQL Server, MySQL and Oracle
  - Build total rows, stacked KPI tables and long-format reports, and reconcile two tables row by row
---

Joins put tables side by side; set operations put query results on top of each other, or compare them as lists.
In this module you stack customers, staff and stores into one list, find returning and lapsed customers, and build
the kinds of month-end outputs finance teams ask for: a revenue table with a total line, a KPI sheet, budget against
actual, and a reconciliation that proves a staging table matches production.

The examples use `customers`, `employees`, `stores`, `orders`, `order_items`, `returns`, `subscriptions`,
`products`, `gl_transactions` and `budgets`. The reporting lesson uses joins and subqueries from the two previous
modules and conditional aggregation from the aggregation module.
