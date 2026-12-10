-- Supply Chain & Inventory Analysis SQL examples
-- Adjust table name if your SQL database uses a different name.

-- 1. Overall KPIs
SELECT
    SUM(Units_Sold) AS total_units_sold,
    SUM(Revenue) AS total_revenue,
    SUM(Total_Profit) AS total_profit,
    AVG(Shipping_Time_Days) AS average_shipping_days
FROM supply_chain_inventory;

-- 2. Inventory risk
SELECT Product_Name, Category, Supplier_Name, Warehouse_Location,
       Stock_Quantity, Reorder_Level, Inventory_Status
FROM supply_chain_inventory
WHERE Inventory_Status IN ('Out of Stock', 'Understock')
ORDER BY Stock_Quantity ASC;

-- 3. Supplier delivery performance
SELECT Supplier_Name,
       COUNT(*) AS total_orders,
       SUM(CASE WHEN Delivary_Status = 'Delayed' THEN 1 ELSE 0 END) AS delayed_orders,
       100.0 * SUM(CASE WHEN Delivary_Status = 'Delayed' THEN 1 ELSE 0 END) / COUNT(*) AS delay_rate_pct,
       AVG(Shipping_Time_Days) AS avg_shipping_days
FROM supply_chain_inventory
GROUP BY Supplier_Name
ORDER BY delay_rate_pct DESC;

-- 4. Product profitability
SELECT Product_Name, SUM(Units_Sold) AS units_sold,
       SUM(Revenue) AS revenue, SUM(Total_Profit) AS total_profit
FROM supply_chain_inventory
GROUP BY Product_Name
ORDER BY total_profit DESC;

-- 5. Monthly demand
SELECT DATE_TRUNC('month', Order_Date) AS order_month,
       SUM(Units_Sold) AS units_sold
FROM supply_chain_inventory
GROUP BY DATE_TRUNC('month', Order_Date)
ORDER BY order_month;
