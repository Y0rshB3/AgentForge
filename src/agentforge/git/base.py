from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class PRResult:
    number: int
    url: str
    title: str


class GitPlatformAdapter(ABC):
    """Interfaz abstracta para plataformas Git.
    Permite agregar GitLab/Bitbucket en fases posteriores.
    """

    @abstractmethod
    async def create_branch(self, repo: str, branch: str, from_branch: str = "main") -> None:
        ...

    @abstractmethod
    async def create_pull_request(
        self, repo: str, title: str, body: str, head: str, base: str = "main"
    ) -> PRResult:
        ...

    @abstractmethod
    async def add_comment(self, repo: str, pr_number: int, body: str) -> None:
        ...
