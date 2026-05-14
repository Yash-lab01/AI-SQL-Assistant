# 🤖 AI SQL Assistant

**Natural Language → SQL** with safety guardrails. Powered by a local LLM (Ollama) and MySQL.

Ask questions in plain English → get SQL queries generated, safety-checked, and executed.

## Features

- 🗣️ **Natural Language to SQL** — Type questions like "Show me all employees in engineering"
- 🛡️ **Safety First** — Destructive queries (DROP, TRUNCATE, DELETE without WHERE) are blocked
- ✅ **Confirmation Workflow** — Write operations show affected row count before execution
- 📝 **Audit Trail** — Every query attempt is logged
- 🔒 **Read-Only Mode** — One toggle to restrict all operations to SELECT
- 🔄 **Auto-Retry** — Failed queries are automatically corrected and retried
- 📊 **Schema-Aware** — LLM knows your tables, columns, and relationships
- 📥 **CSV Export** — Download query results

## Prerequisites

1. **Python 3.11+**
2. **MySQL 8.x** — running locally
3. **Ollama** — [Download](https://ollama.com/download)

## Setup

```bash
# 1. Clone and navigate
cd AI-SQL-Assistant

# 2. Create virtual environment
python -m venv .venv
.venv\Scripts\activate    # Windows
# source .venv/bin/activate  # Linux/Mac

# 3. Install dependencies
pip install -r requirements.txt

# 4. Pull Ollama model (~4GB download)
ollama pull mistral:7b

# 5. Configure MySQL credentials
copy .env.example .env
# Edit .env with your MySQL host, user, password

# 6. (Optional) Seed the demo database
python scripts/seed_sample_db.py

# 7. Run the app
streamlit run app.py
```

## Project Structure

```
├── app.py                  # Streamlit entry point
├── core/
│   ├── agent.py            # LLM agent (NL → SQL pipeline)
│   ├── database.py         # MySQL connection management
│   ├── schema.py           # Schema introspection
│   └── query_explainer.py  # SQL → English explanations
├── safety/
│   ├── classifier.py       # Query type classification
│   ├── guard.py            # Safety gate (block/confirm/allow)
│   ├── sanitizer.py        # Input sanitization
│   └── audit.py            # Audit logging
├── ui/
│   ├── sidebar.py          # Connection form & settings
│   ├── chat.py             # Chat interface
│   └── results.py          # Result display & CSV export
├── tests/                  # Unit tests
└── scripts/
    └── seed_sample_db.py   # Sample database creator
```

## Safety Architecture

| Query Type | Examples | Action |
|---|---|---|
| **READ** | SELECT, SHOW, DESCRIBE | ✅ Auto-execute |
| **WRITE** | INSERT, UPDATE (with WHERE), DELETE (with WHERE) | ⚠️ Confirm first |
| **DESTRUCTIVE** | DROP, TRUNCATE, DELETE/UPDATE without WHERE | 🛑 Blocked |
| **DDL** | CREATE, ALTER | ⚠️ Confirm first |

## Running Tests

```bash
pytest tests/ -v
```

## Tech Stack

- **LLM**: Ollama (mistral:7b)
- **Framework**: LangChain
- **Database**: MySQL + SQLAlchemy
- **UI**: Streamlit
- **Safety**: sqlparse + regex classification
