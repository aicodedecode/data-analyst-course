---
title: Joining tables
summary: Combine Brightcart's tables into one result, from a simple order-to-store lookup to five-table reports, hierarchies, existence checks and complete month-by-store grids. Joins are where most silently wrong numbers come from, so the module ends with fan-out, grain and the checks that catch them.
objectives:
  - Write inner, left, right, full outer, self and cross joins, and predict which rows each one keeps
  - Chain joins along the keys of a data model, and keep outer joins intact through the chain
  - Choose between JOIN, EXISTS, NOT EXISTS and LEFT JOIN ... IS NULL, and avoid the NOT IN NULL trap
  - Build complete grids with CROSS JOIN and zero-fill them with LEFT JOIN
  - Detect fan-out and wrong-grain joins with row counts, key checks and control totals
---

Brightcart stores each fact once: an order knows its customer's id, not the customer's name; an order line knows
its product's id, not the category. Answering almost any business question therefore means joining tables. By the
end of this module you will be able to write the joins behind a real sales report, explain to a colleague why their
left join turned into an inner join, and prove that your totals were not inflated by a join.

You will use `orders`, `order_items`, `products`, `customers` and `stores` for sales questions, `employees` and
`departments` for org charts, `subscriptions` and `web_events` for existence checks, and `budgets` with
`gl_transactions` for the grain pitfalls. Each lesson ends with auto-checked exercises, and the module quiz mixes
recall with reading and debugging realistic queries.
