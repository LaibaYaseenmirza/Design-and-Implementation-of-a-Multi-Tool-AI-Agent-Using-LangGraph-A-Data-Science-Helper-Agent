"""Interactive command-line chat with the Data Science Helper Agent.

Usage:
    python main.py                      # interactive chat (memory kept per session)
    python main.py "your question"      # answer a single question and exit
    python main.py --verbose            # also print every tool call and result
"""
from __future__ import annotations

import sys
import uuid

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agent.graph import build_chat_graph


def run_turn(graph, question: str, thread_id: str, verbose: bool) -> str:
    """Stream one user turn through the graph and return the final answer."""
    config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 25}
    final = ""
    # stream_mode="updates" yields {node_name: state_update} after each node runs.
    for update in graph.stream({"messages": [HumanMessage(question)]}, config,
                               stream_mode="updates"):
        for node, payload in update.items():
            for msg in payload["messages"]:
                if isinstance(msg, AIMessage) and msg.tool_calls:
                    for tc in msg.tool_calls:
                        print(f"  [{node}] -> calls {tc['name']}({tc['args']})")
                elif isinstance(msg, ToolMessage) and verbose:
                    print(f"  [{node}] <- {msg.name}: {msg.content[:300]}")
                elif isinstance(msg, AIMessage):
                    final = msg.content
    return final


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--verbose"]
    verbose = "--verbose" in sys.argv
    graph = build_chat_graph()
    thread_id = str(uuid.uuid4())

    if args:
        print(run_turn(graph, " ".join(args), thread_id, verbose))
        return

    print("Data Science Helper Agent (LangGraph + Groq). Type 'exit' to quit.\n")
    while True:
        try:
            question = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question.lower() in {"exit", "quit"}:
            break
        if question:
            print(f"\nAgent: {run_turn(graph, question, thread_id, verbose)}\n")


if __name__ == "__main__":
    main()
