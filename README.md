# AgentForge

**Sistema multi-agente de desarrollo autónomo de software** — desde la tarea hasta el Pull Request.

[![CI](https://github.com/Y0rshB3/AgentForge/actions/workflows/ci.yml/badge.svg)](https://github.com/Y0rshB3/AgentForge/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)

AgentForge orquesta un equipo de agentes de IA (líder, backend, frontend, QA, auditor) que reciben tareas —vía API, dashboard o Telegram—, planifican, implementan código en tu repositorio, lo validan en el navegador y abren un Pull Request revisado.

## ✨ Features

- 🧠 **Agente líder con LangGraph**: desglosa tareas, pide aclaraciones si hay ambigüedad, planifica y despacha subtareas a agentes especializados
- 🔍 **Auditor como gate obligatorio**: revisa seguridad y calidad antes de cada PR; bloquea si encuentra issues
- 📚 **RAG híbrido con pgvector**: grep exacto → búsqueda semántica + full-text (RRF) → mapa estructural del repo
- 🧩 **Memoria persistente por agente**: cada agente acumula contexto por proyecto en pgvector
- 🤖 **Multi-LLM via LiteLLM**: Anthropic Claude, OpenAI, Gemini, Ollama local, con enrutamiento por agente
- 🖥️ **Code runners intercambiables**: Claude Code, OpenCode, Codex o cualquier CLI custom
- 🌐 **QA con browser real**: Playwright para validación funcional y regresión visual
- 🔀 **Multi-plataforma git**: GitHub, GitLab y Bitbucket
- 📋 **Integraciones**: ClickUp, Jira, Linear, Asana y bot de Telegram
- 📊 **Dashboard**: React 18 + Vite + Tailwind para configurar agentes y monitorear tareas en tiempo real
- 🔐 **Multi-tenant**: JWT con roles, credenciales por proyecto cifradas con AES-256
- 🔭 **Observabilidad**: OpenTelemetry por agente y LangSmith para llamadas LLM

## 🏗️ Arquitectura

```
receive_task → load_context → clarify → plan → dispatch → monitor → audit → consolidate → PR
```

| Componente | Tecnología |
|---|---|
| Orquestación | LangGraph |
| API | FastAPI + SQLAlchemy async + Alembic |
| LLM | LiteLLM (multi-proveedor) |
| RAG y memoria | PostgreSQL + pgvector, nomic-embed-code |
| Cola de mensajes | Redis Streams |
| QA | Playwright |
| Dashboard | React 18 + Vite + Tailwind |

## 🚀 Quick start

Requisitos: Python 3.11+, Docker, Node.js 18+ (dashboard).

```bash
git clone https://github.com/Y0rshB3/AgentForge.git
cd AgentForge

# Configurar entorno
cp .env.example .env   # edita tus API keys

# Infraestructura (PostgreSQL + pgvector, Redis)
docker compose up -d

# Dependencias y migraciones
pip install -e ".[dev]"
alembic upgrade head

# API
uvicorn agentforge.main:app --port 8080

# Worker (en otra terminal)
python -m agentforge.worker.task_worker

# Telegram bot (opcional)
python -m agentforge.telegram.bot

# Dashboard (opcional)
cd dashboard && npm install && npm run dev
```

Producción, todo containerizado:

```bash
docker compose -f docker-compose.prod.yml up -d
```

Documentación completa en [`docs/`](docs/): [getting started](docs/getting-started.md), [arquitectura](docs/architecture.md), [API reference](docs/api-reference.md), [guía de desarrollo](docs/developer-guide.md), [ejemplos](docs/examples.md) y [troubleshooting](docs/troubleshooting.md).

## 🧪 Tests

```bash
pytest tests/ -v --ignore=tests/test_api/test_projects.py --ignore=tests/test_api/test_tasks.py
ruff check src/ tests/
```

## 📁 Estructura

```
src/agentforge/
├── agents/           # leader (LangGraph), backend, frontend, qa, auditor
├── api/v1/           # REST API (projects, tasks, executions, auth, metrics...)
├── auth/             # JWT, roles, multi-tenant
├── db/models/        # SQLAlchemy async models
├── git/              # GitHub, GitLab, Bitbucket adapters
├── integrations/     # ClickUp, Jira, Linear, Asana
├── llm/              # LLM Router (LiteLLM) + prompts por agente
├── memory/           # Memoria persistente por agente (pgvector)
├── rag/              # RAG híbrido: pgvector + grep + mapa estructural
├── telegram/         # Bot y handlers
└── worker/           # Redis Streams consumer
dashboard/            # React 18 + Vite + Tailwind
```

## 🤝 Contribuir

Los issues y pull requests son bienvenidos. Antes de abrir un PR, corre los tests y el linter.

## 📄 Licencia

[MIT](LICENSE)
