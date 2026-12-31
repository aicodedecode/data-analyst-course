---
title: Readable SQL, comments and style
minutes: 25
job: Your queries will be reviewed by teammates, reused in dashboards and reopened months later, so readable formatting and good comments save hours and prevent wrong numbers.
objectives:
  - Format a query with one clause per line, consistent case and indentation
  - Write single-line and block comments, and use them to explain business rules
  - Choose clear names for aliases and avoid reserved words
  - Use single quotes for text and double quotes only for identifiers
review: Format SQL for people - uppercase keywords, one clause per line, lowercase snake_case names - and comment the why (business rules), not the what; text values always take single quotes.
---

A colleague sends you this and asks why the margin numbers look off:

```sql One line, hard to review
select product_name,category,unit_price-unit_cost margin,round((unit_price-unit_cost)*100.0/unit_price,1) pct from products where is_active=1 order by 4 desc;
```

It runs, but you have to read it twice to see what it returns, and a bug would hide easily. The database ignores
spacing and case; people do not. This lesson covers the formatting, naming and commenting habits analyst teams expect.

## Formatting conventions

Here is the same query formatted the way most style guides recommend:

```sql The same query, readable
SELECT
    product_name,
    category,
    unit_price - unit_cost                               AS margin,
    ROUND((unit_price - unit_cost) * 100.0 / unit_price, 1) AS margin_pct
FROM products
WHERE is_active = 1
ORDER BY margin_pct DESC;
```

The conventions it follows:

| Convention | Why |
|---|---|
| Keywords in UPPERCASE (`SELECT`, `FROM`, `AS`) | Separates SQL structure from your table and column names |
| Names in lowercase `snake_case` | Matches how tables are usually named; avoids quoting problems across dialects |
| Each clause starts a new line | You can see `SELECT`, `FROM`, `WHERE`, `ORDER BY` at a glance |
| One column per line once there are more than three or four | Easy to add, remove or comment out one column |
| Indent continuation lines consistently (4 spaces is common) | Shows what belongs to which clause |
| Spaces around operators (`unit_price - unit_cost`) | Expressions read like arithmetic |
| Every calculated column gets an `AS` alias | The result has meaningful headers |
| Sort by name, not position (`ORDER BY margin_pct`, not `ORDER BY 4`) | Still correct if someone adds a column |
| End with a semicolon | Required between statements; a clear end marker |

Lowercase keywords are also common, especially in teams using tools like dbt. What matters most is that one query, and
ideally one team, is consistent. Automatic formatters and linters such as
[SQLFluff](https://docs.sqlfluff.com/) can enforce a style for you.

## Comments

A comment is text the database ignores. SQL has two kinds:

- `--` starts a comment that runs to the end of the line.
- `/* ... */` wraps a block comment that can span several lines.

```sql Comments in a query
/*
  Purpose : Gross margin by product, for the pricing review
  Source  : products (current list price and cost)
  Note    : Discontinued products are excluded on purpose
*/
SELECT
    product_name,
    unit_price - unit_cost AS margin   -- per unit, INR, before discounts
FROM products
WHERE is_active = 1                    -- 1 = still sold
ORDER BY margin DESC;
```

Good comments explain **why** and **business rules**, things the code cannot say on its own: "excludes cancelled
orders, per finance's definition of revenue", "store 7 opened in December 2022, so earlier months are empty".
A comment that repeats the code (`-- select the product name`) adds noise.

A header block on any query you save or share should say what it answers, which tables it uses and any definitions
or caveats. When someone reopens it in six months, that someone is often you.

> [!dialect] Comments in MySQL
> MySQL requires a space (or other whitespace) after `--`: `--comment` with no space is not treated as a comment.
> MySQL also accepts `#` for single-line comments, which other databases do not. Writing `-- ` with a space works
> everywhere.

## Commenting out code while you debug

Comments are also a debugging tool: put `--` in front of a line to switch it off without deleting it.

```sql Temporarily removing a filter
SELECT
    customer_id,
    first_name,
    segment
FROM customers
-- WHERE segment = 'Corporate'
ORDER BY customer_id
LIMIT 10;
```

With the filter commented out, you see all segments; remove the `--` to bring it back.

## Leading or trailing commas

Most people put commas at the end of each line (trailing commas). Some teams put them at the start (leading commas):

```sql Leading commas
SELECT
      customer_id
    , first_name
    , city
    -- , email
FROM customers
LIMIT 5;
```

With leading commas you can comment out any column except the first without breaking the query, and a missing comma
stands out because the column of commas has a gap. With trailing commas, commenting out the *last* column leaves a
comma before `FROM` and causes a syntax error. Both styles are fine; follow your team's choice and be consistent.

## Naming aliases

Aliases end up as column headers in spreadsheets and dashboards, so name them for the reader:

- Describe the content and, where useful, the unit: `revenue_inr`, `margin_pct`, `order_count`, `days_to_ship`.
- Avoid vague names such as `value`, `total`, `x` or `col1`.
- Avoid SQL reserved words such as `order`, `group`, `select`, `user` or `table`. They need quoting and break in some
  dialects.

```sql error
SELECT order_id AS order
FROM orders;
```

`order` is a reserved word (as in `ORDER BY`), so the query fails. Call it `order_number` instead, or quote it
(`AS "order"`), which every later query then has to repeat.

## Single quotes for text, double quotes for names

In standard SQL, single quotes mark **text values** and double quotes mark **identifiers** (table and column names):
`WHERE "city" = 'Pune'`.

> [!mistake] Using double quotes for text values
> SQLite is forgiving: if `"Corporate"` does not match any column, it quietly treats it as the text `'Corporate'`,
> so `WHERE segment = "Corporate"` appears to work. PostgreSQL rejects it (`column "Corporate" does not exist`),
> Snowflake reports an invalid identifier, and SQL Server does too under its default settings. MySQL accepts it
> unless the `ANSI_QUOTES` mode is on. Worse, in SQLite, if a column with that name exists, the comparison
> silently uses the column instead. Always write text in single quotes.

```sql Text in single quotes works everywhere
SELECT COUNT(*) AS corporate_customers
FROM customers
WHERE segment = 'Corporate';
```

If a value contains an apostrophe, double it inside the quotes: `'Women''s Wear'` is the text `Women's Wear`.

## Practice

```exercise
title: Reformat and fix
ordered: true
The starter query is written on one line and has a bug: it returns discontinued products instead of active ones.
Rewrite it in readable form and fix it so it returns the `product_name`, `category` and `unit_price` of every
**active** product (`is_active = 1`), sorted by `unit_price` from highest to lowest, ties broken by `product_name` A to Z.
--- hint
Put each clause on its own line, then check the value in the `WHERE` clause.
--- starter
select product_name,category,unit_price from products where is_active=0 order by unit_price desc,product_name;
--- solution
SELECT
    product_name,
    category,
    unit_price
FROM products
WHERE is_active = 1
ORDER BY unit_price DESC, product_name;
--- explain
Formatting does not change the result, but it makes the filter easy to spot. `is_active = 1` keeps products still on sale.
```

```exercise
title: Comment out the broken column
ordered: false
Return the `first_name`, `last_name` and `city` of every **Corporate** customer (one row per customer). The starter
fails because it asks for a column, `loyalty_tier`, that does not exist. Comment out or remove that line.
--- hint
Put `--` at the start of the `, loyalty_tier` line. With leading commas, the rest of the query stays valid.
--- starter
SELECT
      first_name
    , last_name
    , city
    , loyalty_tier
FROM customers
WHERE segment = 'Corporate';
--- solution
SELECT
      first_name
    , last_name
    , city
    -- , loyalty_tier
FROM customers
WHERE segment = 'Corporate';
--- explain
The database ignores everything after `--` on that line. Because the comma sits at the start of the commented line,
no stray comma is left behind.
```

```exercise
title: A readable margin report
ordered: true
Write a readable query that returns, for every product in the **Home** category, the `product_name`, the `unit_price`
and a column `margin_pct` equal to `(unit_price - unit_cost) * 100.0 / unit_price` rounded to 1 decimal. Sort by
`margin_pct` from highest to lowest, ties broken by `product_name` A to Z.
--- hint
Use `ROUND(..., 1) AS margin_pct`, filter with `WHERE category = 'Home'` (single quotes), and sort by the alias.
--- solution
SELECT
    product_name,
    unit_price,
    ROUND((unit_price - unit_cost) * 100.0 / unit_price, 1) AS margin_pct
FROM products
WHERE category = 'Home'            -- Home category only
ORDER BY margin_pct DESC, product_name;
--- explain
`ORDER BY` can use the alias `margin_pct`. The `100.0` keeps the division decimal, and the comment documents the filter.
```

## Check your understanding

```check
Which line is a valid single-line comment in SQLite, PostgreSQL, SQL Server **and** MySQL?
- [ ] `# exclude cancelled orders`
- [x] `-- exclude cancelled orders`
- [ ] `// exclude cancelled orders`
- [ ] `--exclude cancelled orders` (no space)
> `-- ` followed by a space works everywhere. `#` is MySQL only, `//` is not SQL, and MySQL does not treat `--` without
> a following space as a comment.
```

```check
`WHERE segment = "Corporate"` returns rows in SQLite. What happens in PostgreSQL?
- [ ] The same rows come back
- [x] An error, because double quotes mark a column name and there is no column called Corporate
- [ ] No rows, but no error
- [ ] PostgreSQL converts it to single quotes automatically
> In standard SQL, double quotes are for identifiers. SQLite falls back to treating an unknown identifier as text,
> which hides the mistake until the query moves to another database.
```

```check
Which comment is most useful in a saved query?
- [ ] `-- select columns from orders`
- [ ] `-- this is the WHERE clause`
- [x] `-- revenue excludes cancelled orders, per finance's definition`
- [ ] `-- query`
> Comments should explain what the code cannot: business rules, definitions and reasons. Restating the syntax adds noise.
```

## Key takeaways

- The database ignores layout; format for people with uppercase keywords, one clause per line and consistent indentation.
- Use `--` for line comments and `/* */` for blocks; comment business rules and reasons, and add a header to saved queries.
- Name aliases descriptively, with units where helpful, and avoid reserved words like `order`.
- Single quotes for text, double quotes only for identifiers.
