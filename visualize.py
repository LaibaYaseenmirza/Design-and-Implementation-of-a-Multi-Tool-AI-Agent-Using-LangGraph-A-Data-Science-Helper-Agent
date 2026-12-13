"""Draw the diagrams and evaluation charts used in the README and the report.

Outputs (docs/diagrams/):
    langgraph_graph.mmd       - Mermaid source exported by LangGraph itself
    langgraph_graph.png       - the compiled graph (START -> llm <-> tools -> END)
    system_architecture.png   - layered architecture of the whole system
    message_flow.png          - sequence diagram of message passing for one query
    eval_tool_usage.png       - how often each tool was called across the test queries
    eval_steps_latency.png    - LLM calls, tool calls and latency per query
    eval_tokens.png           - token usage per query

Usage:  python visualize.py          (eval charts need outputs/transcripts/results.json)
"""
from __future__ import annotations

import json
import os
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = Path(__file__).resolve().parent
DIAG = ROOT / "docs" / "diagrams"
RESULTS = ROOT / "outputs" / "transcripts" / "results.json"

BLUE, GREEN, ORANGE, GREY, PURPLE = "#d6e6f5", "#d9f0d3", "#fde3c8", "#eeeeee", "#e6dcf5"


def box(ax, x, y, w, h, text, color, fontsize=10, bold=False, rounded=True):
    style = "round,pad=0.02,rounding_size=0.08" if rounded else "square,pad=0.02"
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=style, fc=color, ec="#333", lw=1.2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fontsize,
            fontweight="bold" if bold else "normal", wrap=True)


def arrow(ax, p1, p2, text="", style="-|>", dashed=False, rad=0.0, color="#333", offset=(0, 0)):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle=style, mutation_scale=14, lw=1.3,
                                 color=color, linestyle="--" if dashed else "-",
                                 connectionstyle=f"arc3,rad={rad}"))
    if text:
        mx, my = (p1[0] + p2[0]) / 2 + offset[0], (p1[1] + p2[1]) / 2 + offset[1]
        ax.text(mx, my, text, ha="center", va="center", fontsize=8.5,
                bbox=dict(fc="white", ec="none", pad=1))


def new_canvas(w, h, xlim, ylim):
    fig, ax = plt.subplots(figsize=(w, h), dpi=150)
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.axis("off")
    return fig, ax


# --------------------------------------------------------------------------- #
def langgraph_diagram() -> None:
    """Export LangGraph's own Mermaid source and draw the graph."""
    os.environ.setdefault("GROQ_API_KEY", "not-needed-for-drawing")
    from agent.graph import build_graph

    graph = build_graph().get_graph()
    (DIAG / "langgraph_graph.mmd").write_text(graph.draw_mermaid(), encoding="utf-8")

    fig, ax = new_canvas(6.5, 7, (0, 10), (0, 11))
    ax.set_title("Compiled LangGraph StateGraph", fontsize=13, fontweight="bold")
    box(ax, 3.5, 9.4, 3, 0.9, "__start__", GREY, bold=True)
    box(ax, 3, 6.6, 4, 1.3, "llm\n(ChatGroq + bind_tools)", BLUE, bold=True)
    box(ax, 0.3, 2.6, 5.2, 2.3,
        "tools  (ToolNode)\n\nlist_datasets   load_csv\ndescribe_data   group_aggregate\n"
        "plot_chart   calculator", GREEN, fontsize=9.5)
    box(ax, 6.6, 0.4, 3, 0.9, "__end__", PURPLE, bold=True)
    arrow(ax, (5, 9.4), (5, 7.9), "START edge")
    arrow(ax, (4.2, 6.6), (4.2, 4.9), "tool_calls present\n(tools_condition)", dashed=True,
          offset=(1.3, 0))
    arrow(ax, (1.5, 4.9), (3.2, 6.9), "ToolMessages\n(back to llm)", rad=-0.4,
          offset=(-1.3, 0.5))
    arrow(ax, (6.4, 6.6), (8.1, 1.3), "no tool_calls\n(final answer)", dashed=True,
          offset=(0.9, 0.4))
    ax.text(5, 0.1, "solid = normal edge, dashed = conditional edge", ha="center",
            fontsize=8, style="italic")
    fig.savefig(DIAG / "langgraph_graph.png", bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------------- #
def architecture_diagram() -> None:
    fig, ax = new_canvas(11, 7, (0, 22), (0, 14))
    ax.set_title("System architecture: Data Science Helper Agent", fontsize=14,
                 fontweight="bold")

    # Layer backgrounds
    for y, h, label in [(11.2, 2.2, "Interface layer"), (5.4, 5.4, "Agent layer (LangGraph)"),
                        (0.3, 4.6, "Tool & data layer")]:
        ax.add_patch(FancyBboxPatch((0.3, y), 21.4, h, boxstyle="round,pad=0.05",
                                    fc="#fafafa", ec="#999", lw=1, ls="--"))
        ax.text(0.6, y + h - 0.35, label, fontsize=9, style="italic", color="#555")

    box(ax, 2, 11.6, 4.5, 1.2, "User", ORANGE, bold=True)
    box(ax, 8.2, 11.6, 5.5, 1.2, "main.py (CLI chat)\nrun_demo.py / notebook", ORANGE)

    box(ax, 1.2, 6.0, 5.5, 3.8, "AgentState (TypedDict)\n\nmessages:\nAnnotated[list,\nadd_messages]",
        GREY, fontsize=9.5)
    box(ax, 8.2, 7.6, 5.5, 2.0, "LLM node\nSystem prompt +\nllm.bind_tools(TOOLS)", BLUE)
    box(ax, 8.2, 5.8, 5.5, 1.2, "ToolNode(TOOLS)", GREEN, bold=True)
    box(ax, 15.3, 7.6, 5.6, 2.0, "Groq Cloud API\nGPT-OSS-120B\n(tool calling)", PURPLE)
    box(ax, 15.3, 5.8, 5.6, 1.2, "MemorySaver\ncheckpointer (thread_id)", GREY, fontsize=9)

    tools = ["list_datasets", "load_csv", "describe_data", "group_aggregate",
             "plot_chart", "calculator"]
    for i, t in enumerate(tools):
        box(ax, 0.9 + i * 3.45, 2.6, 3.2, 1.0, t, GREEN, fontsize=8.5)
    box(ax, 1.5, 0.7, 6.5, 1.2, "data/*.csv  (pandas DataFrames)", "#fff7cc", fontsize=9)
    box(ax, 9, 0.7, 5.5, 1.2, "outputs/plots/*.png\n(matplotlib)", "#fff7cc", fontsize=9)
    box(ax, 15.5, 0.7, 5.2, 1.2, "AST-whitelisted\nmath evaluator", "#fff7cc", fontsize=9)

    arrow(ax, (6.5, 12.2), (8.2, 12.2), "question", style="<|-|>")
    arrow(ax, (11, 11.6), (11, 9.6), "invoke / stream")
    arrow(ax, (13.7, 8.8), (15.3, 8.8), "API call", style="<|-|>")
    arrow(ax, (10.2, 7.6), (10.2, 7.0), "")
    arrow(ax, (11.7, 7.0), (11.7, 7.6), "")
    ax.text(12.7, 7.3, "tool calls / results", fontsize=8)
    arrow(ax, (8.2, 8.4), (6.7, 8.4), "append", style="<|-|>")
    arrow(ax, (13.7, 6.4), (15.3, 6.4), "save state")
    arrow(ax, (11, 5.8), (11, 3.6), "execute")
    arrow(ax, (4.7, 2.6), (4.7, 1.9), "")
    arrow(ax, (15.3, 2.6), (12, 1.9), "")
    arrow(ax, (18.5, 2.6), (18.5, 1.9), "")
    fig.savefig(DIAG / "system_architecture.png", bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------------- #
def message_flow_diagram() -> None:
    """Sequence diagram of message passing for a typical multi-step query (Q2)."""
    actors = ["User", "LangGraph\nState", "LLM node\n(Groq)", "ToolNode", "pandas /\ncalculator"]
    xs = [1.2, 4.2, 7.2, 10.2, 13.2]
    fig, ax = new_canvas(11, 7.5, (0, 14.5), (0, 15))
    ax.set_title("Message passing in Q2 (\"Which region earned the most, and what share?\")\n"
                 "simplified: the initial list_datasets round-trip is omitted",
                 fontsize=12, fontweight="bold")
    for x, a in zip(xs, actors):
        box(ax, x - 1.1, 13.3, 2.2, 1.1, a, BLUE, fontsize=9, bold=True)
        ax.plot([x, x], [0.6, 13.3], color="#999", ls=":", lw=1)
    msgs = [
        (0, 1, "HumanMessage(question)"),
        (1, 2, "[System, Human]"),
        (2, 1, "AIMessage(tool_calls=[group_aggregate])"),
        (1, 3, "route: tools_condition -> tools"),
        (3, 4, "groupby('region').revenue.sum()"),
        (4, 3, "table of 4 regions + total"),
        (3, 1, "ToolMessage (add_messages appends)"),
        (1, 2, "history + ToolMessage"),
        (2, 1, "AIMessage(tool_calls=[calculator])"),
        (3, 4, "5191871.86 / 17715108.59 * 100"),
        (3, 1, "ToolMessage('= 29.31')"),
        (1, 2, "history + ToolMessage"),
        (2, 1, "AIMessage(final answer, no tool_calls)"),
        (1, 0, "route -> END, answer returned"),
    ]
    y = 12.6
    for a, b, text in msgs:
        arrow(ax, (xs[a], y), (xs[b], y), dashed=b < a)
        ax.text((xs[a] + xs[b]) / 2, y + 0.22, text, ha="center", fontsize=7.8)
        y -= 0.85
    fig.savefig(DIAG / "message_flow.png", bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------------- #
def evaluation_charts() -> None:
    if not RESULTS.exists():
        print("No results.json yet - run run_demo.py first; skipping evaluation charts.")
        return
    results = json.loads(RESULTS.read_text(encoding="utf-8"))
    ids = [r["id"] for r in results]

    counts = Counter(t for r in results for t in r["tools_called"])
    names = ["list_datasets", "load_csv", "describe_data", "group_aggregate",
             "plot_chart", "calculator"]
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=150)
    bars = ax.barh(names, [counts.get(n, 0) for n in names], color="#2f6f9f")
    ax.bar_label(bars, padding=3)
    ax.invert_yaxis()
    ax.set_xlabel("Number of calls across all test queries")
    ax.set_title("Tool usage frequency")
    ax.grid(axis="x", alpha=0.3)
    fig.tight_layout()
    fig.savefig(DIAG / "eval_tool_usage.png")
    plt.close(fig)

    fig, ax1 = plt.subplots(figsize=(8, 4.2), dpi=150)
    w = 0.38
    xs = range(len(ids))
    b1 = ax1.bar([i - w / 2 for i in xs], [r["llm_calls"] for r in results], w,
                 label="LLM calls", color="#2f6f9f")
    b2 = ax1.bar([i + w / 2 for i in xs], [r["tool_calls"] for r in results], w,
                 label="Tool calls", color="#7fb77e")
    ax1.bar_label(b1, padding=2, fontsize=8)
    ax1.bar_label(b2, padding=2, fontsize=8)
    ax1.set_xticks(list(xs), ids)
    ax1.set_ylabel("Count")
    ax2 = ax1.twinx()
    ax2.plot(list(xs), [r["latency_s"] for r in results], "o-", color="#d1495b",
             label="Latency (s)")
    ax2.set_ylabel("Latency (seconds)")
    ax2.set_ylim(0, max(r["latency_s"] for r in results) * 1.3)
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=8)
    ax1.set_title("Reasoning steps and latency per query")
    fig.tight_layout()
    fig.savefig(DIAG / "eval_steps_latency.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=150)
    ins = [r["input_tokens"] for r in results]
    outs = [r["output_tokens"] for r in results]
    ax.bar(ids, ins, label="Input tokens", color="#2f6f9f")
    ax.bar(ids, outs, bottom=ins, label="Output tokens", color="#f2a541")
    ax.set_ylabel("Tokens")
    ax.set_title("Token usage per query (all LLM calls in the query)")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(DIAG / "eval_tokens.png")
    plt.close(fig)


if __name__ == "__main__":
    DIAG.mkdir(parents=True, exist_ok=True)
    langgraph_diagram()
    architecture_diagram()
    message_flow_diagram()
    evaluation_charts()
    print("Diagrams written to", DIAG)
