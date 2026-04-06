# API Reference

Base URL: `http://localhost:8080/api/v1`

> La documentación interactiva (Swagger UI) está disponible en `/docs`
> y la especificación OpenAPI en `/openapi.json` cuando el servidor está corriendo.

## Health

| Method | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/health` | Estado del servicio |
| GET | `/health/checks` | Checklists automatizados (env, connections, security) |

## Auth

| Method | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/auth/register` | Registrar usuario |
| POST | `/auth/login` | Login, retorna JWT |

## Projects

| Method | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/projects/` | Listar proyectos |
| POST | `/projects/` | Crear proyecto |
| GET | `/projects/{id}` | Obtener proyecto |
| POST | `/projects/{id}/scan?incremental=false` | Scan RAG (full o incremental) |

## Tasks

| Method | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/tasks/` | Listar tareas (filtros: project_id, status) |
| POST | `/tasks/` | Crear tarea (dispara pipeline) |
| GET | `/tasks/{id}` | Obtener tarea |

## Executions

| Method | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/executions/by-task/{task_id}` | Ejecuciones por tarea |

## Agents

| Method | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/agents/` | Listar configuración de agentes |
| PUT | `/agents/{type}/model` | Cambiar modelo de un agente |
| GET | `/agents/hooks` | Listar hooks registrados |

## Plugins

| Method | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/plugins/agents` | Listar agentes custom |
| PUT | `/plugins/agents/{name}` | Registrar agente custom |
| DELETE | `/plugins/agents/{name}` | Eliminar agente custom |

## Metrics

| Method | Endpoint | Descripción |
|--------|----------|-------------|
| GET | `/metrics/overview` | Métricas globales (tokens, costo, tareas) |
| GET | `/metrics/by-project/{id}` | Métricas por proyecto |

## Webhooks

| Method | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/webhooks/clickup` | Webhook ClickUp |
| POST | `/webhooks/gitlab` | Webhook GitLab |
| POST | `/webhooks/bitbucket` | Webhook Bitbucket |

## WebSocket

| Endpoint | Descripción |
|----------|-------------|
| `ws://localhost:8080/api/v1/ws/tasks/{task_id}` | Streaming en tiempo real de eventos de tarea |

### Mensajes WebSocket

```json
{"type": "agent_started", "agent": "backend", "subtask_id": "st-1", "title": "..."}
{"type": "agent_completed", "agent": "backend", "summary": "...", "tokens": 1500}
{"type": "agent_failed", "agent": "backend", "error": "..."}
{"type": "audit_passed", "summary": "..."}
{"type": "audit_blocked", "summary": "..."}
{"type": "pr_created", "pr_url": "https://...", "pr_number": 42}
```

## Modelos de Datos

### Task Status Flow

```
pending → planning → in_progress → review → completed
                                         → failed
                                   → cancelled
```

### Task Priorities

`low` | `medium` | `high` | `critical`

### Task Sources

`api` | `telegram` | `webhook`

### Agent Types

`leader` | `backend` | `frontend` | `qa` | `auditor` | custom (via plugins)

### User Roles

`admin` | `lead` | `viewer`

### Git Platforms

`github` | `gitlab` | `bitbucket`
