---
title: How this course works
minutes: 15
job: Analysts who get good at SQL fast do it by writing queries every week against real business data, which is exactly how this course is built.
objectives:
  - Name the parts of a lesson and what each one is for
  - Run a query in the lesson editor and read its result
  - Explain how exercises are checked by comparing result sets
  - Plan a weekly study pace that will finish the course
review: Every lesson has objectives, runnable examples, auto-checked exercises and self-checks; type the queries yourself and come back for Review today.
---

You want to become a data analyst who can answer business questions with SQL, without needing someone else to pull
the numbers for you. This course takes you from your first `SELECT` to the patterns used in analyst interviews and
take-home tests. This lesson shows how each page works so you can spend your time on SQL, not on the website.

## The anatomy of a lesson

Every lesson follows the same order, so you always know where you are.

| Part | What it is for |
|---|---|
| Objectives | The 2 to 4 things you can do after the lesson. Read them first and check yourself against them at the end. |
| Concept sections | One idea per section, explained in plain words, each with runnable examples. |
| Common mistake | A callout with the error most learners make on this topic, and how to avoid it. |
| Dialect notes | Where PostgreSQL, SQL Server or MySQL write the same thing differently. |
| Practice | Exercises that are checked automatically, from easy to harder. |
| Check your understanding | Short multiple-choice questions with an explanation for every answer. |
| Key takeaways | A few bullets to reread before the next lesson. |

The header of each lesson also shows an estimated study time and a one-line note on where the topic shows up in a
real analyst's week.

## The runnable editor

Every SQL block with a **Run** button is a live editor connected to the Brightcart database. You can change the
query and run it again as often as you like. Try it now: this query lists Brightcart's departments.

```sql Your first query
SELECT department_name, location
FROM departments;
```

The result is a table with one row per department and two columns, `department_name` and `location`. Now edit the
query: add `, annual_budget` after `location` and run it again. You will see a third column.

Each run starts from a fresh copy of the database. Nothing you type can break the data or affect another lesson,
so experiment freely.

```sql Experiment here: the five most expensive products
SELECT product_name, category, unit_price
FROM products
ORDER BY unit_price DESC
LIMIT 5;
```

You have not learned `ORDER BY` or `LIMIT` yet. Run the block anyway: reading a query before you can write it is
a skill you will use every day at work, when you open a colleague's report or an old dashboard.

## How exercises are checked

An exercise gives you a business question and an empty or partly written editor. When you submit, the site runs
your query and the model solution on the same data and compares the two **result sets**:

- The values must match. Numbers are compared to 2 decimal places, and an empty value (`NULL`) matches `NULL`.
- Column names and column order do not matter, so `SELECT city, first_name` and `SELECT first_name, city` both pass
  if the task asks for those two columns.
- Row order matters only when the task says to sort. Then the prompt tells you exactly how.

This means there is more than one correct query. If your result matches, you are right, even if your SQL looks
different from the model solution. Each exercise also has a hint and, after you finish, an explanation of the
solution.

> [!mistake] Copying the solution instead of typing it
> Reading a solution and nodding along feels like learning but is not. Type every query yourself, run it, break it on
> purpose and read the error. Use the hint before the solution, and if you do look at the solution, close it and
> write the query again from memory.

## Self-checks, Review today and quizzes

- **Check your understanding** questions at the end of each lesson test the idea, not the syntax. Every answer,
  right or wrong, shows an explanation.
- **Review today** is a panel that brings back the key takeaway of lessons you finished 1, 3, 7 and 14 days ago.
  Short, spaced reviews like this are what move a fact into long-term memory. It takes two minutes; do it before
  starting a new lesson.
- **Module quizzes** close each module with 10 to 12 questions that mix recall, predicting what a query returns,
  spotting bugs and choosing the right approach.

## Case studies, the final exam and the certificate

Later in the course you will work through **case studies**: a stakeholder brief, real tables and a chain of tasks
that ends in findings you write up. Each one comes with a README template so you can publish it as a portfolio
project, which is what hiring managers ask to see.

The **final exam** covers the whole course with questions and SQL problems at interview level. When you meet
the requirements shown on the certificate page, you can download a **certificate** of completion.

## How to pace yourself

The course is designed for **6 to 8 hours a week for about 12 weeks**. A steady rhythm beats weekend marathons:

| Day | Suggested work |
|---|---|
| 4 or 5 days a week | One or two lessons (25 to 45 minutes each), starting with Review today |
| End of each module | The module quiz, then redo any exercise you got wrong |
| Every 3 to 4 weeks | A case study, written up as if for your manager |

> [!tip] Keep a query notebook
> Save every query you are proud of in a text file or a notes app, with one line on the business question it answers.
> By the end of the course you will have your own reference of patterns for interviews and for the job.

## Practice

```exercise
title: Run your first exercise
ordered: false
Return the `department_name` and `annual_budget` of every Brightcart department (one row per department).
--- hint
List the two column names after `SELECT`, separated by a comma, and put the table name `departments` after `FROM`.
--- starter
SELECT department_name
FROM departments;
--- solution
SELECT department_name, annual_budget
FROM departments;
--- explain
`SELECT` names the columns you want and `FROM` names the table. The checker ignores column order, so
`SELECT annual_budget, department_name` passes too.
```

```exercise
title: Every column of the stores table
ordered: false
Return **every column** of the `stores` table (one row per store).
--- hint
`SELECT *` means "all columns". The table is called `stores`.
--- solution
SELECT *
FROM stores;
--- explain
`*` is shorthand for every column in the table, in the order they were defined. It is handy for a first look at a
small table.
```

## Check your understanding

```check
Your query returns the right rows and values, but your columns are in a different order from the model solution and
the task did not ask for any sorting. What happens when you submit?
- [x] It passes, because column order and row order are not compared for this task
- [ ] It fails, because the columns must be in the same order as the solution
- [ ] It fails, because the rows must always be in the same order as the solution
- [ ] It passes only if your column names match the solution exactly
> The checker compares values. Column names and order are ignored, and row order counts only when the task says to sort.
```

```check
What is the purpose of the Review today panel?
- [ ] To list exercises you have not attempted yet
- [x] To bring back key takeaways from lessons you finished days ago, so they stick
- [ ] To reset the database to its original state
- [ ] To show the solutions to the module quiz
> Spaced review (1, 3, 7 and 14 days after a lesson) strengthens memory far more than rereading on the same day.
```

```check
Which study plan best matches how the course is designed?
- [ ] Watch all the lessons in one weekend, then do the exercises
- [x] About 6 to 8 hours a week over roughly 12 weeks, typing every query yourself
- [ ] Read the solutions first so you know what correct SQL looks like
- [ ] Skip the self-checks and do only the final exam
> Regular practice with your own typing, plus spaced review, is what builds the skill an employer will test.
```

## Key takeaways

- Each lesson moves from objectives to examples, a common mistake, practice and self-checks.
- Exercises compare your result set with the solution's: values must match, column order does not.
- Type every query yourself and start each session with Review today.
- Plan for 6 to 8 hours a week for about 12 weeks.
