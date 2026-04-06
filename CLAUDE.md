# AgentForge

Sistema multi-agente de desarrollo autónomo de software.

## Stack

- Python 3.11+, FastAPI, SQLAlchemy async, Alembic
- LangGraph (orquestación), LiteLLM (abstracción LLM)
- ChromaDB (RAG), sentence-transformers / OpenAI embeddings
- Redis Streams (cola de mensajes), PostgreSQL (persistencia)
- Docker Compose para infraestructura

## Estructura

```
src/agentforge/
├── agents/         # Agentes: leader (LangGraph), backend
├── api/v1/         # FastAPI endpoints
├── db/models/      # SQLAlchemy models
├── git/            # GitHub adapter, git operations
├── llm/            # LLM Router (LiteLLM), prompts
├── rag/            # ChromaDB, scanner, embeddings, retriever
├── telegram/       # Bot + handlers
├── utils/          # Crypto (AES-256)
└── worker/         # Redis Streams consumer
```

## Comandos

```bash
# Levantar infra
docker compose up -d

# Migraciones
alembic upgrade head

# Correr API
uvicorn agentforge.main:app --host 0.0.0.0 --port 8080

# Correr worker
python -m agentforge.worker.task_worker

# Correr Telegram bot
python -m agentforge.telegram.bot

# Tests
pytest tests/ -v --ignore=tests/test_api/test_projects.py --ignore=tests/test_api/test_tasks.py

# Lint
ruff check src/ tests/
```

## Convenciones

- Async everywhere: SQLAlchemy async, aioredis, httpx async
- Modelos DB: UUID PKs, TimestampMixin, enums como SQLAlchemy Enum
- API: FastAPI con Pydantic v2, `from_attributes=True`
- Embeddings: `EMBEDDING_PROVIDER=local` (gratis) o `openai`
- Credenciales por proyecto cifradas con Fernet (AES-256)
- GitHub token es por proyecto, Anthropic/Telegram keys son globales
