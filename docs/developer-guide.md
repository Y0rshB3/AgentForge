# Developer Guide

## Estructura del proyecto

```
src/agentforge/
├── agents/           # Agentes del sistema
│   ├── base.py       # BaseAgent ABC + AgentResult
│   ├── leader/       # Orquestador (LangGraph)
│   │   ├── state.py  # LeaderState TypedDict
│   │   ├── nodes.py  # Nodos del grafo
│   │   └── graph.py  # Compilación del StateGraph
│   ├── backend/      # Generación de código servidor
│   ├── frontend/     # Generación de componentes UI
│   ├── qa/           # Playwright E2E + visual regression
│   └── auditor/      # Code review + SAST
├── api/v1/           # Endpoints FastAPI
├── auth/             # JWT + password hashing
├── checks/           # Checklists automatizados
├── db/models/        # SQLAlchemy models
├── git/              # Adapters: GitHub, GitLab, Bitbucket
├── hooks/            # Sistema de eventos
├── integrations/     # ClickUp, Jira, Linear, Asana
├── llm/              # LLM Router + prompts
├── memory/           # Memoria persistente por agente
├── observability/    # OpenTelemetry + LangSmith
├── plugins/          # Registro dinámico de agentes
├── rag/              # ChromaDB: scanner, embeddings, retriever
├── telegram/         # Bot + handlers
├── utils/            # Crypto
└── worker/           # Redis Streams consumer
```

## Crear un agente custom

### 1. Implementar BaseAgent

```python
from agentforge.agents.base import AgentResult, BaseAgent

class MyAgent(BaseAgent):
    @property
    def agent_type(self) -> str:
        return "my_agent"

    async def execute(self, subtask: dict, context: str, workspace_path: str) -> AgentResult:
        # subtask tiene: id, title, description, files, project_id
        # context tiene: RAG context + memoria del agente
        # workspace_path: ruta al repo clonado

        # Tu lógica aquí...

        return AgentResult(
            success=True,
            files_created=["path/to/new_file.py"],
            summary="Lo que hizo el agente",
            tokens_used=1500,
        )
```

### 2. Usar memoria del agente

```python
async def execute(self, subtask, context, workspace_path):
    project_id = subtask.get("project_id", "")
    memory = self.get_memory(project_id)

    # Recuperar conocimiento previo
    past_context = await memory.recall_as_context(subtask["description"])

    # ... hacer trabajo ...

    # Almacenar decisión para futuras ejecuciones
    await memory.store_decision(
        decision="Usé pattern X para resolver Y",
        context=subtask["description"],
        files=["file.py"],
    )
```

### 3. Registrar el agente

Via `agents.yml`:
```yaml
agents:
  - name: my_agent
    module: my_module
    class: MyAgent
    description: Mi agente custom
```

O via API:
```bash
curl -X PUT http://localhost:8080/api/v1/plugins/agents/my_agent \
  -H "Content-Type: application/json" \
  -d '{"module": "my_module", "class_name": "MyAgent"}'
```

## Agregar hooks

```python
from agentforge.hooks.events import event_bus, Event

@event_bus.on(Event.PR_CREATED)
async def on_pr(data):
    print(f"PR created: {data['pr_url']}")

# Eventos disponibles:
# TASK_CREATED, TASK_STARTED, TASK_COMPLETED, TASK_FAILED
# AGENT_STARTED, AGENT_COMPLETED, AGENT_FAILED
# AUDIT_PASSED, AUDIT_BLOCKED
# PR_CREATED, SCAN_COMPLETED, CLARIFICATION_NEEDED
```

## Agregar un endpoint API

```python
# src/agentforge/api/v1/my_endpoint.py
from fastapi import APIRouter

router = APIRouter(prefix="/my-feature", tags=["my-feature"])

@router.get("/")
async def my_endpoint():
    return {"message": "hello"}
```

Registrarlo en `src/agentforge/api/router.py`:
```python
from agentforge.api.v1 import my_endpoint
api_router.include_router(my_endpoint.router)
```

## Tests

```bash
# Todos los tests
pytest tests/ -v

# Con coverage
pytest tests/ --cov=agentforge --cov-report=html

# Solo un módulo
pytest tests/test_hooks/ -v

# Lint
ruff check src/ tests/
```

## Convenciones de código

- **Async**: todo I/O es async (SQLAlchemy, Redis, httpx)
- **Types**: UUID para PKs, enums para estados
- **Errors**: no silenciar excepciones, loguear y propagar
- **Tests**: un archivo de test por módulo, mocks para servicios externos
- **Imports**: ruff ordena automáticamente (I001)
- **Líneas**: máximo 120 caracteres
