---
title: Data modeling
summary: Learn how tables are designed, from normalized source systems to star schemas built for reporting, so you can read any database quickly, join it without double counting and shape data the way BI tools such as Power BI expect.
objectives:
  - Recognize 1NF, 2NF and 3NF violations and explain when denormalized tables are the right choice
  - Identify keys, cardinality and relationships, and sketch an ER diagram for a set of tables
  - Build a small star schema with fact and dimension tables and state its grain
  - Choose a slowly changing dimension type and query a Type 2 dimension at a point in time
---

Analysts rarely design production databases, but they work inside other people's designs every day. Knowing why
a source system splits customers, orders and order lines into separate tables, and why a reporting model
recombines them into facts and dimensions, is what lets you join tables correctly the first time and explain your
numbers when someone challenges them.

This module is more conceptual than the others, but every idea is backed by SQL you can run: you will build
denormalized tables, check keys and relationships on the Brightcart data, assemble a star schema from `orders`,
`order_items`, `products`, `customers` and `stores` with `CREATE TABLE ... AS`, and build a Type 2 slowly changing
dimension from `salary_history`. Each runnable block starts from a fresh copy of the database, so tables you create
exist only inside that block.
