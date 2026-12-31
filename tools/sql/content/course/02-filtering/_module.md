---
title: Filtering rows
summary: Keep exactly the rows a business question needs, from a single condition to combined rules, lists, ranges, text patterns and missing values. Most wrong numbers in analytics come from a filter that kept too much or too little, so this module is about precision.
objectives:
  - Filter rows with comparisons, AND, OR, NOT and parentheses, and predict which rows survive
  - Use IN, BETWEEN and LIKE correctly, including their edge cases with dates, wildcards and case
  - Reason about NULL with three-valued logic and write filters that do not silently drop rows
  - Spot the classic filter bugs (missing parentheses, BETWEEN on timestamps, NOT IN with NULL) in someone else's query
---

Every request you get as an analyst starts with "only": only 2025, only the South region, only cancelled
orders, only customers without an email. This module teaches you to turn those words into a `WHERE` clause that
is exactly right, and to check that it is right before you hand over a number.

You will work mostly with the Brightcart `orders`, `customers`, `products` and `employees` tables, plus the
messy `raw_leads` CRM export when the lesson is about patterns and missing values. Each lesson ends with
auto-checked exercises, and the module quiz at the end mixes recall with bug-spotting on realistic queries.
