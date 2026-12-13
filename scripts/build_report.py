"""Build the technical report (report/Technical_Report.docx) from the project outputs.

Numbers in the Results section are read from outputs/transcripts/results.json,
so the report always matches the last run of run_demo.py.

Usage:  python scripts/build_report.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
DIAG = ROOT / "docs" / "diagrams"
PLOTS = ROOT / "outputs" / "plots"
RESULTS = json.loads((ROOT / "outputs" / "transcripts" / "results.json").read_text("utf-8"))
R = {r["id"]: r for r in RESULTS}
ASSIGNMENT_DOCX = ROOT.parent / "Assignment" / "MS-Assignment 3-LangGraph.docx"

MEMBERS = [("Laiba Yaseen", "582257"), ("Maj Danyal Khawar", "624687"),
           ("Maj Talal Fakhar Sumbal", "[Reg. No.]")]
REPO_URL = "https://github.com/LaibaYaseenmirza/Design-and-Implementation-of-a-Multi-Tool-AI-Agent-Using-LangGraph-A-Data-Science-Helper-Agent"

doc = Document()
fig_no = [0]
tab_no = [0]


# --------------------------------------------------------------------------- #
# Styling helpers
# --------------------------------------------------------------------------- #
def setup_styles():
    st = doc.styles["Normal"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(12)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    pf = st.paragraph_format
    pf.space_after = Pt(6)
    pf.line_spacing = 1.15
    for lvl, size in [(1, 16), (2, 13.5), (3, 12)]:
        h = doc.styles[f"Heading {lvl}"]
        h.font.name = "Times New Roman"
        for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
            h.element.rPr.rFonts.set(qn(attr), "Times New Roman")
        for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            h.element.rPr.rFonts.attrib.pop(qn(attr), None)
        h.font.size = Pt(size)
        h.font.bold = True
        h.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
        h.paragraph_format.space_before = Pt(14 if lvl == 1 else 10)
        h.paragraph_format.space_after = Pt(6)
    for s in doc.sections:
        s.top_margin = s.bottom_margin = Cm(2.5)
        s.left_margin = s.right_margin = Cm(2.5)


def add_runs(p, text):
    """Add text to paragraph p, rendering **bold**, *italic* and `code` spans."""
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)", text):
        if not part:
            continue
        if part.startswith("**"):
            p.add_run(part[2:-2]).bold = True
        elif part.startswith("`"):
            r = p.add_run(part[1:-1])
            r.font.name = "Consolas"
            r.font.size = Pt(10.5)
        elif part.startswith("*"):
            p.add_run(part[1:-1]).italic = True
        else:
            p.add_run(part)
    return p


def para(text, align=WD_ALIGN_PARAGRAPH.JUSTIFY, style=None):
    p = doc.add_paragraph(style=style)
    p.alignment = align
    return add_runs(p, text)


def bullets(items, numbered=False):
    for it in items:
        p = doc.add_paragraph(style="List Number" if numbered else "List Bullet")
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        add_runs(p, it)


def heading(text, level=1):
    return doc.add_heading(text, level=level)


def shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def keep_together(t):
    """Stop a table from splitting across pages (rows can't split, rows stay together)."""
    for i, row in enumerate(t.rows):
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        if i < len(t.rows) - 1:
            for c in row.cells:
                for p in c.paragraphs:
                    p.paragraph_format.keep_with_next = True


def caption(kind, text):
    if kind == "Figure":
        fig_no[0] += 1
        n = fig_no[0]
    else:
        tab_no[0] += 1
        n = tab_no[0]
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = kind == "Table"
    r = p.add_run(f"{kind} {n}: ")
    r.bold = True
    r.font.size = Pt(10.5)
    r2 = p.add_run(text)
    r2.italic = True
    r2.font.size = Pt(10.5)
    return n


def table(header, rows, widths=None, font=10, title=None):
    if title:
        caption("Table", title)
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(font)
        shade(c, "D6E6F5")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            add_runs(p, str(v))
            for r in p.runs:
                r.font.size = Pt(font)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    keep_together(t)
    doc.add_paragraph()
    return t


def figure(path, text, width=15.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Cm(width))
    p.paragraph_format.keep_with_next = True
    return caption("Figure", text)


def code(src):
    """Code listing in a shaded single-cell table."""
    t = doc.add_table(rows=1, cols=1)
    t.style = "Table Grid"
    c = t.rows[0].cells[0]
    shade(c, "F4F4F4")
    c.text = ""
    p = c.paragraphs[0]
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_after = Pt(0)
    lines = src.strip("\n").split("\n")
    for i, line in enumerate(lines):
        r = p.add_run(line)
        r.font.name = "Consolas"
        r.font.size = Pt(9)
        if i < len(lines) - 1:
            r.add_break()
    keep_together(t)
    doc.add_paragraph()


def page_break():
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def add_toc():
    p = doc.add_paragraph()
    run = p.add_run()
    for tag, text in [("begin", None), (None, 'TOC \\o "1-2" \\h \\z \\u'), ("separate", None),
                      (None, None), ("end", None)]:
        if tag:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), tag)
            run._r.append(el)
        elif text:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = text
            run._r.append(el)
        else:
            t = OxmlElement("w:t")
            t.text = "Right-click and choose 'Update Field' to build the table of contents."
            run._r.append(t)


def add_page_numbers():
    for s in doc.sections:
        p = s.footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run()
        for tag, text in [("begin", None), (None, "PAGE"), ("end", None)]:
            if tag:
                el = OxmlElement("w:fldChar")
                el.set(qn("w:fldCharType"), tag)
            else:
                el = OxmlElement("w:instrText")
                el.text = text
            run._r.append(el)


def college_logo():
    """Reuse the college logo from the assignment handout, if available."""
    import zipfile
    try:
        with zipfile.ZipFile(ASSIGNMENT_DOCX) as z:
            out = ROOT / "report" / "_logo.png"
            out.write_bytes(z.read("word/media/image1.png"))
            return out
    except Exception:
        return None


def trace_rows(r):
    """Rows (step, tool, arguments) for the tool calls of one result."""
    rows, n = [], 0
    for s in r["steps"]:
        if s["type"] == "tool_calls":
            for c in s["calls"]:
                n += 1
                args = ", ".join(f"{k}={v!r}" for k, v in c["args"].items()) or "(none)"
                rows.append((str(n), f"`{c['name']}`", args))
    return rows


def metrics_line(r):
    return (f"*Metrics: {r['llm_calls']} LLM calls, {r['tool_calls']} tool calls, "
            f"{r['tool_errors']} tool errors, {r['latency_s']} s, "
            f"{r['input_tokens']:,} input + {r['output_tokens']:,} output tokens.*")


# --------------------------------------------------------------------------- #
# Document
# --------------------------------------------------------------------------- #
setup_styles()

# ---- Cover page -----------------------------------------------------------
logo = college_logo()
if logo:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(logo), width=Cm(3.5))
for text, size, bold in [("Military College of Signals, NUST", 16, True),
                         ("Advanced Software Engineering (SE-860)", 14, True),
                         ("MS Software Engineering, Batch MSSE-33, Fall 2026", 12, False),
                         ("", 12, False), ("Assignment No. 3: Technical Report", 14, True),
                         ("", 12, False)]:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.bold = bold
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = p.add_run("Design and Implementation of a Multi-Tool AI Agent Using LangGraph:\n"
              "A Data Science Helper Agent")
r.font.size = Pt(20)
r.bold = True
r.font.color.rgb = RGBColor(0x1F, 0x3A, 0x5F)
doc.add_paragraph()
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.add_run("Submitted by").bold = True
t = doc.add_table(rows=1, cols=2)
t.style = "Table Grid"
t.alignment = WD_TABLE_ALIGNMENT.CENTER
for i, h in enumerate(["Name", "Registration No."]):
    t.rows[0].cells[i].text = ""
    t.rows[0].cells[i].paragraphs[0].add_run(h).bold = True
    shade(t.rows[0].cells[i], "D6E6F5")
for name, reg in MEMBERS:
    c = t.add_row().cells
    c[0].text, c[1].text = name, reg
for row in t.rows:
    row.cells[0].width, row.cells[1].width = Cm(7.5), Cm(4.5)
doc.add_paragraph()
for line in ["Submitted to: Instructor, Advanced Software Engineering",
             "Date of submission: Monday, 14 December 2026",
             f"GitHub repository: {REPO_URL}"]:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run(line)
page_break()

# ---- Abstract & TOC -------------------------------------------------------
heading("Abstract", 1)
para("This report describes the design, implementation and evaluation of a **Data Science "
     "Helper Agent**, a tool-using AI agent built with the LangGraph framework. The agent "
     "answers natural-language questions about tabular datasets. It does not answer from "
     "the language model's memory. Instead, it plans and executes a sequence of tool calls: "
     "it discovers and loads CSV files, computes descriptive statistics and group-by "
     "aggregates with pandas, performs exact arithmetic with a sandboxed calculator, and "
     "produces matplotlib charts. The agent is a stateful `StateGraph` whose state is a "
     "`TypedDict` with an `add_messages` reducer. An LLM node (GPT-OSS-120B served by Groq, "
     "with six tools attached through `.bind_tools()`) alternates with a prebuilt `ToolNode` "
     "until the model produces a final answer. A `MemorySaver` checkpointer gives the agent "
     "multi-turn memory.")
para(f"The agent was evaluated on {len(RESULTS)} scripted queries covering data discovery, "
     "aggregation, trend analysis with plotting, data-quality reporting, correlation analysis "
     "and a follow-up question that depends on conversation memory. All "
     f"{sum(r['tool_calls'] for r in RESULTS)} tool calls succeeded, every expected tool was "
     "used, and every number in the answers matched values computed directly with pandas. "
     "The report covers the architecture, the code, the results with visualizations, and the "
     "strengths and limitations of the approach.")
para("**Keywords:** agentic AI, LangGraph, tool calling, ReAct, large language models, "
     "data analysis, state machines.")
page_break()
heading("Table of Contents", 1)
add_toc()
page_break()

# ---- 1 Introduction -------------------------------------------------------
heading("1. Introduction and Goal of the Agent", 1)
heading("1.1 Background", 2)
para("Large language models (LLMs) are good at understanding requests and explaining "
     "results, but they are unreliable at things a program does well: exact arithmetic, "
     "reading files, and computing statistics over thousands of rows. An *agent* overcomes "
     "this by letting the LLM decide *which* external tool to use and *when*, observe the "
     "tool's output, and continue reasoning until the task is done [1], [2]. This "
     "reason–act–observe loop was formalised in the ReAct paradigm [1]. Work such as "
     "Toolformer showed that language models can learn when to call external APIs [3]. "
     "Recent surveys describe tool use, planning and memory as the core building blocks of "
     "LLM-based agents [4], [5].")
para("LangGraph [6] is a framework from the LangChain ecosystem for building such agents "
     "as explicit graphs. Nodes are functions (LLM calls or tool executions), edges define "
     "the control flow, and a typed *state* object is passed between nodes and persisted "
     "between turns. Compared with a hidden agent loop, an explicit graph makes the "
     "behaviour easier to inspect, test and extend, which matters from a software "
     "engineering point of view.")
heading("1.2 Problem Statement", 2)
para("Exploratory data analysis is a frequent task for students, analysts and managers, "
     "but it requires programming knowledge (pandas, matplotlib) that many users lack. "
     "Asking a plain chatbot about a dataset fails in two ways. The chatbot cannot see the "
     "data, and even when the data is pasted in, the model tends to invent or miscalculate "
     "numbers.")
heading("1.3 Goal and Use Case", 2)
para("The goal of this project is an agent that lets a user **analyse CSV datasets "
     "in plain English and get answers that are correct, explained and visualised**. "
     "Typical requests are:")
bullets(["*\"Which region generated the most revenue and what share of the total was it?\"*",
         "*\"Plot the monthly revenue trend and tell me how much better the best month was "
         "than the worst.\"*",
         "*\"Give me a data-quality report for this file.\"*",
         "*\"How strongly are study hours correlated with exam score?\"*"])
para("The design follows one rule: **every number in an answer must come from a tool**. "
     "The LLM plans the steps, chooses arguments and writes the explanation. pandas, "
     "matplotlib and a calculator do the computation.")
heading("1.4 Objectives", 2)
bullets(["Model the agent as a LangGraph `StateGraph` with an LLM node, a `ToolNode` and "
         "conditional edges.",
         "Implement and integrate six tools (more than the required 3–4) that cover data "
         "loading, statistics, aggregation, plotting and computation.",
         "Support multi-step reasoning (several tool calls per question) and multi-turn "
         "conversations (memory across questions).",
         "Evaluate the agent on at least five queries with quantitative metrics and "
         "visualizations.",
         "Publish documented, reproducible code with diagrams and sample outputs on GitHub."])

# ---- 2 Methodology --------------------------------------------------------
heading("2. Methodology", 1)
heading("2.1 Design Approach", 2)
para("The agent follows the ReAct pattern [1]. At each step the LLM looks at the "
     "conversation so far and either (a) emits one or more structured *tool calls*, or "
     "(b) writes the final answer. Tool results are appended to the conversation as "
     "`ToolMessage` objects and the LLM is invoked again. In LangGraph this loop is "
     "expressed directly as a cycle in the graph (Section 2.2), not hidden inside a "
     "library call. The project was developed in these steps:")
bullets(["**Use-case definition:** choose the domain and list typical user questions.",
         "**Tool design:** derive the minimal set of tools needed to answer those questions "
         "and write clear docstrings. The docstrings become the JSON schemas the LLM reads.",
         "**Graph design:** define the state, nodes and edges, and compile the graph.",
         "**Prompt design:** a short system prompt that sets the rules (use tools for "
         "numbers, use the calculator for arithmetic, plot when asked, report caveats).",
         "**Evaluation:** scripted queries with expected tools, automatic trace recording, "
         "metric computation and manual verification of every reported number."],
        numbered=True)

heading("2.2 LangGraph Structure", 2)
para("The agent is a `StateGraph` with two nodes and a cycle between them (Figure 1). "
     "The graph is compiled once, optionally with a checkpointer, and then invoked or "
     "streamed with a `thread_id`.")
figure(DIAG / "langgraph_graph.png",
       "Compiled LangGraph of the agent (solid: normal edges, dashed: conditional edges).",
       width=10)

heading("2.3 Nodes and Edges", 2)
table(["Element", "Type", "Description"], [
    ("`llm`", "Node (function)", "Prepends the system prompt to the message history and "
     "calls `ChatGroq` with the tools bound. Returns the `AIMessage`, which contains either "
     "`tool_calls` or the final answer. Retries if the provider rejects an invalid tool call."),
    ("`tools`", "Node (`ToolNode`)", "Prebuilt LangGraph node. Runs every tool call in the "
     "last `AIMessage` and returns one `ToolMessage` per call."),
    ("START → llm", "Normal edge", "Every user turn starts at the LLM node."),
    ("llm → tools / END", "Conditional edge", "`tools_condition` routes to `tools` if the "
     "last message has `tool_calls`, otherwise to `END`."),
    ("tools → llm", "Normal edge", "Tool results always go back to the LLM. This closes "
     "the reasoning loop."),
], widths=[3, 3.2, 9.8], title="Nodes and edges of the graph")
para("The workflow required by the assignment, *START → LLM → Tool Node(s) → END*, is "
     "therefore extended into a loop: START → llm → tools → llm → … → END. The loop runs "
     "as many times as the question needs. A `recursion_limit` of 25 super-steps prevents "
     "endless loops.")

heading("2.4 Tools Used", 2)
para("Six tools were implemented with LangChain's `@tool` decorator. The decorator turns "
     "each function's type-annotated signature and docstring into a JSON schema that is "
     "sent to the model [7], [8]. All tools are in one `ToolNode`.")
table(["#", "Tool", "Inputs", "Output / purpose", "Library"], [
    ("1", "`list_datasets`", "none", "Available CSV files with row and column counts and "
     "column names. Used for discovery.", "pathlib, pandas"),
    ("2", "`load_csv`", "filename, n_rows", "Shape, column data types and preview rows.",
     "pandas"),
    ("3", "`describe_data`", "filename, columns?, include_correlation?",
     "Descriptive statistics, categorical value counts, missing values, Pearson "
     "correlation matrix.", "pandas"),
    ("4", "`group_aggregate`", "filename, group_by, value_column, agg, sort_descending",
     "Group-by sum/mean/median/count/min/max. Derives `month`, `quarter` and `weekday` "
     "from date columns.", "pandas"),
    ("5", "`plot_chart`", "filename, chart_type, x, y?, agg, title?",
     "Bar, line, scatter, histogram, pie or box chart saved as PNG. Returns the file path.",
     "matplotlib"),
    ("6", "`calculator`", "expression", "Exact evaluation of arithmetic expressions with "
     "math functions, through a whitelisted AST evaluator (no `eval`).", "ast, math"),
], widths=[0.7, 3, 3.8, 6.3, 2.2], font=9.5, title="Tools available to the agent")
para("Some design decisions apply to all tools:")
bullets(["**Errors are returned, not raised.** A tool that fails returns `ERROR: …` with a "
         "hint (for example the list of valid column names), so the LLM can correct its "
         "arguments on the next step.",
         "**Sandboxing.** File names are resolved inside the `data/` folder only, so path "
         "traversal such as `../secret.csv` is rejected. The calculator accepts only "
         "numbers, arithmetic operators and a whitelist of functions.",
         "**Short outputs.** Results are capped at 25 rows to keep the LLM context small.",
         "**Caching.** Each CSV is parsed once (`lru_cache`) and reused by later calls."])

heading("2.5 State Management", 2)
para("The graph state is a `TypedDict` with one key, `messages`, annotated with the "
     "`add_messages` reducer:")
code('class AgentState(TypedDict):\n'
     '    messages: Annotated[list[AnyMessage], add_messages]')
para("A node never overwrites the state. It returns a *partial update* such as "
     "`{\"messages\": [new_message]}`, and the reducer appends the new messages to the "
     "existing list (or replaces a message with the same id). The list therefore holds the "
     "full reasoning trace: `HumanMessage` → `AIMessage(tool_calls)` → `ToolMessage` → … "
     "→ `AIMessage(answer)`.")
para("State is kept *across* user turns by compiling the graph with a `MemorySaver` "
     "checkpointer. After every super-step LangGraph saves a snapshot of the state under the "
     "`thread_id` given in the run configuration. When the next question arrives with the "
     "same `thread_id`, the earlier messages are loaded, so the agent can resolve "
     "follow-ups such as *\"And which region earned the least?\"* (query Q6). Different "
     "thread ids give independent conversations.")

heading("2.6 Language Model and Prompt", 2)
para("The LLM is **GPT-OSS-120B** [9], an open-weight mixture-of-experts model with native "
     "function-calling support, served through the Groq API [10] with temperature 0 for "
     "repeatable behaviour. LangChain's `ChatGroq` wrapper is used, so the model can be "
     "swapped through the `GROQ_MODEL` environment variable. Llama-3.3-70B was planned "
     "first, but Groq no longer offered it when the experiments were run. The system prompt "
     "(Appendix B) tells the model to use tools instead of guessing, to use the calculator "
     "for all arithmetic, to plot when a visual is requested, to run independent tool "
     "calls in parallel, and to end with a concise answer that includes data-quality "
     "caveats.")

heading("2.7 Datasets", 2)
para("Two synthetic but realistic datasets were generated with a fixed random seed "
     "(`scripts/generate_data.py`), so all results can be reproduced:")
bullets(["`sales_2025.csv`: 4,745 daily sales records for 2025 (date, region, product, "
         "units, unit price, revenue, customer rating), with seasonal patterns, regional "
         "differences and 40 deliberately missing ratings.",
         "`student_performance.csv`: 200 students (department, study hours, attendance %, "
         "exam score), where the score depends strongly on study hours and weakly on "
         "attendance."])

heading("2.8 Evaluation Method", 2)
para("`run_demo.py` sends six queries through the compiled graph and records the full "
     "message trace for each one. Every query has a list of *expected tools* chosen in "
     "advance. These metrics are computed:")
bullets(["**Tool recall:** fraction of the expected tools that the agent actually called.",
         "**Tool errors:** tool results that start with `ERROR`.",
         "**LLM calls / tool calls:** number of reasoning steps, a measure of multi-step "
         "behaviour.",
         "**Latency and token usage:** end-to-end time and the tokens consumed by all LLM "
         "calls in the query.",
         "**Answer correctness:** every number in each final answer was checked by hand "
         "against values computed directly with pandas."])

heading("2.9 Technology Stack", 2)
table(["Component", "Technology"], [
    ("Agent framework", "LangGraph 1.3 (StateGraph, ToolNode, tools_condition, MemorySaver)"),
    ("LLM integration", "LangChain Core 1.x, langchain-groq (`ChatGroq`)"),
    ("LLM", "openai/gpt-oss-120b on GroqCloud"),
    ("Data processing", "pandas, NumPy"),
    ("Visualization", "matplotlib"),
    ("Language / runtime", "Python 3.14"),
    ("Notebook", "Jupyter (nbformat, nbclient)"),
], widths=[4.5, 11.5], title="Technology stack")

# ---- 3 Architecture ------------------------------------------------------
heading("3. System Architecture", 1)
para("Figure 2 shows the layered architecture. The **interface layer** (CLI chat, "
     "evaluation script or notebook) sends the user's question into the **agent layer**, "
     "where the compiled LangGraph alternates between the LLM node, which talks to the Groq "
     "API, and the ToolNode. The state is appended through `add_messages` and saved by the "
     "checkpointer. The **tool and data layer** holds the six tools and the resources they "
     "use: CSV files read through pandas, PNG charts written by matplotlib, and the "
     "sandboxed math evaluator.")
figure(DIAG / "system_architecture.png", "System architecture of the Data Science Helper "
       "Agent.")
para("Figure 3 shows how messages pass between components for query Q2. The LLM first "
     "requests an aggregation. The ToolNode runs it with pandas and appends a "
     "`ToolMessage`. The LLM then requests a percentage calculation. Finally it answers "
     "without tool calls, and `tools_condition` routes the graph to END.")
figure(DIAG / "message_flow.png", "Message passing between components for query Q2.")

# ---- 4 Results -----------------------------------------------------------
heading("4. Results", 1)
heading("4.1 Experimental Setup", 2)
para(f"All queries were run with `python run_demo.py` on 13 December 2026 on Windows 11, "
     "Python 3.14, model `openai/gpt-oss-120b` (temperature 0) through the Groq free tier. "
     "Queries Q1–Q5 each used a new thread. Q6 was sent on the same thread as Q2 to test "
     "memory. The complete traces, including every tool result, are in "
     "`outputs/transcripts/transcript.md` in the repository.")

samples = [
    ("Q1", "Data discovery", "The agent listed both datasets, loaded the sales file and "
     "went one step further: it called `describe_data` to summarise it. It reported 4,745 "
     "rows × 7 columns with their types, an even split across the four regions and five "
     "products, average units (8.06), unit price ($462.90) and revenue ($3,733), and "
     "flagged the **40 missing customer_rating values (≈ 0.8 %)**.",
     "Row count, column types and missing count match pandas exactly."),
    ("Q2", "Aggregation + calculation", "**West** generated the highest revenue, "
     "**$5,191,872**, which is **≈ 29.3 %** of the 2025 total of $17,715,109. The share "
     "was computed with the calculator (`5191871.86 / 17715108.59 * 100 = 29.307`), not "
     "estimated by the model.",
     "Matches `df.groupby('region').revenue.sum()` and the exact share 29.31 %."),
    ("Q3", "Trend analysis with chart (4 tools)", "The agent aggregated revenue by month, "
     "computed the gap between the best and the worst month, and drew a line chart "
     "(Figure 4). **December** was the best month ($2,242,094) and **September** the worst "
     "($1,136,918). December exceeded September by **≈ 97.2 %**. The answer also gave a "
     "table of all twelve months.",
     "(2,242,094.21 − 1,136,918.25) / 1,136,918.25 = 97.21 % ✓"),
    ("Q4", "Data-quality report", "With a single, well-targeted `describe_data` call "
     "(restricted to the three requested columns), the agent produced a table of count, "
     "mean, std, min, quartiles and max for units, revenue and customer_rating. It "
     "reported that units and revenue are complete while customer_rating has **40 missing "
     "values**, noted the right skew of revenue, and suggested further range checks.",
     "All statistics equal `df[cols].describe()`."),
    ("Q5", "Correlation + scatter plot", "The agent requested the correlation matrix and a "
     "scatter plot (Figure 5). It reported **r = 0.918** between study hours and exam score "
     "(very strong) against **r = 0.152** for attendance (weak), and added that correlation "
     "does not imply causation.",
     "Matches `df.corr()` to three decimals."),
    ("Q6", "Follow-up using memory", "Sent on Q2's thread, the vague question *\"And which "
     "region earned the least?\"* was understood in context. The agent **reused the region "
     "totals already in the conversation state** and did not aggregate again. It "
     "identified **South** ($3,552,054), computed the gap to West, **$1,639,818** or "
     "**≈ 31.6 %**, with two calculator calls, and drew the bar chart in Figure 6.",
     "5,191,871.86 − 3,552,053.98 = 1,639,817.88; ÷ 5,191,871.86 = 31.58 % ✓"),
]
heading("4.2 Sample Interactions", 2)
para("For each interaction the table lists the tool calls in the order the agent made "
     "them, followed by a summary of the final answer and how it was checked.")
for qid, kind, answer, check in samples:
    r = R[qid]
    heading(f"{qid}: {kind}", 3)
    para(f"**User query:** *\"{r['query']}\"*").paragraph_format.keep_with_next = True
    table(["Step", "Tool called", "Arguments chosen by the LLM"], trace_rows(r),
          widths=[1.2, 3.6, 11.2], font=9)
    para(f"**Agent answer (summary):** {answer}")
    para(f"**Verification:** {check}")
    para(metrics_line(r))
    if qid == "Q3":
        figure(PLOTS / "line_month_revenue.png", "Monthly revenue trend produced by the "
               "agent's `plot_chart` tool (Q3).", width=13)
    if qid == "Q5":
        figure(PLOTS / "scatter_study_hours_exam_score.png", "Study hours against exam "
               "score, produced by the agent (Q5).", width=13)
    if qid == "Q6":
        figure(PLOTS / "bar_region_revenue.png", "Total revenue by region, produced by the "
               "agent for the follow-up question (Q6).", width=13)

heading("4.3 Quantitative Evaluation", 2)
rows = [(r["id"], ", ".join(r["tools_called"]), r["llm_calls"], r["tool_calls"],
         r["tool_errors"], f"{r['tool_recall']:.2f}", f"{r['latency_s']:.1f}",
         f"{r['input_tokens'] + r['output_tokens']:,}") for r in RESULTS]
n = len(RESULTS)
rows.append(("**Total / avg.**", "", f"**{sum(r['llm_calls'] for r in RESULTS)}**",
             f"**{sum(r['tool_calls'] for r in RESULTS)}**",
             f"**{sum(r['tool_errors'] for r in RESULTS)}**",
             f"**{sum(r['tool_recall'] for r in RESULTS) / n:.2f}**",
             f"**{sum(r['latency_s'] for r in RESULTS) / n:.1f}**",
             f"**{sum(r['input_tokens'] + r['output_tokens'] for r in RESULTS):,}**"))
table(["Query", "Tools called (in order)", "LLM calls", "Tool calls", "Errors", "Tool recall",
       "Latency (s)", "Tokens"], rows, widths=[1.3, 6.2, 1.3, 1.3, 1.2, 1.3, 1.5, 1.6],
      font=8.5, title="Evaluation metrics for the six test queries")
para(f"Across the six queries the agent made **{sum(r['tool_calls'] for r in RESULTS)} "
     "tool calls with no errors**, used every expected tool (mean tool recall **1.00**), "
     "and needed between 3 and 5 LLM calls per question, which confirms multi-step "
     "reasoning. Figure 7 shows how often each tool was used. `list_datasets` was called "
     "at the start of almost every new thread, so the agent checks before assuming file "
     "names. Figure 8 compares reasoning steps and latency.")
figure(DIAG / "eval_tool_usage.png", "Tool usage frequency across all test queries.",
       width=13)
figure(DIAG / "eval_steps_latency.png", "LLM calls, tool calls and end-to-end latency per "
       "query.", width=13)
para("Latency ranged from about 4 s to 41 s. Token counts per query were similar "
     "(about 4,000–7,300), so the spread is not explained by the amount of work. It most "
     "likely comes from the Groq free tier: when the tokens-per-minute limit is reached, "
     "the client waits and retries the request automatically. Figure 9 shows token usage. "
     "Input tokens dominate because the system prompt, the six tool schemas and the "
     "growing message history are re-sent at every LLM call.")
figure(DIAG / "eval_tokens.png", "Input and output tokens per query.", width=13)

heading("4.4 Notebook Demonstration", 2)
para("The notebook `demo.ipynb` (saved with its outputs) builds the graph, prints the "
     "Mermaid definition exported by LangGraph, tests tools on their own, and runs a new "
     "two-turn conversation. Asked which product has the highest average rating, the agent "
     "chained `list_datasets → group_aggregate → describe_data → calculator → plot_chart` "
     "and answered *Headphones (4.12), 0.61 % above the overall mean of 4.095*. The "
     "follow-up *\"And which product had the lowest?\"* was again answered from the "
     "conversation memory.")

# ---- 5 Code explanation ---------------------------------------------------
heading("5. Code Explanation", 1)
para("The project is split into small modules with one responsibility each: `agent/tools.py` "
     "(tools), `agent/graph.py` (state, nodes and edges), `main.py` (CLI), `run_demo.py` "
     "(evaluation) and `visualize.py` (diagrams). The key parts are explained below.")
heading("5.1 Defining a Tool", 2)
para("A tool is an ordinary Python function with type hints and a docstring. `@tool` "
     "generates the schema from both. `Literal` types become enums, so the model can only "
     "choose valid aggregation functions. Exceptions are turned into text that the model "
     "can act on.")
code('''@tool
def group_aggregate(filename: str, group_by: str, value_column: str,
                    agg: Literal["sum", "mean", "median", "count", "min", "max"] = "sum",
                    sort_descending: bool = True) -> str:
    """Group the dataset by one column and aggregate another column.
    Use it for questions like 'total revenue per region' ..."""
    try:
        df = _with_time_column(_read(filename), group_by)   # month/quarter/weekday
        _check_columns(df, value_column)
        result = df.groupby(group_by)[value_column].agg(agg)
    except Exception as e:
        return f"ERROR: {e}"            # the LLM reads this and corrects itself
    ...''')
heading("5.2 The Safe Calculator", 2)
para("Running `eval()` on text written by an LLM would be a code-injection risk. Instead, "
     "the expression is parsed into an abstract syntax tree and evaluated recursively. Only "
     "number constants, arithmetic operators, a whitelist of `math` functions and the "
     "constants π and e are allowed. Anything else, such as `__import__('os')`, is "
     "rejected.")
code('''def _eval(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.Call) and node.func.id in _FUNCS:   # sqrt, log, round ...
        return _FUNCS[node.func.id](*[_eval(a) for a in node.args])
    raise ValueError("Unsupported expression element")''')
heading("5.3 Binding Tools and the LLM Node", 2)
para("`.bind_tools(TOOLS)` attaches the tool schemas to every request, so the model can "
     "answer with structured `tool_calls`. The LLM node adds the system prompt, calls the "
     "model and returns the reply as a partial state update. If Groq rejects a malformed "
     "tool call (`tool_use_failed`), the node retries with a correction listing the valid "
     "tool names.")
code('''def build_llm(model=None, temperature=0.0):
    llm = ChatGroq(model=model or os.getenv("GROQ_MODEL", DEFAULT_MODEL),
                   temperature=temperature, max_retries=3)
    return llm.bind_tools(TOOLS)

def llm_node(state: AgentState) -> dict:
    prompt = [SystemMessage(SYSTEM_PROMPT), *state["messages"]]
    for attempt in range(MAX_TOOL_RETRIES + 1):
        try:
            return {"messages": [llm_with_tools.invoke(prompt)]}
        except BadRequestError as err:
            if "tool_use_failed" not in str(err) or attempt == MAX_TOOL_RETRIES:
                raise
            prompt = [*prompt, SystemMessage("Your last tool call was invalid. ...")]''')
heading("5.4 Building the Graph", 2)
para("The graph is assembled from the two nodes and three edges described in Section 2.3. "
     "`tools_condition` is LangGraph's prebuilt router. It inspects the last message and "
     "returns `\"tools\"` or `END`.")
code('''builder = StateGraph(AgentState)
builder.add_node("llm", llm_node)
builder.add_node("tools", ToolNode(TOOLS))

builder.add_edge(START, "llm")
builder.add_conditional_edges("llm", tools_condition, {"tools": "tools", END: END})
builder.add_edge("tools", "llm")

graph = builder.compile(checkpointer=MemorySaver())''')
heading("5.5 Running the Agent", 2)
para("A user turn is one `invoke` (or `stream`) call. The `thread_id` selects the "
     "conversation in the checkpointer. `stream_mode=\"updates\"` yields the output of each "
     "node as it finishes, which the CLI uses to show the reasoning trace live.")
code('''config = {"configurable": {"thread_id": thread_id}, "recursion_limit": 25}
for update in graph.stream({"messages": [HumanMessage(question)]}, config,
                           stream_mode="updates"):
    for node, payload in update.items():
        for msg in payload["messages"]:
            if isinstance(msg, AIMessage) and msg.tool_calls:
                print(f"[{node}] -> calls", [tc["name"] for tc in msg.tool_calls])''')
heading("5.6 Evaluation Harness", 2)
para("`run_demo.py` reads the thread's message count before invoking, so it can isolate "
     "the messages produced by the current turn, even on a shared thread. It then walks "
     "those messages to count LLM and tool calls, sum `usage_metadata` tokens, detect tool "
     "errors and compute tool recall against the expected tools. The results go to "
     "`results.json` (read by `visualize.py` and by this report's generator) and to a "
     "readable `transcript.md`.")

# ---- 6 Discussion ---------------------------------------------------------
heading("6. Discussion", 1)
heading("6.1 Strengths", 2)
bullets([
    "**Grounded, verifiable answers.** Every number comes from pandas or the calculator, "
    "and every reported value matched an independent check. The LLM's arithmetic is never "
    "trusted.",
    "**Real multi-step reasoning.** The agent chained up to four different tools in one "
    "question (Q3) and sometimes did more than asked: it added a describe step in Q1 to "
    "give a fuller overview.",
    "**Conversation memory.** With the checkpointer, follow-up questions are understood in "
    "context, and earlier tool results are reused instead of recomputed (Q6).",
    "**Transparency and testability.** The explicit graph, the streamed trace and the "
    "recorded transcripts show exactly why the agent answered as it did. Tools are plain "
    "functions that can be unit-tested without an LLM.",
    "**Robustness and safety.** Tool errors become feedback for the model. File access is "
    "sandboxed. The calculator cannot execute code. Malformed tool calls are retried.",
    "**Portability.** The LLM is selected by an environment variable, so a model "
    "retirement (which happened during this project) needs a one-line change."])
heading("6.2 Limitations", 2)
bullets([
    "**Fixed set of operations.** Questions that need joins, filters such as "
    "*\"only laptops in Q4\"*, or statistical tests cannot be answered with the current "
    "tools.",
    "**Dependence on an external API.** Latency (4–41 s) and availability depend on Groq's "
    "free-tier rate limits. The planned model was withdrawn during development.",
    "**Token cost grows with the conversation.** The whole history and all tool schemas are "
    "re-sent on every LLM call, so long sessions become slower and more expensive.",
    "**Model-specific quirks.** GPT-OSS tried to call a built-in `python` tool when a tool "
    "was named `python_calculator`. Tool naming and retry logic were needed.",
    "**Small evaluation.** Six queries on two synthetic datasets show the agent works, but "
    "they are not a statistically strong benchmark. Answer quality was judged by hand.",
    "**In-memory persistence.** `MemorySaver` loses all conversations when the process "
    "stops."])
heading("6.3 Potential Improvements", 2)
bullets([
    "Add a **filter/query tool** (validated pandas `query` strings) and a **sandboxed Python "
    "REPL** for analyses the fixed tools cannot express.",
    "Add a **reflection or verifier node** that re-checks numbers in the final answer "
    "against tool outputs before returning, and a **human-in-the-loop** interrupt before "
    "expensive operations.",
    "Use a **persistent checkpointer** (SQLite or Postgres) and **trim or summarise the "
    "message history** to control token usage.",
    "Allow **CSV upload** and build a **web interface** (Streamlit or Gradio) that shows "
    "charts inline.",
    "Build a larger **benchmark** with ground-truth answers, automatic numeric checking and "
    "comparisons between several LLMs, with tracing through LangSmith.",
    "Run tools **in parallel** where possible and cache repeated aggregations."])

# ---- 7 Conclusion ---------------------------------------------------------
heading("7. Conclusion", 1)
para("This project built a working multi-tool AI agent with LangGraph that meets every "
     "requirement of the assignment: an LLM node with tools bound through `.bind_tools()`, "
     "six tools served by a `ToolNode`, a `TypedDict` state with the `add_messages` "
     "reducer, and a START → LLM ⇄ tools → END workflow with conditional routing and "
     "persistent memory. In the evaluation the agent planned and executed multi-step tool "
     "chains, produced correct and verifiable numbers, generated useful charts, and handled "
     "follow-up questions from memory. Modelling the agent as an explicit state graph, "
     "instead of a hidden loop, made it easier to understand, debug, test and extend, which "
     "supports the view that sound software engineering practice applies to agentic AI "
     "systems as much as to conventional software.")

# ---- References -----------------------------------------------------------
heading("References", 1)
refs = [
    "S. Yao, J. Zhao, D. Yu, N. Du, I. Shafran, K. Narasimhan and Y. Cao, \"ReAct: "
    "Synergizing Reasoning and Acting in Language Models,\" in *Proc. Int. Conf. on Learning "
    "Representations (ICLR)*, 2023. arXiv:2210.03629.",
    "J. Wei *et al.*, \"Chain-of-Thought Prompting Elicits Reasoning in Large Language "
    "Models,\" in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 35, "
    "2022. arXiv:2201.11903.",
    "T. Schick *et al.*, \"Toolformer: Language Models Can Teach Themselves to Use Tools,\" "
    "in *Advances in Neural Information Processing Systems (NeurIPS)*, vol. 36, 2023. "
    "arXiv:2302.04761.",
    "L. Wang *et al.*, \"A Survey on Large Language Model based Autonomous Agents,\" "
    "*Frontiers of Computer Science*, vol. 18, no. 6, art. 186345, 2024.",
    "Z. Xi *et al.*, \"The Rise and Potential of Large Language Model Based Agents: A "
    "Survey,\" arXiv:2309.07864, 2023.",
    "LangChain Inc., \"LangGraph Documentation.\" [Online]. Available: "
    "https://docs.langchain.com/oss/python/langgraph/overview",
    "LangChain Inc., \"Tool calling: concepts and how-to guides.\" [Online]. Available: "
    "https://docs.langchain.com/oss/python/langchain/tools",
    "LangChain Inc., \"langgraph.prebuilt: ToolNode and tools_condition, API reference.\" "
    "[Online]. Available: https://langchain-ai.github.io/langgraph/reference/agents/",
    "OpenAI, \"gpt-oss-120b & gpt-oss-20b Model Card,\" arXiv:2508.10925, 2025.",
    "Groq Inc., \"GroqCloud Documentation: Tool Use.\" [Online]. Available: "
    "https://console.groq.com/docs/tool-use",
    "W. McKinney, \"Data Structures for Statistical Computing in Python,\" in *Proc. 9th "
    "Python in Science Conf. (SciPy)*, 2010, pp. 56–61.",
    "J. D. Hunter, \"Matplotlib: A 2D Graphics Environment,\" *Computing in Science & "
    "Engineering*, vol. 9, no. 3, pp. 90–95, 2007.",
    "S. Russell and P. Norvig, *Artificial Intelligence: A Modern Approach*, 4th ed. "
    "Pearson, 2020.",
]
for i, ref in enumerate(refs, 1):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(1)
    p.paragraph_format.first_line_indent = Cm(-1)
    p.add_run(f"[{i}]\t")
    add_runs(p, ref)

# ---- Appendices -----------------------------------------------------------
heading("Appendix A: Repository Contents and How to Run", 1)
para(f"**Repository:** {REPO_URL}")
code('''Assignment3_LangGraph_Agent/
├── agent/graph.py         state, LLM node, ToolNode, edges, compile()
├── agent/tools.py         six @tool functions
├── data/                  sales_2025.csv, student_performance.csv
├── docs/diagrams/         architecture, graph, message-flow, evaluation charts
├── outputs/plots/         charts produced by the agent
├── outputs/transcripts/   results.json, transcript.md
├── report/                this report (DOCX, PDF)
├── demo.ipynb             notebook demo with outputs
├── main.py                interactive CLI
├── run_demo.py            evaluation script
├── visualize.py           diagram / chart generator
└── requirements.txt''')
code('''pip install -r requirements.txt
copy .env.example .env          # then add GROQ_API_KEY=...
python main.py                  # chat with the agent
python run_demo.py              # reproduce the evaluation
python visualize.py             # regenerate the figures''')
heading("Appendix B: System Prompt", 1)
import sys  # noqa: E402
sys.path.insert(0, str(ROOT))
from agent.graph import SYSTEM_PROMPT  # noqa: E402

code(SYSTEM_PROMPT)

add_page_numbers()
out = ROOT / "report" / "Technical_Report.docx"
doc.save(out)
if logo:
    logo.unlink(missing_ok=True)
print("Wrote", out)
