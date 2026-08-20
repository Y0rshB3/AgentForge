# Troubleshooting AgentForge

## Diagnóstico rápido

```bash
# 1. Verificar servicios
docker compose ps

# 2. Ejecutar health checks automatizados
curl http://localhost:8080/api/v1/health/checks | python -m json.tool

# 3. Ver logs del worker
docker compose logs worker --tail=50

# 4. Ver estado de tareas
curl http://localhost:8080/api/v1/tasks/ | python -m json.tool
```

## Problemas comunes

### Worker no procesa tareas

**Síntoma:** Las tareas quedan en estado `pending` indefinidamente.

**Diagnóstico:**
```bash
# Verificar que Redis está corriendo
docker compose exec redis redis-cli ping

# Verificar el consumer group
docker compose exec redis redis-cli XINFO GROUPS tasks:pending

# Ver si hay mensajes pendientes
docker compose exec redis redis-cli XLEN tasks:pending
```

**Soluciones:**
1. Verificar que el worker está corriendo: `docker compose logs worker`
2. Verificar `REDIS_URL` en `.env`
3. Reiniciar worker: `docker compose restart worker`

### LLM no responde / timeout

**Síntoma:** Tareas fallan con "LLM call failed" o timeout.

**Diagnóstico:**
```bash
# Verificar API key
curl -H "x-api-key: $ANTHROPIC_API_KEY" \
  -H "content-type: application/json" \
  -H "anthropic-version: 2023-06-01" \
  https://api.anthropic.com/v1/messages \
  -d '{"model":"claude-sonnet-4-20250514","max_tokens":10,"messages":[{"role":"user","content":"hi"}]}'
```

**Soluciones:**
1. Verificar `ANTHROPIC_API_KEY` en `.env`
2. Verificar fallback model: `FALLBACK_MODEL` configurado
3. Aumentar timeout en config del agente via API

### El scan RAG falla

**Síntoma:** `POST /projects/{id}/scan` no indexa archivos.

**Diagnóstico:**
```bash
# Verificar PostgreSQL con pgvector
docker compose exec postgres psql -U agentforge -c "SELECT extversion FROM pg_extension WHERE extname = 'vector';"

# Ver embeddings indexados
docker compose exec postgres psql -U agentforge -c "SELECT count(*) FROM code_embeddings;"
```

**Soluciones:**
1. Verificar que el repo está clonado en `WORKSPACE_DIR`
2. Verificar que la migración `011_add_pgvector_embeddings` está aplicada (`alembic current`)
3. Para embeddings locales: verificar que `sentence-transformers` está instalado

### Audit bloquea todos los PRs

**Síntoma:** El auditor siempre devuelve "block".

**Diagnóstico:**
```bash
# Ver ejecuciones del auditor
curl http://localhost:8080/api/v1/executions/by-task/{task_id} | python -m json.tool
```

**Soluciones:**
1. Revisar los prompts del auditor en `src/agentforge/llm/prompts/auditor.py`
2. Ajustar temperatura del auditor (bajar a 0.0 para más consistencia)
3. Verificar que el RAG tiene contexto de convenciones del proyecto

## Logs y métricas clave

| Log pattern | Significado |
|------------|-------------|
| `Worker started, listening on tasks:pending` | Worker listo |
| `Processing task {id}` | Tarea en progreso |
| `Plan generated: N subtasks` | Leader descompuso la tarea |
| `BackendAgent completed: X created, Y modified` | Agente terminó |
| `Audit result: passed=True` | Código aprobado |
| `Created PR #N on {repo}` | PR creado exitosamente |
| `Worker shutting down, cleaning up...` | Graceful shutdown |

| Endpoint de métricas | Qué muestra |
|---------------------|-------------|
| `GET /health` | Estado básico del servicio |
| `GET /health/checks` | Checklist completo de validación |
| `GET /metrics/overview` | Tokens, costo, tareas totales |
| `GET /metrics/by-project/{id}` | Métricas por proyecto y agente |
| `GET /agents/hooks` | Hooks registrados en el event bus |
