import logging

import httpx

from agentforge.integrations.base import ExternalTask, TaskSourceAdapter

logger = logging.getLogger(__name__)


class JiraAdapter(TaskSourceAdapter):
    """Adaptador para Jira Cloud REST API v3."""

    def __init__(self, base_url: str, email: str, api_token: str):
        self._base_url = base_url.rstrip("/")
        self._auth = (email, api_token)

    async def get_task(self, task_id: str) -> ExternalTask:
        async with httpx.AsyncClient(auth=self._auth) as client:
            resp = await client.get(f"{self._base_url}/rest/api/3/issue/{task_id}")
            resp.raise_for_status()
            data = resp.json()

        fields = data["fields"]
        return ExternalTask(
            external_id=data["key"],
            title=fields.get("summary", ""),
            description=self._extract_description(fields.get("description")),
            status=fields.get("status", {}).get("name", ""),
            priority=fields.get("priority", {}).get("name", "Medium"),
            url=f"{self._base_url}/browse/{data['key']}",
            assignee=fields.get("assignee", {}).get("displayName") if fields.get("assignee") else None,
        )

    async def get_tasks(self, project_key: str, status: str | None = None) -> list[ExternalTask]:
        jql = f'project = "{project_key}"'
        if status:
            jql += f' AND status = "{status}"'

        async with httpx.AsyncClient(auth=self._auth) as client:
            resp = await client.get(
                f"{self._base_url}/rest/api/3/search",
                params={"jql": jql, "maxResults": 50},
            )
            resp.raise_for_status()

        tasks = []
        for issue in resp.json().get("issues", []):
            fields = issue["fields"]
            tasks.append(ExternalTask(
                external_id=issue["key"],
                title=fields.get("summary", ""),
                description=self._extract_description(fields.get("description")),
                status=fields.get("status", {}).get("name", ""),
                priority=fields.get("priority", {}).get("name", "Medium"),
                url=f"{self._base_url}/browse/{issue['key']}",
            ))
        return tasks

    async def update_status(self, task_id: str, status: str) -> None:
        # Jira necesita transition_id, esto es simplificado
        logger.info("Jira status update for %s to %s (requires transition mapping)", task_id, status)

    async def add_comment(self, task_id: str, comment: str) -> None:
        async with httpx.AsyncClient(auth=self._auth) as client:
            await client.post(
                f"{self._base_url}/rest/api/3/issue/{task_id}/comment",
                json={"body": {"type": "doc", "version": 1, "content": [
                    {"type": "paragraph", "content": [{"type": "text", "text": comment}]}
                ]}},
            )

    def _extract_description(self, desc) -> str:
        if not desc:
            return ""
        if isinstance(desc, str):
            return desc
        # Jira ADF format - extract text nodes
        texts = []
        self._walk_adf(desc, texts)
        return " ".join(texts)

    def _walk_adf(self, node, texts):
        if isinstance(node, dict):
            if node.get("type") == "text":
                texts.append(node.get("text", ""))
            for child in node.get("content", []):
                self._walk_adf(child, texts)
