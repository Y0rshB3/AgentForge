import pytest

from agentforge.hooks.events import Event, EventBus


@pytest.fixture
def bus():
    return EventBus()


@pytest.mark.asyncio
async def test_register_and_emit(bus):
    received = []

    async def handler(data):
        received.append(data)

    bus.register(Event.TASK_CREATED, handler)
    await bus.emit(Event.TASK_CREATED, {"task_id": "123"})

    assert len(received) == 1
    assert received[0]["task_id"] == "123"
    assert received[0]["event"] == "task.created"


@pytest.mark.asyncio
async def test_decorator_registration(bus):
    received = []

    @bus.on(Event.AGENT_COMPLETED)
    async def on_complete(data):
        received.append(data)

    await bus.emit(Event.AGENT_COMPLETED, {"summary": "done"})
    assert len(received) == 1


@pytest.mark.asyncio
async def test_multiple_handlers(bus):
    calls = []

    async def h1(data):
        calls.append("h1")

    async def h2(data):
        calls.append("h2")

    bus.register(Event.TASK_STARTED, h1)
    bus.register(Event.TASK_STARTED, h2)
    await bus.emit(Event.TASK_STARTED)

    assert calls == ["h1", "h2"]


@pytest.mark.asyncio
async def test_handler_error_does_not_break_pipeline(bus):
    calls = []

    async def bad_handler(data):
        raise ValueError("boom")

    async def good_handler(data):
        calls.append("ok")

    bus.register(Event.TASK_FAILED, bad_handler)
    bus.register(Event.TASK_FAILED, good_handler)
    await bus.emit(Event.TASK_FAILED)

    assert calls == ["ok"]


@pytest.mark.asyncio
async def test_global_handler(bus):
    received = []

    async def global_handler(data):
        received.append(data["event"])

    bus.register_global(global_handler)
    await bus.emit(Event.TASK_CREATED)
    await bus.emit(Event.PR_CREATED)

    assert received == ["task.created", "pr.created"]


@pytest.mark.asyncio
async def test_unregister(bus):
    calls = []

    async def handler(data):
        calls.append(1)

    bus.register(Event.TASK_CREATED, handler)
    await bus.emit(Event.TASK_CREATED)
    assert len(calls) == 1

    bus.unregister(Event.TASK_CREATED, handler)
    await bus.emit(Event.TASK_CREATED)
    assert len(calls) == 1  # no new calls


@pytest.mark.asyncio
async def test_clear(bus):
    async def handler(data):
        pass

    bus.register(Event.TASK_CREATED, handler)
    bus.register(Event.TASK_FAILED, handler)
    assert len(bus.list_handlers()) == 2

    bus.clear()
    assert len(bus.list_handlers()) == 0


def test_list_handlers(bus):
    async def my_hook(data):
        pass

    bus.register(Event.PR_CREATED, my_hook)
    handlers = bus.list_handlers()
    assert "pr.created" in handlers
    assert "my_hook" in handlers["pr.created"]


@pytest.mark.asyncio
async def test_emit_no_handlers(bus):
    # No debe fallar si no hay handlers
    await bus.emit(Event.SCAN_COMPLETED, {"project_id": "abc"})


def test_event_values():
    assert Event.TASK_CREATED.value == "task.created"
    assert Event.AGENT_STARTED.value == "agent.started"
    assert Event.PR_CREATED.value == "pr.created"
    assert Event.AUDIT_BLOCKED.value == "audit.blocked"
