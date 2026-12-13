"""Tools available to the Data Science Helper Agent.

Each function is decorated with ``@tool`` so LangChain can turn its signature
and docstring into a JSON schema. That schema is what the LLM sees when the
tools are bound with ``llm.bind_tools(TOOLS)``, so the docstrings are written
for the model: they say what the tool does and what each argument means.

Tools
-----
1. list_datasets      - discover the CSV files the agent may use
2. load_csv           - load a CSV and show its schema and first rows
3. describe_data      - summary statistics, missing values, correlations
4. group_aggregate    - pandas group-by aggregation (sum / mean / count ...)
5. plot_chart         - draw a matplotlib chart and save it as PNG
6. calculator  - evaluate a math expression safely
"""
from __future__ import annotations

import ast
import math
import operator
import re
from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional

import matplotlib

matplotlib.use("Agg")  # headless backend: draw to files, no window needed
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402
import pandas as pd  # noqa: E402
from langchain_core.tools import tool  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
PLOT_DIR = ROOT / "outputs" / "plots"
MAX_ROWS_IN_OUTPUT = 25  # keep tool results short so they fit in the LLM context


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _resolve(filename: str) -> Path:
    """Return the path of a dataset inside DATA_DIR, refusing anything outside it."""
    path = (DATA_DIR / Path(filename).name).resolve()
    if path.parent != DATA_DIR.resolve() or path.suffix.lower() != ".csv":
        raise ValueError(f"'{filename}' is not a CSV file in the data folder.")
    if not path.exists():
        available = ", ".join(p.name for p in DATA_DIR.glob("*.csv"))
        raise FileNotFoundError(f"'{filename}' not found. Available datasets: {available}")
    return path


@lru_cache(maxsize=8)
def _read(filename: str) -> pd.DataFrame:
    """Read a CSV once and cache it; later tool calls reuse the DataFrame."""
    df = pd.read_csv(_resolve(filename))
    for col in df.columns:  # parse date-like columns so time grouping works
        if "date" in col.lower():
            df[col] = pd.to_datetime(df[col], errors="coerce")
    return df


def _with_time_column(df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Support derived columns 'month', 'quarter' and 'weekday' from a date column."""
    if column in df.columns:
        return df
    date_cols = [c for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c])]
    if column in {"month", "quarter", "weekday"} and date_cols:
        df = df.copy()
        d = df[date_cols[0]]
        df[column] = {"month": d.dt.month, "quarter": d.dt.quarter,
                      "weekday": d.dt.day_name()}[column]
        return df
    raise KeyError(f"Column '{column}' not found. Columns: {list(df.columns)}")


def _check_columns(df: pd.DataFrame, *cols: Optional[str]) -> None:
    missing = [c for c in cols if c and c not in df.columns]
    if missing:
        raise KeyError(f"Unknown column(s) {missing}. Columns: {list(df.columns)}")


# --------------------------------------------------------------------------- #
# Tool 1 - list datasets
# --------------------------------------------------------------------------- #
@tool
def list_datasets() -> str:
    """List the CSV datasets available for analysis, with their row and column counts.
    Call this first when the user does not name a file."""
    lines = []
    for p in sorted(DATA_DIR.glob("*.csv")):
        df = _read(p.name)
        lines.append(f"- {p.name}: {len(df)} rows, {df.shape[1]} columns "
                     f"({', '.join(df.columns)})")
    return "\n".join(lines) or "No datasets found."


# --------------------------------------------------------------------------- #
# Tool 2 - load CSV
# --------------------------------------------------------------------------- #
@tool
def load_csv(filename: str, n_rows: int = 5) -> str:
    """Load a CSV dataset and return its shape, column data types and first rows.

    Args:
        filename: name of the CSV file, e.g. 'sales_2025.csv'.
        n_rows: how many rows to preview (default 5, max 25).
    """
    try:
        df = _read(filename)
    except Exception as e:  # errors go back to the LLM as text so it can recover
        return f"ERROR: {e}"
    n_rows = max(1, min(int(n_rows), MAX_ROWS_IN_OUTPUT))
    dtypes = "\n".join(f"  {c}: {t}" for c, t in df.dtypes.astype(str).items())
    return (f"Dataset '{filename}': {df.shape[0]} rows x {df.shape[1]} columns\n"
            f"Column types:\n{dtypes}\n\nFirst {n_rows} rows:\n"
            f"{df.head(n_rows).to_string(index=False)}")


# --------------------------------------------------------------------------- #
# Tool 3 - describe data
# --------------------------------------------------------------------------- #
@tool
def describe_data(filename: str, columns: Optional[list[str]] = None,
                  include_correlation: bool = False) -> str:
    """Compute descriptive statistics (count, mean, std, min, quartiles, max),
    missing values per column, and optionally the correlation matrix of numeric columns.

    Args:
        filename: name of the CSV file.
        columns: optional list of columns to describe; all columns if omitted.
        include_correlation: if true, also return the Pearson correlation matrix.
    """
    try:
        df = _read(filename)
        if columns:
            _check_columns(df, *columns)
            df = df[columns]
    except Exception as e:
        return f"ERROR: {e}"
    numeric = df.select_dtypes("number")
    out = [f"Rows: {len(df)}"]
    if not numeric.empty:
        out.append("Numeric summary:\n" + numeric.describe().round(3).to_string())
    categorical = df.select_dtypes(exclude=["number", "datetime"])
    for col in categorical.columns:
        counts = categorical[col].value_counts().head(10)
        out.append(f"Value counts for '{col}':\n{counts.to_string()}")
    missing = df.isna().sum()
    missing = missing[missing > 0]
    out.append("Missing values:\n" + (missing.to_string() if len(missing) else "  none"))
    if include_correlation and numeric.shape[1] > 1:
        out.append("Correlation matrix:\n" + numeric.corr().round(3).to_string())
    return "\n\n".join(out)


# --------------------------------------------------------------------------- #
# Tool 4 - group-by aggregation
# --------------------------------------------------------------------------- #
@tool
def group_aggregate(filename: str, group_by: str, value_column: str,
                    agg: Literal["sum", "mean", "median", "count", "min", "max"] = "sum",
                    sort_descending: bool = True) -> str:
    """Group the dataset by one column and aggregate another column.
    Use it for questions like 'total revenue per region' or 'average score per department'.

    Args:
        filename: name of the CSV file.
        group_by: column to group by. 'month', 'quarter' and 'weekday' are also accepted
            and are derived from the date column.
        value_column: numeric column to aggregate.
        agg: aggregation function: sum, mean, median, count, min or max.
        sort_descending: sort the result from largest to smallest (default true).
    """
    try:
        df = _with_time_column(_read(filename), group_by)
        _check_columns(df, value_column)
        result = df.groupby(group_by)[value_column].agg(agg)
    except Exception as e:
        return f"ERROR: {e}"
    if group_by not in {"month", "quarter"}:
        result = result.sort_values(ascending=not sort_descending)
    total = result.sum() if agg in {"sum", "count"} else None
    text = result.round(2).head(MAX_ROWS_IN_OUTPUT).to_string()
    header = f"{agg}({value_column}) grouped by {group_by}:\n"
    footer = f"\nGrand total: {round(float(total), 2)}" if total is not None else ""
    return header + text + footer


# --------------------------------------------------------------------------- #
# Tool 5 - plotting
# --------------------------------------------------------------------------- #
@tool
def plot_chart(filename: str,
               chart_type: Literal["bar", "line", "scatter", "hist", "pie", "box"],
               x: str, y: Optional[str] = None,
               agg: Literal["sum", "mean", "count", "median"] = "sum",
               title: Optional[str] = None) -> str:
    """Draw a chart from a dataset with matplotlib and save it as a PNG file.

    Args:
        filename: name of the CSV file.
        chart_type: 'bar', 'line' or 'pie' aggregate y by x; 'scatter' plots raw x vs y;
            'hist' plots the distribution of x; 'box' plots y grouped by category x.
        x: column for the x-axis (or the column to histogram). 'month', 'quarter' and
            'weekday' are derived from the date column.
        y: numeric column for the y-axis (not needed for 'hist').
        agg: how to aggregate y for bar/line/pie charts (default 'sum').
        title: optional chart title.
    Returns the path of the saved image.
    """
    try:
        df = _with_time_column(_read(filename), x)
        _check_columns(df, y)
        if chart_type not in {"hist"} and not y:
            return "ERROR: argument 'y' is required for this chart type."
        fig, ax = plt.subplots(figsize=(8, 4.8), dpi=120)
        if chart_type in {"bar", "line", "pie"}:
            data = df.groupby(x)[y].agg(agg)
            if chart_type == "bar":
                data.plot.bar(ax=ax, color="#2f6f9f", edgecolor="black")
            elif chart_type == "line":
                data.plot.line(ax=ax, marker="o", color="#2f6f9f")
            else:
                data.plot.pie(ax=ax, autopct="%1.1f%%", startangle=90)
                ax.set_ylabel("")
            if chart_type != "pie":
                ax.set_ylabel(f"{agg} of {y}")
        elif chart_type == "scatter":
            ax.scatter(df[x], df[y], alpha=0.6, color="#2f6f9f", edgecolor="white")
            ax.set_xlabel(x)
            ax.set_ylabel(y)
        elif chart_type == "hist":
            df[x].dropna().plot.hist(ax=ax, bins=20, color="#2f6f9f", edgecolor="black")
            ax.set_xlabel(x)
        elif chart_type == "box":
            df.boxplot(column=y, by=x, ax=ax, grid=False)
            fig.suptitle("")
        ax.set_title(title or f"{chart_type.title()} chart of {y or x} by {x}")
        if chart_type != "pie":
            ax.grid(axis="y", alpha=0.3)
            # Readable tick labels: 2,000,000 instead of 2.0 with a 1e6 offset.
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
        if chart_type == "bar":
            ax.tick_params(axis="x", labelrotation=0)
        fig.tight_layout()
        PLOT_DIR.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r"[^a-z0-9]+", "_", f"{chart_type}_{x}_{y or ''}".lower()).strip("_")
        path = PLOT_DIR / f"{slug}.png"
        fig.savefig(path)
        plt.close(fig)
    except Exception as e:
        plt.close("all")
        return f"ERROR: {e}"
    return f"Chart saved to {path.relative_to(ROOT).as_posix()}"


# --------------------------------------------------------------------------- #
# Tool 6 - safe calculator
# --------------------------------------------------------------------------- #
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Pow: operator.pow, ast.Mod: operator.mod,
        ast.FloorDiv: operator.floordiv, ast.USub: operator.neg, ast.UAdd: operator.pos}
_FUNCS = {name: getattr(math, name) for name in
          ("sqrt", "log", "log10", "exp", "sin", "cos", "tan", "floor", "ceil")}
_FUNCS.update(abs=abs, round=round, min=min, max=max)
_CONSTS = {"pi": math.pi, "e": math.e}


def _eval(node: ast.AST):
    """Evaluate an AST containing only numbers, arithmetic and whitelisted functions."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS:
        return _FUNCS[node.func.id](*[_eval(a) for a in node.args])
    if isinstance(node, ast.Name) and node.id in _CONSTS:
        return _CONSTS[node.id]
    raise ValueError(f"Unsupported expression element: {ast.dump(node)[:60]}")


@tool
def calculator(expression: str) -> str:
    """Evaluate a mathematical expression exactly, e.g. '(1520340 - 1210000) / 1210000 * 100'.
    Supports + - * / // % **, parentheses, sqrt, log, log10, exp, abs, round, min, max, pi, e.
    Use it for percentages, growth rates, ratios and any arithmetic instead of guessing.

    Args:
        expression: the arithmetic expression to evaluate.
    """
    try:
        value = _eval(ast.parse(expression, mode="eval").body)
    except Exception as e:
        return f"ERROR: could not evaluate '{expression}': {e}"
    return f"{expression} = {round(value, 6) if isinstance(value, float) else value}"


TOOLS = [list_datasets, load_csv, describe_data, group_aggregate, plot_chart, calculator]
