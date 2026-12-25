-- Every query starts with "-- name: <query_name>". helpers.py runs them by name.
-- Postgres (Neon). helpers.py sets the search_path to this project's schema, so use bare table names.
-- Contribution = net revenue - delivery cost - other variable cost (packing, payment, discounts) - fixed cost.
-- A month is 30 days; days = 7 x the weeks a store has data for. Synthetic data, assumptions in generate_dataset.py.

-- name: weekly_store_pnl
-- One row per store and week, with the week-on-week change in orders and a running contribution total.
WITH wk AS (
  SELECT w.store_id, s.city_tier, w.week_start::date AS week_start, w.orders,
         w.net_revenue - w.delivery_cost - w.other_cost - s.fixed_cost_month * 7.0 / 30 AS contribution
  FROM store_weeks w JOIN stores s USING (store_id)
)
SELECT store_id, city_tier, week_start, orders,
       orders - LAG(orders) OVER (PARTITION BY store_id ORDER BY week_start) AS orders_change,
       ROUND(contribution) AS contribution,
       ROUND(SUM(contribution) OVER (PARTITION BY store_id ORDER BY week_start)) AS running_contribution
FROM wk
ORDER BY store_id, week_start;

-- name: ramp_curve
-- Cohorts by store age: how much of a mature store's daily orders a young store reaches (all tiers pooled).
WITH per_store AS (
  SELECT s.store_id, s.city_tier, s.age_months, SUM(w.orders) / (7.0 * COUNT(*)) AS orders_day
  FROM stores s JOIN store_weeks w USING (store_id)
  GROUP BY s.store_id, s.city_tier, s.age_months
), mature AS (
  SELECT city_tier, PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY orders_day) AS mature_orders_day
  FROM per_store WHERE age_months >= 9 GROUP BY city_tier
)
-- Same 3-month bands as the scorecard uses to age-adjust young stores.
SELECT CASE LEAST(age_months / 3, 3) WHEN 0 THEN 'Under 3 months' WHEN 1 THEN '3-5 months'
            WHEN 2 THEN '6-8 months' ELSE '9 months or more' END AS age_band,
       MIN(age_months) AS from_month,
       COUNT(*) AS stores,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY orders_day / mature_orders_day)::numeric, 2) AS ramp_index
FROM per_store JOIN mature USING (city_tier)
GROUP BY 1
ORDER BY from_month;

-- name: store_scorecard
-- One row per store: the economics, the band (Keep, Ramping, Fix, Exit) and the main driver behind a loss.
WITH per_store AS (
  SELECT store_id, SUM(orders) / (7.0 * COUNT(*)) AS orders_day, SUM(gov)::numeric / SUM(orders) AS aov,
         SUM(net_revenue)::numeric / SUM(orders) AS rev_po, SUM(delivery_cost)::numeric / SUM(orders) AS delivery_po,
         SUM(other_cost)::numeric / SUM(orders) AS other_po
  FROM store_weeks GROUP BY store_id
), s AS (
  SELECT st.*, p.orders_day, p.aov, p.rev_po, p.delivery_po, p.other_po,
         p.rev_po - p.delivery_po - p.other_po AS margin_po
  FROM stores st JOIN per_store p USING (store_id)
), tier AS (  -- the benchmark: the median mature store (9+ months) in the same city tier
  SELECT city_tier,
         PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY orders_day) AS med_orders_day,
         PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY aov) AS med_aov,
         PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY delivery_po) AS med_delivery_po,
         PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY skus_listed) AS med_skus
  FROM s WHERE age_months >= 9 GROUP BY city_tier
), age_band AS (  -- the ramp curve, measured: young stores' orders as a share of their tier's mature median
  SELECT LEAST(s.age_months / 3, 3) AS band,
         PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY s.orders_day / t.med_orders_day) AS ramp_index
  FROM s JOIN tier t USING (city_tier) GROUP BY 1
), ramp AS (
  SELECT s.store_id, CASE WHEN s.age_months >= 9 THEN 1 ELSE LEAST(a.ramp_index, 1) END AS ramp_factor
  FROM s JOIN age_band a ON a.band = LEAST(s.age_months / 3, 3)
), calc AS (
  SELECT s.*, t.med_orders_day, t.med_aov, t.med_delivery_po, t.med_skus, r.ramp_factor,
         s.orders_day * 30 * s.margin_po - s.fixed_cost_month AS contribution_month,
         s.orders_day / r.ramp_factor * 30 * s.margin_po - s.fixed_cost_month AS mature_contribution_month,
         CASE WHEN s.margin_po > 0 THEN s.fixed_cost_month / (30 * s.margin_po) END AS breakeven_orders_day,
         -- Rupees a month gained if one driver moved to the tier median (0 when already at or past it).
         -- 0.14 = take rate 17% minus platform-funded discounts 3%: what each extra rupee of basket adds.
         GREATEST(t.med_orders_day - s.orders_day, 0) * 30 * GREATEST(s.margin_po, 0) AS gain_density,
         s.orders_day * 30 * GREATEST(t.med_aov - s.aov, 0) * 0.14 AS gain_basket,
         s.orders_day * 30 * GREATEST(s.delivery_po - t.med_delivery_po, 0) AS gain_delivery
  FROM s JOIN tier t USING (city_tier) JOIN ramp r USING (store_id)
), banded AS (
  SELECT c.*,
         CASE WHEN contribution_month >= 0 THEN 'Keep'
              WHEN age_months < 9 AND mature_contribution_month >= 0 THEN 'Ramping'
              WHEN contribution_month + GREATEST(gain_density, gain_basket, gain_delivery) >= 0 THEN 'Fix'
              ELSE 'Exit' END AS band,
         CASE WHEN GREATEST(gain_density, gain_basket, gain_delivery) = 0 THEN 'None'
              WHEN gain_density >= GREATEST(gain_basket, gain_delivery) THEN 'Low density'
              WHEN gain_basket >= gain_delivery THEN 'Small baskets'
              ELSE 'High delivery cost' END AS main_driver
  FROM calc c
)
SELECT b.store_id, b.city, b.city_tier, b.age_months, b.skus_listed, b.open_hours, b.eta_min,
       ROUND(b.orders_day::numeric, 0) AS orders_day, ROUND(b.aov, 0) AS aov,
       ROUND(b.rev_po, 1) AS rev_po, ROUND(b.delivery_po, 1) AS delivery_po, ROUND(b.other_po, 1) AS other_po,
       ROUND(b.margin_po, 1) AS margin_po, b.fixed_cost_month, ROUND(b.ramp_factor::numeric, 2) AS ramp_factor,
       ROUND(b.contribution_month) AS contribution_month,
       ROUND(b.mature_contribution_month) AS mature_contribution_month,
       ROUND(b.breakeven_orders_day::numeric, 0) AS breakeven_orders_day,
       ROUND(b.med_orders_day::numeric, 0) AS tier_orders_day, ROUND(b.med_aov::numeric, 0) AS tier_aov,
       ROUND(b.med_delivery_po::numeric, 1) AS tier_delivery_po, ROUND(b.med_skus::numeric) AS tier_skus,
       ROUND(b.gain_density::numeric) AS gain_density, ROUND(b.gain_basket::numeric) AS gain_basket,
       ROUND(b.gain_delivery::numeric) AS gain_delivery,
       b.band, b.main_driver, c.cluster_name, c.suggested_fix,
       RANK() OVER (ORDER BY b.contribution_month) AS loss_rank,
       NTILE(10) OVER (ORDER BY b.contribution_month) AS decile
FROM banded b JOIN store_clusters c USING (store_id)
ORDER BY b.contribution_month;

-- name: tier_breakeven
-- What a typical store in each tier needs: average fixed cost over the order-weighted margin per order.
WITH per_store AS (
  SELECT w.store_id, s.city_tier, s.fixed_cost_month, SUM(w.orders) / (7.0 * COUNT(*)) AS orders_day,
         SUM(w.net_revenue - w.delivery_cost - w.other_cost)::numeric / SUM(w.orders) AS margin_po
  FROM store_weeks w JOIN stores s USING (store_id)
  GROUP BY w.store_id, s.city_tier, s.fixed_cost_month
)
SELECT city_tier, COUNT(*) AS stores,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY orders_day)::numeric) AS median_orders_day,
       ROUND(SUM(orders_day * margin_po) / SUM(orders_day), 1) AS margin_po,
       ROUND(AVG(fixed_cost_month)) AS avg_fixed_cost_month,
       ROUND(AVG(fixed_cost_month) / (30 * SUM(orders_day * margin_po) / SUM(orders_day))) AS breakeven_orders_day,
       ROUND(100.0 * AVG((orders_day * 30 * margin_po < fixed_cost_month)::int), 1) AS pct_below_breakeven
FROM per_store
GROUP BY city_tier
ORDER BY breakeven_orders_day;

-- name: bottom_decile
-- The 10% of stores with the lowest contribution: how much they lose a month, and where they are.
WITH ranked AS (
  SELECT w.store_id, s.city_tier,
         SUM(w.net_revenue - w.delivery_cost - w.other_cost) * 30.0 / (7 * COUNT(*)) - s.fixed_cost_month AS contribution_month,
         NTILE(10) OVER (ORDER BY SUM(w.net_revenue - w.delivery_cost - w.other_cost) * 30.0 / (7 * COUNT(*)) - s.fixed_cost_month) AS decile
  FROM store_weeks w JOIN stores s USING (store_id)
  GROUP BY w.store_id, s.city_tier, s.fixed_cost_month
)
SELECT COUNT(*) AS stores,
       ROUND(SUM(contribution_month)) AS contribution_month,
       ROUND(100.0 * SUM(contribution_month) / (SELECT SUM(contribution_month) FROM ranked WHERE contribution_month < 0), 1) AS pct_of_all_losses,
       COUNT(*) FILTER (WHERE city_tier = 'Metro') AS metro,
       COUNT(*) FILTER (WHERE city_tier = 'Tier 2') AS tier_2,
       COUNT(*) FILTER (WHERE city_tier = 'Tier 3') AS tier_3
FROM ranked
WHERE decile = 1;

-- name: city_rollup
-- Exit a whole city, or close its weakest stores? Store bands and contribution per city.
WITH per_store AS (
  SELECT w.store_id, s.city, s.city_tier,
         SUM(w.net_revenue - w.delivery_cost - w.other_cost) * 30.0 / (7 * COUNT(*)) - s.fixed_cost_month AS contribution_month
  FROM store_weeks w JOIN stores s USING (store_id)
  GROUP BY w.store_id, s.city, s.city_tier, s.fixed_cost_month
)
SELECT city, city_tier, COUNT(*) AS stores,
       COUNT(*) FILTER (WHERE contribution_month < 0) AS losing_stores,
       ROUND(SUM(contribution_month)) AS contribution_month,
       ROUND(SUM(contribution_month) FILTER (WHERE contribution_month >= 0)) AS from_profitable_stores,
       RANK() OVER (ORDER BY SUM(contribution_month)) AS loss_rank
FROM per_store
GROUP BY city, city_tier
ORDER BY contribution_month;

-- name: fix_by_cluster
-- Past pilots: the average gain per order of each fix, for each demand-pattern cluster (model/cluster.py).
SELECT c.cluster_name, t.fix, COUNT(*) AS pilots,
       ROUND(AVG(t.contrib_per_order_after - t.contrib_per_order_before)::numeric, 1) AS gain_per_order,
       RANK() OVER (PARTITION BY c.cluster_name ORDER BY AVG(t.contrib_per_order_after - t.contrib_per_order_before) DESC) AS fix_rank
FROM fix_trials t JOIN store_clusters c USING (store_id)
GROUP BY c.cluster_name, t.fix
ORDER BY c.cluster_name, fix_rank;
