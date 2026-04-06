from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass
class AgentResult:
    success: bool
    files_created: list[str] = field(default_factory=list)
    files_modified: list[str] = field(default_factory=list)
    summary: str = ""
    tokens_used: int = 0
    error: str | None = None


class BaseAgent(ABC):
    """Interfaz común para todos los agentes especializados."""

    @property
    @abstractmethod
    def agent_type(self) -> str:
        ...

    @abstractmethod
    async def execute(self, subtask: dict, context: str, workspace_path: str) -> AgentResult:
        """Ejecuta una subtarea y retorna el resultado."""
        ...
