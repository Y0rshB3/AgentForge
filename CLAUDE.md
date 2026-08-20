# AgentForge

Sistema multi-agente de desarrollo autónomo de software.

## Stack

- Python 3.11+, FastAPI, SQLAlchemy async, Alembic
- LangGraph (orquestación), LiteLLM (abstracción LLM)
- pgvector (RAG híbrido + memoria por agente), nomic-embed-code / OpenAI embeddings
- Redis Streams (cola de mensajes), PostgreSQL (persistencia + vectores)
- Playwright (QA browser automation, visual regression)
- React 18 + Vite + Tailwind (dashboard)
- Docker Compose para infraestructura

## Estructura

```
src/agentforge/
├── agents/           # leader (LangGraph), backend, frontend, qa, auditor
├── api/v1/           # health, projects, tasks, executions, agents, auth, metrics, webhooks
├── auth/             # JWT, password hashing, role-based deps
├── db/models/        # Project, Task, Execution, Credential, User, Tenant
├── git/              # GitHub, GitLab, Bitbucket adapters + factory
├── integrations/     # ClickUp, Jira, Linear, Asana
├── llm/              # LLM Router (LiteLLM), prompts por agente
├── memory/           # Memoria persistente por agente (pgvector)
├── observability/    # OpenTelemetry tracing, LangSmith
├── rag/              # pgvector, hybrid retriever, grep search, structural map, scanner
├── telegram/         # Bot + handlers (/nueva, /estado, /proyectos, /escanear)
├── utils/            # Crypto (AES-256)
└── worker/           # Redis Streams consumer con graceful shutdown
dashboard/            # React 18 + Vite + Tailwind
```

## Leader Graph (LangGraph)

```
receive_task → load_context → clarify → plan → dispatch → monitor → audit → consolidate → END
```

- `clarify`: evalúa si la tarea es ambigua, genera preguntas via Telegram
- `audit`: AuditorAgent como gate obligatorio pre-PR, bloquea si hay issues de seguridad
- `dispatch`: inyecta tracing OpenTelemetry por agente

## Comandos

```bash
# === DESARROLLO ===
docker compose up -d                    # Levantar infra (PostgreSQL+pgvector, Redis)
alembic upgrade head                    # Migraciones
uvicorn agentforge.main:app --port 8080 # API
python -m agentforge.worker.task_worker # Worker
python -m agentforge.telegram.bot       # Telegram bot
cd dashboard && npm install && npm run dev  # Dashboard

# === PRODUCCIÓN ===
docker compose -f docker-compose.prod.yml up -d  # Todo containerizado

# === TESTS ===
pytest tests/ -v --ignore=tests/test_api/test_projects.py --ignore=tests/test_api/test_tasks.py
ruff check src/ tests/
```

## Convenciones

- Async everywhere: SQLAlchemy async, aioredis, httpx async
- Modelos DB: UUID PKs, TimestampMixin, enums como SQLAlchemy Enum
- API: FastAPI con Pydantic v2, `from_attributes=True`
- Embeddings: `EMBEDDING_PROVIDER=nomic` (código, default), `local` (genérico), `openai`
- Credenciales por proyecto cifradas con Fernet (AES-256)
- GitHub token es por proyecto, Anthropic/Telegram keys son globales
- Auth: JWT con roles (admin, lead, viewer), multi-tenant por namespace
- RAG híbrido: grep exacto → pgvector semántico + full-text (RRF) → mapa estructural
- Memoria: cada agente tiene su propia memoria en pgvector por proyecto
- Observabilidad: OpenTelemetry spans por agente, LangSmith para LLM calls
