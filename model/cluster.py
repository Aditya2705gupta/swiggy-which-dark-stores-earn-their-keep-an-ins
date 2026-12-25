"""Cluster dark stores by demand pattern, then suggest the past fix that worked best for similar stores.

Features (each relative to the store's city-tier median, so a Tier 3 store is compared with Tier 3 stores):
orders per day, basket size, delivery cost per order, late-night share of orders.
Baseline: one fix for every store (the fix with the best average result in the training stores).
Model: KMeans clusters; each cluster gets the fix with the best average result among its training stores.
Both are scored on held-out stores (30%): the average gain per order of held-out pilots that used the
suggested fix. Pilot fixes were assigned at random, so that average is a fair estimate.
"""
import json
from pathlib import Path

import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
FEATURES = ["orders_rel", "aov_rel", "delivery_rel", "late_share"]
NAMES = {"orders_rel": "Thin demand", "aov_rel": "Small baskets", "delivery_rel": "Costly delivery",
         "late_share": "Late-night heavy"}


def features() -> pd.DataFrame:
    stores = pd.read_csv(DATA / "stores.csv")
    weeks = pd.read_csv(DATA / "store_weeks.csv")
    g = weeks.groupby("store_id").sum(numeric_only=True)
    f = pd.DataFrame({"orders_day": g.orders / (7 * weeks.week_start.nunique()), "aov": g.gov / g.orders,
                      "delivery_cpo": g.delivery_cost / g.orders, "late_share": g.late_night_orders / g.orders})
    f = stores[["store_id", "city_tier"]].join(f, on="store_id")
    med = f.groupby("city_tier")[["orders_day", "aov", "delivery_cpo"]].transform("median")
    f["orders_rel"], f["aov_rel"], f["delivery_rel"] = f.orders_day / med.orders_day, f.aov / med.aov, f.delivery_cpo / med.delivery_cpo
    return f


def cluster() -> dict:
    f = features()
    x = StandardScaler().fit_transform(f[FEATURES])
    scores = {k: silhouette_score(x, KMeans(k, n_init=10, random_state=42).fit_predict(x)) for k in range(3, 7)}
    # k=4: one cluster per fix plus one healthy group. k=3 scores a little higher on silhouette but folds the
    # costly-delivery stores into the healthy ones, which hides the one group the rider-model fix is for.
    k = 4
    km = KMeans(k, n_init=10, random_state=42).fit(x)
    f["cluster"] = km.labels_

    # Name each cluster by its most unusual feature (z-score of the centre); "lower" is worse for orders and basket.
    names = {}
    for c, centre in enumerate(km.cluster_centers_):
        z = dict(zip(FEATURES, centre))
        badness = {"orders_rel": -z["orders_rel"], "aov_rel": -z["aov_rel"], "delivery_rel": z["delivery_rel"],
                   "late_share": z["late_share"]}
        worst = max(badness, key=badness.get)
        names[c] = NAMES[worst] if badness[worst] > 0.75 else "Close to tier median"
    f["cluster_name"] = f.cluster.map(names)

    trials = pd.read_csv(DATA / "fix_trials.csv")
    trials["gain"] = trials.contrib_per_order_after - trials.contrib_per_order_before
    t = trials.merge(f[["store_id", "cluster"]], on="store_id")
    train, test = train_test_split(t, test_size=0.3, random_state=42)
    one_fix = train.groupby("fix").gain.mean().idxmax()
    per_cluster = train.groupby(["cluster", "fix"]).gain.mean().unstack().idxmax(axis=1).to_dict()
    base = test[test.fix == one_fix].gain
    model = test[test.fix == test.cluster.map(per_cluster)].gain
    metrics = {
        "k": int(k), "silhouette": round(float(scores[k]), 3),
        "silhouette_by_k": {str(n): round(float(s), 3) for n, s in scores.items()},
        "baseline_fix": one_fix, "baseline_gain_per_order": round(float(base.mean()), 1), "baseline_n": int(len(base)),
        "cluster_gain_per_order": round(float(model.mean()), 1), "cluster_n": int(len(model)),
        "test_stores": int(len(test)),
        "clusters": {names[c]: {"stores": int((f.cluster == c).sum()), "suggested_fix": per_cluster[c]} for c in sorted(names)},
    }
    f["suggested_fix"] = f.cluster.map(per_cluster)
    f[["store_id", "cluster", "cluster_name", "suggested_fix"]].to_csv(DATA / "store_clusters.csv", index=False)
    (ROOT / "model" / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    return metrics


if __name__ == "__main__":
    print(json.dumps(cluster(), indent=2))
