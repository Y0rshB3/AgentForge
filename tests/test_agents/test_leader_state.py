from agentforge.agents.leader.state import SubTask


def test_subtask_structure():
    subtask: SubTask = {
        "id": "st-1",
        "title": "Create user model",
        "description": "Create SQLAlchemy model for users",
        "agent": "backend",
        "files": ["src/models/user.py"],
        "dependencies": [],
        "status": "pending",
        "output": None,
    }
    assert subtask["agent"] == "backend"
    assert subtask["status"] == "pending"
    assert subtask["output"] is None


def test_subtask_with_dependencies():
    subtask: SubTask = {
        "id": "st-2",
        "title": "Create user API",
        "description": "REST endpoints for users",
        "agent": "backend",
        "files": ["src/api/users.py"],
        "dependencies": ["st-1"],
        "status": "pending",
        "output": None,
    }
    assert "st-1" in subtask["dependencies"]
