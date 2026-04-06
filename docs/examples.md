# Ejemplos de Uso

## 1. Flujo básico: crear proyecto y tarea via API

```bash
# Registrar un proyecto
curl -X POST http://localhost:8080/api/v1/projects/ \
  -H "Content-Type: application/json" \
  -d '{
    "name": "mi-api",
    "repo_url": "https://github.com/tu-org/mi-api.git",
    "git_platform": "github"
  }'

# Escanear el repo (indexar en RAG)
curl -X POST http://localhost:8080/api/v1/projects/{project_id}/scan

# Crear una tarea
curl -X POST http://localhost:8080/api/v1/tasks/ \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": "{project_id}",
    "title": "Agregar endpoint de login con JWT",
    "description": "Crear POST /auth/login que reciba email y password, valide contra la DB, y retorne un JWT token. Incluir tests unitarios.",
    "priority": "high"
  }'

# Consultar estado
curl http://localhost:8080/api/v1/tasks/{task_id}
```

## 2. Configurar modelo por agente

```bash
# Ver configuración actual de agentes
curl http://localhost:8080/api/v1/agents/

# Cambiar el Backend a GPT-4o
curl -X PUT http://localhost:8080/api/v1/agents/backend/model \
  -H "Content-Type: application/json" \
  -d '{"model_id": "openai/gpt-4o", "temperature": 0.2}'

# Usar Haiku para QA (más barato)
curl -X PUT http://localhost:8080/api/v1/agents/qa/model \
  -H "Content-Type: application/json" \
  -d '{"model_id": "anthropic/claude-3-5-haiku-20241022"}'
```

## 3. Registrar un agente custom via plugin

```yaml
# agents.yml
agents:
  - name: devops
    module: my_agents.devops
    class: DevOpsAgent
    model: anthropic/claude-sonnet-4-20250514
    description: Maneja Docker, CI/CD, infraestructura
```

```python
# my_agents/devops.py
from agentforge.agents.base import AgentResult, BaseAgent

class DevOpsAgent(BaseAgent):
    @property
    def agent_type(self) -> str:
        return "devops"

    async def execute(self, subtask, context, workspace_path) -> AgentResult:
        # Tu lógica aquí
        ...
```

O via API REST:
```bash
curl -X PUT http://localhost:8080/api/v1/plugins/agents/devops \
  -H "Content-Type: application/json" \
  -d '{"module": "my_agents.devops", "class_name": "DevOpsAgent"}'
```

## 4. Registrar hooks de eventos

```python
from agentforge.hooks.events import event_bus, Event

@event_bus.on(Event.PR_CREATED)
async def notify_slack(data):
    """Enviar notificación a Slack cuando se crea un PR."""
    pr_url = data["pr_url"]
    # slack_webhook.send(f"New PR: {pr_url}")

@event_bus.on(Event.AUDIT_BLOCKED)
async def alert_on_block(data):
    """Alerta cuando el auditor bloquea un PR."""
    print(f"BLOCKED: {data['summary']}")

@event_bus.on(Event.TASK_FAILED)
async def log_failure(data):
    """Log detallado de tareas fallidas."""
    print(f"Task {data['task_id']} failed: {data.get('error')}")
```

## 5. Telegram Bot

```
/nueva mi-api Agregar endpoint de autenticación JWT
/estado abc12345
/proyectos
/escanear mi-api
/agentes
```

## 6. Re-indexación incremental del RAG

```bash
# Scan completo (primera vez)
curl -X POST http://localhost:8080/api/v1/projects/{id}/scan

# Scan incremental (solo archivos modificados)
curl -X POST "http://localhost:8080/api/v1/projects/{id}/scan?incremental=true"
```

## 7. Health checks

```bash
curl http://localhost:8080/api/v1/health/checks | python -m json.tool
```

Respuesta:
```json
{
  "status": "healthy",
  "passed": 8,
  "failed": 0,
  "total": 10,
  "checks": [
    {"category": "config", "check": "ANTHROPIC_API_KEY", "passed": true, ...},
    {"category": "connection", "check": "PostgreSQL", "passed": true, ...},
    {"category": "security", "check": "DEBUG_MODE", "passed": true, ...}
  ]
}
```
