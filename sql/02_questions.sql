-- The 12 business questions. DuckDB. Run AFTER sql/01_clean_and_margin.sql in the same session
-- (needs tables: raw_orders, orders_clean, orders_econ, exp, stores).
-- Night = 00:00-03:59 IST (hr < 4). Since launch = dt >= 2026-09-28.

-- Q1 Delivered orders after cleaning (all 16 weeks)
SELECT count(*) AS q1_delivered_orders FROM orders_clean;

-- Q2 Net GMV (GMV - refunds) by city since launch, ranked
SELECT rank() OVER (ORDER BY sum(gmv - refund_amt) DESC) AS rnk, city_c AS city, round(sum(gmv - refund_amt),0) AS net_gmv
FROM orders_clean WHERE dt >= DATE '2026-09-28' GROUP BY city_c ORDER BY rnk;

-- Q3 Share of orders since launch that are night orders
SELECT round(100.0*avg((hr<4)::INT),2) AS q3_night_share_pct FROM orders_clean WHERE dt >= DATE '2026-09-28';

-- Q4 AOV (GMV per order) night vs day since launch
SELECT CASE WHEN hr<4 THEN 'night' ELSE 'day' END AS part, round(avg(gmv),2) AS aov_gmv, round(avg(gmv - refund_amt),2) AS aov_net_of_refunds
FROM orders_clean WHERE dt >= DATE '2026-09-28' GROUP BY 1 ORDER BY 1;

-- Q5 On-time % (delivered_minutes <= promised_minutes) night vs day since launch
SELECT CASE WHEN hr<4 THEN 'night' ELSE 'day' END AS part, round(100.0*avg((delivered_minutes <= promised_minutes)::INT),2) AS on_time_pct
FROM orders_clean WHERE dt >= DATE '2026-09-28' GROUP BY 1 ORDER BY 1;

-- Q6 Contribution margin per order, night vs day since launch.
-- Night store cost = 2300 x 16 night stores x 56 nights, charged in full (store-nights with no orders included).
WITH nights AS (SELECT count(*) AS n FROM generate_series(DATE '2026-09-28', (SELECT max(dt) FROM orders_clean), INTERVAL 1 DAY)),
     st AS (SELECT count(*) AS s FROM stores WHERE night_enabled),
     base AS (SELECT is_night, count(*) AS orders, sum(net_revenue - rider_cost - packaging) AS contrib_before_store
              FROM orders_econ WHERE dt >= DATE '2026-09-28' GROUP BY is_night)
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS part, orders,
       round((contrib_before_store - CASE WHEN is_night THEN 2300.0*(SELECT n FROM nights)*(SELECT s FROM st) ELSE 0 END)/orders,2) AS cm_per_order
FROM base ORDER BY 1;

-- Q7 City with the most negative contribution margin per night order (store cost allocated per store-night, no empty store-nights)
SELECT city, count(*) AS night_orders, round(avg(net_revenue - rider_cost - packaging - store_cost),2) AS cm_per_night_order
FROM orders_econ WHERE is_night AND dt >= DATE '2026-09-28' GROUP BY city ORDER BY cm_per_night_order;

-- Q8 Night repeat rate: % of customers with a night order since launch who placed >= 2
SELECT round(100.0*avg((n>=2)::INT),2) AS q8_night_repeat_pct, count(*) AS night_customers
FROM (SELECT customer_id, count(*) n FROM orders_clean WHERE hr<4 AND dt >= DATE '2026-09-28' GROUP BY 1);

-- Q9 Refund rate = refunded GMV / GMV, night vs day since launch
SELECT CASE WHEN hr<4 THEN 'night' ELSE 'day' END AS part, round(100.0*sum(refund_amt)/sum(gmv),2) AS refund_rate_pct
FROM orders_clean WHERE dt >= DATE '2026-09-28' GROUP BY 1 ORDER BY 1;

-- Q10 Duplicate order rows removed (raw rows minus distinct order_id)
SELECT count(*) - count(DISTINCT order_id) AS q10_duplicate_rows_removed FROM raw_orders;

-- Q11 Raw rows with UTC timestamps (suffix Z / legacy_pos)
SELECT count(*) AS q11_utc_rows FROM raw_orders WHERE created_at LIKE '%Z';

-- Q12 Night orders per assigned user since launch, free delivery vs control, and % lift
WITH u AS (SELECT experiment_group, count(*) AS users FROM exp GROUP BY 1),
     o AS (SELECT e.experiment_group, count(*) AS night_orders FROM orders_clean c JOIN exp e USING (customer_id)
           WHERE c.hr<4 AND c.dt >= DATE '2026-09-28' GROUP BY 1)
SELECT u.experiment_group, u.users, o.night_orders, round(o.night_orders*1.0/u.users,4) AS orders_per_user FROM u JOIN o USING (experiment_group);
