from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class ExternalTask:
    external_id: str
    title: str
    description: str
    status: str
    priority: str
    url: str
    assignee: str | None = None


class TaskSourceAdapter(ABC):
    """Interfaz abstracta para fuentes externas de tareas."""

    @abstractmethod
    async def get_task(self, task_id: str) -> ExternalTask: ...

    @abstractmethod
    async def get_tasks(self, project_key: str, status: str | None = None) -> list[ExternalTask]: ...

    @abstractmethod
    async def update_status(self, task_id: str, status: str) -> None: ...

    @abstractmethod
    async def add_comment(self, task_id: str, comment: str) -> None: ...
