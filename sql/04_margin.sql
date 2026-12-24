-- Order-level margin before store cost.
CREATE OR REPLACE VIEW order_margin AS
SELECT o.*, c.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee
       - r.rider_cost_per_order - c.packaging_cost_per_order AS margin_before_store
FROM orders_clean o
JOIN rider_cost r ON r.hour = o.hour_ist
CROSS JOIN cost_sheet c;

-- Store cost: every night-enabled store x every calendar night since launch.
CREATE OR REPLACE TABLE night_store_cost AS
SELECT s.city, s.store_id, d.night::DATE AS night, c.night_store_cost_per_store_per_night_inr AS store_cost
FROM stores s
CROSS JOIN range(DATE '2026-09-28',
                 (SELECT max(created_at_ist)::DATE + 1 FROM orders_clean), INTERVAL 1 DAY) d(night)
CROSS JOIN cost_sheet c
WHERE s.night_enabled;
