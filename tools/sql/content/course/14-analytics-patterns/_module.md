---
title: Analytics patterns
summary: The recurring query shapes behind most analyst requests (top N per group, streaks and gaps, pivots, latest record per key, share and growth, Pareto and RFM segmentation, medians and percentiles), each built from window functions, CTEs and conditional aggregation you already know.
objectives:
  - Recognize which standard pattern a business question calls for and write it from memory
  - Rank, number and compare rows within groups to answer top-N, latest-record, streak and gap questions
  - Reshape results between long and wide form, and compute shares, growth and contribution to growth
  - Segment items and customers with running totals and NTILE, and compute medians and percentiles without built-in functions
  - Make tie-breaking, NULL handling and threshold choices explicit so results are reproducible
---

Most requests an analyst gets are new versions of a few old questions: the best products in each category, the
longest login streak, a grid with years across the top, each employee's current salary, which region grew fastest,
which customers to reward, what a typical order is worth. In this module you learn the standard SQL pattern for each
one, why it works, and the tie, NULL and threshold decisions that make the difference between a correct answer and a
plausible-looking wrong one. Each lesson also shows how other databases (PostgreSQL, SQL Server, MySQL and the cloud
warehouses) express the same idea.

The lessons use the Brightcart `orders`, `order_items`, `products`, `customers`, `employees`, `departments`,
`salary_history`, `subscriptions` and `app_logins` tables. By the end you should be able to look at a stakeholder's
question, name the pattern, and write the query without searching for it.
