---
title: Window functions
summary: Calculate across related rows without collapsing them. Rankings, running totals, month-over-month change, moving averages and percentiles are the queries that separate a job-ready analyst from a beginner, and every one is a window function.
objectives:
  - Add group totals, averages and percent-of-total columns to detail rows with OVER and PARTITION BY
  - Rank rows with ROW_NUMBER, RANK, DENSE_RANK and NTILE, and return the top N per group
  - Build running totals and moving averages with explicit ROWS and RANGE frames, avoiding the default-frame and missing-date traps
  - Compare rows with LAG and LEAD for month-over-month, year-over-year and time-between-events questions
  - Describe distributions with PERCENT_RANK, CUME_DIST, FIRST_VALUE, LAST_VALUE and NTH_VALUE, and know where PERCENTILE_CONT exists
---

A window function computes across a set of rows related to the current row, such as its department, its customer
or the previous seven days, and returns the answer on every row instead of collapsing them. In this module you will
use them to answer the requests that fill an analyst's week: top products per category, year-to-date revenue,
growth versus last month, smoothed daily trends and "where does this salary sit in its team".

The examples use Brightcart `orders` and `order_items` for revenue, `products`, `employees` and `salary_history`
for rankings and comparisons, `stores` for regional leaderboards and `web_events` for daily activity. Pay close
attention to frames: most wrong window results in real work come from a default frame nobody wrote down.
