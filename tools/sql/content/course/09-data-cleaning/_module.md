---
title: Data cleaning
summary: Turn a messy export into data you can trust. Profile it, standardize text, parse dates and numbers stored as text, remove duplicates, and write checks that catch problems before they reach a report. Real analyst work starts here, because real data is never clean.
objectives:
  - Profile an unfamiliar table for size, key uniqueness, missing values, variants and mixed formats
  - Standardize text with TRIM, LOWER, REPLACE and CASE mappings, and parse four date formats into ISO dates
  - Convert currency text with symbols, separators, suffixes and placeholders into numbers safely
  - Find duplicates and keep one deterministic record per key with ROW_NUMBER
  - Write data quality checks that return zero rows when healthy, covering uniqueness, completeness, valid values, orphans and reconciliations
---

Most of an analyst's time on a new dataset goes into understanding and fixing it, not into the final query. In this
module you will take one deliberately messy CRM export from first look to a clean, deduplicated, checked result:
leads per city and source, leads per month, and a pipeline value sales can rely on.

The main dataset is `raw_leads`: names with stray spaces, emails in mixed case, five phone formats, city spelling
variants (Bangalore and Bengaluru, Bombay and Mumbai), dates in four formats and deal values like `'₹203,000'`,
`'150k'` and `'N/A'`, with duplicates included on purpose. The last lesson turns to `orders`, `order_items`,
`returns`, `products` and `customers` to build a data quality suite, and finds two real problems in them.
