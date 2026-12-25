# Tableau dashboard spec: dark store scorecard

Aditya publishes this on Tableau Public from the extracts in this folder (written by `report/charts.py` from
the SQL results). Synthetic data.

## Data source
- `store_scorecard.csv`: one row per store (the main source).
- `tier_breakeven.csv`: one row per tier.
- `city_rollup.csv`: one row per city.
- `fix_by_cluster.csv`: one row per cluster and fix.
No joins needed; `city` links the scorecard to the city roll-up if you want a dashboard action.

## Sheets
1. **Stores, worst to best:** bar chart. Columns: `store_id` sorted by `contribution_month` ascending. Rows:
   `contribution_month`. Colour: `band` (Exit red, Fix amber, Ramping blue, Keep green). Filter: `city_tier`.
2. **Break-even by tier:** horizontal bars. Rows: `city_tier`. Columns: `median_orders_day` and
   `breakeven_orders_day` (dual bars, break-even dark, median grey). Label both.
3. **Scorecard table:** text table. Rows: `store_id`, `city`. Columns: `orders_day`, `breakeven_orders_day`,
   `aov`, `delivery_po`, `contribution_month`, `band`, `main_driver`, `suggested_fix`. Filters: `city_tier`,
   `band`.
4. **City call:** text table from `city_rollup.csv`. Rows: `city`. Columns: `stores`, `losing_stores`,
   `contribution_month`. Calculated field `Call` = IF ISNULL([from_profitable_stores]) THEN "Exit city" ELSE
   "Close or fix stores" END. Sort by `loss_rank`.
5. **Fix by cluster:** highlight table. Rows: `cluster_name`. Columns: `fix`. Colour and label: `gain_per_order`.

## Dashboard layout
- Top: one number, the sum of `contribution_month` where `decile` = 1 (₹1.21 crore lost a month in this
  sample), with the caption "lost by the bottom 10% of stores".
- Left two thirds: sheet 1 above sheet 3. Right third: sheet 2, then sheet 4, then sheet 5.
- Filters `city_tier` and `band` at the top, applied to sheets 1 and 3.

## Click steps
1. Connect to Text file, add the four CSVs as separate data sources.
2. Build sheets 1 to 5 as above; set band colours by editing the colour legend.
3. For the top number: new sheet, drag `contribution_month` to Text, filter `decile` = 1, format as currency
   (₹, no decimals).
4. New dashboard, 1200 × 800, tiled layout as above; add the two filters and set them to "Apply to selected
   worksheets" (sheets 1 and 3).
5. Publish to Tableau Public and paste the link below.

## Published link
Not published yet. Until then the README shows `report/stores.png` and `report/breakeven.png`.
