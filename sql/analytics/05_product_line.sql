SELECT
    p.product_line,
    COUNT(DISTINCT p.product_id) AS products_sold,
    COUNT(*) AS order_lines,
    SUM(f.quantity) AS units_sold,
    ROUND(SUM(f.sales_amount), 2) AS revenue
FROM fact_sales f
JOIN dim_products p ON f.product_id = p.product_id
GROUP BY p.product_line
ORDER BY revenue DESC;