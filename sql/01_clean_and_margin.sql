-- DuckDB. Run: duckdb < sql/01_clean_and_margin.sql   (expects raw CSVs in ./raw)
CREATE OR REPLACE TABLE raw_orders AS SELECT * FROM read_csv('raw/orders.csv', header=true, types={'created_at':'VARCHAR','promo_code':'VARCHAR'});

-- 1-5. clean: city map, UTC->IST, drop tests, dedupe, fold refunds
CREATE OR REPLACE TABLE o_typed AS
SELECT *,
  CASE lower(trim(city)) WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
       WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
       WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
       WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' END AS city_c,
  CASE WHEN source_system='legacy_pos'
       THEN CAST(replace(replace(created_at,'T',' '),'Z','') AS TIMESTAMP) + INTERVAL 330 MINUTE
       ELSE CAST(created_at AS TIMESTAMP) END AS created_ist
FROM raw_orders
WHERE NOT is_test AND customer_id NOT LIKE 'C_TEST%' AND order_id NOT LIKE 'T%';

CREATE OR REPLACE TABLE o_dedup AS   -- one row per order_id, prefer app
SELECT * EXCLUDE rn FROM (SELECT *, row_number() OVER (PARTITION BY order_id ORDER BY source_system) rn FROM o_typed) WHERE rn=1;

CREATE OR REPLACE TABLE refunds AS
SELECT replace(order_id,'-R','') AS base_id, -sum(gmv) AS refund_amt FROM o_dedup WHERE order_id LIKE '%-R' GROUP BY 1;

CREATE OR REPLACE TABLE orders_clean AS
SELECT o.*, coalesce(r.refund_amt,0) AS refund_amt, extract(hour FROM created_ist) AS hr, CAST(created_ist AS DATE) AS dt
FROM o_dedup o LEFT JOIN refunds r ON o.order_id=r.base_id
WHERE o.order_id NOT LIKE '%-R' AND o.status <> 'CANCELLED';

-- 6. margin build-up (cost_sheet.json: 22% goods margin, Rs7 packaging, Rs2300/store/night, rider cost by hour)
CREATE OR REPLACE TABLE rider AS SELECT * FROM read_csv_auto('raw/cost_rider_by_hour.csv');
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv_auto('raw/stores.csv');
CREATE OR REPLACE TABLE exp AS SELECT * FROM read_csv_auto('raw/experiment_assignment.csv');

CREATE OR REPLACE TABLE store_night_orders AS
SELECT store_id, dt, count(*) n FROM orders_clean WHERE hr<4 GROUP BY 1,2;

CREATE OR REPLACE TABLE orders_econ AS
SELECT c.order_id, c.customer_id, c.store_id, c.city_c AS city, c.dt, c.hr, (c.hr<4) AS is_night, e.experiment_group,
  CASE WHEN hr<4 THEN 'Night (00-04)' WHEN hr<7 THEN 'Early (04-07)' WHEN hr<12 THEN 'Morning (07-12)'
       WHEN hr<18 THEN 'Afternoon (12-18)' WHEN hr<22 THEN 'Evening (18-22)' ELSE 'Late (22-24)' END AS band,
  c.gmv - c.refund_amt AS net_gmv, c.discount, c.delivery_fee,
  0.22*((c.gmv - c.refund_amt) - c.discount) + c.delivery_fee AS net_revenue,
  r.rider_cost_per_order AS rider_cost, 7.0 AS packaging,
  CASE WHEN c.hr<4 THEN 2300.0/s.n ELSE 0 END AS store_cost
FROM orders_clean c
JOIN rider r ON r.hour=c.hr
JOIN exp e USING (customer_id)
LEFT JOIN store_night_orders s ON s.store_id=c.store_id AND s.dt=c.dt;

-- M2: contribution margin per order by hour band x city (post-launch window)
SELECT band, city, count(*) orders, round(avg(net_gmv),1) aov, round(avg(net_revenue),1) net_rev, round(avg(rider_cost),1) rider,
       round(avg(packaging),1) pack, round(avg(store_cost),1) store,
       round(avg(net_revenue-rider_cost-packaging-store_cost),1) cm_per_order
FROM orders_econ WHERE dt>=DATE '2026-09-28' GROUP BY ALL ORDER BY band, city;

-- M4: experiment (night orders), per assigned customer
WITH n AS (SELECT customer_id, count(*) n_orders, sum(net_revenue-rider_cost-packaging-store_cost) cm FROM orders_econ WHERE is_night GROUP BY 1)
SELECT e.experiment_group, count(*) customers, avg((n.n_orders IS NOT NULL)::INT) conversion,
       avg(coalesce(n.n_orders,0)) orders_per_customer, avg(coalesce(n.cm,0)) cm_per_customer
FROM exp e LEFT JOIN n USING (customer_id) GROUP BY 1;
