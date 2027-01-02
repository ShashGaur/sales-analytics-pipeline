SELECT
    p.category,
    p.subcategory,
    COUNT(*) AS order_lines,
    SUM(f.quantity) AS units_sold,
    ROUND(SUM(f.sales_amount), 2) AS revenue,
    ROUND(AVG(f.unit_price), 2) AS avg_unit_price
FROM fact_sales f
JOIN dim_products p ON f.product_id = p.product_id
GROUP BY p.category, p.subcategory
ORDER BY revenue DESC;