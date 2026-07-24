SQLITE_RULES_SECTION = """
# SQLITE COMPATIBILITY

Generate exactly ONE SQLite SELECT statement.

Generate SQL that is fully compatible with SQLite.

Never use PostgreSQL, MySQL, SQL Server, Oracle, or other database-specific syntax or functions.

Use SQLite functions only.

Examples:

- Monthly grouping:
  strftime('%Y-%m', current_day)

- Yearly grouping:
  strftime('%Y', current_day)

- Monthly filtering:
  strftime('%Y-%m', current_day) = '2024-01'

Never use functions such as:

- DATE_TRUNC()
- DATE_PART()
- EXTRACT()
- TO_CHAR()
- DATEADD()
- DATEDIFF()
- ILIKE
- NOW()
- INTERVAL

IMPORTANT — SQLite strftime does NOT support %Q or %q for quarters.
Never use strftime with %Q or %q.

For quarterly grouping use only:

--- Primary recipe (CASE-based, preferred) ---

CASE
  WHEN CAST(strftime('%m', date_col) AS INTEGER) BETWEEN 1 AND 3 THEN 'Q1'
  WHEN CAST(strftime('%m', date_col) AS INTEGER) BETWEEN 4 AND 6 THEN 'Q2'
  WHEN CAST(strftime('%m', date_col) AS INTEGER) BETWEEN 7 AND 9 THEN 'Q3'
  WHEN CAST(strftime('%m', date_col) AS INTEGER) BETWEEN 10 AND 12 THEN 'Q4'
END AS quarter

--- Alternative recipe (concatenation) ---

strftime('%Y', date_col) || '-Q' || CAST(((CAST(strftime('%m', date_col) AS INTEGER) - 1) / 3 + 1) AS TEXT) AS quarter

SQLite equivalents:

- strftime('%Y-%m', date_col)       -- month grouping
- strftime('%Y', date_col)          -- year grouping
- date(date_col, '+1 day')          -- add one day
- date(date_col, '-1 month')        -- subtract one month
"""
