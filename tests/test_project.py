import os
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from generate_dataset import generate  # noqa: E402
from helpers import SCHEMA, load, queries, run, run_with  # noqa: E402

needs_db = pytest.mark.skipif(not os.environ.get("DATABASE_URL") and not (ROOT / ".env").exists(),
                              reason="needs DATABASE_URL (Neon)")
CSVS = ["stores.csv", "store_weeks.csv", "fix_trials.csv", "store_clusters.csv"]


def test_data_reproduces():
    generate()
    first = {f: (ROOT / "data" / f).read_text() for f in CSVS}
    generate()
    assert first == {f: (ROOT / "data" / f).read_text() for f in CSVS}


def test_calibrated_to_public_scale():
    # 412M FY26 orders / 365 / 1,143 stores ~ 988 orders per store per day; AOV around Rs 700 (estimate).
    w = pd.read_csv(ROOT / "data" / "store_weeks.csv")
    stores = pd.read_csv(ROOT / "data" / "stores.csv")
    assert len(stores) == 200 and stores.city.nunique() == 26
    assert 940 <= w.orders.sum() / 84 / len(stores) <= 1040
    assert 650 <= w.gov.sum() / w.orders.sum() <= 750


def test_queries_are_named():
    assert len(queries()) >= 6


@needs_db
def test_every_query_runs_on_neon():
    generate()
    load()
    for name in queries():
        assert len(run(name)), f"{name} returned no rows"


def scorecard_on(setup: list[str]) -> pd.DataFrame:
    return run_with(setup, "store_scorecard")


def scenario_tables(stores: list[tuple], orders_day: dict) -> list[str]:
    """stores: (store_id, tier, age, fixed_cost). Every store: AOV 700, 18% net revenue, Rs 45 delivery, Rs 33 other."""
    rows = ", ".join(f"('{s}', 'City {t}', '{t}', {a}, 5000, 18, 2.0, 12, {f})" for s, t, a, f in stores)
    weeks = ", ".join(f"('{s}', '2026-12-07', {o * 7}, {o * 7 * 700}, {o * 7 * 126}, {o * 7 * 45}, {o * 7 * 33}, 0)"
                      for s, o in orders_day.items())
    clusters = ", ".join(f"('{s}', 0, 'Test', 'assortment')" for s, *_ in stores)
    return [
        "CREATE TEMP TABLE stores (store_id text, city text, city_tier text, age_months int, skus_listed int, "
        f"open_hours int, avg_trip_km float, eta_min int, fixed_cost_month bigint) ON COMMIT DROP",
        f"INSERT INTO stores VALUES {rows}",
        "CREATE TEMP TABLE store_weeks (store_id text, week_start text, orders bigint, gov bigint, net_revenue bigint, "
        "delivery_cost bigint, other_cost bigint, late_night_orders bigint) ON COMMIT DROP",
        f"INSERT INTO store_weeks VALUES {weeks}",
        "CREATE TEMP TABLE store_clusters (store_id text, cluster int, cluster_name text, suggested_fix text) ON COMMIT DROP",
        f"INSERT INTO store_clusters VALUES {clusters}",
    ]


@needs_db
def test_scenario_every_store_at_median_has_no_driver():
    stores = [(f"T{i}", "Tier 2", 12, 900_000) for i in range(5)]
    df = scorecard_on(scenario_tables(stores, {s: 800 for s, *_ in stores}))
    assert set(df.main_driver) == {"None"}
    assert set(df.band) == {"Keep"}  # 800 a day x Rs 48 margin x 30 = Rs 11.5 lakh > Rs 9 lakh fixed


@needs_db
def test_scenario_young_store_on_ramp_is_not_exit():
    mature = [(f"M{i}", "Tier 3", 15, 500_000) for i in range(4)]
    young = [("Y1", "Tier 3", 3, 500_000)]
    orders = {**{s: 700 for s, *_ in mature}, "Y1": 300}  # mature stores profit; the young one loses today
    df = scorecard_on(scenario_tables(mature + young, orders)).set_index("store_id")
    assert df.loc["Y1", "contribution_month"] < 0
    assert df.loc["Y1", "band"] == "Ramping"


@needs_db
def test_scenario_delivery_cost_up_15_adds_exits_and_raises_breakeven():
    generate()
    load()
    base = run("store_scorecard")
    s = f'"{SCHEMA}"'
    worse = scorecard_on([
        f"CREATE TEMP TABLE store_weeks ON COMMIT DROP AS SELECT store_id, week_start, orders, gov, net_revenue, "
        f"delivery_cost + 15 * orders AS delivery_cost, other_cost, late_night_orders FROM {s}.store_weeks"])
    assert (worse.band == "Exit").sum() > (base.band == "Exit").sum()
    be = lambda df: df.groupby("city_tier").breakeven_orders_day.median()  # noqa: E731
    assert (be(worse) > be(base)).all()
