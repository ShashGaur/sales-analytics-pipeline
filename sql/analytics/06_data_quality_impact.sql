WITH total AS (
    SELECT SUM(sales_amount) AS total_revenue FROM fact_sales
)
SELECT
    dq_reason,
    data_quality_flag,
    dq_amount_mismatch,
    COUNT(*) AS rows,
    ROUND(SUM(f.sales_amount), 2) AS revenue,
    ROUND(SUM(f.sales_amount) * 100.0 / (SELECT total_revenue FROM total), 2) AS pct_revenue
FROM fact_sales f
GROUP BY dq_reason, data_quality_flag, dq_amount_mismatch
ORDER BY revenue DESC;