"""Observabilidad: OpenTelemetry tracing para AgentForge.

Cada ejecución de agente genera un span con:
- Tipo de agente, modelo LLM usado
- Tokens consumidos, latencia
- Archivos creados/modificados
- Resultado (success/failure)

Se exporta a cualquier backend compatible con OTLP (Jaeger, Grafana Tempo, etc.)
y opcionalmente a LangSmith para trazabilidad de llamadas LLM.
"""

import logging
import time
from contextlib import asynccontextmanager

logger = logging.getLogger(__name__)

_tracer = None
_initialized = False


def init_tracing():
    """Inicializa OpenTelemetry si está configurado."""
    global _tracer, _initialized

    if _initialized:
        return

    _initialized = True

    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        resource = Resource.create({
            "service.name": "agentforge",
            "service.version": "0.1.0",
        })

        provider = TracerProvider(resource=resource)
        exporter = OTLPSpanExporter()
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)

        _tracer = trace.get_tracer("agentforge")
        logger.info("OpenTelemetry tracing initialized")

    except ImportError:
        logger.info("OpenTelemetry not installed, tracing disabled")
    except Exception as e:
        logger.warning("Failed to initialize tracing: %s", e)


def get_tracer():
    """Retorna el tracer global, o un NoOp tracer si no está inicializado."""
    if _tracer is None:
        init_tracing()

    if _tracer is not None:
        return _tracer

    # Fallback: NoOp tracer
    return _NoOpTracer()


class _NoOpSpan:
    """Span que no hace nada (cuando tracing está deshabilitado)."""

    def set_attribute(self, key, value):
        pass

    def set_status(self, status):
        pass

    def record_exception(self, exc):
        pass

    def end(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass


class _NoOpTracer:
    """Tracer que no hace nada."""

    def start_span(self, name, **kwargs):
        return _NoOpSpan()

    def start_as_current_span(self, name, **kwargs):
        return _NoOpSpan()


@asynccontextmanager
async def trace_agent_execution(agent_type: str, task_id: str, project_id: str):
    """Context manager que crea un span para la ejecución de un agente.

    Uso:
        async with trace_agent_execution("backend", task_id, project_id) as span:
            span.set_attribute("llm.model", "claude-sonnet")
            result = await agent.execute(...)
            span.set_attribute("llm.tokens", result.tokens_used)
    """
    tracer = get_tracer()
    start_time = time.monotonic()

    span = tracer.start_span(
        f"agent.{agent_type}",
        attributes={
            "agent.type": agent_type,
            "task.id": task_id,
            "project.id": project_id,
        },
    )

    try:
        yield span
    except Exception as e:
        span.record_exception(e)
        span.set_attribute("agent.error", str(e))
        raise
    finally:
        elapsed_ms = (time.monotonic() - start_time) * 1000
        span.set_attribute("agent.duration_ms", round(elapsed_ms, 1))
        span.end()
        logger.debug("Agent %s span: %.1fms (task=%s)", agent_type, elapsed_ms, task_id[:8])


@asynccontextmanager
async def trace_llm_call(model: str, agent_type: str):
    """Context manager para trazar llamadas LLM individuales."""
    tracer = get_tracer()
    start_time = time.monotonic()

    span = tracer.start_span(
        "llm.completion",
        attributes={
            "llm.model": model,
            "llm.agent_type": agent_type,
        },
    )

    try:
        yield span
    except Exception as e:
        span.record_exception(e)
        raise
    finally:
        elapsed_ms = (time.monotonic() - start_time) * 1000
        span.set_attribute("llm.duration_ms", round(elapsed_ms, 1))
        span.end()


def init_langsmith():
    """Configura LangSmith para trazabilidad de llamadas LLM.

    Requiere LANGSMITH_API_KEY en variables de entorno.
    LiteLLM tiene integración nativa con LangSmith via callbacks.
    """
    import os

    langsmith_key = os.environ.get("LANGSMITH_API_KEY", "")
    if not langsmith_key:
        logger.info("LangSmith not configured (LANGSMITH_API_KEY not set)")
        return

    try:
        import litellm

        litellm.success_callback = ["langsmith"]
        litellm.failure_callback = ["langsmith"]
        os.environ.setdefault("LANGSMITH_PROJECT", "agentforge")

        logger.info("LangSmith tracing enabled (project: agentforge)")
    except Exception as e:
        logger.warning("Failed to configure LangSmith: %s", e)
