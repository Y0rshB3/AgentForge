import logging

import httpx

from agentforge.git.base import GitPlatformAdapter, PRResult

logger = logging.getLogger(__name__)


class BitbucketAdapter(GitPlatformAdapter):
    """Implementación de GitPlatform para Bitbucket Cloud via REST API 2.0."""

    def __init__(self, token: str):
        self._token = token
        self._base_url = "https://api.bitbucket.org/2.0"
        self._headers = {"Authorization": f"Bearer {token}"}

    async def create_branch(self, repo: str, branch: str, from_branch: str = "main") -> None:
        async with httpx.AsyncClient() as client:
            # Obtener hash del branch fuente
            resp = await client.get(
                f"{self._base_url}/repositories/{repo}/refs/branches/{from_branch}",
                headers=self._headers,
            )
            resp.raise_for_status()
            source_hash = resp.json()["target"]["hash"]

            # Crear branch
            resp = await client.post(
                f"{self._base_url}/repositories/{repo}/refs/branches",
                headers=self._headers,
                json={"name": branch, "target": {"hash": source_hash}},
            )
            resp.raise_for_status()
        logger.info("Created branch %s on Bitbucket %s", branch, repo)

    async def create_pull_request(
        self, repo: str, title: str, body: str, head: str, base: str = "main"
    ) -> PRResult:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self._base_url}/repositories/{repo}/pullrequests",
                headers=self._headers,
                json={
                    "title": title,
                    "description": body,
                    "source": {"branch": {"name": head}},
                    "destination": {"branch": {"name": base}},
                },
            )
            resp.raise_for_status()
            data = resp.json()

        pr_url = data.get("links", {}).get("html", {}).get("href", "")
        logger.info("Created PR #%d on Bitbucket %s: %s", data["id"], repo, pr_url)
        return PRResult(number=data["id"], url=pr_url, title=data["title"])

    async def add_comment(self, repo: str, pr_number: int, body: str) -> None:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self._base_url}/repositories/{repo}/pullrequests/{pr_number}/comments",
                headers=self._headers,
                json={"content": {"raw": body}},
            )
            resp.raise_for_status()
        logger.info("Added comment to PR #%d on Bitbucket %s", pr_number, repo)
