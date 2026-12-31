---
title: Subqueries and CTEs
summary: Put queries inside queries to compare rows with benchmarks, aggregate in two steps, filter by computed lists, and build results as a readable chain of named steps. Recursive CTEs then handle hierarchies and date series of any length.
objectives:
  - Use scalar subqueries to compare rows with averages, extremes and totals, and know how they behave with zero or many rows
  - Aggregate in two steps with derived tables and filter with IN subqueries at the right grain
  - Write correlated subqueries for "compared with its own group" questions and rewrite them as joins when performance matters
  - Structure multi-step analysis as chained CTEs and explain how databases inline or materialize them
  - Build recursive CTEs for org charts, referral chains and date series, with guards that guarantee they stop
---

Many business questions need an intermediate result before the final answer: the average to compare against, the
order totals to average, the customer summary to group by segment. This module teaches every place a query can sit
inside another, and then the `WITH` clause, which turns nested logic into a sequence of named, checkable steps,
the way most production analytics SQL is written.

You will use `orders`, `order_items`, `products` and `customers` for revenue questions, `employees` and
`salary_history` for benchmarks and org charts, and `customers.referred_by` for referral chains. Each lesson ends with
auto-checked exercises, and the module quiz mixes recall with predicting results and spotting bugs.
