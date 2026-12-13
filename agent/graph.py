"""LangGraph definition of the Data Science Helper Agent.

Graph shape (a ReAct loop):

    START --> llm --(tool_calls?)--> tools --> llm --> ... --(no tool_calls)--> END

* ``llm``   : LLM node. The Groq-hosted model, with the tools bound through
              ``.bind_tools(TOOLS)``, reads the conversation and either answers
              or asks for one or more tool calls.
* ``tools`` : a prebuilt ``ToolNode`` that runs every requested tool and appends
              one ``ToolMessage`` per call to the state.
* The conditional edge ``tools_condition`` routes to ``tools`` when the last AI
  message contains tool calls and to ``END`` otherwise.
"""
from __future__ import annotations

import os
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from groq import BadRequestError
from langchain_core.messages import AnyMessage, SystemMessage
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition

from agent.tools import TOOLS

load_dotenv()

DEFAULT_MODEL = "openai/gpt-oss-120b"
MAX_TOOL_RETRIES = 2  # retries when the model emits an invalid tool call

SYSTEM_PROMPT = """You are a careful data science assistant. You answer questions about the \
CSV datasets in the data folder by calling tools, never by guessing numbers.

Rules:
1. If you do not know which file or which columns to use, call list_datasets or load_csv first.
2. Use group_aggregate or describe_data to get every number you report.
3. Use calculator for any arithmetic (percentages, differences, ratios, growth).
4. When the user asks for a chart or a visual, call plot_chart and mention the saved file path.
5. You may call several tools in one step when they do not depend on each other.
6. Finish with a short, well-structured answer: the key numbers, what they mean,
   and any data-quality caveats (for example missing values)."""


class AgentState(TypedDict):
    """State that flows through the graph.

    ``add_messages`` is a reducer: when a node returns {"messages": [...]}, the new
    messages are appended to the existing list (or replace a message with the same
    id) instead of overwriting it. That is what makes the conversation stateful.
    """
    messages: Annotated[list[AnyMessage], add_messages]


def build_llm(model: str | None = None, temperature: float = 0.0):
    """Create the Groq chat model and bind the tools to it."""
    llm = ChatGroq(model=model or os.getenv("GROQ_MODEL", DEFAULT_MODEL),
                   temperature=temperature, max_retries=3)
    return llm.bind_tools(TOOLS)


def build_graph(model: str | None = None, checkpointer=None):
    """Assemble and compile the StateGraph.

    Args:
        model: Groq model name; defaults to $GROQ_MODEL or openai/gpt-oss-120b.
        checkpointer: optional LangGraph checkpointer. Passing ``MemorySaver()`` keeps
            the conversation across calls that share the same ``thread_id``.
    """
    llm_with_tools = build_llm(model)

    def llm_node(state: AgentState) -> dict:
        """LLM node: send the system prompt + history, return the model's reply.

        If the provider rejects a malformed tool call (e.g. the model invents a tool
        that is not bound), retry with a corrective instruction instead of crashing.
        """
        prompt = [SystemMessage(SYSTEM_PROMPT), *state["messages"]]
        for attempt in range(MAX_TOOL_RETRIES + 1):
            try:
                return {"messages": [llm_with_tools.invoke(prompt)]}
            except BadRequestError as err:
                if "tool_use_failed" not in str(err) or attempt == MAX_TOOL_RETRIES:
                    raise
                names = ", ".join(t.name for t in TOOLS)
                prompt = [*prompt, SystemMessage(
                    f"Your last tool call was invalid. Only these tools exist: {names}. "
                    "Use exactly one of these names.")]

    builder = StateGraph(AgentState)
    builder.add_node("llm", llm_node)
    builder.add_node("tools", ToolNode(TOOLS))

    builder.add_edge(START, "llm")
    # tools_condition returns "tools" if the last message has tool_calls, else END.
    builder.add_conditional_edges("llm", tools_condition, {"tools": "tools", END: END})
    builder.add_edge("tools", "llm")  # feed tool results back to the LLM

    return builder.compile(checkpointer=checkpointer)


def build_chat_graph(model: str | None = None):
    """Graph with in-memory checkpointing, for multi-turn chat sessions."""
    return build_graph(model, checkpointer=MemorySaver())
