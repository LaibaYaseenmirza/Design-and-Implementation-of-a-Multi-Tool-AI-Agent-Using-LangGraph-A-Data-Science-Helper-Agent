"""Run the evaluation queries and record what the agent did.

For each query this script records the full message trace (every LLM step,
tool call, tool result and the final answer), the latency, the number of LLM
calls and the token usage. It writes:

    outputs/transcripts/results.json   - machine-readable results and metrics
    outputs/transcripts/transcript.md  - readable transcript of every interaction

Query 6 is a follow-up sent on the same thread as query 2, to show that the
checkpointer keeps the conversation state between turns.

Usage:  python run_demo.py
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agent.graph import build_chat_graph

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "outputs" / "transcripts"

# (id, thread, query, expected tools) - expected tools are used to score correctness
QUERIES = [
    ("Q1", "t1",
     "What datasets do you have? Show me the structure of the sales data.",
     ["list_datasets", "load_csv"]),
    ("Q2", "t2",
     "Which region generated the most revenue in 2025, and what percentage of the "
     "total revenue did it contribute?",
     ["group_aggregate", "calculator"]),
    ("Q3", "t3",
     "Plot the monthly revenue trend for 2025 as a line chart. Which month had the "
     "highest revenue, which the lowest, and by what percentage did the best month "
     "exceed the worst?",
     ["group_aggregate", "plot_chart", "calculator"]),
    ("Q4", "t4",
     "Give me a data-quality report for sales_2025.csv: missing values and summary "
     "statistics for units, revenue and customer_rating.",
     ["describe_data"]),
    ("Q5", "t5",
     "In the student performance data, how strongly is study_hours correlated with "
     "exam_score compared with attendance_pct? Make a scatter plot of study hours "
     "against exam score.",
     ["describe_data", "plot_chart"]),
    ("Q6", "t2",
     "And which region earned the least? How much less revenue did it make than the "
     "top region, in absolute terms and as a percentage? Show all regions in a bar chart.",
     ["calculator", "plot_chart"]),
]


def run_query(graph, qid: str, thread: str, query: str, expected: list[str]) -> dict:
    config = {"configurable": {"thread_id": thread}, "recursion_limit": 25}
    before = len(graph.get_state(config).values.get("messages", [])) if thread else 0
    t0 = time.perf_counter()
    state = graph.invoke({"messages": [HumanMessage(query)]}, config)
    latency = time.perf_counter() - t0
    new_msgs = state["messages"][before:]

    steps, tools_called, llm_calls, tokens_in, tokens_out = [], [], 0, 0, 0
    for m in new_msgs:
        if isinstance(m, HumanMessage):
            steps.append({"type": "human", "content": m.content})
        elif isinstance(m, AIMessage):
            llm_calls += 1
            usage = m.usage_metadata or {}
            tokens_in += usage.get("input_tokens", 0)
            tokens_out += usage.get("output_tokens", 0)
            if m.tool_calls:
                for tc in m.tool_calls:
                    tools_called.append(tc["name"])
                steps.append({"type": "tool_calls",
                              "calls": [{"name": tc["name"], "args": tc["args"]}
                                        for tc in m.tool_calls]})
            else:
                steps.append({"type": "final_answer", "content": m.content})
        elif isinstance(m, ToolMessage):
            steps.append({"type": "tool_result", "name": m.name, "content": m.content})

    errors = sum(1 for s in steps if s["type"] == "tool_result" and s["content"].startswith("ERROR"))
    hit = [t for t in expected if t in tools_called]
    return {"id": qid, "thread": thread, "query": query, "expected_tools": expected,
            "tools_called": tools_called, "tool_recall": round(len(hit) / len(expected), 2),
            "llm_calls": llm_calls, "tool_calls": len(tools_called), "tool_errors": errors,
            "latency_s": round(latency, 2), "input_tokens": tokens_in,
            "output_tokens": tokens_out, "steps": steps,
            "final_answer": next((s["content"] for s in reversed(steps)
                                  if s["type"] == "final_answer"), "")}


def to_markdown(results: list[dict]) -> str:
    lines = ["# Agent interaction transcripts\n"]
    for r in results:
        lines.append(f"## {r['id']} (thread `{r['thread']}`)\n")
        lines.append(f"**User:** {r['query']}\n")
        for s in r["steps"]:
            if s["type"] == "tool_calls":
                for c in s["calls"]:
                    lines.append(f"- **LLM -> tool** `{c['name']}({json.dumps(c['args'])})`")
            elif s["type"] == "tool_result":
                body = s["content"] if len(s["content"]) < 1500 else s["content"][:1500] + "\n..."
                lines.append(f"- **{s['name']} result:**\n\n```\n{body}\n```")
        lines.append(f"\n**Agent:** {r['final_answer']}\n")
        lines.append(f"*Metrics: {r['llm_calls']} LLM calls, {r['tool_calls']} tool calls, "
                     f"{r['latency_s']} s, {r['input_tokens']}+{r['output_tokens']} tokens, "
                     f"tool recall {r['tool_recall']}*\n")
    return "\n".join(lines)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    graph = build_chat_graph()
    results = []
    for qid, thread, query, expected in QUERIES:
        print(f"Running {qid}: {query[:70]}...")
        r = run_query(graph, qid, thread, query, expected)
        print(f"   tools={r['tools_called']}  llm_calls={r['llm_calls']}  {r['latency_s']}s")
        results.append(r)
        time.sleep(8)  # stay under the Groq free-tier tokens-per-minute limit
    (OUT / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    (OUT / "transcript.md").write_text(to_markdown(results), encoding="utf-8")
    print(f"\nSaved {OUT / 'results.json'} and transcript.md")


if __name__ == "__main__":
    main()
