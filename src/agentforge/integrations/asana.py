import logging

import httpx

from agentforge.integrations.base import ExternalTask, TaskSourceAdapter

logger = logging.getLogger(__name__)

ASANA_API = "https://app.asana.com/api/1.0"


class AsanaAdapter(TaskSourceAdapter):
    """Adaptador para Asana REST API."""

    def __init__(self, access_token: str):
        self._headers = {"Authorization": f"Bearer {access_token}"}

    async def get_task(self, task_id: str) -> ExternalTask:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{ASANA_API}/tasks/{task_id}",
                headers=self._headers,
                params={"opt_fields": "name,notes,assignee.name,memberships.section.name,permalink_url"},
            )
            resp.raise_for_status()
            data = resp.json()["data"]

        status = ""
        memberships = data.get("memberships", [])
        if memberships:
            status = memberships[0].get("section", {}).get("name", "")

        return ExternalTask(
            external_id=data["gid"],
            title=data.get("name", ""),
            description=data.get("notes", ""),
            status=status,
            priority="Medium",
            url=data.get("permalink_url", ""),
            assignee=data.get("assignee", {}).get("name") if data.get("assignee") else None,
        )

    async def get_tasks(self, project_key: str, status: str | None = None) -> list[ExternalTask]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{ASANA_API}/projects/{project_key}/tasks",
                headers=self._headers,
                params={"opt_fields": "name,notes,assignee.name,memberships.section.name,permalink_url", "limit": 50},
            )
            resp.raise_for_status()

        tasks = []
        for item in resp.json().get("data", []):
            section = ""
            memberships = item.get("memberships", [])
            if memberships:
                section = memberships[0].get("section", {}).get("name", "")
            tasks.append(ExternalTask(
                external_id=item["gid"],
                title=item.get("name", ""),
                description=item.get("notes", ""),
                status=section,
                priority="Medium",
                url=item.get("permalink_url", ""),
            ))
        return tasks

    async def update_status(self, task_id: str, status: str) -> None:
        logger.info("Asana status update for %s to %s (requires section move)", task_id, status)

    async def add_comment(self, task_id: str, comment: str) -> None:
        async with httpx.AsyncClient() as client:
            await client.post(
                f"{ASANA_API}/tasks/{task_id}/stories",
                headers=self._headers,
                json={"data": {"text": comment}},
            )
