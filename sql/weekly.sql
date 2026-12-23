-- Turns 1.47 million purchases into one row per product line per week.
--
-- Tables that exist before this runs:
--   purchases   what each household bought
--   products    one row per product
--   promotions  which products had a display or a spot in the weekly ad, by store and week

-- A product line is one maker's products of the same type and size, such as 12-packs of
-- cola. Flavors are sold at the same price and go on sale together, so they belong together.
CREATE TABLE lines AS
SELECT
    product_id,
    product_category AS category,
    manufacturer_id || ' | ' || product_type || ' | ' || package_size AS line
FROM products
WHERE package_size IS NOT NULL AND product_type IS NOT NULL;

-- Keep the 112 stores with promotion records, and full weeks only. Week 1 is cut short.
-- paid    what the shopper paid per unit, with the store's discounts taken off
-- regular the shelf price before those discounts
CREATE TABLE sales AS
SELECT
    lines.line,
    lines.category,
    p.product_id,
    p.store_id,
    p.week,
    p.quantity AS units,
    p.sales_value + p.coupon_match_disc AS paid,
    p.sales_value + p.coupon_match_disc + p.retail_disc AS regular
FROM purchases AS p
JOIN lines USING (product_id)
WHERE p.store_id IN (SELECT DISTINCT store_id FROM promotions)
  AND p.week BETWEEN 2 AND 53
  AND p.quantity > 0
  AND p.sales_value + p.coupon_match_disc > 0;

-- Each product's usual shelf price for the year.
CREATE TABLE usual_prices AS
SELECT product_id, MEDIAN(regular / units) AS usual_price
FROM sales
GROUP BY product_id;

-- price: what people paid, divided by the usual price. 0.80 means 20% off.
-- It is worked out per store first and then averaged, so that stores with a deal do not
-- count for more just because the deal made them sell more.
CREATE TABLE line_weeks AS
WITH by_store AS (
    SELECT line, category, store_id, week,
           SUM(units) AS units,
           SUM(paid) / SUM(units * usual_price) AS price
    FROM sales
    JOIN usual_prices USING (product_id)
    GROUP BY line, category, store_id, week
)
SELECT line, category, week, SUM(units) AS units, AVG(price) AS price
FROM by_store
GROUP BY line, category, week;

-- Only lines sold in almost every week, with enough sales to measure.
CREATE TABLE steady_lines AS
SELECT line, category, COUNT(*) AS weeks_sold, SUM(units) AS total_units
FROM line_weeks
GROUP BY line, category
HAVING COUNT(*) >= 50 AND SUM(units) >= 400;

-- Only categories with at least 8 such lines from at least 3 makers, so one odd product or
-- one brand cannot decide the answer. Drink mixes drop out here: its 9 lines were a single
-- brand's packets in slightly different sizes, and they all went on sale together.
-- Alcohol and cigarettes are left out because their prices almost never change.
CREATE TABLE big_categories AS
SELECT category
FROM steady_lines
WHERE category NOT IN ('BEERS/ALES', 'CIGARETTES', 'DOMESTIC WINE')
GROUP BY category
HAVING COUNT(*) >= 8 AND COUNT(DISTINCT SPLIT_PART(line, ' | ', 1)) >= 3;

-- display and ad: the share of stores and flavors that had one that week, from 0 to 1.
-- They come from store records, not purchases, so selling more does not raise them.
CREATE TABLE support AS
WITH line_products AS (
    SELECT DISTINCT line, product_id FROM sales WHERE line IN (SELECT line FROM steady_lines)
),
line_sizes AS (
    SELECT line, COUNT(*) AS products FROM line_products GROUP BY line
),
one_each AS (
    SELECT product_id, store_id, week,
           MAX(CASE WHEN display <> '0' THEN 1 ELSE 0 END) AS display,
           MAX(CASE WHEN ad <> '0' THEN 1 ELSE 0 END) AS ad
    FROM promotions
    GROUP BY product_id, store_id, week
)
SELECT
    line_products.line,
    one_each.week,
    SUM(one_each.display) / (MAX(line_sizes.products) * (SELECT COUNT(DISTINCT store_id) FROM promotions)) AS display,
    SUM(one_each.ad) / (MAX(line_sizes.products) * (SELECT COUNT(DISTINCT store_id) FROM promotions)) AS ad
FROM one_each
JOIN line_products USING (product_id)
JOIN line_sizes USING (line)
GROUP BY line_products.line, one_each.week;

-- baskets: how busy the stores were that week.
CREATE TABLE store_traffic AS
SELECT week, COUNT(DISTINCT basket_id) AS baskets
FROM purchases
WHERE store_id IN (SELECT DISTINCT store_id FROM promotions)
GROUP BY week;

CREATE TABLE weekly AS
SELECT
    line_weeks.category,
    line_weeks.line,
    line_weeks.week,
    CAST(line_weeks.units AS INTEGER) AS units,
    ROUND(line_weeks.price, 4) AS price,
    ROUND(COALESCE(support.display, 0), 4) AS display,
    ROUND(COALESCE(support.ad, 0), 4) AS ad,
    store_traffic.baskets
FROM line_weeks
JOIN store_traffic USING (week)
LEFT JOIN support ON support.line = line_weeks.line AND support.week = line_weeks.week
WHERE line_weeks.line IN (SELECT line FROM steady_lines)
  AND line_weeks.category IN (SELECT category FROM big_categories)
ORDER BY 1, 2, 3;
