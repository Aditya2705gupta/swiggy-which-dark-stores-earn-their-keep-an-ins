"""Charts for the report and README, drawn from app/data.json (the SQL results, written by helpers.py --snapshot)."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
V = json.loads((ROOT / "app" / "data.json").read_text())["views"]
INK, GREY, NEG = "#0a1317", "#a4b0bc", "#b3112e"
BAND = {"Keep": "#0d7a24", "Ramping": "#1456b8", "Fix": "#c98a06", "Exit": NEG}
plt.rcParams.update({"font.family": "Helvetica", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})


def breakeven():
    t = sorted(V["tier_breakeven"], key=lambda r: ["Metro", "Tier 2", "Tier 3"].index(r["city_tier"]))
    fig, ax = plt.subplots(figsize=(6.4, 2.8), dpi=200)
    y = range(len(t))
    ax.barh([i + 0.18 for i in y], [r["median_orders_day"] for r in t], height=0.34, color=GREY, label="Median store today")
    ax.barh([i - 0.18 for i in y], [r["breakeven_orders_day"] for r in t], height=0.34, color=INK, label="Needed to break even")
    for i, r in enumerate(t):
        ax.text(r["median_orders_day"] + 15, i + 0.18, f'{r["median_orders_day"]:,.0f}', va="center", fontsize=9)
        ax.text(r["breakeven_orders_day"] + 15, i - 0.18, f'{r["breakeven_orders_day"]:,.0f}', va="center", fontsize=9, weight="bold")
    ax.set_yticks(list(y), [r["city_tier"] for r in t])
    ax.invert_yaxis()
    ax.set_xlabel("Orders per store per day")
    ax.legend(frameon=False, loc="lower right", fontsize=8)
    fig.tight_layout()
    fig.savefig(ROOT / "report" / "breakeven.png")


def stores():
    s = sorted(V["store_scorecard"], key=lambda r: r["contribution_month"])
    fig, ax = plt.subplots(figsize=(6.4, 2.8), dpi=200)
    ax.bar(range(len(s)), [r["contribution_month"] / 1e5 for r in s], width=1.0, color=[BAND[r["band"]] for r in s])
    ax.axhline(0, color=INK, lw=0.8)
    ax.axvspan(-0.5, len(s) / 10 - 0.5, color=NEG, alpha=0.07)
    ax.text(len(s) / 20, min(r["contribution_month"] for r in s) / 1e5 * 0.95, "bottom 10%", ha="center", fontsize=8, color=NEG)
    ax.set_ylabel("Contribution a month (₹ lakh)")
    ax.set_xlabel("200 stores, worst to best")
    ax.set_xticks([])
    for band, col in BAND.items():
        ax.bar(0, 0, color=col, label=band)
    ax.legend(frameon=False, ncol=4, fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(ROOT / "report" / "stores.png")


def tableau_extracts():
    import pandas as pd
    for name in ["store_scorecard", "tier_breakeven", "city_rollup", "fix_by_cluster"]:
        pd.DataFrame(V[name]).to_csv(ROOT / "tableau" / f"{name}.csv", index=False)


if __name__ == "__main__":
    breakeven()
    stores()
    tableau_extracts()
    print("wrote report/breakeven.png, report/stores.png and tableau/*.csv")
