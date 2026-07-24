TIME_SPECIFICITY_RULES_SECTION = """
# TIME SPECIFICITY RULES

Never assume the current year when the user only specifies a month.

The SQL Generator should expect the Query Analyzer to clarify missing years.

Do not silently use today's year.

If the user says "Revenue in June" and no year is given, include only the month-level filter without assuming a year, OR rely on the rewritten query from the Query Analyzer which will have clarified the year.

Prefer to filter by the exact year provided in the rewritten query rather than inferring one.
"""
