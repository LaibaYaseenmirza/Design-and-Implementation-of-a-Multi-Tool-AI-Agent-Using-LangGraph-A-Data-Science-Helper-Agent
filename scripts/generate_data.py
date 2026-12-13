"""Generate the sample datasets used by the Data Science Helper Agent.

The data is synthetic but realistic, and it is generated with a fixed random
seed, so every run produces identical CSV files (reproducible results).

Run:  python scripts/generate_data.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
RNG = np.random.default_rng(42)


def make_sales() -> pd.DataFrame:
    """Daily retail sales for 2025 across 4 regions and 5 products."""
    dates = pd.date_range("2025-01-01", "2025-12-31", freq="D")
    regions = ["North", "South", "East", "West"]
    products = {"Laptop": 950, "Phone": 620, "Tablet": 410, "Headphones": 85, "Monitor": 240}
    region_factor = {"North": 1.15, "South": 0.85, "East": 1.0, "West": 1.25}

    rows = []
    for d in dates:
        # Seasonality: sine term plus a holiday boost, so revenue peaks in Nov/Dec.
        season = 1 + 0.35 * np.sin((d.day_of_year - 80) / 365 * 2 * np.pi) ** 2
        if d.month in (11, 12):
            season *= 1.4
        for region in regions:
            # Not every product sells in every region every day.
            for product, base_price in products.items():
                if RNG.random() < 0.35:
                    continue
                units = max(1, int(RNG.poisson(6 * season * region_factor[region])))
                price = round(base_price * RNG.uniform(0.9, 1.1), 2)
                rating = float(np.clip(RNG.normal(4.1, 0.5), 1, 5).round(1))
                rows.append((d.date().isoformat(), region, product, units, price,
                             round(units * price, 2), rating))
    df = pd.DataFrame(rows, columns=["date", "region", "product", "units",
                                     "unit_price", "revenue", "customer_rating"])
    # Inject a few missing ratings so the agent has data-quality issues to report.
    idx = RNG.choice(df.index, size=40, replace=False)
    df.loc[idx, "customer_rating"] = np.nan
    return df


def make_students() -> pd.DataFrame:
    """Student performance data: study hours vs. exam score."""
    n = 200
    hours = RNG.uniform(1, 20, n).round(1)
    attendance = RNG.uniform(50, 100, n).round(0)
    score = np.clip(30 + 2.6 * hours + 0.25 * attendance + RNG.normal(0, 6, n), 0, 100).round(0)
    dept = RNG.choice(["CS", "SE", "EE", "ME"], n)
    return pd.DataFrame({"student_id": range(1, n + 1), "department": dept,
                         "study_hours": hours, "attendance_pct": attendance,
                         "exam_score": score})


if __name__ == "__main__":
    DATA_DIR.mkdir(exist_ok=True)
    make_sales().to_csv(DATA_DIR / "sales_2025.csv", index=False)
    make_students().to_csv(DATA_DIR / "student_performance.csv", index=False)
    print("Wrote:", *[p.name for p in DATA_DIR.glob("*.csv")])
