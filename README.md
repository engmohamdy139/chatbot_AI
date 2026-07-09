# Sales Intelligence Chatbot

A Multi-Agent Chatbot for Retail Analytics that answers natural language questions about chocolate sales data.

## Architecture

```
User → FastAPI → Main Orchestrator (ReAct) → SQL Agent / Web Search Agent → Response
```

### Multi-Agent System

- **Main Orchestrator Agent** (GPT-4o-mini): Routes queries to sub-agents, synthesizes responses
- **SQL Agent** (Qwen 2.5 14B): Generates and executes SQL against the database
- **Web Search Agent**: Isolated web search (no DB access)

### Memory (4 Layers)

1. **Conversation Buffer**: Last 5 turns per session (in-memory)
2. **Schema Cache**: Tables/columns/relationships (Redis, 1h TTL)
3. **Semantic Cache**: NL Query → SQL (Redis + embeddings, 24h TTL)
4. **User Profile**: Timezone, city, chart preference (persistent)

## Setup

### Prerequisites

- Python 3.10+
- Ollama (with `qwen2.5:14b` model)
  ```bash
  ollama pull qwen2.5:14b
  ```
- Redis (optional — falls back to in-memory cache)
- OpenAI API key

### Installation

1. Clone the repository:
   ```bash
   cd sales_chatbot
   ```

2. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Configure environment:
   ```bash
   cp .env.example .env
   # Edit .env with your OpenAI API key and other settings
   ```

5. Seed the database:
   ```bash
   python -m scripts.seed_db
   ```

### Running

Start the server:

```bash
uvicorn app.app:app --reload --host 0.0.0.0 --port 8000
```

### API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/chat?message=...&session_id=...` | Send a message to the chatbot |
| GET | `/chat/history?session_id=...` | Get conversation history |
| DELETE | `/chat/history?session_id=...` | Clear conversation history |
| GET | `/health` | Health check |
| GET | `/schema` | Database schema |
| GET | `/audit` | Audit log |
| GET | `/stats` | System statistics |

### Example Queries

- "What was our total revenue yesterday?"
- "Show me the top 5 products by revenue"
- "Which store had the highest profit margin?"
- "How many new customers did we get today?"
- "Create a chart of daily revenue for the last week"
- "What are the current chocolate market trends?" (web search)

## Security

- AST-based SQL validation (sqlglot)
- Read-only database execution
- Row limit: 10,000 per query
- Query timeout: 30 seconds
- Blocked destructive SQL keywords
- PII masking (customer IDs hashed, ages binned)
- Web Search agent isolated from DB context
- Full audit logging

## Tech Stack

- **Backend**: FastAPI
- **Main LLM**: GPT-4o-mini (OpenAI)
- **SQL LLM**: Qwen 2.5 14B (Ollama)
- **Validation**: sqlglot
- **Charts**: matplotlib
- **Cache**: Redis (in-memory fallback)