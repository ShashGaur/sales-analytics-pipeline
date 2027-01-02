
WITH snapshot AS (
    SELECT MAX(order_date) AS snapshot_date FROM fact_sales
),
base AS (
    SELECT
        customer_id,
        MAX(order_date) AS last_order,
        COUNT(DISTINCT order_number) AS frequency,
        SUM(sales_amount) AS monetary
    FROM fact_sales
    WHERE order_date IS NOT NULL
    GROUP BY customer_id
),
scored AS (
    SELECT
        b.customer_id,
        b.last_order,
        b.frequency,
        ROUND(b.monetary, 2) AS monetary,
        DATE_DIFF('day', b.last_order, s.snapshot_date) AS recency_days,
        NTILE(5) OVER (ORDER BY DATE_DIFF('day', b.last_order, s.snapshot_date) DESC) AS r_score,
        NTILE(5) OVER (ORDER BY b.frequency ASC) AS f_score,
        NTILE(5) OVER (ORDER BY b.monetary ASC) AS m_score
    FROM base b
    CROSS JOIN snapshot s
)
SELECT
    customer_id,
    last_order,
    frequency,
    monetary,
    recency_days,
    r_score,
    f_score,
    m_score,
    CASE
        WHEN r_score >= 4 AND f_score >= 4 THEN 'Champion'
        WHEN r_score >= 3 AND f_score >= 3 THEN 'Loyal'
        WHEN r_score <= 2 AND f_score >= 3 THEN 'At Risk'
        WHEN r_score <= 2 AND f_score <= 2 THEN 'Lost'
        ELSE 'Regular'
    END AS segment
FROM scored
ORDER BY monetary DESC;