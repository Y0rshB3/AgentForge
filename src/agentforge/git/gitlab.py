import logging

import httpx

from agentforge.git.base import GitPlatformAdapter, PRResult

logger = logging.getLogger(__name__)


class GitLabAdapter(GitPlatformAdapter):
    """Implementación de GitPlatform para GitLab via REST API v4."""

    def __init__(self, token: str, base_url: str = "https://gitlab.com"):
        self._token = token
        self._base_url = base_url.rstrip("/")
        self._headers = {"PRIVATE-TOKEN": token}

    def _encode_project(self, repo: str) -> str:
        """owner/repo → owner%2Frepo para la API de GitLab."""
        return repo.replace("/", "%2F")

    async def create_branch(self, repo: str, branch: str, from_branch: str = "main") -> None:
        encoded = self._encode_project(repo)
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self._base_url}/api/v4/projects/{encoded}/repository/branches",
                headers=self._headers,
                params={"branch": branch, "ref": from_branch},
            )
            resp.raise_for_status()
        logger.info("Created branch %s on GitLab %s", branch, repo)

    async def create_pull_request(
        self, repo: str, title: str, body: str, head: str, base: str = "main"
    ) -> PRResult:
        encoded = self._encode_project(repo)
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self._base_url}/api/v4/projects/{encoded}/merge_requests",
                headers=self._headers,
                json={
                    "source_branch": head,
                    "target_branch": base,
                    "title": title,
                    "description": body,
                },
            )
            resp.raise_for_status()
            data = resp.json()

        mr_url = data.get("web_url", "")
        logger.info("Created MR !%d on GitLab %s: %s", data["iid"], repo, mr_url)
        return PRResult(number=data["iid"], url=mr_url, title=data["title"])

    async def add_comment(self, repo: str, pr_number: int, body: str) -> None:
        encoded = self._encode_project(repo)
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self._base_url}/api/v4/projects/{encoded}/merge_requests/{pr_number}/notes",
                headers=self._headers,
                json={"body": body},
            )
            resp.raise_for_status()
        logger.info("Added note to MR !%d on GitLab %s", pr_number, repo)
