SELECT
    DATE_TRUNC('month', order_date) AS order_month,
    COUNT(*) AS order_lines,
    COUNT(DISTINCT order_number) AS orders,
    SUM(quantity) AS units_sold,
    ROUND(SUM(sales_amount), 2) AS revenue
FROM fact_sales
WHERE order_date IS NOT NULL
GROUP BY 1
ORDER BY 1;