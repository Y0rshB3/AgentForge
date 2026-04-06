"""Sistema de eventos y hooks del ciclo de vida de AgentForge.

Permite registrar callbacks que se ejecutan en puntos clave del pipeline:

    from agentforge.hooks.events import event_bus, Event

    @event_bus.on(Event.AGENT_COMPLETED)
    async def on_agent_done(data):
        print(f"Agent {data['agent_type']} finished: {data['summary']}")

    # O registrar inline
    event_bus.register(Event.PR_CREATED, my_callback)

Eventos disponibles:
    TASK_CREATED       → tarea nueva creada via API/Telegram
    TASK_STARTED       → worker empieza a procesar tarea
    TASK_COMPLETED     → tarea completada exitosamente
    TASK_FAILED        → tarea falló

    AGENT_STARTED      → agente inicia ejecución de subtarea
    AGENT_COMPLETED    → agente completó subtarea
    AGENT_FAILED       → agente falló

    AUDIT_PASSED       → auditor aprobó el código
    AUDIT_BLOCKED      → auditor bloqueó el PR

    PR_CREATED         → PR creado en GitHub/GitLab/Bitbucket
    SCAN_COMPLETED     → RAG scan terminó

    CLARIFICATION_NEEDED → agente líder necesita aclaración del usuario
"""

import enum
import logging
from collections import defaultdict
from collections.abc import Callable, Coroutine
from typing import Any

logger = logging.getLogger(__name__)


class Event(str, enum.Enum):
    # Task lifecycle
    TASK_CREATED = "task.created"
    TASK_STARTED = "task.started"
    TASK_COMPLETED = "task.completed"
    TASK_FAILED = "task.failed"

    # Agent lifecycle
    AGENT_STARTED = "agent.started"
    AGENT_COMPLETED = "agent.completed"
    AGENT_FAILED = "agent.failed"

    # Audit
    AUDIT_PASSED = "audit.passed"
    AUDIT_BLOCKED = "audit.blocked"

    # Git
    PR_CREATED = "pr.created"

    # RAG
    SCAN_COMPLETED = "scan.completed"

    # Clarification
    CLARIFICATION_NEEDED = "clarification.needed"


# Type for hook callbacks: async functions that take a dict
HookCallback = Callable[[dict[str, Any]], Coroutine[Any, Any, None]]


class EventBus:
    """Bus de eventos central. Registra y ejecuta hooks del ciclo de vida."""

    def __init__(self):
        self._handlers: dict[Event, list[HookCallback]] = defaultdict(list)
        self._global_handlers: list[HookCallback] = []

    def register(self, event: Event, callback: HookCallback) -> None:
        """Registra un callback para un evento específico."""
        self._handlers[event].append(callback)
        logger.debug("Registered hook for %s: %s", event.value, callback.__name__)

    def register_global(self, callback: HookCallback) -> None:
        """Registra un callback que se ejecuta en TODOS los eventos."""
        self._global_handlers.append(callback)

    def on(self, event: Event):
        """Decorator para registrar hooks.

        @event_bus.on(Event.TASK_COMPLETED)
        async def my_hook(data):
            ...
        """
        def decorator(func: HookCallback) -> HookCallback:
            self.register(event, func)
            return func
        return decorator

    def unregister(self, event: Event, callback: HookCallback) -> None:
        """Elimina un callback registrado."""
        if callback in self._handlers[event]:
            self._handlers[event].remove(callback)

    def clear(self, event: Event | None = None) -> None:
        """Elimina todos los handlers de un evento, o todos si no se especifica."""
        if event:
            self._handlers[event].clear()
        else:
            self._handlers.clear()
            self._global_handlers.clear()

    async def emit(self, event: Event, data: dict[str, Any] | None = None) -> None:
        """Emite un evento, ejecutando todos los callbacks registrados.

        Los callbacks se ejecutan secuencialmente. Si uno falla, se loguea
        el error y se continúa con el siguiente (no se interrumpe el pipeline).
        """
        payload = {"event": event.value, **(data or {})}

        handlers = self._handlers.get(event, []) + self._global_handlers

        if not handlers:
            return

        logger.debug("Emitting %s with %d handlers", event.value, len(handlers))

        for handler in handlers:
            try:
                await handler(payload)
            except Exception:
                logger.exception("Hook failed for event %s: %s", event.value, handler.__name__)

    def list_handlers(self) -> dict[str, list[str]]:
        """Lista todos los handlers registrados (para debugging/API)."""
        result = {}
        for event, handlers in self._handlers.items():
            if handlers:
                result[event.value] = [h.__name__ for h in handlers]
        if self._global_handlers:
            result["*"] = [h.__name__ for h in self._global_handlers]
        return result


# Singleton global
event_bus = EventBus()
