"""Build and execute demo.ipynb (so the committed notebook contains real outputs).

Usage:  python scripts/build_notebook.py
"""
from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
md, code = nbformat.v4.new_markdown_cell, nbformat.v4.new_code_cell

cells = [
    md("# Data Science Helper Agent: LangGraph demo\n\n"
       "This notebook builds the agent, shows its graph, tests each tool on its own, "
       "and runs example conversations, including a multi-turn follow-up that relies "
       "on the graph's memory (checkpointer).\n\n"
       "**Requirements:** `pip install -r requirements.txt` and a `.env` file with "
       "`GROQ_API_KEY`."),
    code("import os, sys\n"
         "sys.path.insert(0, os.path.abspath('.'))\n"
         "from IPython.display import Image, Markdown, display\n"
         "from langchain_core.messages import HumanMessage, AIMessage, ToolMessage\n"
         "from agent.graph import build_chat_graph\n"
         "from agent.tools import TOOLS\n"
         "print('Tools bound to the LLM:', [t.name for t in TOOLS])"),
    md("## 1. The compiled graph\n"
       "`START → llm → (tools_condition) → tools → llm → … → END`. "
       "The Mermaid source below is exported by LangGraph itself."),
    code("graph = build_chat_graph()\n"
         "print(graph.get_graph().draw_mermaid())\n"
         "display(Image('docs/diagrams/langgraph_graph.png', width=420))"),
    md("## 2. Tools tested on their own (no LLM)\n"
       "Each tool is a LangChain `@tool`, so it can be called directly with `.invoke()`."),
    code("from agent.tools import group_aggregate, calculator\n"
         "print(group_aggregate.invoke({'filename': 'sales_2025.csv', 'group_by': 'product',\n"
         "                              'value_column': 'revenue', 'agg': 'sum'}))\n"
         "print(calculator.invoke({'expression': 'sqrt(144) + 10 / 4'}))"),
    md("## 3. Helper that runs one turn and prints the reasoning trace"),
    code("def ask(question, thread_id='demo'):\n"
         "    config = {'configurable': {'thread_id': thread_id}, 'recursion_limit': 25}\n"
         "    for update in graph.stream({'messages': [HumanMessage(question)]}, config,\n"
         "                               stream_mode='updates'):\n"
         "        for node, payload in update.items():\n"
         "            for m in payload['messages']:\n"
         "                if isinstance(m, AIMessage) and m.tool_calls:\n"
         "                    for tc in m.tool_calls:\n"
         "                        print(f'[{node}] calls {tc[\"name\"]}({tc[\"args\"]})')\n"
         "                elif isinstance(m, ToolMessage):\n"
         "                    print(f'[{node}] {m.name} returned {len(m.content)} chars')\n"
         "                elif isinstance(m, AIMessage):\n"
         "                    display(Markdown(m.content))"),
    md("## 4. Multi-step query: aggregation + calculation + chart"),
    code("ask('Which product had the highest average customer rating? Plot average rating '\n"
         "    'per product as a bar chart and tell me how far the best product is above the '\n"
         "    'overall average rating, in percent.', thread_id='nb1')"),
    code("display(Image('outputs/plots/bar_product_customer_rating.png', width=600))"),
    md("## 5. Follow-up on the same thread (uses the conversation memory)"),
    code("ask('And which product had the lowest? Give me the gap between the two.', "
         "thread_id='nb1')"),
    md("## 6. Results of the scripted evaluation (`run_demo.py`)"),
    code("import json, pandas as pd\n"
         "res = json.load(open('outputs/transcripts/results.json', encoding='utf-8'))\n"
         "pd.DataFrame(res)[['id', 'tools_called', 'llm_calls', 'tool_calls', 'tool_errors',\n"
         "                   'tool_recall', 'latency_s', 'input_tokens', 'output_tokens']]"),
    code("display(Image('docs/diagrams/eval_tool_usage.png', width=600))\n"
         "display(Image('docs/diagrams/eval_steps_latency.png', width=600))"),
]

nb = nbformat.v4.new_notebook(cells=cells)
nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
NotebookClient(nb, timeout=300, kernel_name="python3",
               resources={"metadata": {"path": str(ROOT)}}).execute()
nbformat.write(nb, ROOT / "demo.ipynb")
print("Wrote demo.ipynb")
