@module 00-start-here
title: Start here: Excel in the analyst job
short: Start here
summary: Why Excel is still the tool every analyst uses daily, which version you need, and how to get the most out of this track.
outcomes: Explain where Excel fits next to SQL and Power BI | Set up Excel (Microsoft 365, Excel for the web or Excel 2021/2024) and know which functions each version has | Use the lessons, checks, quizzes and projects in the right order
@lesson excel-for-analysts | Excel in the data analyst job | 10
summary: What analysts actually do in Excel, and why it comes before SQL and Power BI in this course.

Ask ten data analysts which tool they open first in the morning and most will say Excel. Job descriptions for Data Analyst, MIS Analyst, Business Analyst and Reporting Analyst roles in India list it more often than any other skill, usually as "advanced Excel": lookups, PivotTables, dashboards and data cleaning.

## What the work looks like

| Task | What you do in Excel | Where it is taught |
|---|---|---|
| Monthly MIS report | Pull an export, clean it, summarise it with SUMIFS or a PivotTable, chart it | Modules 3, 8, 9 |
| "Can you check these numbers?" | Reconcile two lists with XLOOKUP and conditional formatting | Modules 2, 5 |
| Ad-hoc question from a manager | Filter, sort, FILTER/UNIQUE, a quick chart | Modules 1, 7, 9 |
| Target and incentive sheets | IF/IFS rules, approximate-match commission tiers | Modules 4, 5 |
| Budget or pricing scenario | Goal Seek, data tables, Solver | Module 10 |

## Why Excel first

Excel teaches the ideas every other tool uses: a **table** of rows and columns, **filtering**, **grouping and aggregating**, **joining** two tables on a key, and **calculated columns versus summaries**. SQL writes the same ideas as queries (`WHERE`, `GROUP BY`, `JOIN`), and Power BI uses them in Power Query and DAX. Learn them once with the data in front of you and the next two tracks go faster.

:::tip The analyst habit
Before any formula, ask: what is one row of this data (an order, an employee, a day)? Most Excel mistakes come from mixing grains, such as adding a monthly total to a list of orders.
:::

## Exercise

Open any spreadsheet you have used recently (a bank statement export works). Write down what one row represents, which columns are numbers you could add up, and which are categories you could group by.

+++ Show a model answer
For a bank statement: one row is one transaction. *Amount* (debit and credit) can be summed; *Date* can be grouped by month; *Description* or *Category* can be grouped. The balance column should not be summed: it is a running total, a different grain.
+++

@lesson setup | Set up Excel and know your version | 12
summary: Which Excel you need, what is free, and which functions arrived in which version.

You can do this whole track in **Microsoft 365** (the subscription desktop app) or in **Excel for the web**, which is free with a Microsoft account at office.com. Excel 2021 and Excel 2024 (one-time purchase) cover almost everything. Excel 2016 and 2019 miss the newer functions.

| Feature | 365 and web | Excel 2024 | Excel 2021 | Excel 2019 and older |
|---|---|---|---|---|
| XLOOKUP, FILTER, SORT, UNIQUE, SEQUENCE | Yes | Yes | Yes | No |
| LET | Yes | Yes | Yes | No |
| LAMBDA, TEXTBEFORE, TEXTAFTER, TEXTSPLIT, VSTACK | Yes | Yes | No | No |
| Power Query (Get & Transform) | Yes (web: limited) | Yes | Yes | Yes (2016+) |
| Power Pivot / Data Model | Desktop on Windows | Windows | Windows | Windows (most editions) |
| Solver add-in | Desktop; web via add-in | Yes | Yes | Yes |

:::note Mac users
Excel for Mac has the same functions as Windows in Microsoft 365. Power Pivot is not available on Mac, and some shortcuts differ: Cmd usually replaces Ctrl, and **Cmd+T** toggles absolute references instead of F4.
:::

## Settings worth changing on day one

1. **File > Options > Formulas**: keep *Automatic* calculation on.
2. **File > Options > Advanced**: turn on *Automatically insert a decimal point* only if you know you want it (most people do not).
3. Show the **Developer** tab only if you need it; this track does not.
4. Set your regional format (Control Panel on Windows) to English (India) if you want ₹ and the lakh grouping 1,00,000 by default.

## Exercise

Open Excel and type `=XLOOKUP(1, {1,2}, {"yes","no"})` in any cell. What happens?

+++ Show the answer
If you see **yes**, your Excel has XLOOKUP and dynamic arrays, and every lesson will work. If you see `#NAME?`, your version is older than 2021: use Excel for the web (free) for this track.
+++

@lesson how-to-use | How to use this track | 8
summary: Read, do, check, review: how the lessons, quizzes, projects and exam fit together.

Each lesson has the same shape:

1. **On the job** and **By the end you can**: why it matters and what you will be able to do.
2. **Worked examples**: a small sheet with column letters and row numbers, the formulas, and the results. The results on the page are computed from that data by a script, so what you get in Excel should match exactly. Type the data in and try it.
3. **Your turn: finish it**: a formula with a blank (`___`) to complete before you look at the answer.
4. **Exercise**: a task with a hidden solution.
5. **Check yourself**: two or three quick questions. They come back in *Review today* after 1, 3, 7 and 14 days, which is how the ideas stick.

Each module ends with a **quiz** (70% to pass) that mixes in questions from earlier modules. After module 11, take the **final exam** and build the three **portfolio projects**. Finish everything to unlock the track certificate.

:::tip Pace
About 3 to 5 hours a week gets you through in 6 to 8 weeks. Two short sessions beat one long one.
:::

## Exercise

Decide your weekly slots now and put them in your calendar: two or three sessions of 45 to 60 minutes.

+++ Show a suggestion
For example: Tuesday and Thursday 8:00 to 8:45 pm for lessons, Saturday morning for the module quiz and an exercise or project task.
+++

@quiz
Q: Which statement best describes why this course teaches Excel before SQL and Power BI?
- Excel is going away, so learn it quickly first
* Excel shows the same core ideas (filter, group, aggregate, join) with the data in front of you
- SQL and Power BI need Excel installed to run
- Power BI cannot read anything except Excel files
E: Filtering, grouping, aggregating and joining are the same ideas in all three tools; Excel makes them visible.
Q: Your Excel shows #NAME? for =XLOOKUP(...). What is the most likely cause?
- The lookup value is missing
* The Excel version is older than 2021, so XLOOKUP does not exist
- Calculation is set to manual
- The sheet is protected
E: #NAME? means Excel does not recognise a function name. XLOOKUP needs Excel 2021, 2024, Microsoft 365 or Excel for the web.
Q: A bank statement has a running Balance column. Why should you not SUM it?
- Balances are text
* Each balance already includes all earlier transactions, so adding them counts money many times
- SUM ignores negative numbers
- Excel cannot sum more than 1,000 rows
E: A running balance is a cumulative value at a different grain from the individual transactions.
Q: Which of these needs Excel 365, Excel 2024 or the web version rather than Excel 2021?
- XLOOKUP
- FILTER
* TEXTBEFORE
- LET
E: TEXTBEFORE, TEXTAFTER, TEXTSPLIT and LAMBDA arrived after Excel 2021.
Q: On a Mac, which shortcut toggles a cell reference between relative and absolute?
- F4
* Cmd+T
- Ctrl+Shift+4
- Option+A
E: F4 does this on Windows; Excel for Mac uses Cmd+T.
