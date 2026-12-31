---
title: Time-based analysis
summary: Turn timestamped rows into the time-series answers stakeholders ask for every week, such as monthly trends, growth rates, cohort retention, churn, funnels and sessions, without gaps or double counting.
objectives:
  - Build date spines with a recursive CTE and fill missing days and months with zeros
  - Calculate month-over-month, year-over-year and year-to-date figures with LAG, self joins and NULLIF
  - Build cohort retention matrices, churn rates and N-day retention from activity tables
  - Measure ordered conversion funnels and build sessions from raw clickstream events
---

Most business questions have a time axis: "How did November compare to October?", "Do customers who joined in
the festive season come back?", "How many Plus members cancelled last month?". This module teaches the patterns
analysts reuse for these questions. Each one is built from tools you already know (CTEs, joins, conditional
aggregation and window functions), combined in a specific, repeatable way.

You will work with `orders` and `order_items` for trends and cohorts, `subscriptions` for churn, `app_logins` for
day-N retention, and `web_events` for funnels and sessions. Window functions
([LAG and LEAD](../08-window-functions/04-lag-lead.html), running totals) and
[recursive CTEs](../06-subqueries-ctes/05-recursive-ctes.html) appear in almost every lesson, so revisit those if
they feel shaky.
