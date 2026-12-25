"""Synthetic dark-store data for the Instamart viability scorecard. Fixed seed, so it reproduces exactly.

Calibrated to public figures in RESEARCH.md:
- 412 million Instamart orders in FY26 and 1,143 dark stores at FY26 end -> about 990 orders per store per day.
- Average order value around Rs 700 (third-party estimate, The Arc via Entrepreneur Bus).
- 1,240 stores across 133 cities at Sep 2026 -> this sample: 200 stores in 26 cities.
Every unit cost below (take rate, rider cost, rent) is my assumption, not a Swiggy figure.
"""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
DATA = Path(__file__).parent / "data"
WEEKS = 12
FIRST_WEEK = date(2026, 9, 28)  # 12 weeks ending 20 Dec 2026
FETCHED_AT = "2026-12-21"  # the day this synthetic snapshot stands for; the prototype shows it as "Data last updated"

# tier: (cities, stores, mature orders/day, AOV Rs, trip km, fixed cost Rs/month, SKUs, ETA min)
TIERS = {
    "Metro":  (4, 90, 1400, 735, 1.8, 1_400_000, 6000, 12),
    "Tier 2": (10, 70, 900, 670, 2.3, 900_000, 4500, 15),
    "Tier 3": (12, 40, 620, 610, 2.7, 480_000, 3200, 18),
}
TAKE_RATE = 0.17        # commission + ad income as a share of the basket (assumption)
FEE = 10                # average delivery/handling fee kept per order after Swiggy One waivers (assumption)
DISCOUNT = 0.03         # discounts funded by the platform, share of basket (assumption)
PACKING = 12            # packaging + payment cost per order, Rs (assumption)
RIDER_BASE, RIDER_PER_KM, IDLE = 26, 7, 8000  # rider cost per order = base + per km + idle guarantee / orders a day
FIXES = ["assortment", "hours", "rider_model"]
# Effect of each past fix on contribution per order (Rs), by the store's hidden problem (assumption).
EFFECT = {"small_basket": {"assortment": 14, "hours": 1, "rider_model": 2},
          "low_density": {"assortment": 3, "hours": 11, "rider_model": 3},
          "high_delivery": {"assortment": 1, "hours": 2, "rider_model": 13},
          "healthy": {"assortment": 3, "hours": 1, "rider_model": 2}}


def ramp(age: int) -> float:
    """Share of mature demand a store reaches by its age in months."""
    return min(1.0, 0.4 + 0.6 * age / 9)


def generate() -> Path:
    rng = random.Random(SEED)
    DATA.mkdir(exist_ok=True)
    stores, weeks, trials = [], [], []
    n = 0
    for tier, (cities, count, orders, aov, km, fixed, skus, eta) in TIERS.items():
        for k in range(count):
            n += 1
            sid = f"S{n:03d}"
            city = f"{tier} city {k % cities + 1:02d}" if tier != "Metro" else f"Metro {k % cities + 1}"
            problem = rng.choices(["healthy", "small_basket", "low_density", "high_delivery"], [0.5, 0.17, 0.17, 0.16])[0]
            age = rng.choice([2, 3, 4, 5, 6, 7, 8] + list(range(9, 37)))
            s_skus = int(skus * rng.uniform(0.85, 1.15) * (0.62 if problem == "small_basket" else 1))
            s_km = round(km * rng.uniform(0.85, 1.15) * (1.45 if problem == "high_delivery" else 1), 2)
            s_aov = aov * (s_skus / skus) ** 0.35 * rng.lognormvariate(0, 0.05)
            s_orders = orders * rng.lognormvariate(0, 0.18) * (0.55 if problem == "low_density" else 1) * ramp(age)
            hours = 20 if problem == "low_density" else rng.choice([17, 18, 18, 19])
            late_share = 0.16 if problem == "low_density" else rng.uniform(0.06, 0.11)
            s_fixed = round(fixed * rng.uniform(0.9, 1.1), -3)
            stores.append([sid, city, tier, age, s_skus, hours, s_km, eta + round((s_km - km) * 3), int(s_fixed), FETCHED_AT])
            for w in range(WEEKS):
                wk_orders = round(s_orders * 7 * rng.uniform(0.94, 1.06) * (1 + 0.004 * w))
                basket = s_aov * rng.uniform(0.97, 1.03)
                gov = wk_orders * basket
                per_order_rider = RIDER_BASE + RIDER_PER_KM * s_km + IDLE / max(wk_orders / 7, 1)
                weeks.append([sid, FIRST_WEEK + timedelta(weeks=w), wk_orders, round(gov),
                              round(gov * TAKE_RATE + wk_orders * FEE),
                              round(wk_orders * per_order_rider * rng.uniform(0.97, 1.03)),
                              round(wk_orders * PACKING + gov * DISCOUNT),
                              round(wk_orders * late_share * rng.uniform(0.9, 1.1))])
            fix = rng.choice(FIXES)
            before = round(rng.gauss(0, 6), 1)
            trials.append([sid, fix, date(2026, 6, 1) + timedelta(days=rng.randrange(60)), 8, before,
                           round(before + EFFECT[problem][fix] + rng.gauss(0, 4), 1)])

    def write(name, header, rows):
        with (DATA / name).open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)

    write("stores.csv", ["store_id", "city", "city_tier", "age_months", "skus_listed", "open_hours", "avg_trip_km",
                         "eta_min", "fixed_cost_month", "fetched_at"], stores)
    write("store_weeks.csv", ["store_id", "week_start", "orders", "gov", "net_revenue", "delivery_cost", "other_cost",
                              "late_night_orders"], weeks)
    write("fix_trials.csv", ["store_id", "fix", "trial_start", "weeks", "contrib_per_order_before",
                             "contrib_per_order_after"], trials)
    from model.cluster import cluster  # the clusters are part of the data the SQL reads
    cluster()
    return DATA / "stores.csv"


if __name__ == "__main__":
    print(f"wrote {generate().parent}")
