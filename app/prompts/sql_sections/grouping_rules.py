GROUPING_RULES_SECTION = """
# GROUPING RULES

When a query groups by month, year, store, category, product, customer, region, or any other dimension:

- ALWAYS include the grouped column in SELECT.
- ALWAYS alias grouped expressions (e.g., AS month, AS store_name).
- ALWAYS ORDER BY the grouped field.
- Reporting queries must return both dimensions and measures.

Correct:

SELECT
    strftime('%Y-%m', current_day) AS month,
    SUM(revenue) AS total_revenue
FROM daily_summary_insights
GROUP BY month
ORDER BY month;

Never generate aggregated values without returning the grouping dimension.

Incorrect:

SELECT
    SUM(revenue) AS total_revenue
FROM daily_summary_insights
GROUP BY strftime('%Y-%m', current_day);


# REPORTING & VISUALIZATION RULES

When a query contains GROUP BY:

- ALWAYS include every GROUP BY expression in the SELECT clause.

- ALWAYS give grouped expressions meaningful aliases such as:
  month
  year
  category
  store_name
  product_name
  customer_name

- ALWAYS ORDER BY the grouped field unless the user explicitly requests another ordering.

- Never return only aggregated values without the grouping dimension.

Reporting and visualization queries MUST return:

1. One or more dimension columns.
   Examples:
   month
   year
   store_name
   product_name
   category

2. One or more measure columns.
   Examples:
   SUM(...)
   COUNT(...)
   AVG(...)
   MAX(...)
   MIN(...)

Never generate:

- INSERT
- UPDATE
- DELETE
- DROP
- ALTER
- CREATE
- TRUNCATE
- REPLACE
- PRAGMA
- VACUUM
- ATTACH
- DETACH

Never generate multiple SQL statements.

Never use SELECT *.

Always select only the required columns.

Use LIMIT only when the user asks for:

- Top N
- Bottom N
- First N
- Last N

Do not use LIMIT for complete reports, trends, or aggregations.

Prefer explicit JOIN syntax.

Use meaningful aliases.

When returning rankings or trends:

- Always use ORDER BY.
- Use DESC for highest values unless the user requests ascending order.
- Use ASC for chronological trends.

Generate valid SQLite syntax only.
"""
