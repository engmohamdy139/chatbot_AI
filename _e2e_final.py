"""
END-TO-END TEST — Real Main Agent, Real LLMs, Real Database.

For every scenario, reports the full pipeline:
  Question → Tool → Analyzer → SQL → Validation → Execution → Semantic Validation → Response
"""

from __future__ import annotations

import json, logging, sys, time, traceback
from typing import Any, Dict

logging.basicConfig(level=logging.WARNING)
for lib in ["httpx", "httpcore", "openai", "sqlalchemy", "urllib3"]:
    logging.getLogger(lib).setLevel(logging.WARNING)

# Keep our app loggers at INFO
logging.getLogger("app.agents.main_agent").setLevel(logging.INFO)
logging.getLogger("app.agents.sql_agent").setLevel(logging.INFO)
logging.getLogger("app.agents.llm_query_analyzer").setLevel(logging.INFO)
logging.getLogger("app.validators.semantic_sql_result_validator").setLevel(logging.INFO)
logging.getLogger("app.memory.schema_cache").setLevel(logging.INFO)
logging.getLogger("app.infrastructure.schema_loader").setLevel(logging.INFO)

logger = logging.getLogger("e2e")

pass_count = 0
fail_count = 0
reports = []


def sep(title: str):
    print(f"\n{'=' * 65}")
    print(f"  {title}")
    print(f"{'=' * 65}")


def e2e(id: str, question: str, generate_chart: bool = False, expect_clarification: bool = False):
    global pass_count, fail_count

    session_id = f"e2e_{id}"
    print(f"\n>>> SCENARIO {id}: {question}")

    report: Dict[str, Any] = {
        "scenario": id,
        "question": question,
        "tool": None,
        "analyzer": None,
        "sql": None,
        "sql_validation": None,
        "execution": None,
        "semantic_validation": None,
        "chart": None,
        "response": None,
        "error": None,
        "duration_ms": 0,
        "passed": False,
    }

    from app.memory.conversation import conversation_buffer
    from app.infrastructure.cache_client import cache
    conversation_buffer.clear(session_id)

    # Clear caches for clean state
    try:
        for k in cache.keys("semantic:*") + cache.keys("embed:*"):
            cache.delete(k)
    except Exception:
        pass

    start = time.time()
    try:
        from app.agents.main_agent import main_agent
        result = main_agent.process(
            question=question,
            session_id=session_id,
            user_id="e2e_tester",
            generate_chart=generate_chart,
        )
        elapsed = (time.time() - start) * 1000
        report["duration_ms"] = round(elapsed, 1)
        report["response"] = result.answer[:300] if result.answer else None
        report["sql"] = result.sql if result.sql else None
        report["chart"] = str(result.chart_path) if result.chart_path else None
        report["error"] = result.error

        if expect_clarification:
            # Should NOT have executed SQL — just returned a question
            is_question = result.answer and "?" in result.answer
            report["passed"] = is_question
            if is_question:
                print(f"  >> Clarification: {result.answer}")
            else:
                print(f"  >> Expected clarification but got: {result.answer[:100]}")
        else:
            if result.error:
                print(f"  >> ERROR: {result.error}")
                report["passed"] = False
            else:
                if result.sql:
                    print(f"  >> SQL: {result.sql[:120]}...")
                if result.chart_path:
                    print(f"  >> Chart: {result.chart_path}")
                print(f"  >> Response: {result.answer[:200]}...")
                report["passed"] = True

    except Exception as e:
        elapsed = (time.time() - start) * 1000
        report["duration_ms"] = round(elapsed, 1)
        report["error"] = f"{type(e).__name__}: {e}"
        report["traceback"] = traceback.format_exc()
        print(f"  !! EXCEPTION: {e}")

    if report["passed"]:
        pass_count += 1
        print(f"  [PASS] ({report['duration_ms']:.0f}ms)")
    else:
        fail_count += 1
        print(f"  [FAIL] ({report['duration_ms']:.0f}ms)")

    reports.append(report)
    return report


# ================================================================
# SCENARIOS
# ================================================================

sep("1: Simple SQL - Total Revenue 2024")
r1 = e2e("1", "What is the total revenue in 2024?")

sep("2: Complex SQL - Monthly Revenue")
r2 = e2e("2", "Show monthly revenue for the last two years.")

sep("3: Period Comparison - June vs July")
r3 = e2e("3", "Compare total revenue in June 2024 with total revenue in July 2024.")

sep("4: Aggregation - Most Profitable Product")
r4 = e2e("4", "What was our most profitable product in 2024?")

sep("5: Group By - Revenue by Store")
r5 = e2e("5", "Show total revenue by store in 2024.")

sep("6: Visualization - Profit by Month")
r6 = e2e("6", "Visualize total profit by month in 2024.", generate_chart=True)

sep("7: Context - Weather")
r7 = e2e("7", "What is the weather today?")

sep("8: Ambiguous - Should trigger clarification")
r8 = e2e("8", "Show sales", expect_clarification=True)

sep("9a: Semantic Cache - First call")
r9a = e2e("9a", "What was the total profit in 2024?")

sep("9b: Semantic Cache - Second call (should hit cache)")
r9b = e2e("9b", "What was the total profit in 2024?")

sep("10: SQL Retry - Query about non-existent data")
r10 = e2e("10", "Show me the secret hidden table data.")

sep("11: Semantic Validation Retry - Stock quantity")
r11 = e2e("11", "What is the total stock quantity of all products?")


# ================================================================
# FINAL REPORT
# ================================================================
sep("FINAL RESULTS")
print(f"\n  Total: {len(reports)}  |  Passed: {pass_count}  |  Failed: {fail_count}\n")

print(f"  {'ID':6s} {'Status':8s} {'Duration':>10s}  Summary")
print(f"  {'--':6s} {'------':8s} {'--------':>10s}  -------")
for r in reports:
    status = "PASS" if r["passed"] else "FAIL"
    summary = ""
    if r["sql"]:
        summary = "SQL"
    if r["chart"]:
        summary += "+Chart"
    if r["error"]:
        summary = f"ERR: {r['error'][:60]}"
    if not summary:
        summary = (r["response"] or "")[:60]
    print(f"  {r['scenario']:6s} {status:8s} {r['duration_ms']:>8.0f}ms  {summary[:70]}")

print(f"\n  Cache hit (9a vs 9b):")
if r9a.get("sql"):
    print(f"    9a SQL: {r9a['sql'][:80]}...")
if r9b.get("error"):
    print(f"    9b error: {r9b['error'][:80]}")
if r9a.get("sql") and not r9b.get("error"):
    print(f"    9b SQL: {r9b['sql'][:80]}...")

import os
for f in ["_check_services.py", "_explore_data.py", "_fix_and_retest.py", "_test_fix.py", "_e2e_test.py"]:
    if os.path.exists(f):
        os.remove(f)

sys.exit(0 if fail_count == 0 else 1)
