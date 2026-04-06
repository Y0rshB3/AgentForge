from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from agentforge.memory.agent_memory import AgentMemory


@dataclass
class AgentResult:
    success: bool
    files_created: list[str] = field(default_factory=list)
    files_modified: list[str] = field(default_factory=list)
    summary: str = ""
    tokens_used: int = 0
    error: str | None = None
    decisions: list[str] = field(default_factory=list)


class BaseAgent(ABC):
    """Interfaz común para todos los agentes especializados.

    Cada agente tiene acceso a su propia memoria persistente
    donde acumula decisiones, patrones y aprendizajes entre ejecuciones.
    """

    def __init__(self):
        self._memory: AgentMemory | None = None

    @property
    @abstractmethod
    def agent_type(self) -> str:
        ...

    def get_memory(self, project_id: str) -> AgentMemory:
        """Obtiene la memoria del agente para un proyecto específico."""
        if self._memory is None or self._memory.project_id != project_id:
            self._memory = AgentMemory(self.agent_type, project_id)
        return self._memory

    @abstractmethod
    async def execute(self, subtask: dict, context: str, workspace_path: str) -> AgentResult:
        """Ejecuta una subtarea y retorna el resultado."""
        ...
