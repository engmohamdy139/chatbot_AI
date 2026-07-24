"""Generate 50+ YAML conversation scenario files."""

from __future__ import annotations

import os
from typing import Any, Dict, List

import yaml

SCENARIOS_DIR = os.path.join(
    os.path.dirname(__file__), "scenarios"
)


def write_scenario(data: Dict[str, Any], count: int) -> str:
    name = data["name"]
    safe = name.lower().replace(" ", "_").replace("-", "to_").replace("—", "").replace("__", "_")
    safe = safe.replace(",", "").replace("'", "").replace("(", "").replace(")", "")
    safe = safe.strip("_")
    filename = f"{safe}.yaml"
    filepath = os.path.join(SCENARIOS_DIR, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        yaml.dump(data, f, default_flow_style=False, allow_unicode=True, sort_keys=False)
    return filename


scenarios: List[Dict[str, Any]] = []

# 1-3: Revenue -> Time -> Draw
for spec, q_spec, q_draw in [
    ("january", "Only January", "Show monthly revenue for Jan 2024"),
    ("q1", "Only Q1", "Show monthly revenue for Q1 2024"),
    ("march", "Only March", "Show monthly revenue for Mar 2024"),
]:
    scenarios.append({
        "name": f"Revenue to {spec.title()} to Draw",
        "turns": [
            {"user": "Show monthly revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "month", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
            {"user": q_spec, "expected_question": q_draw, "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
            {"user": "Draw it", "expected_question": f"{q_draw} chart", "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
        ],
    })

# 4-5: Revenue -> Compare
scenarios.append({
    "name": "Revenue - Compare with 2023",
    "turns": [
        {"user": "Show monthly revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "month", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
        {"user": "Compare with 2023", "expected_question": "compare revenue by month in 2024 with 2023", "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
    ],
})

scenarios.append({
    "name": "Revenue - Compare with previous year",
    "turns": [
        {"user": "Show quarterly profit for 2024", "analysis": {"intent": "Profit Analysis", "metric": "profit", "group_by": "quarter", "time_period": "2024"}, "expected_state": {"metric": "profit", "group_by": "quarter", "time_period": "2024"}},
        {"user": "Compare with previous year", "expected_question": "compare profit by quarter in 2024 with previous period", "expected_state": {"metric": "profit", "group_by": "quarter", "time_period": "2024"}},
    ],
})

# 6: Revenue -> Use profit instead
scenarios.append({
    "name": "Revenue - Use profit instead",
    "turns": [
        {"user": "Show monthly revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "month", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
        {"user": "Use profit instead", "expected_question": "profit by month in 2024", "expected_state": {"metric": "profit", "group_by": "month", "time_period": "2024"}},
    ],
})

# 7: Revenue -> Use sales instead (synonym maps to "revenue" — same metric)
scenarios.append({
    "name": "Revenue - Use sales instead",
    "turns": [
        {"user": "Show monthly revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "month", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
        {"user": "Use sales instead", "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
    ],
})

# 8-10: Revenue -> Same for stores / products / customers
for entity, entity_name in [("stores", "store"), ("products", "product"), ("customers", "customer")]:
    scenarios.append({
        "name": f"Revenue - Same for {entity}",
        "turns": [
            {"user": "Show revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "time_period": "2024"}, "expected_state": {"metric": "revenue", "time_period": "2024"}},
            {"user": f"Same for {entity}", "expected_question": f"revenue by {entity_name} in 2024", "expected_state": {"metric": "revenue", "time_period": "2024"}},
        ],
    })

# 11: Revenue -> Discounted orders
scenarios.append({
    "name": "Revenue - Only discounted orders",
    "turns": [
        {"user": "Show revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "time_period": "2024"}, "expected_state": {"metric": "revenue", "time_period": "2024"}},
        {"user": "Only discounted orders", "expected_question": "revenue only discounted orders in 2024", "expected_state": {"metric": "revenue", "time_period": "2024"}},
    ],
})

# 12-13: Revenue -> Draw chart types
for chart_keyword, chart_name in [("Draw line chart", "line"), ("Draw bar chart", "bar")]:
    scenarios.append({
        "name": f"Revenue - {chart_name.title()} chart",
        "turns": [
            {"user": "Show monthly revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "month", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
            {"user": chart_keyword, "expected_question": "show revenue by month chart for 2024", "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
        ],
    })

# 14-16: Profit flows
scenarios.append({
    "name": "Profit - Only March - Draw",
    "turns": [
        {"user": "Show profit by month for 2024", "analysis": {"intent": "Profit Analysis", "metric": "profit", "group_by": "month", "time_period": "2024"}, "expected_state": {"metric": "profit", "group_by": "month", "time_period": "2024"}},
        {"user": "Only March", "expected_question": "profit by month for Mar 2024", "expected_state": {"metric": "profit", "group_by": "month", "time_period": "2024"}},
        {"user": "Draw it", "expected_question": "profit by month for Mar 2024 chart", "expected_state": {"metric": "profit", "group_by": "month", "time_period": "2024"}},
    ],
})

scenarios.append({
    "name": "Profit - Compare with 2022",
    "turns": [
        {"user": "Show quarterly profit for 2024", "analysis": {"intent": "Profit Analysis", "metric": "profit", "group_by": "quarter", "time_period": "2024"}, "expected_state": {"metric": "profit", "group_by": "quarter", "time_period": "2024"}},
        {"user": "Compare with 2022", "expected_question": "compare profit by quarter in 2024 with 2022", "expected_state": {"metric": "profit", "group_by": "quarter", "time_period": "2024"}},
    ],
})

scenarios.append({
    "name": "Profit - Use revenue instead",
    "turns": [
        {"user": "Show monthly profit for 2024", "analysis": {"intent": "Profit Analysis", "metric": "profit", "group_by": "month", "time_period": "2024"}, "expected_state": {"metric": "profit", "group_by": "month", "time_period": "2024"}},
        {"user": "Use revenue instead", "expected_question": "revenue by month in 2024", "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
    ],
})

# 17: Store -> Change metric -> Draw
scenarios.append({
    "name": "Store - Change metric - Draw",
    "turns": [
        {"user": "Show revenue by store for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "store", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "store", "time_period": "2024"}},
        {"user": "Use profit instead", "expected_question": "profit by store in 2024", "expected_state": {"metric": "profit", "group_by": "store", "time_period": "2024"}},
        {"user": "Draw it", "expected_question": "profit by store in 2024 chart", "expected_state": {"metric": "profit", "group_by": "store", "time_period": "2024"}},
    ],
})

# 18: Product -> Quarter -> Compare
scenarios.append({
    "name": "Product - Quarter - Compare",
    "turns": [
        {"user": "Show revenue by product for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "product", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "product", "time_period": "2024"}},
        {"user": "Only Q3", "expected_question": "revenue by product for Q3 2024", "expected_state": {"metric": "revenue", "group_by": "product", "time_period": "2024"}},
        {"user": "Compare with Q2", "expected_question": "compare revenue by product for Q3 2024 with previous period", "expected_state": {"metric": "revenue", "group_by": "product", "time_period": "2024"}},
    ],
})

# 19-20: Multiple sessions
scenarios.append({
    "name": "Multiple sessions — Session A Revenue",
    "session_id": "session_a",
    "turns": [
        {"user": "Show revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "time_period": "2024"}, "expected_state": {"metric": "revenue", "time_period": "2024"}},
    ],
})

scenarios.append({
    "name": "Multiple sessions — Session B Profit",
    "session_id": "session_b",
    "turns": [
        {"user": "Show profit for 2023", "analysis": {"intent": "Profit Analysis", "metric": "profit", "time_period": "2023"}, "expected_state": {"metric": "profit", "time_period": "2023"}},
    ],
})

# 21: Unknown follow-up
scenarios.append({
    "name": "Unknown follow-up unchanged",
    "turns": [
        {"user": "Show revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "time_period": "2024"}, "expected_state": {"metric": "revenue", "time_period": "2024"}},
        {"user": "Interesting...", "expected_question": "Interesting...", "expected_state": {"metric": "revenue", "time_period": "2024"}},
    ],
})

# 22-23: Revenue -> Plot it / Show graph
scenarios.append({
    "name": "Revenue - Plot it",
    "turns": [
        {"user": "Show monthly revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "month", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
        {"user": "Plot it", "expected_question": "show revenue by month chart for 2024", "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
    ],
})

scenarios.append({
    "name": "Revenue - Show graph",
    "turns": [
        {"user": "Show revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "time_period": "2024"}, "expected_state": {"metric": "revenue", "time_period": "2024"}},
        {"user": "Show graph", "expected_question": "show revenue chart for 2024", "expected_state": {"metric": "revenue", "time_period": "2024"}},
    ],
})

# 24-35: Only -> month variations
for month in ["Jan", "Feb", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]:
    month_lower = month.lower()
    scenarios.append({
        "name": f"Revenue - Only {month}",
        "turns": [
            {"user": "Show revenue by month for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "month", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
            {"user": f"Only {month_lower}", "expected_question": f"revenue by month for {month} 2024", "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
        ],
    })

# 36: Same analysis by category
scenarios.append({
    "name": "Revenue - Same analysis by category",
    "turns": [
        {"user": "Show revenue by store for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "store", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "store", "time_period": "2024"}},
        {"user": "Same for customers", "expected_question": "revenue by customer in 2024", "expected_state": {"metric": "revenue", "time_period": "2024"}},
    ],
})

# 37: Empty question passthrough
scenarios.append({
    "name": "Empty question passthrough",
    "turns": [
        {"user": "Show revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "time_period": "2024"}, "expected_state": {"metric": "revenue", "time_period": "2024"}},
        {"user": "", "expected_question": ""},
    ],
})

# 38-39: Filter only
scenarios.append({
    "name": "Revenue - Filter premium only",
    "turns": [
        {"user": "Show revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "time_period": "2024"}, "expected_state": {"metric": "revenue", "time_period": "2024"}},
        {"user": "Only premium customers", "expected_question": "revenue only premium customers in 2024", "expected_state": {"metric": "revenue", "time_period": "2024"}},
    ],
})

scenarios.append({
    "name": "Revenue - Filter online stores",
    "turns": [
        {"user": "Show revenue by store for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "store", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "store", "time_period": "2024"}},
        {"user": "Only online stores", "expected_question": "revenue by store only online stores in 2024", "expected_state": {"metric": "revenue", "group_by": "store", "time_period": "2024"}},
    ],
})

scenarios.append({
    "name": "Revenue - Filter chocolate products",
    "turns": [
        {"user": "Show revenue by product for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "product", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "product", "time_period": "2024"}},
        {"user": "Only chocolate products", "expected_question": "revenue by product only chocolate products in 2024", "expected_state": {"metric": "revenue", "group_by": "product", "time_period": "2024"}},
    ],
})

# 41: Quarterly profit draw
scenarios.append({
    "name": "Quarterly profit - Draw",
    "turns": [
        {"user": "Show quarterly profit for 2024", "analysis": {"intent": "Profit Analysis", "metric": "profit", "group_by": "quarter", "time_period": "2024"}, "expected_state": {"metric": "profit", "group_by": "quarter", "time_period": "2024"}},
        {"user": "Draw it", "expected_question": "show profit by quarter chart for 2024", "expected_state": {"metric": "profit", "group_by": "quarter", "time_period": "2024"}},
    ],
})

# 42: Yearly revenue compare
scenarios.append({
    "name": "Yearly revenue - Compare with 2022",
    "turns": [
        {"user": "Show yearly revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "year", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "year", "time_period": "2024"}},
        {"user": "Compare with 2022", "expected_question": "compare revenue by year in 2024 with 2022", "expected_state": {"metric": "revenue", "group_by": "year", "time_period": "2024"}},
    ],
})

# 43: Daily revenue
scenarios.append({
    "name": "Daily revenue - Show graph",
    "turns": [
        {"user": "Show daily revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "day", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "day", "time_period": "2024"}},
        {"user": "Show graph", "expected_question": "show revenue by day chart for 2024", "expected_state": {"metric": "revenue", "group_by": "day", "time_period": "2024"}},
    ],
})

# 44: Chain — Revenue -> Profit -> Stores -> Draw
scenarios.append({
    "name": "Chain — Revenue - Profit - Stores - Draw",
    "turns": [
        {"user": "Show monthly revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "month", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
        {"user": "Use profit instead", "expected_question": "profit by month in 2024", "expected_state": {"metric": "profit", "group_by": "month", "time_period": "2024"}},
        {"user": "Same for stores", "expected_question": "profit by store in 2024", "expected_state": {"metric": "profit", "time_period": "2024"}},
        {"user": "Draw it", "expected_question": "show profit by store chart for 2024", "expected_state": {"metric": "profit", "time_period": "2024"}},
    ],
})

# 45: Comparison vs keyword
scenarios.append({
    "name": "Revenue - Vs 2022",
    "turns": [
        {"user": "Show revenue by month for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "month", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
        {"user": "vs 2022", "expected_question": "compare revenue by month in 2024 with 2022", "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
    ],
})

# 46: Metric synonym resolution
scenarios.append({
    "name": "Income alias - Use earnings alias",
    "turns": [
        {"user": "Show monthly income for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "month", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
        {"user": "Use earnings instead", "expected_question": "profit by month in 2024", "expected_state": {"metric": "profit", "group_by": "month", "time_period": "2024"}},
    ],
})

# 47: No analysis — greeting
scenarios.append({
    "name": "No analysis — greeting unchanged",
    "turns": [
        {"user": "Show revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "time_period": "2024"}, "expected_state": {"metric": "revenue", "time_period": "2024"}},
        {"user": "Hello", "expected_question": "Hello", "expected_state": {"metric": "revenue", "time_period": "2024"}},
    ],
})

# 48: Previous state preserved when only intent changes
scenarios.append({
    "name": "Previous state preserved",
    "turns": [
        {"user": "Show revenue by store for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "store", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "store", "time_period": "2024"}},
        {"user": "Show profit", "analysis": {"intent": "Profit Analysis", "metric": "profit"}, "expected_state": {"metric": "profit", "group_by": "store", "time_period": "2024"}},
    ],
})

# 49: Thanks — unchanged
scenarios.append({
    "name": "Thanks unchanged",
    "turns": [
        {"user": "Show revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "time_period": "2024"}, "expected_state": {"metric": "revenue", "time_period": "2024"}},
        {"user": "Thanks", "expected_question": "Thanks", "expected_state": {"metric": "revenue", "time_period": "2024"}},
    ],
})

# 50: Only Q4
scenarios.append({
    "name": "Revenue - Only Q4",
    "turns": [
        {"user": "Show revenue by month for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "month", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
        {"user": "Only q4", "expected_question": "revenue by month for Q4 2024", "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
    ],
})

# 51: Create chart keyword
scenarios.append({
    "name": "Revenue - Create chart",
    "turns": [
        {"user": "Show monthly revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "month", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
        {"user": "Create chart", "expected_question": "show revenue by month chart for 2024", "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
    ],
})

# 52: Make a chart
scenarios.append({
    "name": "Revenue - Make a chart",
    "turns": [
        {"user": "Show monthly revenue for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "month", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
        {"user": "Make a chart", "expected_question": "show revenue by month chart for 2024", "expected_state": {"metric": "revenue", "group_by": "month", "time_period": "2024"}},
    ],
})

# 53: Second quarter
scenarios.append({
    "name": "Revenue - Second quarter",
    "turns": [
        {"user": "Show revenue by quarter for 2024", "analysis": {"intent": "Revenue Analysis", "metric": "revenue", "group_by": "quarter", "time_period": "2024"}, "expected_state": {"metric": "revenue", "group_by": "quarter", "time_period": "2024"}},
        {"user": "Only q2", "expected_question": "revenue by quarter for Q2 2024", "expected_state": {"metric": "revenue", "group_by": "quarter", "time_period": "2024"}},
    ],
})

# Write all files
count = 0
for s in scenarios:
    filename = write_scenario(s, count + 1)
    count += 1
    print(f"  {count}. {filename}")

print(f"\nTotal: {count} YAML scenario files created")
