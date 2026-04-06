import logging

import httpx

from agentforge.integrations.base import ExternalTask, TaskSourceAdapter

logger = logging.getLogger(__name__)

LINEAR_API = "https://api.linear.app/graphql"


class LinearAdapter(TaskSourceAdapter):
    """Adaptador para Linear GraphQL API."""

    def __init__(self, api_key: str):
        self._headers = {"Authorization": api_key, "Content-Type": "application/json"}

    async def get_task(self, task_id: str) -> ExternalTask:
        query = """
        query($id: String!) {
            issue(id: $id) {
                id identifier title description
                state { name }
                priority
                url
                assignee { name }
            }
        }"""
        data = await self._query(query, {"id": task_id})
        issue = data["data"]["issue"]
        return self._to_external_task(issue)

    async def get_tasks(self, project_key: str, status: str | None = None) -> list[ExternalTask]:
        query = """
        query($teamKey: String!, $first: Int) {
            issues(filter: { team: { key: { eq: $teamKey } } }, first: $first) {
                nodes {
                    id identifier title description
                    state { name }
                    priority
                    url
                    assignee { name }
                }
            }
        }"""
        data = await self._query(query, {"teamKey": project_key, "first": 50})
        return [self._to_external_task(n) for n in data["data"]["issues"]["nodes"]]

    async def update_status(self, task_id: str, status: str) -> None:
        logger.info("Linear status update for %s to %s", task_id, status)

    async def add_comment(self, task_id: str, comment: str) -> None:
        mutation = """
        mutation($issueId: String!, $body: String!) {
            commentCreate(input: { issueId: $issueId, body: $body }) {
                success
            }
        }"""
        await self._query(mutation, {"issueId": task_id, "body": comment})

    async def _query(self, query: str, variables: dict) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                LINEAR_API,
                headers=self._headers,
                json={"query": query, "variables": variables},
            )
            resp.raise_for_status()
            return resp.json()

    def _to_external_task(self, issue: dict) -> ExternalTask:
        priority_map = {0: "None", 1: "Urgent", 2: "High", 3: "Medium", 4: "Low"}
        return ExternalTask(
            external_id=issue.get("identifier", issue.get("id", "")),
            title=issue.get("title", ""),
            description=issue.get("description", "") or "",
            status=issue.get("state", {}).get("name", ""),
            priority=priority_map.get(issue.get("priority", 3), "Medium"),
            url=issue.get("url", ""),
            assignee=issue.get("assignee", {}).get("name") if issue.get("assignee") else None,
        )
