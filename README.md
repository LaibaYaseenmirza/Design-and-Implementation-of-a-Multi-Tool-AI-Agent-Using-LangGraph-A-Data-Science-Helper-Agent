# Data Science Helper Agent: a multi-tool AI agent built with LangGraph

**Course:** Advanced Software Engineering (SE-860), MS Software Engineering (MSSE-33), Military College of Signals, NUST. Assignment 3.

**Repository:** https://github.com/LaibaYaseenmirza/Design-and-Implementation-of-a-Multi-Tool-AI-Agent-Using-LangGraph-A-Data-Science-Helper-Agent

**Group:** Laiba Yaseen (582257), Maj Danyal Khawar (624687), Maj Talal Fakhar Sumbal

The agent answers plain-English questions about CSV datasets. It decides for itself which tools to call: it lists and loads data, computes statistics and group-by aggregates, does arithmetic with an exact calculator, and draws charts. It then explains the results. The agent is a stateful LangGraph `StateGraph` that loops between an LLM node and a `ToolNode` until the question is answered.

![LangGraph](docs/diagrams/langgraph_graph.png)

## Features

| Requirement | How it is met |
|---|---|
| LLM node | `llm` node: `ChatGroq` (`openai/gpt-oss-120b`) with tools bound by `.bind_tools(TOOLS)` |
| 3–4+ tools via `ToolNode` | 6 tools in one `ToolNode(TOOLS)`: `list_datasets`, `load_csv`, `describe_data`, `group_aggregate`, `plot_chart`, `calculator` |
| State with `TypedDict` + `add_messages` | `AgentState(TypedDict)` with `messages: Annotated[list[AnyMessage], add_messages]` |
| Edges START → LLM → tools → END | `START → llm`, conditional `llm → tools / END` (`tools_condition`), `tools → llm` |
| Multi-turn memory | `MemorySaver` checkpointer keyed by `thread_id` |
| ≥ 5 test queries | 6 scripted queries in `run_demo.py` (one is a follow-up on the same thread) |
| Visualizations | Architecture, graph and message-flow diagrams, tool-generated plots, evaluation charts |

## Project structure

```
Assignment3_LangGraph_Agent/
├── agent/
│   ├── graph.py          # AgentState, LLM node, ToolNode, edges, compile()
│   └── tools.py          # the 6 @tool functions
├── data/                 # sales_2025.csv (4,745 rows), student_performance.csv (200 rows)
├── docs/diagrams/        # architecture, graph, message-flow and evaluation charts
├── outputs/
│   ├── plots/            # charts produced by the agent's plot_chart tool
│   └── transcripts/      # results.json + transcript.md of the test queries
├── report/               # technical report (DOCX + PDF)
├── scripts/
│   ├── generate_data.py  # reproducible synthetic datasets (seed 42)
│   └── build_notebook.py # builds and executes demo.ipynb
├── demo.ipynb            # demo notebook with saved outputs
├── main.py               # interactive CLI chat
├── run_demo.py           # runs the evaluation queries and records metrics
├── visualize.py          # draws all diagrams and evaluation charts
├── requirements.txt
└── .env.example
```

## Setup

Requires Python 3.10 or newer (tested on 3.14).

```bash
git clone https://github.com/LaibaYaseenmirza/Design-and-Implementation-of-a-Multi-Tool-AI-Agent-Using-LangGraph-A-Data-Science-Helper-Agent.git
cd Design-and-Implementation-of-a-Multi-Tool-AI-Agent-Using-LangGraph-A-Data-Science-Helper-Agent
python -m venv .venv
.venv\Scripts\activate            # Windows   (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env            # Linux/macOS: cp .env.example .env
```

Get a free API key at <https://console.groq.com/keys> and put it in `.env`:

```
GROQ_API_KEY=gsk_...
GROQ_MODEL=openai/gpt-oss-120b
```

`.env` is in `.gitignore`. Never commit it.

## Usage

```bash
python scripts/generate_data.py      # (re)create the datasets: already included
python main.py                       # interactive chat
python main.py --verbose "Total units sold per product?"   # one question, show tool results
python run_demo.py                   # run the 6 evaluation queries -> outputs/transcripts/
python visualize.py                  # redraw diagrams and evaluation charts
python scripts/build_notebook.py     # rebuild and execute demo.ipynb
```

Example session:

```
You: Which region generated the most revenue in 2025, and what share of the total?
  [llm] -> calls list_datasets({})
  [llm] -> calls group_aggregate({'filename': 'sales_2025.csv', 'group_by': 'region', 'value_column': 'revenue', 'agg': 'sum'})
  [llm] -> calls calculator({'expression': '5191871.86 / 17715108.59 * 100'})
Agent: West generated the most revenue: $5,191,872, about 29.3% of the $17,715,109 total.
```

## Tools

| Tool | Purpose | Backed by |
|---|---|---|
| `list_datasets()` | Find the available CSV files and their columns | pathlib, pandas |
| `load_csv(filename, n_rows)` | Shape, column types, preview rows | pandas |
| `describe_data(filename, columns, include_correlation)` | Summary stats, value counts, missing values, correlation matrix | pandas |
| `group_aggregate(filename, group_by, value_column, agg)` | Group-by sum/mean/median/count/min/max; `month`, `quarter`, `weekday` derived from dates | pandas |
| `plot_chart(filename, chart_type, x, y, agg, title)` | Bar, line, scatter, hist, pie or box chart saved as PNG | matplotlib |
| `calculator(expression)` | Exact arithmetic through an AST whitelist (no `eval`) | `ast`, `math` |

Tools return errors as text (`ERROR: ...`) instead of raising, so the LLM can see the error and correct itself. File access is limited to the `data/` folder.

## Results (6 test queries)

| ID | Question (short) | Tools called | LLM calls | Latency (s) |
|---|---|---|---|---|
| Q1 | Available datasets + structure of sales data | list_datasets, load_csv, describe_data | 4 | 4.2 |
| Q2 | Top region by revenue and its % share | list_datasets, group_aggregate, calculator | 4 | 22.9 |
| Q3 | Monthly revenue trend chart, best vs. worst month | list_datasets, group_aggregate, calculator, plot_chart | 5 | 40.8 |
| Q4 | Data-quality report | list_datasets, describe_data | 3 | 14.4 |
| Q5 | Correlation of study hours vs. attendance with score + scatter | list_datasets, describe_data, plot_chart | 4 | 41.4 |
| Q6 | Follow-up to Q2: lowest region, gap, bar chart | plot_chart, calculator ×2 | 4 | 4.0 |

All 18 tool calls succeeded (0 errors). Every expected tool was used (tool recall 1.0). Every number reported was checked against direct pandas output. Q6 reused the region totals from Q2 that were stored in the thread's memory, so it did not aggregate again. Full traces are in [`outputs/transcripts/transcript.md`](outputs/transcripts/transcript.md).

| Monthly revenue (Q3) | Study hours vs. score (Q5) | Revenue by region (Q6) |
|---|---|---|
| ![](outputs/plots/line_month_revenue.png) | ![](outputs/plots/scatter_study_hours_exam_score.png) | ![](outputs/plots/bar_region_revenue.png) |

![Steps and latency](docs/diagrams/eval_steps_latency.png)

## Architecture

![Architecture](docs/diagrams/system_architecture.png)

![Message flow](docs/diagrams/message_flow.png)

## Notes

- The datasets are synthetic, generated with a fixed seed so results can be reproduced.
- The model was switched from `llama-3.3-70b-versatile` (no longer offered by Groq) to `openai/gpt-oss-120b`. Any Groq model that supports tool calling can be set with `GROQ_MODEL`.
- gpt-oss was trained with a built-in tool named `python`. A tool called `python_calculator` made it emit calls to that unbound tool, so the tool is named `calculator`. The LLM node also retries when Groq rejects an invalid tool call (`tool_use_failed`).
