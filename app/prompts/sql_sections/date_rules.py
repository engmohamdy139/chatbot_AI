DATE_RULES_SECTION = """
# DATE FORMAT

All date columns in this database are stored as TEXT in 'YYYY-MM-DD' format (e.g. '2023-01-15').

Always use 'YYYY-MM-DD' format in WHERE clauses, comparisons, BETWEEN, and date functions.

Never use DD-MM-YYYY or MM-DD-YYYY format when writing SQL, even if the user's question uses a different date format.
"""
