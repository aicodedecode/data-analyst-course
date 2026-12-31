---
title: Study plan
summary: A 12-week plan at about 6 to 8 hours a week, and a 6-week fast track for learners who already know some SQL, both ending with the final exam and a portfolio of case studies.
---

The course has 16 modules, 6 portfolio case studies, 5 sets of interview questions and a final exam: roughly 90 hours of work in total, including review. The lesson times below come from each lesson's own estimate and include its exercises. Pick the plan that fits your calendar, then protect the hours: three or four sessions a week of 90 minutes to 2 hours work better than one long weekend session.

## How to use this plan

- **Study in order.** Each module builds on the ones before it. The case studies are placed in the week after you have learned every skill they need.
- **Type every query.** Run the examples, change them, and break them on purpose. Reading SQL is not the same skill as writing it.
- **Finish each module with its quiz.** Every module quiz after the first mixes in three questions from earlier modules. Aim for 80% before moving on; if you score lower, reread the lessons behind the questions you missed.
- **Keep an error log.** Write down each mistake that cost you more than five minutes (a `LEFT JOIN` filtered in `WHERE`, integer division, a missing tie-breaker) and the fix. Read it before every interview.
- **Use the reference pages.** Keep the [cheat sheet](cheat-sheet.html) open while you practice and look up unfamiliar words in the [glossary](glossary.html). The [datasets page](datasets.html) has every table and column.

## Spaced review

You forget most of a new idea within days unless you pull it back out of memory. Build review into every week rather than cramming before the exam.

| When | What to do | Time |
|---|---|---|
| Start of each session | Clear the **Review today** list on the [course page](../course/index.html). It brings each finished lesson back 1, 3, 7 and 14 days after you complete it. | 10 to 15 min |
| End of each week | Retake the quiz of the module you finished the week before, without notes. | 20 min |
| End of each week | Redo two exercises you found hard, from a blank editor, without the hint. | 20 to 30 min |
| Every third week | Cover the SQL column of one [cheat sheet](cheat-sheet.html) section and write each pattern from memory, then check. | 20 min |
| Before the exam | Reread your error log and the key takeaways of any lesson you marked as hard. | 1 hour |

Recall beats rereading: answering a question from memory, even badly, fixes an idea far better than reading the lesson again. When a review item feels easy, move on; when it feels hard, that is the review working.

## 12-week plan (about 6 to 8 hours a week)

| Week | Focus | Hours |
|---|---|---|
| 1 | Foundations and SELECT | 6 |
| 2 | Filtering and functions | 7 |
| 3 | Aggregation, first joins | 6 |
| 4 | Joins and subqueries | 6.5 |
| 5 | Set operations, first case study | 7.5 |
| 6 | Window functions, HR case study | 7 |
| 7 | Data cleaning, CRM case study | 7.5 |
| 8 | Time-based analysis, funnel case study | 8 |
| 9 | Data modeling, DDL and DML | 8 |
| 10 | Performance and analytics patterns | 8 |
| 11 | SQL in the stack, retention case study | 8 |
| 12 | Finance case study, interviews, final exam | 8 |

### Week 1: Foundations and SELECT

- Work through [Start here](../course/00-start-here/index.html), including [setting up a real database](../course/00-start-here/05-setup-and-dialects.html) on your own machine.
- Complete [Querying with SELECT](../course/01-select-basics/index.html): columns, aliases, `DISTINCT`, `ORDER BY`, `LIMIT` and style.
- Take both module quizzes.
- Spend 20 minutes in the [playground](../playground.html) exploring `orders`, `customers` and `products` with `LIMIT 20`.

### Week 2: Filtering and functions

- Complete [Filtering rows](../course/02-filtering/index.html). Give [NULL and three-valued logic](../course/02-filtering/05-null-logic.html) extra time; it causes more wrong answers at work than any other topic.
- Complete [Functions and expressions](../course/03-functions/index.html): strings, numbers and integer division, dates, `COALESCE`, `CASE` and `CAST`.
- Take both quizzes. Start your error log.

### Week 3: Aggregation and first joins

- Complete [Aggregation and grouping](../course/04-aggregation/index.html). [How a query is evaluated](../course/04-aggregation/06-order-of-execution.html) explains half of the error messages you will see.
- Start [Joining tables](../course/05-joins/index.html): [INNER JOIN](../course/05-joins/01-inner-join.html), [outer joins](../course/05-joins/02-outer-joins.html) and [joining three or more tables](../course/05-joins/03-multi-table-joins.html).
- Take the aggregation quiz. Weekly review: retake the week 2 quizzes.

### Week 4: Joins and subqueries

- Finish the joins module: [self joins](../course/05-joins/04-self-joins.html), [semi and anti joins](../course/05-joins/05-semi-and-anti-joins.html), [CROSS JOIN](../course/05-joins/06-cross-joins.html) and [join pitfalls](../course/05-joins/07-join-pitfalls.html). The last one is the most important lesson in the module.
- Complete [Subqueries and CTEs](../course/06-subqueries-ctes/index.html).
- Take both quizzes.

### Week 5: Set operations and your first case study

- Complete [Set operations](../course/07-set-operations/index.html) and its quiz.
- Do the [Retail sales performance review](../projects/01-retail-sales-performance.html) case study end to end, including the written findings. This is your first portfolio piece.
- Work through the twenty [easy coding problems](../interview/03-coding-easy.html), giving yourself about 7 minutes each. Note any you could not finish and retry them next week.

### Week 6: Window functions and the HR case study

- Complete [Window functions](../course/08-window-functions/index.html). Write each ranking function on the same data and compare the output until the differences between `ROW_NUMBER`, `RANK` and `DENSE_RANK` are obvious to you.
- Take the quiz.
- Do the [HR attrition and pay equity review](../projects/03-hr-attrition-pay-equity.html) case study.

### Week 7: Data cleaning and the CRM case study

- Complete [Data cleaning](../course/09-data-cleaning/index.html) and its quiz.
- Do the [CRM data cleaning](../projects/06-crm-data-cleaning.html) case study. Messy-data tasks are common in take-home tests.
- Answer the first 15 [concept questions](../interview/01-concepts.html) aloud before opening each model answer.

### Week 8: Time-based analysis and the funnel case study

- Complete [Time-based analysis](../course/10-time-analysis/index.html): date spines, period-over-period, cohorts, retention, funnels and sessions.
- Take the quiz.
- Do the [E-commerce conversion funnel](../projects/02-ecommerce-funnel.html) case study.
- Answer concept questions 16 to 30 the same way.

### Week 9: Data modeling, DDL and DML

- Complete [Data modeling](../course/11-data-modeling/index.html). [Grain](../course/11-data-modeling/04-grain.html) is the idea interviewers test most.
- Complete [Creating and changing data](../course/12-ddl-dml/index.html).
- Take both quizzes.
- Finish the remaining [concept questions](../interview/01-concepts.html).

### Week 10: Performance and analytics patterns

- Complete [Query performance](../course/13-performance/index.html).
- Complete [Analytics patterns](../course/14-analytics-patterns/index.html): top N per group, gaps and islands, pivots, latest record, share and growth, Pareto and RFM, medians.
- Take both quizzes. This is the heaviest week of lessons, so keep the review sessions short and focused on the Review today list.

### Week 11: SQL in the stack and the retention case study

- Complete [SQL in the analytics stack](../course/15-sql-in-the-stack/index.html), including [take-home tests and live interviews](../course/15-sql-in-the-stack/04-take-home-and-interviews.html), and its quiz.
- Do the [Subscription retention](../projects/04-subscription-retention.html) case study.
- Work through the [scenario questions](../interview/02-scenario.html): outline what you would clarify and which tables you would use before reading each model answer.

### Week 12: Finance case study, interviews and the final exam

- Do the [Finance budget variance](../projects/05-finance-budget-variance.html) case study.
- Solve at least five [medium problems](../interview/04-coding-medium.html) and three [hard problems](../interview/05-coding-hard.html). Finish the rest in the weeks after the course.
- Reread your error log, then sit the [final exam](../exam/index.html) in one 90-minute session. The pass mark is 75%. If you miss it, review the modules behind the questions you got wrong and retake it a few days later.
- Publish your six case studies with the README templates they include.

## 6-week fast track (about 12 to 15 hours a week)

For learners who already write basic `SELECT` queries. Before each module you think you know, take its quiz cold: if you score 80% or more, skim the lessons and do only the exercises; otherwise study the module in full. Keep the spaced-review routine above; it matters more at this pace, not less.

| Week | Modules | Case studies and interview practice | Hours |
|---|---|---|---|
| 1 | 00 to 04 | None | 12 |
| 2 | 05 to 07 | Retail sales performance | 14 |
| 3 | 08, 09 | CRM data cleaning | 13 |
| 4 | 10, 14 | E-commerce funnel | 14 |
| 5 | 11 to 13 | Subscription retention; concept questions | 14 |
| 6 | 15 | Finance budget variance; coding problems; final exam | 14 |

### Fast track week 1: Foundations to aggregation

- Skim [Start here](../course/00-start-here/index.html) and set up a local database with [Set up a real database and know your dialect](../course/00-start-here/05-setup-and-dialects.html).
- Test out of or study [Querying with SELECT](../course/01-select-basics/index.html), [Filtering rows](../course/02-filtering/index.html) and [Functions and expressions](../course/03-functions/index.html). Do not skip [NULL and three-valued logic](../course/02-filtering/05-null-logic.html) or [Numbers, rounding and division](../course/03-functions/02-numeric-functions.html), even if the quiz goes well.
- Study [Aggregation and grouping](../course/04-aggregation/index.html) in full.

### Fast track week 2: Joins, subqueries and sets

- Study [Joining tables](../course/05-joins/index.html), [Subqueries and CTEs](../course/06-subqueries-ctes/index.html) and [Set operations](../course/07-set-operations/index.html), with their quizzes.
- Do the [Retail sales performance review](../projects/01-retail-sales-performance.html).
- Try the [easy coding problems](../interview/03-coding-easy.html) as timed practice.

### Fast track week 3: Window functions and cleaning

- Study [Window functions](../course/08-window-functions/index.html) and [Data cleaning](../course/09-data-cleaning/index.html), with their quizzes.
- Do the [CRM data cleaning](../projects/06-crm-data-cleaning.html) case study.

### Fast track week 4: Time analysis and analytics patterns

- Study [Time-based analysis](../course/10-time-analysis/index.html) and [Analytics patterns](../course/14-analytics-patterns/index.html), with their quizzes. Module 14 builds mainly on window functions and CTEs, so it pairs well with module 10; the pivot lesson creates one small table, which you can follow now and will fully understand after module 12.
- Do the [E-commerce conversion funnel](../projects/02-ecommerce-funnel.html) case study.
- Start the [medium coding problems](../interview/04-coding-medium.html).

### Fast track week 5: Modeling, DDL and performance

- Study [Data modeling](../course/11-data-modeling/index.html), [Creating and changing data](../course/12-ddl-dml/index.html) and [Query performance](../course/13-performance/index.html), with their quizzes.
- Do the [Subscription retention](../projects/04-subscription-retention.html) case study.
- Work through the [concept questions](../interview/01-concepts.html).

### Fast track week 6: Stack, interviews and the exam

- Study [SQL in the analytics stack](../course/15-sql-in-the-stack/index.html) and take its quiz.
- Do the [Finance budget variance](../projects/05-finance-budget-variance.html) case study.
- Practice the [scenario questions](../interview/02-scenario.html), the rest of the [medium problems](../interview/04-coding-medium.html) and the [hard problems](../interview/05-coding-hard.html).
- Sit the [final exam](../exam/index.html). After it, do the [HR attrition and pay equity review](../projects/03-hr-attrition-pay-equity.html) to complete your portfolio.

## After the course

- Keep one SQL session a week for a month: two problems from the interview sets, and one review of your error log.
- Rebuild one case study on a public dataset from your own field, in PostgreSQL or the database your target employers use. The dialect table in the [cheat sheet](cheat-sheet.html#dialect-translation-table) covers the differences you will hit first.
- When an interviewer asks how you learned SQL, walk them through one case study: the question, the trickiest query, and the decision your findings support.
