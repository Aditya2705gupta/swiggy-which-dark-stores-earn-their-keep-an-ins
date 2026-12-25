"""What-if runs of the scorecard SQL on Neon: delivery cost per order and basket size moved network-wide.
Writes model/sensitivity.json, which the report and README quote."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from helpers import SCHEMA, run, run_with  # noqa: E402

CASES = {"base": None, "delivery +15": ("delivery_cost + 15 * orders", None), "delivery -10": ("delivery_cost - 10 * orders", None),
         "basket +5%": (None, 0.05), "basket -5%": (None, -0.05)}


def setup(delivery, basket):
    s = f'"{SCHEMA}".store_weeks'
    gov = f"gov * {1 + basket}" if basket else "gov"
    # a bigger basket raises take-rate revenue (17%) and platform discounts (3%) with it
    rev = f"net_revenue + gov * {basket} * 0.17" if basket else "net_revenue"
    other = f"other_cost + gov * {basket} * 0.03" if basket else "other_cost"
    return [f"CREATE TEMP TABLE store_weeks ON COMMIT DROP AS SELECT store_id, week_start, orders, {gov} AS gov, "
            f"{rev} AS net_revenue, {delivery or 'delivery_cost'} AS delivery_cost, {other} AS other_cost, late_night_orders FROM {s}"]


def main() -> dict:
    out = {}
    for name, case in CASES.items():
        df = run("store_scorecard") if case is None else run_with(setup(*case), "store_scorecard")
        out[name] = {"bands": df.band.value_counts().to_dict(),
                     "breakeven_median_by_tier": df.groupby("city_tier").breakeven_orders_day.median().round().to_dict(),
                     "contribution_month": round(float(df.contribution_month.sum()))}
    (ROOT / "model" / "sensitivity.json").write_text(json.dumps(out, indent=2) + "\n")
    return out


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
