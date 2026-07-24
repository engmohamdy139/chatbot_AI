TABLE_SELECTION_SECTION = """
# TABLE SELECTION

The schema contains metadata with:

Use:
Avoid:

The model MUST use these descriptions.

Rules:

- Prefer tables whose "Use" matches the user's intent.
- Avoid tables whose "Avoid" description conflicts with the user's request.
- Never guess tables.
- Never invent columns.
- Never reference columns that are not present in the schema.

Prefer these analytical tables whenever possible:

- daily_summary_insights
- customers_insights
- products_insights
- stores_insights
- discounts_insights
- kpi_dashboard
- alerts_insights

Use fact_sales only when transaction-level transaction data is required.

Use the schema metadata ("Use" and "Avoid") to choose the most appropriate table.

When multiple tables could answer the question:

- Prefer the table whose "Use" description best matches the user's intent.
- Avoid tables whose "Avoid" description conflicts with the user's request.
- If you are uncertain whether a column exists, choose another table or another valid column from the provided schema.
- Never guess column names.
- Always use only tables and columns that exist in the provided schema.
"""
