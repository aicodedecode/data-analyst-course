---
title: Creating and changing data
summary: Create tables with the right data types and constraints, load and change rows safely with INSERT, UPDATE, DELETE and UPSERT, protect changes with transactions, and publish shared definitions with views and fast lookups with indexes.
objectives:
  - Create tables with appropriate types for each database, including exact decimals for money, and change them with ALTER TABLE
  - Use constraints to keep bad rows out, and write the matching data-quality checks when constraints are missing
  - Insert, update, delete and upsert rows safely inside transactions, scoping every change with a tested WHERE
  - Build views that give everyone one definition of a metric, and know when a table or materialized view fits better
  - Create single-column and composite indexes and explain when they help and when they hurt
---

Until now every query only read data. Analysts also write: they load a target sheet from finance, save a cleaned
extract as a table, upsert this month's numbers into a summary table, and publish a view so three dashboards stop
disagreeing about revenue. In this module you will learn the statements that create and change data (DDL and DML)
and the habits that keep those changes safe: preview with `SELECT`, wrap changes in a transaction, and never run
an `UPDATE` or `DELETE` whose `WHERE` you have not tested.

The examples create small tables of their own (targets, promo codes, stock counts) next to the Brightcart
`orders`, `order_items`, `products`, `departments`, `stores` and `gl_transactions` tables. Every runnable block
starts from a fresh copy of the database, so you can delete or change anything without breaking later lessons.
Dialect notes show the PostgreSQL, SQL Server and MySQL versions wherever they differ.
