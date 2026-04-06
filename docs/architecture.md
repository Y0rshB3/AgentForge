# Arquitectura AgentForge

## Diagrama de Capas

```
┌─────────────────────────────────────────────────────────────┐
│                    CAPA DE ENTRADA                          │
│  Telegram Bot · API REST · ClickUp Webhook · GitLab/BB     │
└─────────────────────┬───────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│                 CAPA DE ORQUESTACIÓN                        │
│  Agente Líder (LangGraph) · Task Router · Redis Streams     │
│                                                             │
│  receive → load_context → clarify → plan → dispatch         │
│                                     → monitor → audit       │
│                                     → consolidate → END     │
└─────────────────────┬───────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│              CAPA DE AGENTES ESPECIALIZADOS                  │
│                                                             │
│  ┌──────────┐ ┌──────────┐ ┌────────┐ ┌─────────┐          │
│  │ Backend  │ │ Frontend │ │   QA   │ │ Auditor │          │
│  │ Código   │ │ UI/UX    │ │ E2E    │ │ Review  │          │
│  │ Tests    │ │ Estilos  │ │ Visual │ │ SAST    │          │
│  │ DB       │ │ A11y     │ │ Perf   │ │ Approve │          │
│  └──────────┘ └──────────┘ └────────┘ └─────────┘          │
│                                                             │
│  + Agentes Custom via Plugin Registry (agents.yml)          │
└─────────────────────┬───────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│              CAPA DE MEMORIA Y CONTEXTO                      │
│  ChromaDB (RAG por proyecto) · Memoria por agente            │
│  Decision Log · Embeddings (local/OpenAI)                    │
└─────────────────────┬───────────────────────────────────────┘
                      │
┌─────────────────────▼───────────────────────────────────────┐
│              CAPA DE INTEGRACIONES                            │
│  GitHub/GitLab/Bitbucket · ClickUp/Jira/Linear/Asana        │
│  LLM APIs (Claude/GPT/Gemini/Ollama) · OpenTelemetry        │
└─────────────────────────────────────────────────────────────┘
```

## Diagrama de Secuencia: Tarea → PR

```mermaid
sequenceDiagram
    actor User
    participant TG as Telegram Bot
    participant API as FastAPI
    participant Redis as Redis Streams
    participant Worker
    participant Leader as Agente Líder
    participant RAG as ChromaDB
    participant Backend as Agente Backend
    participant Auditor as Agente Auditor
    participant Git as GitHub

    User->>TG: /nueva mi-api "Agregar login JWT"
    TG->>API: POST /tasks/
    API->>Redis: xadd tasks:pending
    API-->>TG: Task created ✅

    Redis->>Worker: xreadgroup
    Worker->>Leader: invoke(initial_state)

    Leader->>RAG: load_context (query semántico)
    RAG-->>Leader: contexto del proyecto

    Leader->>Leader: clarify (¿es ambigua?)
    Leader->>Leader: plan (descomponer en subtareas)

    Leader->>Backend: dispatch(subtask: "crear auth endpoint")
    Backend->>Backend: LLM genera código
    Backend->>Backend: write_file(workspace)
    Backend-->>Leader: AgentResult(files_created, summary)

    Leader->>Auditor: audit(todos los archivos generados)
    Auditor->>Auditor: LLM revisa código
    Auditor-->>Leader: approve ✅

    Leader->>Git: clone, branch, commit, push
    Leader->>Git: create_pull_request
    Git-->>Leader: PR #42 url

    Leader-->>Worker: final_state
    Worker->>TG: notify_task_completed(pr_url)
    TG-->>User: ✅ PR: github.com/.../pull/42
```

## Diagrama de Estado: Task Lifecycle

```mermaid
stateDiagram-v2
    [*] --> pending: task created
    pending --> planning: worker picks up
    planning --> in_progress: plan generated
    in_progress --> review: agents complete
    review --> completed: audit passed + PR created
    review --> failed: audit blocked
    in_progress --> failed: agent error
    pending --> cancelled: user cancels
    completed --> [*]
    failed --> [*]
    cancelled --> [*]
```

## Matriz de Decisión de Agentes

| Tarea | Agente | Modelo sugerido | Justificación |
|-------|--------|----------------|---------------|
| API endpoint, DB migration | Backend | Claude Sonnet | Código complejo, necesita razonamiento |
| Componente React/Vue | Frontend | Claude Sonnet | UI coherente con design system |
| Validación E2E | QA | Claude Haiku | Generación de scripts repetitivos |
| Code review pre-PR | Auditor | Claude Sonnet | Análisis profundo de seguridad |
| Orquestación/planning | Leader | Claude Sonnet | Descomposición de tareas |
| Tarea custom | Plugin | Configurable | Via agents.yml |

## Comparativa: Sub-agentes vs Plugins

| Aspecto | Sub-agentes built-in | Plugins (agents.yml) |
|---------|---------------------|----------------------|
| Registro | Hardcoded en _get_agent() | YAML o API REST |
| Modelo | Configurable via API | Configurable en YAML |
| Memoria | ChromaDB por agente | ChromaDB por agente |
| Ciclo de vida | Managed por Leader | Managed por Leader |
| Caso de uso | Agentes core del sistema | Agentes específicos del equipo |
