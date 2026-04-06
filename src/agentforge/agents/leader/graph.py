from langgraph.graph import END, StateGraph

from agentforge.agents.leader.nodes import (
    audit,
    clarify,
    consolidate,
    dispatch,
    load_context,
    monitor,
    plan,
    receive_task,
    should_clarify,
    should_continue,
    wait_clarification,
)
from agentforge.agents.leader.state import LeaderState


def build_leader_graph():
    """Construye y compila el grafo del Agente Líder.

    Flujo:
        receive_task → load_context → clarify →(necesita?)→ wait_clarification
                                                    ↓ no                ↓
                                                   plan ←───────────────┘
                                                    ↓
                                                 dispatch → monitor
                                                    ↑           |
                                                    +-- (más?) -+
                                                                ↓
                                                              audit → consolidate → END
    """
    graph = StateGraph(LeaderState)

    graph.add_node("receive_task", receive_task)
    graph.add_node("load_context", load_context)
    graph.add_node("clarify", clarify)
    graph.add_node("wait_clarification", wait_clarification)
    graph.add_node("plan", plan)
    graph.add_node("dispatch", dispatch)
    graph.add_node("monitor", monitor)
    graph.add_node("audit", audit)
    graph.add_node("consolidate", consolidate)

    graph.set_entry_point("receive_task")
    graph.add_edge("receive_task", "load_context")
    graph.add_edge("load_context", "clarify")
    graph.add_conditional_edges(
        "clarify",
        should_clarify,
        {
            "wait_clarification": "wait_clarification",
            "plan": "plan",
        },
    )
    graph.add_edge("wait_clarification", "plan")
    graph.add_edge("plan", "dispatch")
    graph.add_edge("dispatch", "monitor")
    graph.add_conditional_edges(
        "monitor",
        should_continue,
        {
            "dispatch": "dispatch",
            "audit": "audit",
            "consolidate": "consolidate",
        },
    )
    graph.add_edge("audit", "consolidate")
    graph.add_edge("consolidate", END)

    return graph.compile()


leader_graph = build_leader_graph()
