import mysql.connector

conn = mysql.connector.connect(
    host='localhost', port=3306,
    user='root', password='R@m@201602', database='dummy'
)
cursor = conn.cursor()

query = """
SELECT 
    p.product_id,
    p.product_name,
    SUM(oi.quantity) AS total_units_sold,
    SUM(oi.quantity * oi.unit_price) AS total_revenue,
    COUNT(DISTINCT oi.order_id) AS num_orders
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
JOIN orders o ON oi.order_id = o.order_id
GROUP BY p.product_id, p.product_name
ORDER BY total_revenue DESC
LIMIT 10
"""

cursor.execute(query)
rows = cursor.fetchall()

print(f"{'Rank':<5} {'Product':<30} {'Units':<8} {'Orders':<8} {'Revenue':>14}")
print('-' * 70)
for i, r in enumerate(rows, 1):
    print(f"{i:<5} {str(r[1]):<30} {r[2]:<8} {r[4]:<8} Rs. {r[3]:>9,.2f}")

cursor.close()
conn.close()
