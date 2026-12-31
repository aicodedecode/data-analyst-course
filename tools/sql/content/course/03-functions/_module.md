---
title: Functions and expressions
summary: Transform values inside a query, from cleaning text and rounding money to date arithmetic, replacing missing values, bucketing with CASE and converting types. These are the tools that turn raw columns into the fields a report actually needs.
objectives:
  - Clean and reshape text with LENGTH, UPPER, LOWER, TRIM, SUBSTR, INSTR, REPLACE and concatenation
  - Calculate with numbers safely, avoiding integer division and division by zero, and round correctly
  - Truncate, shift, format and subtract dates in SQLite, and translate the same logic to PostgreSQL, SQL Server and MySQL
  - Replace or create missing values with COALESCE and NULLIF, and bucket rows with CASE
  - Explain SQLite's type affinity and convert values with CAST without silent errors
---

Most columns are not report-ready. Names arrive with stray spaces, emails need their domain pulled out, prices
need rounding, timestamps need to become months, missing values need a sensible label and numbers stored as text
need converting. This module covers the built-in functions and expressions that do that work inside `SELECT`,
`WHERE` and `ORDER BY`.

The examples use `customers`, `products`, `orders`, `order_items`, `employees` and `subscriptions`, plus the
deliberately messy `raw_leads` export. The course runs on SQLite, and function names vary more between databases
than any other part of SQL, so every lesson shows the PostgreSQL, SQL Server and MySQL equivalents you will meet at
work.
