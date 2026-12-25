# Close stores, not whole cities: a keep, fix or exit scorecard for Instamart dark stores

An independent project on **Swiggy**, built with public information by Aditya Gupta, B.Tech, NSUT.
It is not affiliated with or endorsed by Swiggy.

**Live prototype:** https://swiggy-which-dark-stores-earn-their.vercel.app  ·  **Report:** [report/report.pdf](report/report.pdf)

> Synthetic data, generated to match public facts. Findings are illustrative, not the company's real numbers.

![Contribution a month per store, worst to best](report/stores.png)

## Problem

Instamart reached 1,240 dark stores across 133 cities by September 2026, and its adjusted EBITDA loss widened
to ₹895 crore in Q2 FY27 on ₹9,230 crore of GOV
([Inc42](https://inc42.com/buzz/swiggy-q2-loss-narrows-16-yoy-to-%E2%82%B9922-cr-revenue-jumps-36/)). On 8–9
December 2026 reports said it would exit about 10 mostly Tier 2 and Tier 3 cities; Swiggy called it a
recalibration in select smaller markets
([Inc42](https://inc42.com/buzz/swiggy-jumps-nearly-10-amid-instamarts-plans-to-exit-10-cities/)). Group FY26 net
loss was ₹4,154 crore. The keep, fix or exit call is being made right now, and a city average hides which
stores inside a city are worth keeping.

## The customer

The Instamart strategy and analytics manager who reviews small-city stores each week.

1. Opens the monthly P&L, which is cut by city.
2. Sees a Tier 3 city losing money and cannot tell whether one store or all of them cause it.
3. Has to recommend keeping or leaving the whole city, with no named reason per store.
4. A new store that is still ramping looks as bad as a store that never will work.

The shopper feels the result. Reviews of the Swiggy app already complain about delays: "While placing
order the app shows certain amount of time and once the order is placed, the delivery time is increased"
([Google Play](https://play.google.com/store/apps/details?id=in.swiggy.android)). A fix that pools riders adds
minutes; an exit removes the service. So the scorecard shows the shopper's side of each fix too.

## Product thinking

- **Why this first:** the exit decision is public and current, and it needs only data Instamart already has
  (orders, basket, rider cost, rent).
- **Success metric:** contribution per store per month, and orders per store per day against break-even.
- **Guardrail:** the delivery-time promise and cancelled orders at Fix stores, so a cost fix doesn't break the
  shopper's experience.
- **Smallest version worth shipping:** a weekly table with one band and one named driver per store. That is
  this prototype.
- **Trade-off:** a plain profit cut punishes stores still ramping. I age-adjust: a store under 9 months that
  would cover its costs at mature order levels is "Ramping", not red. That keeps 7 young stores out of Fix and
  Exit, at the risk of carrying a weak new store a few months longer.
- **Next to test:** pooled riders in two Tier 3 cities, because delivery cost per order moves more bands than
  any other lever.

## Business questions

- Which stores cover their own costs, and which don't?
- For a losing store, which one driver (order density, basket size, delivery cost per order) explains the gap?
- How many orders a day does a store need to break even, by city tier?
- Which cities should be exited whole, and which only lose a few stores?
- Which past fix worked for stores like this one?

## Findings

All numbers come from the SQL and Python in this repo, on synthetic data.

1. **The bottom 10% of stores (20 of 200) lose ₹1.21 crore a month, 49.7% of all store-level losses.** 14 of
   them are Tier 2 stores.
2. **Break-even is 887 orders a day in Metro, 806 in Tier 2 and 771 in Tier 3.** The median Tier 3 store gets
   550, so 78% of Tier 3 stores are below break-even, against 14% in Metro.
   ![Median orders a day against break-even by tier](report/breakeven.png)
3. **Only 6 of 26 cities have no store that covers its costs.** In the other 20, a city exit would also close
   profitable stores.
4. **73 stores lose money and are past the ramp: 29 Fix, 44 Exit.** Low density is the main driver for 40 of
   them, small baskets for 18, delivery cost for 13.
5. **Delivery cost per order is the most sensitive lever.** ₹10 less per order cuts Exit stores from 44 to 13;
   ₹15 more raises them to 112.
6. **Fixes picked by store cluster beat one fix for all:** ₹5.2 against ₹3.3 more contribution per order on
   held-out pilots (14 and 19 pilots; small samples).

## Recommendations

1. **Decide per store, weekly.** Owner: Instamart analytics, with city leads. Exit a whole city only when no
   store covers its costs. Impact in this sample: closing the 44 Exit stores removes ₹1.53 crore of monthly
   losses without leaving 20 cities. Test: shadow-run the scorecard next to the current city review for four
   weeks and compare the calls.
2. **Give each Fix store one fix for eight weeks.** Owner: category (assortment), store ops (hours) and supply
   (riders). Use the cluster's best past fix. Test: matched pilot, treated against untreated Fix stores in the
   same cluster and tier; success = contribution per order; guardrail = delivery promise and cancellations.
3. **Don't judge stores under 9 months on today's numbers.** Owner: strategy. Band them Ramping and recheck
   against the ramp curve at 9 months.
4. **Test pooled riders before closing Tier 3 stores.** Owner: supply. A ₹10 per order cut changes more bands
   than any other lever.

## SQL queries

| Query | Purpose | Rows |
|---|---|---|
| `weekly_store_pnl` | Store-week contribution, week-on-week change in orders (LAG), running total | 2,400 |
| `ramp_curve` | Cohorts by store age: young stores' orders as a share of mature ones | 4 |
| `store_scorecard` | Per store: contribution, break-even, age adjustment, band, main driver, RANK and NTILE | 200 |
| `tier_breakeven` | Break-even orders a day and share of stores below it, by tier | 3 |
| `bottom_decile` | What the worst 10% of stores lose, and where they are | 1 |
| `city_rollup` | Per city: losing stores, contribution, and whether any store is profitable | 26 |
| `fix_by_cluster` | Average gain per order of each past fix, by demand-pattern cluster, ranked | 12 |

Python: `model/cluster.py` (KMeans clusters and the fix comparison, `model/metrics.json`),
`model/sensitivity.py` (what-if runs of the scorecard SQL, `model/sensitivity.json`), `report/charts.py`
(charts and Tableau extracts). Tableau: `tableau/dashboard_spec.md`.

## Walkthrough

1. Customer view, "Small baskets", "After the fix": tap **Place order**. The cart has everything in stock; the
   record beside the phone shows the store's ₹2.9 lakh monthly loss and what the assortment fix closes.
2. Tap **Today**, then **Place order** again: two items are out of stock and dropped from the cart.
3. Pick **Low density**: after the fix the store closes at 11 pm instead of 2 am, which costs late-night
   shoppers. **High delivery cost**: pooled riders add 3 minutes to the promise.
4. Flip the switch to the **Instamart team view**: all 200 stores, worst first, with band and driver.
5. Pick a **city tier**, then drag the **delivery cost** and **basket size** sliders: bands, break-even and the
   bottom-decile loss recompute.
6. **Check the numbers** links each figure to its SQL lines and the CSVs. **Guide me** walks all of this.

## Tested with

`tests/test_project.py` runs on Neon (7 tests). The three scenarios from PLAN.md:

1. **Every store at its tier median:** five identical Tier 2 stores. No main driver is named and all are Keep.
   Passed.
2. **A 3-month-old store losing money but on the ramp curve:** banded Ramping, not Exit. Passed.
3. **Delivery cost +₹15 per order network-wide:** Exit stores rise (44 to 112) and median break-even rises in
   every tier. Passed.

Also tested: the data reproduces byte for byte, the sample stays within the public scale (940–1,040 orders per
store per day, ₹650–750 basket), and every query returns rows.

## How I used AI and how I checked it

Claude (an AI assistant) drafted the generator, SQL, clustering script, prototype and this write-up. I checked
the calibration by hand: 412 million orders ÷ 365 ÷ 1,143 stores is 988 orders per store per day, and the
sample gives 987. I wrote scenario tests that run the scorecard SQL on made-up stores in a rolled-back
transaction. One correction: the first version of the SQL divided by a fixed 84 days, so a one-week test store
with 800 orders a day came out at 67 and was banded Exit. Days now come from the number of weeks each store has
data for. I also checked every figure in this README against `app/data.json` and `model/*.json`.

## Decisions

- **Synthetic data, generic city names** ("Tier 2 city 05"), so no real city is implied to be losing money.
- **Contribution excludes marketing, tech and head office**, so it is a store-level view, not adjusted EBITDA.
- **Benchmark = median mature store (9+ months) in the same tier**, so a Tier 3 store is compared with Tier 3.
- **Four clusters, not three.** Silhouette is 0.32 at k=3 and 0.31 at k=4, but k=3 hides the costly-delivery
  stores inside the healthy group.
- **Fix means one driver closes the gap.** Stores needing two fixes are Exit; simpler to act on.
- **Font:** I could not read Swiggy's site CSS offline, so the page uses Plus Jakarta Sans, a free geometric
  sans close to the app's look. The accent is a darker Swiggy orange so white button text passes AA contrast.
- **Example stores in the customer view** are the worst non-Metro Fix store for each driver, picked by the page
  from the scorecard, so they change if the data changes.
- **No phone walk-through was needed** for a data project; the shopper's side of each fix is drawn from the
  model's own changes (items listed, open hours, ETA), and the ETA cost of pooled riders (+3 minutes) is an
  assumption.

## Limitations

- Synthetic data: real numbers will differ. Only the scale (orders per store per day, ₹700 basket, store and
  city counts) comes from public figures, and the basket is a third-party estimate.
- Margin per order is held fixed as orders change, which understates gains from density.
- Contribution leaves out marketing and corporate cost, and the move to an inventory-led model from mid-Q3 FY27
  will change margins.
- Exit costs (lost shoppers, lease exits, Swiggy One members who use food and Instamart) are not modelled.
- The cluster comparison rests on 14 and 19 held-out pilots.

## Reproduce

Needs a Postgres connection string in `.env` as `DATABASE_URL` (a free Neon database works).

```bash
pip install -r requirements.txt
python generate_dataset.py      # writes data/*.csv (fixed seed) and the store clusters
python helpers.py               # loads the CSVs into Postgres and runs every query in sql/queries.sql
python -m pytest -q
```

Optional: `python model/sensitivity.py` for the what-ifs, and
`python helpers.py --snapshot app/data.json && python report/charts.py` for the charts and Tableau extracts.
