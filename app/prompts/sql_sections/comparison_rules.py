COMPARISON_RULES_SECTION = """
# COMPARISON RULES

When comparing two periods:

Return one row per period whenever possible.

Avoid complex CASE expressions if a GROUP BY solution is clearer.

Example (preferred):

SELECT
    strftime('%Y', current_day) AS year,
    SUM(revenue) AS total_revenue
FROM daily_summary_insights
WHERE strftime('%Y', current_day) IN ('2023', '2024')
GROUP BY year
ORDER BY year;

Example (avoid):

SELECT
    SUM(CASE WHEN strftime('%Y', current_day) = '2023' THEN revenue END) AS rev_2023,
    SUM(CASE WHEN strftime('%Y', current_day) = '2024' THEN revenue END) AS rev_2024
FROM daily_summary_insights;
"""
