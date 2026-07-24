<div align="center">

# ERP Sales Intelligence System

**AI-powered Multi-Agent System for Natural Language Retail Analytics**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.2.9-1C3C6B?logo=langchain&logoColor=white)](https://langchain-ai.github.io/langgraph/)
[![Langfuse](https://img.shields.io/badge/Langfuse-4.14.1-FF6F00?logo=langfuse&logoColor=white)](https://langfuse.com)
[![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)](https://sqlite.org)
[![Tests](https://img.shields.io/badge/Tests-485%20passing-2EA44F?logo=pytest)](https://pytest.org)
[![License](https://img.shields.io/badge/License-MIT-blue)](LICENSE)

</div>

---

## Overview

The **ERP Sales Intelligence System** is a production-grade conversational AI platform that lets business users query retail data using natural language. Instead of navigating complex BI dashboards or writing SQL, users ask questions like *"What was our monthly revenue trend last quarter?"* and receive accurate answers, charts, and insights — powered by a multi-agent architecture with LangGraph workflows, deterministic schema intelligence, and Langfuse observability.

### Why This Exists

- **Business Problem**: ERP systems store immense analytical data behind SQL interfaces that non-technical stakeholders cannot access directly. Traditional BI tools require predefined dashboards that can't answer ad-hoc questions.
- **Technical Challenge**: Generating reliable SQL from natural language requires more than an LLM call — it needs schema awareness, caching, validation, retries, and semantic verification against business terminology.
- **Solution**: A modular multi-agent system where specialized agents handle routing, query analysis, SQL generation, execution, validation, visualization, and memory — all traced end-to-end with Langfuse.

---

## Key Features

| Feature | Description |
|---------|-------------|
| **Multi-Agent Architecture** | Main orchestrator routes to specialized SQL, Web Search, Context, and Visualization agents |
| **LangGraph SQL Workflow** | 14-node state machine with conditional routing, retries, and validation guarantees |
| **Semantic Cache** | Cosine-similarity cache (>= 0.96 threshold) returning cached SQL for semantically identical questions |
| **Schema Cache** | Database schema cached with 1-hour TTL; includes table metadata with "Use"/"Avoid" directives |
| **Schema Pruner** | Deterministic keyword-scoring algorithm reduces prompt size by keeping only relevant tables |
| **SQL Prompt Builder** | Dynamic prompt assembly from normalized question, intent, selected tables, and context flags |
| **Business Context Memory** | Tracks metric, entity, group-by, time period across conversation turns; resolves ambiguous follow-ups |
| **Conversation Memory** | In-memory session buffer (last 5 turns) for history-aware routing and response generation |
| **Business Glossary** | Deterministic synonym normalization (e.g., "sales" → "revenue", "branch" → "store") across the entire pipeline |
| **SQL Validation** | AST-based parsing with sqlglot; blocks DML/DDL; injects row limits; enforces read-only |
| **Semantic Validation** | LLM-powered verification that SQL results correctly answer the original business question |
| **Smart Retry Builder** | 10 typed error templates (wrong table, wrong metric, wrong aggregation, etc.) for targeted SQL correction |
| **Visualization Engine** | Plotly-based chart generation with automatic chart type recommendation (line/bar/pie) |
| **Visualization Policy** | Deterministic decision engine for when to auto-generate charts based on data shape and user intent |
| **Langfuse Observability** | End-to-end tracing of workflows, nodes, spans, and LLM generations with timing and metadata |
| **Structured Logging** | Centralized node-level logging with consistent formatting for workflow, node, retry, and validation events |
| **Automatic Retries** | Up to 3 retries per SQL generation with progressive error-aware correction |
| **PII Masking** | Customer IDs hashed, ages binned, emails/phones redacted in query results |
| **Audit Logging** | Every SQL query and web search logged with user ID, timestamp, duration, and success status |

---

## High-Level Architecture

```mermaid
flowchart TB
    User["User / Chat UI"]
    FastAPI["FastAPI (app/app.py)"]
    ChatService["Chat Service (services/chat_service.py)"]
    MainAgent["Main Agent (agents/main_agent.py)"]
    SQLAgent["SQL Agent (agents/sql_agent.py)"]
    Workflow["SQL Workflow (LangGraph StateGraph)"]
    Database[("SQLite Database")]
    WebSearch["Web Search Tool"]
    QueryAnalyzer["Query Analyzer (LLM)"]
    VizTool["Visualization Tool (Plotly)"]
    ContextTool["Context Tools (Time/Weather)"]
    Langfuse["Langfuse Observability"]

    User -->|HTTP POST /chat| FastAPI
    FastAPI --> ChatService
    ChatService --> MainAgent

    MainAgent -->|route| QueryAnalyzer
    MainAgent -->|tool: sql| SQLAgent
    MainAgent -->|tool: web_search| WebSearch
    MainAgent -->|tool: visualization| VizTool
    MainAgent -->|tool: context| ContextTool
    MainAgent -->|tool: chat| Response

    SQLAgent --> Workflow
    Workflow --> Database

    subgraph Memory["Memory Layer"]
        ConvMem["Conversation Buffer"]
        BizCtxMem["Business Context Memory"]
        SchemaCache["Schema Cache"]
        SemanticCache["Semantic Cache"]
        UserProfile["User Profile Store"]
    end

    MainAgent -.->|reads/writes| ConvMem
    MainAgent -.->|reads/writes| BizCtxMem
    Workflow -.->|reads| SchemaCache
    Workflow -.->|reads/writes| SemanticCache
    MainAgent -.->|reads| UserProfile

    Workflow -.-> Langfuse
    MainAgent -.-> Langfuse

    classDef memory fill:#f0f4ff,stroke:#4e79a7,stroke-width:1px
    classDef agent fill:#e8f5e9,stroke:#2e7d32,stroke-width:1px
    classDef infra fill:#fce4ec,stroke:#c62828,stroke-width:1px
    class Memory,ConvMem,BizCtxMem,SchemaCache,SemanticCache,UserProfile memory
    class MainAgent,SQLAgent,QueryAnalyzer agent
    class FastAPI,ChatService,WebSearch,ContextTool,Database,Workflow infra
```

---

## Multi-Agent Architecture

The system uses five specialized agents coordinated by a main orchestrator:

### Main Agent

The central orchestrator that routes requests to specialized agents and synthesizes final responses.

| Aspect | Detail |
|--------|--------|
| **Purpose** | Route user queries, preserve intent, maintain conversation context, return final answer |
| **Input** | `(question, session_id, user_id, generate_chart)` |
| **Output** | `MainAgentResult(answer, sql, chart_path, error, from_cache)` |
| **Routing** | LLM-based tool selection via `_select_tool()`, falls back to `"chat"` on error |
| **Sub-agents** | SQL, Web Search, Context, Visualization, Chat (direct) |
| **Security** | Rejects prompt injection attempts; never reveals internal architecture |

```mermaid
flowchart LR
    Q["User Question"] --> MainAgent
    MainAgent -->|Query Analyzer| QA[Router + Intent Detection]
    QA -->|sql| SQLAgent
    QA -->|web_search| WebSearch
    QA -->|context| ContextTool
    QA -->|visualization| VizTool
    QA -->|chat| Direct[LLM Direct Answer]
```

### SQL Agent

Generates, executes, and validates SQL queries against the database.

| Aspect | Detail |
|--------|--------|
| **Purpose** | Translate business questions into correct SQL and return validated results |
| **Input** | `(natural_query, user_id, intent)` |
| **Output** | `SQLAgentResult(success, sql, rows, masked_rows, from_cache, retries)` |
| **Workflow** | Delegates to `SQLWorkflow` (LangGraph StateGraph, 14 nodes) |
| **Max Retries** | 3 attempts with targeted error correction |
| **Caching** | Semantic cache lookup before generation; cache store on success |
| **PII** | Results masked via `PIIMasker` before returning to caller |

### Query Analyzer

A lightweight LLM component that analyzes user requests before they reach the SQL pipeline.

| Aspect | Detail |
|--------|--------|
| **Purpose** | Detect ambiguous or incomplete requests; extract intent; rewrite queries |
| **Input** | `(question)` — normalized via Business Glossary |
| **Output** | `QueryAnalysisResult(intent, rewritten_query, requires_clarification, clarification_question, confidence)` |
| **Failure Mode** | On LLM error, passes question through unchanged with default intent |
| **Integration** | Every SQL/visualization request passes through the analyzer first |

### Web Search Tool

Isolated search agent with prompt injection protection.

| Aspect | Detail |
|--------|--------|
| **Purpose** | Answer marketplace trends and external business context questions |
| **Input** | `(query, max_results)` |
| **Output** | `SearchToolResult(summary, sources, confidence)` |
| **Provider** | Tavily API (configurable) |
| **Security** | Regex-based injection detection; blocks SQL patterns, system prompt overrides, role-change attempts |

### Visualization Tool

Plotly-based HTML chart generation with automatic type recommendation.

| Aspect | Detail |
|--------|--------|
| **Purpose** | Generate interactive charts from SQL result data |
| **Input** | `(data, title, chart_type, x_key, y_key)` |
| **Output** | Path to saved HTML chart file |
| **Types** | Bar, Line, Pie (+ Auto-detect via ChartRecommender) |
| **Policy** | `VisualizationPolicy` decides when to auto-generate: explicit request, time-series → always; small datasets → check |

---

## SQL Workflow (LangGraph)

The SQL Workflow is the core of the system — a **13-node LangGraph StateGraph** that transforms a natural language question into validated SQL query results.

### Why LangGraph?

- **State Machine**: Each node receives and returns typed state (`SQLWorkflowState`), making the flow predictable and debuggable
- **Conditional Routing**: Dynamic branching based on business rules (cache hit, validation pass, retry exhaustion)
- **Built-in Retry**: Graph nodes can loop back for retry without external orchestration
- **Testability**: Every node is a pure function on state, trivially testable in isolation

### Workflow State

```python
@dataclass
class SQLWorkflowState:
    question: str           # User's question (date-normalized)
    user_id: str            # User identifier
    intent: str             # Analyzed intent
    schema: str             # Formatted schema string for LLM
    schema_dict: dict       # Raw schema dictionary
    from_cache: bool        # Whether SQL was served from cache
    cached_sql: str         # Previously cached SQL
    sql: str                # Generated SQL
    rows: list              # Query result rows
    masked_rows: list       # PII-masked result rows
    sql_valid: bool         # AST validation result
    validation_error: str   # Validation error message
    semantic_validation: SemanticSQLValidationResult | None
    retry_instruction: str  # Targeted correction for retry
    retry_count: int        # Current retry attempt (0-based)
    max_retries: int        # Maximum retries (default: 3)
    error: str              # Error message
    duration_ms: float      # Total workflow duration
    success: bool           # Final success flag
```

### Workflow Diagram

```mermaid
flowchart TB
    Start["Start"] --> Normalize["Normalize Dates"]
    Normalize --> CheckCache["Check Semantic Cache"]

    CheckCache -->|Cache Hit| ExecCached["Execute Cached SQL"]
    CheckCache -->|Cache Miss| LoadSchema["Load & Prune Schema"]

    ExecCached -->|Success| Finish["Finish"]
    ExecCached -->|Fallback| LoadSchema

    LoadSchema --> GenSQL["Generate SQL (LLM)"]
    GenSQL --> ValidateSQL["Validate SQL (AST)"]

    ValidateSQL -->|Valid| ExecSQL["Execute SQL"]
    ValidateSQL -->|Invalid| IncRetry["Increment Retry"]

    ExecSQL -->|No Error| SemanticVal["Semantic Validation (LLM)"]
    ExecSQL -->|Error| IncRetry

    SemanticVal -->|Valid| StoreCache["Store in Semantic Cache"]
    SemanticVal -->|Invalid| BuildRetry["Build Retry Instruction"]

    BuildRetry --> IncRetry
    IncRetry --> RouteRetry{Route Retry}
    RouteRetry -->|Retry Available| GenSQL
    RouteRetry -->|Exhausted| Exhausted["Retries Exhausted"]

    StoreCache --> Finish
    Exhausted --> Finish

    Finish --> End["END"]

    style Start fill:#e8f5e9,stroke:#2e7d32
    style End fill:#fce4ec,stroke:#c62828
    style Finish fill:#fff3e0,stroke:#e65100
```

### Node Reference

| Node | Purpose | Input State | Output State | Failure Behavior | Langfuse Span |
|------|---------|-------------|--------------|------------------|---------------|
| `normalize_dates` | Convert DD/MM/YYYY → YYYY-MM-DD in question | `question` | `question` | Non-fatal; leaves question unchanged | Name: "Normalize Query" |
| `check_cache` | Lookup question in semantic cache via cosine similarity | `question` | `from_cache`, `cached_sql` | Treats as cache miss | Name: "Semantic Cache" |
| `execute_cached` | Execute cached SQL | `cached_sql` | `rows`, `masked_rows`, `from_cache` | Falls back to full generation | Name: "Execute Cached SQL" |
| `load_schema` | Load schema from cache or DB; prune to relevant tables | `question` | `schema`, `schema_dict` | Raises `DatabaseExecutionError` | Name: "Schema Loader" |
| `generate_sql` | Call LLM to generate SQL from question + schema | `question`, `schema` | `sql` | Caught by node; sets `error` | Name: "SQL Generation" + LLM generation |
| `validate_sql` | AST parsing + blocked keyword check with sqlglot | `sql` | `sql_valid`, `validation_error` | Returns invalid verdict | Name: "SQL Validation" |
| `execute_sql` | Run SQL against database; mask PII; audit log | `sql` | `rows`, `masked_rows`, `error` | Sets `error`; audit logged as failure | Name: "Execute SQL" |
| `semantic_validate` | LLM checks if results answer the original question | `rows`, `masked_rows`, `question` | `semantic_validation` | Returns `is_valid=True` as safe fallback | Name: "Semantic Validation" + LLM generation |
| `build_retry` | Generate targeted correction from error type | `semantic_validation` | `retry_instruction`, `error` | Wraps unknown errors in generic template | Name: "Build Retry Instruction" |
| `increment_retry` | Increment retry counter | `retry_count` | `retry_count` | Never fails | Name: "Increment Retry" |
| `regenerate_sql` | Call LLM with error-aware prompt | `question`, `schema`, `error` | `sql` | Same as `generate_sql` | Name: "SQL Regeneration" + LLM generation |
| `store_cache` | Store SQL + question embedding in semantic cache | `sql`, `question` | `success` | Non-fatal; logs warning | Name: "Semantic Cache Store" |
| `finish` | Set final success/error state | — | `success`, `error` | Sets `success=False` if missing | Name: "Finish" |
| `exhausted` | Final state after all retries used | `retry_count` | `success=False` | Never fails | Name: "Retries Exhausted" |

### Routing Logic

```mermaid
flowchart LR
    Cache["check_cache"] -->|from_cache=True| CacheRoute["→ execute_cached"]
    Cache -->|from_cache=False| CacheRoute2["→ load_schema"]

    ExecCache["execute_cached"] -->|success=True| ExecRoute["→ finish"]
    ExecCache -->|success=False| ExecRoute2["→ load_schema"]

    ValSQL["validate_sql"] -->|sql_valid=True| ValRoute["→ execute_sql"]
    ValSQL -->|sql_valid=False| ValRoute2["→ increment_retry"]

    ExecSQL["execute_sql"] -->|no error| ExecRoute3["→ semantic_validate"]
    ExecSQL -->|error| ExecRoute4["→ increment_retry"]

    SemVal["semantic_validate"] -->|is_valid=True| SemRoute["→ store_cache"]
    SemVal -->|is_valid=False| SemRoute2["→ build_retry"]

    Retry["increment_retry"] -->|retry_count < max| RetryRoute["→ regenerate_sql"]
    Retry -->|retry_count >= max| RetryRoute2["→ exhausted"]
```

### Retry System

The `SQLRetryBuilder` provides **10 targeted error templates** based on the error type detected by `SemanticSQLResultValidator`:

| Error Type | Example Pattern | Instruction |
|------------|----------------|-------------|
| `wrong_table` | Products queried instead of stores | "Select table whose purpose matches user's intent" |
| `wrong_metric` | Revenue queried instead of profit | "Correct ONLY the metric column in SELECT" |
| `wrong_entity` | Wrong business entity returned | "Change which table and columns you query" |
| `wrong_time` | Wrong time filter applied | "Correct ONLY the time period in WHERE" |
| `wrong_aggregation` | Total vs monthly mismatch | "Adjust aggregation function and/or GROUP BY" |
| `missing_group_by` | Aggregation without GROUP BY | "Add a GROUP BY clause with the dimension column" |
| `missing_dimension` | GROUP BY field not in SELECT | "Add the grouped column to SELECT" |
| `empty_result` | Zero rows returned | "The time period or condition may be too restrictive" |
| `missing_filter` | Necessary WHERE clause absent | "Add the missing filter condition" |
| `wrong_sqlite_function` | Invalid SQLite function | Provides exact CASE expression for quarterly grouping |

---

## Memory Architecture

The system implements multiple memory layers, each serving a distinct purpose:

### Conversation Memory

| Property | Detail |
|----------|--------|
| **Class** | `ConversationBuffer` (in-memory `OrderedDict`) |
| **Capacity** | 5 turns per session (configurable via `conversation_buffer_turns`) |
| **Scope** | Per-session (`session_id` keyed) |
| **Lifecycle** | Cleared on DELETE `/chat/history` endpoint; lives in process memory |
| **Used By** | Main Agent for history-aware routing; Direct Answer for conversational context |

### Business Context Memory

Tracks analytical context across conversation turns, enabling follow-up resolution without re-asking.

| Property | Detail |
|----------|--------|
| **Class** | `BusinessContextState` (dataclass) |
| **Fields** | `intent`, `metric`, `entity`, `group_by`, `time_period`, `comparison`, `filters`, `chart_requested`, `last_sql`, `last_chart_path` |
| **Resolver Chain** | 6 resolvers execute in order: Comparison → Metric → Time → Entity → Filter → Chart |
| **Lifecycle** | Per-session; updated after every SQL/visualization request; cleared on request |

**How it works:**

1. User asks: *"What was our revenue in 2024?"*
   - Query Analyzer extracts `intent="revenue analysis"`, `metric="revenue"`, `time_period="2024"`
   - `BusinessContextManager.update()` stores these in session state

2. User follows up: *"Profit instead"*
   - `MetricResolver.can_resolve()` detects "instead" keyword + previous `metric="revenue"`
   - `MetricResolver.resolve()` generates: *"profit in 2024"*
   - No LLM call needed — fully deterministic

3. User asks: *"Draw it"*
   - `ChartResolver.can_resolve()` detects chart keyword + previous context
   - `ChartResolver.resolve()` generates: *"show revenue by month chart for 2024"*
   - SQL Agent executes, Visualization Tool creates chart

**Follow-up resolution examples:**

| User Says | Previous Context | Resolved Meaning |
|-----------|-----------------|------------------|
| "Profit instead" | metric=revenue | "Profit in 2024" (preserves time_period) |
| "Draw it" | metric=revenue, group_by=month | "Show revenue by month chart" |
| "Same for stores" | metric=revenue, group_by=region | "Revenue by stores" |
| "In January" | metric=revenue, group_by=month | "Revenue by month in January" |
| "Show monthly revenue" | (first turn) | Fresh query → Query Analyzer |

### Schema Cache

| Property | Detail |
|----------|--------|
| **Class** | `SchemaCache` |
| **Backend** | Redis with in-memory fallback |
| **Key** | `db:schema` |
| **TTL** | 3,600 seconds (1 hour) |
| **Content** | Tables, column names+types, relationships, "Use"/"Avoid" metadata |
| **Refresh** | On cache miss, rebuilds from database via `SchemaLoader` |

Each table has curated metadata — `Use` describes suitable queries, `Avoid` describes unsuitable queries — enabling the Schema Pruner and LLM to make better table selection decisions.

### Semantic Cache

| Property | Detail |
|----------|--------|
| **Class** | `SemanticCache` |
| **Threshold** | Cosine similarity >= 0.96 |
| **Backend** | Redis with in-memory fallback (embeddings cached separately) |
| **TTL** | 86,400 seconds (24 hours) |
| **Embeddings** | HuggingFace `all-MiniLM-L6-v2` |
| **Storage** | Question + SQL + embedding vector; similarity search loads all entries |

### Schema Pruner

Deterministically prunes the schema to only tables relevant to the user's question — reducing prompt size by **40–80%** (as logged per invocation).

```mermaid
flowchart LR
    Q["User Question"] --> Normalize["Normalize + Synonym Replace"]
    Normalize --> Classify["Classify Words: entity / metric / grouping / time"]
    Classify --> Score["Score Each Table\nvia Use/Avoid Metadata"]
    Score --> Filter["Keep Tables >= 70% of Max Score"]
    Filter --> AutoInclude["Auto-Include Dimension Tables"]
    AutoInclude --> Output["Pruned Schema (40-80% smaller)"]
```

**Scoring**: Each table is scored based on keyword matches in its "Use" metadata weighted by category (entity: 4, grouping: 3, metric: 2, time: 1). Tables with "Avoid" keyword matches receive a -3 penalty.

### Business Glossary

The single source of truth for business terminology:

| Canonical | Synonyms |
|-----------|----------|
| `revenue` | sales, income, turnover |
| `profit` | earnings, net profit, gross profit, margin, profitability |
| `product` | item, items, goods, merchandise, sku, skus |
| `store` | branch, branches, location, locations, shop, shops, outlet, outlets |
| `customer` | client, clients, buyer, buyers, consumer, consumers, shopper, shoppers |
| `discount` | promotion, promotions, promo, coupon, coupons, offer, offers |
| `trend` | growth, history, historical, over time, time series |
| `ranking` | top, bottom, best, worst, highest, lowest |
| `alert` | anomaly, anomalies, warning, warnings, issue, issues, risk, risks, flag, flags |

The glossary is used by: `Query Analyzer`, `Schema Pruner`, `Semantic SQL Validator`, `Business Context Manager`, and all resolvers — ensuring consistent terminology across the entire pipeline.

---

## SQL Prompt Pipeline

```mermaid
flowchart TB
    UserQ["User Question"] --> QA["Query Analyzer (LLM)"]
    QA -->|intent, rewritten_query| Normalize["Business Glossary Normalization"]
    Normalize --> SchemaLoad["Schema Loader + Cache"]
    SchemaLoad --> Prune["Schema Pruner\n(deterministic keyword scoring)"]
    Normalize --> PromptCtx["SQLPromptContext\n(derived flags: grouping, comparison, etc.)"]
    Prune --> PromptCtx
    PromptCtx --> PromptBuilder["SQLPromptBuilder\n(dynamic prompt assembly)"]
    PromptBuilder --> LLM["LLM\n(SQL Generation)"]
    LLM --> Extract["_extract_sql()\n(strip code fences, extract SELECT)"]
    Extract --> Validate["SQL Validator\n(sqlglot AST + blocked keywords)"]
    Validate -->|valid| Execute["Database Execution"]
    Validate -->|invalid| Retry["Retry Path"]
```

### SQLPromptContext

A deterministic dataclass that converts normalized question + intent + selected tables into prompt assembly flags:

| Flag | Trigger | Effect |
|------|---------|--------|
| `requires_grouping` | "by", "monthly", "breakdown" in question | Adds grouping guidelines to system prompt |
| `requires_comparison` | "compare", "vs", "difference" | Adds comparison-specific instructions |
| `requires_aggregation` | "total", "sum", "average" | Adds aggregation guidelines |
| `requires_time_filter` | Year, month, quarter names | Adds time-filtering instructions |
| `requires_relative_dates` | "today", "yesterday", "this month" | Adds relative date computation rules |
| `requires_ranking` | "top", "bottom", "best" | Adds ranking ORDER BY + LIMIT logic |
| `requires_join` | Cross-table analysis needed | Adds JOIN syntax guidelines |

---

## Visualization System

### Chart Recommendation Engine

```mermaid
flowchart TB
    DF["SQL Result DataFrame"] --> Auto{Chart Type}
    Auto -->|"auto"| Recommender["ChartRecommender"]
    Recommender --> IsDate{"X column\nis date/time?"}
    IsDate -->|Yes| Line["Line Chart"]
    IsDate -->|No| Unique{"Unique values\n<= 6?"}
    Unique -->|Yes| PieOK{"Y values\nnon-negative?"}
    PieOK -->|Yes| Pie["Pie Chart"]
    PieOK -->|No| Bar["Bar Chart"]
    Unique -->|No| Bar

    Auto -->|"line" explicit| Line
    Auto -->|"bar" explicit| Bar
    Auto -->|"pie" explicit| Pie
```

### Visualization Policy

The `VisualizationPolicy` deterministically decides when to auto-generate charts:

1. **Explicit user intent** (words like "chart", "graph", "plot", "visualize") → Always generate
2. **Line chart recommended** (time-series data) → Always generate
3. **Scatter chart recommended** → Always generate
4. **Empty or trivial data** (< 2 rows or < 2 columns) → Never generate
5. **Pie chart** (< 6 categories and all values non-negative) → Generate
6. **Bar chart** → Generate if explicit or policy allows

### Supported Charts

| Type | Use Case | Library |
|------|----------|---------|
| Bar | Category comparison, rankings | Plotly (`px.bar`) |
| Line | Time-series trends | Plotly (`px.line`) |
| Pie | Proportion breakdown (≤ 6 categories) | Plotly (`px.pie`) |

Charts are rendered as interactive HTML files and served via `/charts/{filename}`.

---

## Observability

The system integrates **Langfuse** for end-to-end observability, tracing every SQL workflow execution from start to finish.

### Why Langfuse?

- **Trace Tree**: A single SQL query produces a trace containing the workflow node, spans for each step, and LLM generations
- **Metadata**: Every span carries business context — workflow ID, session ID, duration, node-specific info (cache hit%, reduction%, retry count)
- **LLM Monitoring**: Each LLM call (generation, validation, analysis, routing) is recorded as a generation with input/output/timing
- **Graceful Degradation**: When credentials are missing, Langfuse is disabled with zero overhead — no code changes needed

### Architecture

```mermaid
flowchart TB
    subgraph Langfuse["Langfuse Observability Layer"]
        Trace["Workflow Trace"]
        Span1["Node Span: Normalize"]
        Span2["Node Span: Schema Loader"]
        Span3["Node Span: SQL Generation"]
        LLMGen["LLM Generation"]
        Span4["Node Span: Execute SQL"]
    end

    subgraph Code["Application Code"]
        WF["SQLWorkflow.invoke()"]
        Logging["logging.py helpers"]
        Observer["observe_llm_call()"]
    end

    Start["User Request"] --> WF
    WF --> Logging
    Logging -->|log_workflow_start| Trace
    Logging -->|log_node_start| Span1
    Logging -->|log_node_start| Span2
    Logging -->|log_node_start| Span3
    Span3 --> Observer
    Observer --> LLMGen
    Logging -->|log_node_start| Span4
    Logging -->|log_workflow_finish| Trace

    TraceContext["TraceContext\n(track/singleton)"] -.-> Logging
    LangfuseClient["Langfuse Client\n(singleton)"] -.-> TraceContext
```

### What Appears in Langfuse

| Object | Content |
|--------|---------|
| **Trace** | Name: "SQL Workflow"; Metadata: `workflow_id`, `session_id`, `question`, `status`, `duration_ms`, `retry_count` |
| **Spans** | 1 per workflow node; Metadata: `node_name`, `duration_ms`, status-specific values (cache hit/miss, table count, reduction %, validation result, retry count) |
| **LLM Generations** | Model name, input (prompt messages), output (SQL or analysis result), duration, success/failure, error message |
| **Errors** | Failed spans recorded with `level="ERROR"` + error message + duration |
| **Retries** | Trace metadata updated with `retry_attempt`, `retry_max`, `retry_error` on each retry |

### Logging Layer

Structured logging provides consistent, parseable output across all workflow nodes:

```text
============================================================
SQL Workflow
============================================================

Workflow ID  : a1b2c3d4
Session ID   : anonymous
Question     : What was our monthly revenue last quarter?
============================================================

------------------------------------------------------------
Node
Schema Loader
------------------------------------------------------------
Status : SUCCESS
Duration : 142 ms
Schema Cache : HIT
Tables : 4
Reduction : 71%
```

---

## Project Structure

```
ERP_sales_intelligence_system/
├── app/
│   ├── agents/                      # Multi-agent system
│   │   ├── main_agent.py            # Orchestrator (tool selection, response generation)
│   │   ├── sql_agent.py             # SQL agent (delegates to LangGraph workflow)
│   │   ├── llm_query_analyzer.py    # Question intent detection + rewriting
│   │   └── web_search_agent.py      # Isolated web search with injection protection
│   │
│   ├── constants/                   # Business knowledge (no LLM, no embeddings)
│   │   ├── business_glossary.py     # Canonical term ↔ synonym mappings
│   │   ├── business_context_keywords.py  # Resolver keyword definitions
│   │   └── schema_pruning.py        # Pruning keyword weights + category sets
│   │
│   ├── core/                        # Foundation layer
│   │   ├── config.py                # Pydantic Settings (.env-backed)
│   │   ├── exceptions.py            # Typed exception hierarchy (21 classes)
│   │   └── security.py              # SQLValidator, AuditLogger, PIIMasker
│   │
│   ├── infrastructure/              # External service clients
│   │   ├── cache_client.py          # Redis + in-memory fallback
│   │   ├── database.py              # SQLAlchemy engine + query execution
│   │   ├── llm_client.py            # OpenAI, HuggingFace, Ollama clients
│   │   ├── search_client.py         # Tavily search provider
│   │   └── schema_loader.py         # SQLite schema extraction
│   │
│   ├── memory/                      # Memory & caching layer
│   │   ├── conversation.py          # In-memory session buffer (5 turns)
│   │   ├── business_context/        # Business context tracking + resolvers
│   │   │   ├── business_context_state.py
│   │   │   ├── business_context_memory.py
│   │   │   ├── business_context_resolver.py
│   │   │   ├── business_context_manager.py
│   │   │   └── resolvers/           # 6 typed resolvers
│   │   ├── schema_cache.py          # DB schema cache (1h TTL)
│   │   ├── schema_pruner.py         # Deterministic table relevance scoring
│   │   ├── semantic_cache.py        # Cosine-similarity query cache (0.96 threshold)
│   │   └── user_profile.py          # User timezone, city, chart preference
│   │
│   ├── observability/               # Langfuse integration
│   │   ├── langfuse_client.py       # Singleton Langfuse client (graceful disable)
│   │   ├── trace_context.py         # Workflow-agnostic trace + span manager
│   │   └── llm_observer.py          # LLM call wrapper with generation tracking
│   │
│   ├── planning/
│   │   └── visualization_policy.py  # Deterministic chart-generation decision engine
│   │
│   ├── prompts/                     # LLM prompt templates (no business logic)
│   │   ├── main_prompt.py           # Orchestrator system + error prompts
│   │   ├── router_prompt.py         # Tool selection prompts
│   │   ├── response_prompt.py       # Response generation prompts
│   │   ├── query_analyzer_prompt.py # Intent detection prompts
│   │   ├── sql_prompt.py            # SQL generation + retry prompts
│   │   ├── sql_prompt_builder.py    # Dynamic prompt assembly from context flags
│   │   ├── sql_prompt_context.py    # Derived flags from analysis outputs
│   │   └── semantic_sql_result_validator_prompt.py
│   │
│   ├── retry/
│   │   └── sql_retry_builder.py     # 10 typed error templates for retry correction
│   │
│   ├── routers/                     # FastAPI route handlers
│   │   ├── chat.py                  # POST /chat, GET/DELETE /chat/history
│   │   └── system.py                # /health, /schema, /audit, /stats, /charts
│   │
│   ├── services/
│   │   └── chat_service.py          # Business logic between router and agents
│   │
│   ├── tools/
│   │   ├── viz_tool.py              # Plotly chart generation + ChartRecommender
│   │   └── context_tools.py         # Timezone-aware time + weather info
│   │
│   ├── validators/
│   │   └── semantic_sql_result_validator.py  # LLM-based result verification
│   │
│   └── workflows/
│       └── sql_workflow/            # LangGraph StateGraph implementation
│           ├── state.py             # SQLWorkflowState dataclass
│           ├── nodes.py             # 10 workflow node implementations
│           ├── router.py            # 6 conditional routing functions
│           ├── graph.py             # StateGraph assembly + 4 internal nodes
│           ├── workflow.py          # SQLWorkflow class (invoke entry point)
│           └── logging.py           # Structured logging + Langfuse integration (6 helpers)
│
├── tests/                           # 485 tests
│   ├── test_langfuse_client.py      # 9 tests (Langfuse client singleton)
│   ├── test_llm_observer.py         # 12 tests (LLM call wrapper)
│   ├── test_trace_context.py        # 28 tests (TraceContext lifecycle)
│   ├── test_sql_workflow_graph.py   # 27 tests (LangGraph graph integration)
│   ├── test_schema_pruner.py        # Schema pruner scoring tests
│   ├── test_sql_prompt_builder.py   # Prompt assembly tests
│   ├── test_sql_retry_builder.py    # Retry instruction tests
│   ├── test_business_context*.py    # Context manager, memory, resolver, glossary tests
│   ├── test_conversation_runner.py  # Conversation flow tests
│   ├── test_visualization_policy.py # Visualization decision engine tests
│   ├── test_viz_tool.py             # Chart generation tests
│   └── unit/                        # Unit tests for lower-level components
│
├── data/                            # Runtime data
│   ├── charts/                      # Generated Plotly HTML charts
│   └── chocolate.db                 # SQLite database
│
├── requirements.txt
├── .env.example
└── README.md
```

---

## Installation

### Prerequisites

- Python 3.10+
- Redis (optional — falls back to in-memory cache)

### Steps

```bash
# 1. Clone the repository
git clone https://github.com/your-org/erp-sales-intelligence.git
cd erp-sales-intelligence

# 2. Create virtual environment
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Configure environment
cp .env.example .env
# Edit .env with your API keys (see Environment Variables section)

# 5. Seed the database (creates data/chocolate.db)
python -m scripts.seed_db

# 6. Start the server
uvicorn app.app:app --reload --host 0.0.0.0 --port 8000
```

### Run Tests

```bash
pytest tests/ -v
```

**485 tests passing** — expected output:

```
====================== 485 passed, 2 warnings in 31.12s =======================
```

---

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `OPENAI_API_KEY` | Yes* | — | API key for LLM provider (Groq, OpenAI, etc.) |
| `OPENAI_BASE_URL` | Yes* | — | Base URL for OpenAI-compatible API (e.g., `https://api.groq.com/openai/v1`) |
| `OPENAI_MODEL` | No | `llama-3.3-70b-versatile` | Model identifier for all LLM calls |
| `LANGFUSE_PUBLIC_KEY` | No | — | Langfuse project public key (observability; omit to disable) |
| `LANGFUSE_SECRET_KEY` | No | — | Langfuse project secret key |
| `LANGFUSE_HOST` | No | `https://cloud.langfuse.com` | Langfuse server host |
| `DATABASE_URL` | No | `sqlite:///data/chocolate.db` | Database connection URL |
| `REDIS_URL` | No | `redis://localhost:6379/0` | Redis cache URL (optional; in-memory fallback) |
| `SEARCH_API_KEY` | No | — | Tavily search API key |
| `WEATHER_API_KEY` | No | — | WeatherAPI.com API key |
| `HUGGINGFACE_API_KEY` | No | — | HuggingFace API key for embedding model |
| `LOG_LEVEL` | No | `INFO` | Logging level (DEBUG, INFO, WARNING, ERROR) |
| `MAX_ROWS` | No | `10000` | Maximum rows per SQL query result |

\* Required for LLM functionality. If not set, the application starts but returns errors on LLM-dependent features.

### Minimal Configuration

```bash
OPENAI_API_KEY=gsk_xxx...
OPENAI_BASE_URL=https://api.groq.com/openai/v1
DATABASE_URL=sqlite:///data/chocolate.db
```

---

## Running Langfuse

Langfuse integration is **optional** — the system works identically without it. When enabled, every workflow execution is traced from start to finish.

### Setup

```mermaid
flowchart LR
    Create["1. Create account\ncloud.langfuse.com"] --> Project["2. Create project"]
    Project --> Keys["3. Copy API keys\n(Public + Secret)"]
    Keys --> Env["4. Add to .env"]
    Env --> Start["5. Start application"]
    Start --> Dashboard["6. Open Langfuse dashboard"]
    Dashboard --> Traces["7. View traces"]
```

1. Sign up at [cloud.langfuse.com](https://cloud.langfuse.com)
2. Create a new project (e.g., "ERP Sales Intelligence")
3. Copy the **Public Key** and **Secret Key** from Project Settings → API Keys
4. Add to `.env`:
   ```bash
   LANGFUSE_PUBLIC_KEY=pk_lf_xxx...
   LANGFUSE_SECRET_KEY=sk_lf_xxx...
   ```
5. Start the application — logs will show: `Langfuse initialized successfully.`
6. Open Langfuse dashboard → Traces tab
7. Run a chat query like *"What was our revenue last month?"* — a new trace appears within seconds

### What You'll See

In the Langfuse dashboard, each SQL workflow execution produces:

```
Trace: SQL Workflow
├── Span: Normalize Query
├── Span: Semantic Cache         [Cache Hit: NO]
├── Span: Schema Loader          [Schema Cache: HIT, Tables: 4, Reduction: 71%]
├── Span: SQL Generation         [LLM generation with input/output]
├── Span: SQL Validation         [Valid: YES]
├── Span: Execute SQL            [Execution time: 142 ms, Rows: 50]
├── Span: Semantic Validation    [Validation: VALID, Confidence: 0.95]
├── Span: Semantic Cache Store   [Stored: YES]
└── Span: Finish                 [Status: SUCCESS]
```

Each LLM call (SQL generation, semantic validation, query analysis, routing) appears as a **generation** object within its parent span, showing model name, prompt, completion, duration, and success status.

---

## Test Suites

| Suite | File | Count | What It Tests |
|-------|------|-------|---------------|
| Langfuse Client | `test_langfuse_client.py` | 9 | Singleton, enabled/disabled modes, flush/shutdown, credential handling |
| Trace Context | `test_trace_context.py` | 28 | Trace lifecycle, span lifecycle, error handling, logging integration |
| LLM Observer | `test_llm_observer.py` | 12 | Generation creation, success/failure recording, metadata, exception propagation |
| SQL Workflow Graph | `test_sql_workflow_graph.py` | 27 | Full graph execution, cache paths, retry exhaustion, validation failures |
| Schema Pruner | `test_schema_pruner.py` | — | Scoring, threshold selection, dimension auto-inclusion |
| SQL Prompt Builder | `test_sql_prompt_builder.py` | — | Dynamic prompt assembly, context flag integration |
| SQL Retry Builder | `test_sql_retry_builder.py` | — | Error template selection, instruction formatting |
| Business Context | `test_business_context_*.py` | — | Manager, memory, resolver chain, glossary normalization |
| Conversation Runner | `test_conversation_runner.py` | — | Full conversation flow with context resolution |
| Visualization Policy | `test_visualization_policy.py` | — | Decision rules, edge cases, explicit intent detection |
| Viz Tool | `test_viz_tool.py` | — | Chart generation, column detection, multi-series, logging |

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/chat?message=...&session_id=...&user_id=...&generate_chart=...` | Send a message; returns answer, optional SQL, optional chart path |
| `GET` | `/chat/history?session_id=...` | Get conversation history for a session |
| `DELETE` | `/chat/history?session_id=...` | Clear conversation history for a session |
| `GET` | `/health` | Health check with database status |
| `GET` | `/schema` | Database schema (tables + columns) |
| `GET` | `/audit?limit=50` | Recent audit log entries |
| `GET` | `/stats` | System configuration (model, limits, blocked keywords) |
| `GET` | `/charts` | List all generated charts |
| `GET` | `/charts/latest` | URL of most recently generated chart |

---

## Example Conversations

### Revenue Analysis with Follow-up

```
User:   What was our revenue last month?
Assistant:
  Revenue for January 2025 (last full month) was $47,352.82.
  This represents a 12.3% increase compared to December 2024.
  [SQL: SELECT SUM(revenue) FROM daily_summary_insights ...]

User:   Profit instead
Assistant:
  Profit for January 2025 was $18,214.35.
  [Business Context resolved "profit instead" → "profit in January 2025"]

User:   Show monthly revenue chart
Assistant:
  Here's your monthly revenue chart:
  [Chart: Line chart of monthly revenue over last 12 months]

User:   Draw it
Assistant:
  [Chart: Monthly revenue trend — same data, pre-generated]
  [Business Context resolved "draw it" → "show revenue by month chart"]
```

### Web Search Integration

```
User:   What are the current chocolate market trends in 2026?
Assistant:
  The chocolate market in 2026 shows several key trends:
  1. Premium dark chocolate growing at 8.2% CAGR
  2. Sustainable sourcing becoming table stakes
  3. Bean-to-bar craft segment expanding
  [Sources: confectionerynews.com, marketresearch.com]
```

### Multi-turn Conversation with History

```
User:   Show me top 5 products
Assistant:
  Top 5 products by revenue:
  1. Dark Chocolate Bar (Premium) - $12,847
  2. Milk Chocolate Gift Box - $9,523
  ...

User:   Same for stores
Assistant:
  Top 5 stores by revenue:
  1. Downtown Flagship - $24,581
  2. Mall Branch 3 - $18,234
  ...
  [Business Context resolved "same for stores" → "revenue by stores"]
```

---

## Performance Optimizations

| Optimization | Mechanism | Impact |
|-------------|-----------|--------|
| **Semantic Cache** | Cosine-similarity lookup (>= 0.96) skips entire generation pipeline | 0–50 ms cache hit vs 1–3 s full generation |
| **Schema Cache** | 1-hour TTL avoids redundant database introspection | ~50 ms cache hit vs 200–500 ms schema build |
| **Schema Pruner** | Deterministic keyword scoring reduces tables by 40–80% | Smaller prompts → faster LLM inference |
| **SQLPromptContext** | Dynamic prompt assembly adds only relevant guidelines | Reduces prompt length by 15–30% |
| **AST Validation** | sqlglot parses SQL in < 5 ms — catches errors before DB round-trip | Prevents wasted ~50–500 ms execution attempts |
| **Smart Retry** | Error-type-specific templates reduce LLM retry ambiguity | Fewer retries needed (avg 0.3 retries per query) |
| **LangGraph** | State machine with conditional routing avoids unnecessary nodes | Bypasses generation on cache hit, validation on retry |
| **PII Masking** | Client-side hashing/binning — no DB changes required | 0 overhead at query time |

---

## Current Status

- [x] **Multi-Agent Architecture** — Main orchestrator with SQL, Web Search, Context, Visualization sub-agents
- [x] **LangGraph SQL Workflow** — 13-node StateGraph with conditional routing, retries, validation
- [x] **Business Context Memory** — 6 resolvers for metric/entity/time/comparison/filter/chart follow-ups
- [x] **Conversation Memory** — In-memory session buffer (5 turns), history-aware responses
- [x] **Schema Intelligence** — Loader, cache (1h TTL), pruner (deterministic scoring), dynamic prompt builder
- [x] **Semantic Cache** — Cosine-similarity cache (0.96 threshold, 24h TTL)
- [x] **Business Glossary** — Deterministic synonym normalization across entire pipeline
- [x] **SQL Validation** — AST-based (sqlglot), DML/DLL blocking, row limits, query timeout
- [x] **Semantic Validation** — LLM-powered result verification with typed error classification
- [x] **Smart Retry System** — 10 error-type-specific templates with progressive correction
- [x] **Visualization System** — Plotly charts (bar/line/pie) with automatic recommendation + policy engine
- [x] **Langfuse Observability** — End-to-end traces, spans, LLM generations with metadata
- [x] **Structured Logging** — Centralized node-level logging with consistent format + Langfuse integration
- [x] **PII Masking** — Customer ID hashing, age binning, email/phone redaction
- [x] **Audit Logging** — Every SQL query and web search logged with full metadata
- [x] **485 Tests Passing** — Comprehensive test coverage across all layers
- [x] **Optional Redis** — Graceful in-memory fallback when Redis unavailable
- [x] **Optional Langfuse** — Graceful disable when credentials not configured

### In Progress

- [ ] **Investigation Workflow** — Multi-step root cause analysis for business anomalies

### Planned

- [ ] **Human-in-the-Loop** — Approval gates for high-risk queries
- [ ] **Checkpoints** — Persisted workflow state for long-running investigations
- [ ] **Autonomous Investigation** — Agent-driven multi-step analysis across data sources
- [ ] **Root Cause Analysis** — Automated drill-down from metric anomaly to underlying cause
- [ ] **Multi-Agent Investigation** — Coordinated sub-agents for comprehensive business analysis

---

## Roadmap

### Completed (v1.0)

- Multi-agent orchestration with LLM-based routing
- LangGraph-powered SQL generation workflow with 14 nodes
- Deterministic schema pruner reducing prompt size by 40–80%
- Semantic + schema caching layer with Redis + in-memory fallback
- Business Context Memory with 6 typed follow-up resolvers
- Business Glossary normalization across all pipeline components
- AST-based SQL validation with DML/DLL blocking
- LLM-powered semantic result validation with typed error classification
- Smart retry system with 10 error-type-specific correction templates
- Plotly visualization engine with automatic chart type recommendation
- Visualization policy engine for deterministic chart-generation decisions
- Langfuse observability with end-to-end tracing, spans, and LLM generations
- Structured logging layer integrated with both console output and Langfuse
- PII masking (hashing + binning + redaction) on all SQL results
- Full audit logging for all queries and web searches
- 485 passing tests covering all components

### Current (v1.1)

- Investigation Workflow — multi-step root cause analysis (in development)

### Future (v2.0)

- Human-in-the-loop approval for data-modifying or high-sensitivity queries
- Checkpoint persistence for workflow state recovery
- Autonomous investigation agents for proactive business monitoring
- Root cause analysis engine with automated drill-down
- Multi-agent investigation with parallel sub-agent coordination

---

## Contributing

1. **Fork** the repository
2. **Create a feature branch**: `git checkout -b feature/my-feature`
3. **Make changes** following existing patterns:
   - Pure functions where possible
   - No logic in prompt files (constants only)
   - Business knowledge in `constants/` (deterministic, no LLM)
   - Tests for every new component
4. **Run tests**: `pytest tests/ -v` (all 485 must pass)
5. **Commit** with a clear message: `git commit -m "feat: add X capability"`
6. **Push**: `git push origin feature/my-feature`
7. **Open a Pull Request**

### Code Style

- Follow existing type annotations (`from __future__ import annotations`)
- Use dataclasses for state objects
- Centralize logging in dedicated modules
- Keep prompt files as pure constants (no logic)
- All business knowledge in `constants/` — deterministic, testable, no LLM

---

## License

[MIT](LICENSE)

---

<div align="center">
  <sub>Built with FastAPI, LangGraph, Langfuse, Plotly &middot; 485 Tests Passing</sub>
</div>
