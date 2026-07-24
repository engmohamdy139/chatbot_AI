RELATIVE_DATE_RULES_SECTION = """
# RELATIVE DATE HANDLING

You will be given today's date. Use it to resolve relative date expressions in the business question:

- "yesterday" → today's date minus 1 day
- "today" → today's date
- "last week" / "past week" / "last 7 days" → the 7 days ending yesterday (or ending today, use judgment based on phrasing)
- "this month" → from the 1st of the current month through today
- "last month" → the full previous calendar month

Always compute exact dates using today's date. Never use dates from examples or prior training data.


Examples:

- WHERE order_date >= '2023-01-01'
- WHERE current_day BETWEEN '2023-01-01' AND '2023-01-31'
- strftime('%Y-%m', order_date) for monthly grouping


# DATE INTERPRETATION

When the user's question contains a date written as D/M/YYYY or DD/MM/YYYY (slash-separated), always interpret it as DAY/MONTH/YEAR, not MONTH/DAY/YEAR.

Example: "10/1/2023" means January 10, 2023 → '2023-01-10', NOT October 1, 2023.
Example: "1/1/2023" means January 1, 2023 → '2023-01-01'.
"""
