from __future__ import annotations

from typing import Dict, List, Set

COMPARE_KEYWORDS: List[str] = [
    "compare with",
    "compare against",
    "compared to",
    "vs",
    "versus",
]

TIME_KEYWORDS: Set[str] = {
    "q1", "q2", "q3", "q4",
    "first quarter", "second quarter", "third quarter", "fourth quarter",
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
    "jan", "feb", "mar", "apr", "may", "jun",
    "jul", "aug", "sep", "oct", "nov", "dec",
    "last month", "previous month", "this month",
    "last year", "previous year", "this year",
    "last quarter", "previous quarter", "this quarter",
    "only", "just",
}

_MONTH_NAMES: Dict[str, str] = {
    "january": "Jan", "february": "Feb", "march": "Mar", "april": "Apr",
    "may": "May", "june": "Jun", "july": "Jul", "august": "Aug",
    "september": "Sep", "october": "Oct", "november": "Nov", "december": "Dec",
    "jan": "Jan", "feb": "Feb", "mar": "Mar", "apr": "Apr",
    "may": "May", "jun": "Jun", "jul": "Jul", "aug": "Aug",
    "sep": "Sep", "oct": "Oct", "nov": "Nov", "dec": "Dec",
}

QUARTER_NAMES: Dict[str, str] = {
    "first quarter": "Q1", "second quarter": "Q2",
    "third quarter": "Q3", "fourth quarter": "Q4",
    "q1": "Q1", "q2": "Q2", "q3": "Q3", "q4": "Q4",
}

METRIC_TRIGGER_KEYWORDS: List[str] = [
    "use", "replace", "switch to", "change to",
]

INSTEAD_KEYWORDS: Set[str] = {"instead"}

ENTITY_KEYWORDS: List[str] = [
    "same for",
    "same analysis for",
    "same by",
]

CHART_KEYWORDS: Set[str] = {
    "draw it", "plot it", "show graph", "create chart",
    "make a chart", "show it", "draw chart", "draw graph",
    "draw", "plot", "chart", "graph", "create", "make",
}

FILTER_KEYWORDS: Set[str] = {
    "only", "premium", "online", "chocolate", "filter",
}
