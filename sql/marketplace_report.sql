-- Отчёт по площадкам за период. Денежные поля хранятся в копейках.
WITH revenue AS (
    SELECT s.id AS sale_id, s.marketplace,
           SUM(si.quantity * si.unit_price_kopecks) AS revenue
    FROM sales s
    JOIN sale_items si ON si.sale_id = s.id
    WHERE s.sale_date BETWEEN :date_from AND :date_to
    GROUP BY s.id, s.marketplace
),
costs AS (
    SELECT fa.sale_id, SUM(fa.quantity * fa.unit_cost_kopecks) AS cogs
    FROM fifo_allocations fa
    GROUP BY fa.sale_id
),
expense_totals AS (
    SELECT sale_id, SUM(amount_kopecks) AS expenses
    FROM expenses
    GROUP BY sale_id
)
SELECT r.marketplace,
       SUM(r.revenue) AS revenue_kopecks,
       SUM(COALESCE(c.cogs, 0)) AS cogs_kopecks,
       SUM(COALESCE(e.expenses, 0)) AS expenses_kopecks,
       SUM(r.revenue - COALESCE(c.cogs, 0) - COALESCE(e.expenses, 0)) AS profit_kopecks
FROM revenue r
LEFT JOIN costs c ON c.sale_id = r.sale_id
LEFT JOIN expense_totals e ON e.sale_id = r.sale_id
GROUP BY r.marketplace
ORDER BY profit_kopecks DESC;
