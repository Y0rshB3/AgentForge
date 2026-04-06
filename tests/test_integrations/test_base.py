from agentforge.integrations.base import ExternalTask


def test_external_task():
    task = ExternalTask(
        external_id="PROJ-123",
        title="Fix login bug",
        description="Users can't login with SSO",
        status="To Do",
        priority="High",
        url="https://jira.example.com/PROJ-123",
        assignee="John Doe",
    )
    assert task.external_id == "PROJ-123"
    assert task.assignee == "John Doe"


def test_external_task_no_assignee():
    task = ExternalTask(
        external_id="1",
        title="Task",
        description="Desc",
        status="Open",
        priority="Medium",
        url="https://example.com",
    )
    assert task.assignee is None
