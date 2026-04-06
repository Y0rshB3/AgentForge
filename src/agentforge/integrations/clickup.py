import logging

import httpx

logger = logging.getLogger(__name__)

CLICKUP_API = "https://api.clickup.com/api/v2"


class ClickUpClient:
    """Cliente para ClickUp API v2. Soporta lectura de tareas, actualización de estado y webhooks."""

    def __init__(self, api_key: str):
        self._api_key = api_key
        self._headers = {"Authorization": api_key, "Content-Type": "application/json"}

    async def get_task(self, task_id: str) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{CLICKUP_API}/task/{task_id}",
                headers=self._headers,
                params={"custom_task_ids": "false", "include_subtasks": "true"},
            )
            resp.raise_for_status()
            return resp.json()

    async def get_tasks(self, list_id: str, statuses: list[str] | None = None) -> list[dict]:
        params = {}
        if statuses:
            for s in statuses:
                params["statuses[]"] = s
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{CLICKUP_API}/list/{list_id}/task",
                headers=self._headers,
                params=params,
            )
            resp.raise_for_status()
            return resp.json().get("tasks", [])

    async def update_task_status(self, task_id: str, status: str) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.put(
                f"{CLICKUP_API}/task/{task_id}",
                headers=self._headers,
                json={"status": status},
            )
            resp.raise_for_status()
            return resp.json()

    async def add_comment(self, task_id: str, comment: str) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{CLICKUP_API}/task/{task_id}/comment",
                headers=self._headers,
                json={"comment_text": comment},
            )
            resp.raise_for_status()
            return resp.json()

    async def set_custom_field(self, task_id: str, field_id: str, value) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{CLICKUP_API}/task/{task_id}/field/{field_id}",
                headers=self._headers,
                json={"value": value},
            )
            resp.raise_for_status()
            return resp.json()

    async def create_webhook(self, team_id: str, endpoint: str, events: list[str]) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{CLICKUP_API}/team/{team_id}/webhook",
                headers=self._headers,
                json={"endpoint": endpoint, "events": events},
            )
            resp.raise_for_status()
            return resp.json()
