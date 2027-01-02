SELECT
    c.country,
    COUNT(DISTINCT f.customer_id) AS customers,
    COUNT(DISTINCT f.order_number) AS orders,
    ROUND(SUM(f.sales_amount), 2) AS revenue,
    ROUND(SUM(f.sales_amount) / COUNT(DISTINCT f.order_number), 2) AS avg_order_value
FROM fact_sales f
JOIN dim_customers c ON f.customer_id = c.customer_id
GROUP BY c.country
ORDER BY revenue DESC;