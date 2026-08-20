# Getting Started

## Requisitos

- Python 3.11+
- Docker & Docker Compose
- Node.js 18+ (para el dashboard)

## Setup rápido

### 1. Clonar y configurar

```bash
git clone <repo-url>
cd AgentForge

# Copiar variables de entorno
cp .env.example .env
```

Editar `.env` con tus keys:

```bash
ANTHROPIC_API_KEY=sk-ant-...       # Requerido
TELEGRAM_BOT_TOKEN=123456:ABC-...  # Requerido para bot
ENCRYPTION_KEY=$(python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
```

### 2. Levantar infraestructura

```bash
docker compose up -d
```

Esto levanta PostgreSQL (con pgvector) y Redis.

### 3. Instalar dependencias y migrar

```bash
pip install -e ".[dev]"
alembic upgrade head
```

### 4. Verificar instalación

```bash
# Health check
uvicorn agentforge.main:app --port 8080 &
curl http://localhost:8080/api/v1/health

# Checklists automatizados
curl http://localhost:8080/api/v1/health/checks | python -m json.tool

# Tests
pytest tests/ -v --ignore=tests/test_api/test_projects.py --ignore=tests/test_api/test_tasks.py
```

### 5. Registrar primer proyecto

```bash
curl -X POST http://localhost:8080/api/v1/projects/ \
  -H "Content-Type: application/json" \
  -d '{"name": "mi-app", "repo_url": "https://github.com/tu-org/mi-app.git"}'
```

### 6. Levantar el worker y Telegram bot

```bash
# En terminales separadas:
python -m agentforge.worker.task_worker
python -m agentforge.telegram.bot
```

### 7. Dashboard (opcional)

```bash
cd dashboard
npm install
npm run dev
# Abrir http://localhost:3000
```

## Producción

```bash
docker compose -f docker-compose.prod.yml up -d
```

Esto levanta todo containerizado con múltiples workers.
