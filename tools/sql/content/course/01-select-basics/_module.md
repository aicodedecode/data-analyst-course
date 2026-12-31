---
title: Querying with SELECT
summary: The building blocks of every query. Choose columns, calculate new ones, remove duplicates, sort results and return only the top rows, written in a style your colleagues can read.
objectives:
  - Write SELECT queries that return exactly the columns a request needs
  - Create calculated columns with arithmetic, text concatenation and clear aliases
  - List unique values with DISTINCT and sort results with ORDER BY, including NULL handling
  - Return the top N rows or a page of results in SQLite and in other dialects
  - Format and comment SQL so it is easy to review and reuse
---

Every analyst query, however long, starts with `SELECT ... FROM ...`. In this module you will learn to pick and
calculate columns, list the distinct values in a column, sort results reliably, and return only the rows you need,
such as the ten best-selling products.

The examples use the Brightcart `products`, `customers`, `orders`, `order_items` and `employees` tables. You will
also learn the formatting and commenting habits that make your SQL easy for a reviewer, or for you in six months, to
understand.
