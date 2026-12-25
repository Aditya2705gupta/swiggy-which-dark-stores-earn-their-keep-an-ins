# Plan: which dark stores earn their keep

## Who uses it
The Instamart strategy and analytics manager who reviews small-city stores every week and has to say, per
store, keep it, fix it (and with what), or close it. Instamart leadership and finance read the roll-up.

## The one question
For each dark store: does it cover its own costs, and if not, which single driver (order density, basket size
or delivery cost per order) would close the gap, or is the gap too big to fix?

## Data model (synthetic, fixed seed)
- `stores.csv`: one row per store. store_id, city, city_tier (Metro, Tier 2, Tier 3), age_months, skus_listed,
  open_hours, avg_trip_km, eta_min, fixed_cost_month (rent, staff, utilities).
- `store_weeks.csv`: 12 weeks per store. week_start, orders, gov, net_revenue, delivery_cost, other_cost,
  late_night_orders.
- `fix_trials.csv`: one past pilot per store (assortment, hours or rider_model, picked at random), with
  contribution per order before and after.
- `store_clusters.csv`: written by `model/cluster.py` (KMeans demand-pattern cluster per store).

Calibration (from RESEARCH.md): 412 million Instamart orders in FY26 over 1,143 stores at year end, so the
sample should average roughly 990 orders per store per day; average order value about ₹700 (third-party
estimate). 200 stores in 26 cities, mimicking 1,240 stores in 133 cities. Unit costs are my assumptions.

## Analysis
- SQL (`sql/queries.sql`): weekly store P&L with LAG; ramp curve by store age (cohorts); the scorecard
  (tier medians, driver gains, keep / ramping / fix / exit, RANK and NTILE); break-even by tier; bottom decile;
  driver summary; city roll-up; fix results by cluster.
- Python: `model/cluster.py` clusters stores by demand pattern (KMeans, k by silhouette), then picks the best
  past fix per cluster. Baseline: one fix for every store. Evaluated on held-out stores (30%).
- Rules: contribution = net revenue − delivery cost − other variable cost − fixed cost, per month. Break-even
  orders per day = fixed cost / 30 / variable margin per order. A store under 9 months old whose
  age-adjusted orders would cover its costs is "Ramping", not red.

## Prototype screen
Stage band with the headline number and a Today / Fix flowchart. Customer view: an Instamart-style phone for
one shopper at a "fix" store, today vs after the fix (bigger assortment, shorter hours or a pooled rider
model). Team view: the scorecard table with tier and band filters, KPIs, two sensitivity sliders (basket size,
delivery cost per order) that recompute every flag and the break-even line, the city roll-up, and "Check the
numbers".

## Three test scenarios that differ from the main data
1. All stores mature and every metric at its tier median: no store is flagged for a driver (tests the driver
   logic finds nothing when nothing is below median).
2. A new store (3 months) losing money but on the ramp curve: banded "Ramping", not "Exit".
3. Delivery cost per order up ₹15 across the network: the number of exit stores rises and break-even
   orders per day rise in every tier.

## Headline number
Break-even orders per store per day by tier, and the monthly contribution in rupees lost by the bottom decile
of stores (computed, filled in after the run).
