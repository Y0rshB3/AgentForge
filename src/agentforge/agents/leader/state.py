from typing import Annotated, TypedDict

from langgraph.graph.message import add_messages


class SubTask(TypedDict):
    id: str
    title: str
    description: str
    agent: str
    files: list[str]
    dependencies: list[str]
    status: str
    output: dict | None


class LeaderState(TypedDict):
    # Entrada
    task_id: str
    task_title: str
    task_description: str
    project_id: str
    project_repo_url: str
    project_branch: str

    # Contexto RAG
    rag_context: str
    project_structure: str

    # Clarification
    clarification_needed: bool
    clarification_questions: list[str]

    # Plan
    subtasks: list[SubTask]
    branch_name: str

    # Ejecución
    current_subtask_index: int
    results: list[dict]

    # Audit
    audit_passed: bool
    audit_summary: str

    # Git
    workspace_path: str
    pr_url: str

    # Telegram
    source_chat_id: str

    # LLM
    messages: Annotated[list, add_messages]
    tokens_used: int

    # Error
    error: str | None
