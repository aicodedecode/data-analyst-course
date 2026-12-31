---
title: Query performance
summary: Understand how a database turns your SQL into a physical plan, read EXPLAIN output in SQLite, PostgreSQL and SQL Server, write filters that indexes can use, and apply the query patterns that keep reports fast on large tables and cheap on pay-per-scan warehouses.
objectives:
  - Explain the difference between a query's logical order and the physical plan the optimizer chooses
  - Read EXPLAIN QUERY PLAN in SQLite and estimated versus actual plans in PostgreSQL and SQL Server
  - Rewrite non-sargable filters (functions, arithmetic, casts on columns) into index-friendly ones
  - Choose efficient patterns such as EXISTS over JOIN plus DISTINCT, UNION ALL, and pre-aggregation before joins
---

A correct query that takes twenty minutes is a problem for you and for everyone sharing the database. In this
module you will learn what the engine actually does with your SQL (scans, index searches, join methods, sorts),
how to ask it for the plan with `EXPLAIN`, and how to change a query or add an index so the plan improves. You
will check every change by comparing plans before and after, rather than guessing.

The examples use the Brightcart `orders`, `order_items`, `web_events`, `customers` and `gl_transactions` tables,
and the indexes the course database already has: `idx_orders_customer`, `idx_order_items_order`,
`idx_order_items_product` and `idx_web_events_time`. The tables are small enough that every query runs instantly
in the browser, so focus on the plans: the same plan on a table a million times larger is what makes the difference.
