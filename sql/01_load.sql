-- Raw files, loaded without changes. orders is read as text so nothing is silently converted.
CREATE OR REPLACE TABLE raw_orders      AS SELECT * FROM read_csv('data/orders.csv', header=true, all_varchar=true);
CREATE OR REPLACE TABLE stores          AS SELECT * FROM read_csv('data/stores.csv', header=true);
CREATE OR REPLACE TABLE customers       AS SELECT * FROM read_csv('data/customers.csv', header=true);
CREATE OR REPLACE TABLE experiment      AS SELECT * FROM read_csv('data/experiment_assignment.csv', header=true);
CREATE OR REPLACE TABLE rider_cost      AS SELECT * FROM read_csv('data/cost_rider_by_hour.csv', header=true);
CREATE OR REPLACE TABLE cost_sheet      AS SELECT * FROM read_json('data/cost_sheet.json');
