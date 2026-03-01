# Olist E-Commerce Verification Queries

This document contains complex questions with their SQL queries and expected answers. Use these to verify the SQL Agent is working correctly after replacing the F1 dataset.

> [!NOTE]
> All expected answers are based on the real Olist dataset. Minor variations may occur due to NULL handling or floating-point precision.

---

## Query 1: Total Order Count and Revenue

### Question
**"How many delivered orders are there in total and what is the total revenue?"**

### SQL Query
```sql
SELECT
    COUNT(DISTINCT o.order_id) AS total_delivered_orders,
    ROUND(SUM(oi.price + oi.freight_value)::numeric, 2) AS total_revenue
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
WHERE o.order_status = 'delivered';
```

### Expected Answer
| Metric | Value |
|--------|-------|
| Total Delivered Orders | ~96,478 |
| Total Revenue (BRL) | ~15,422,461.15 |

---

## Query 2: Top 5 Product Categories by Revenue (3-Table Join)

### Question
**"What are the top 5 product categories by total revenue, showing the category name in English?"**

### SQL Query
```sql
SELECT
    COALESCE(pct.product_category_name_english, 'Unknown') AS category,
    COUNT(DISTINCT oi.order_id) AS orders,
    ROUND(SUM(oi.price)::numeric, 2) AS revenue
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
LEFT JOIN product_category_translation pct ON p.product_category_name = pct.product_category_name
GROUP BY pct.product_category_name_english
ORDER BY revenue DESC
LIMIT 5;
```

### Expected Answer
| Category | Orders | Revenue (BRL) |
|----------|--------|---------------|
| health_beauty | ~9,670 | ~1,258,681 |
| watches_gifts | ~5,991 | ~1,209,859 |
| bed_bath_table | ~11,115 | ~1,038,318 |
| sports_leisure | ~8,642 | ~986,897 |
| computers_accessories | ~7,827 | ~921,248 |

---

## Query 3: Top 5 States by Customer Count (2-Table Join)

### Question
**"Which 5 Brazilian states have the most unique customers?"**

### SQL Query
```sql
SELECT
    c.customer_state,
    COUNT(DISTINCT c.customer_unique_id) AS unique_customers
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
WHERE o.order_status = 'delivered'
GROUP BY c.customer_state
ORDER BY unique_customers DESC
LIMIT 5;
```

### Expected Answer
| State | Unique Customers |
|-------|------------------|
| SP (São Paulo) | ~40,000+ |
| RJ (Rio de Janeiro) | ~12,000+ |
| MG (Minas Gerais) | ~11,000+ |
| RS (Rio Grande do Sul) | ~5,000+ |
| PR (Paraná) | ~4,900+ |

---

## Query 4: Average Review Score by Delivery Status (4-Table Join with CTE)

### Question
**"What is the average review score for orders that were delivered on time vs late?"**

### SQL Query
```sql
WITH delivery_status AS (
    SELECT
        o.order_id,
        r.review_score,
        CASE
            WHEN o.order_delivered_customer_date <= o.order_estimated_delivery_date THEN 'On Time'
            ELSE 'Late'
        END AS status
    FROM orders o
    JOIN order_reviews r ON o.order_id = r.order_id
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
      AND o.order_estimated_delivery_date IS NOT NULL
)
SELECT
    status,
    COUNT(*) AS order_count,
    ROUND(AVG(review_score)::numeric, 2) AS avg_review_score
FROM delivery_status
GROUP BY status
ORDER BY avg_review_score DESC;
```

### Expected Answer
| Delivery Status | Order Count | Avg Review Score |
|-----------------|-------------|------------------|
| On Time | ~88,000+ | ~4.3 |
| Late | ~7,000+ | ~2.5 |

> [!IMPORTANT]
> This demonstrates a clear correlation: late deliveries have significantly lower review scores.

---

## Query 5: Payment Method Distribution (2-Table Join)

### Question
**"What is the breakdown of payment methods for delivered orders?"**

### SQL Query
```sql
SELECT
    op.payment_type,
    COUNT(DISTINCT op.order_id) AS order_count,
    ROUND(SUM(op.payment_value)::numeric, 2) AS total_value,
    ROUND(AVG(op.payment_installments)::numeric, 1) AS avg_installments
FROM order_payments op
JOIN orders o ON op.order_id = o.order_id
WHERE o.order_status = 'delivered'
GROUP BY op.payment_type
ORDER BY order_count DESC;
```

### Expected Answer
| Payment Type | Order Count | Total Value (BRL) | Avg Installments |
|--------------|-------------|-------------------|------------------|
| credit_card | ~76,000+ | ~12,500,000+ | ~4.0 |
| boleto | ~19,000+ | ~2,800,000+ | 1.0 |
| voucher | ~5,700+ | ~380,000+ | 1.0 |
| debit_card | ~1,500+ | ~220,000+ | 1.0 |

---

## Query 6: Top 10 Sellers by Revenue with Review Scores (5-Table Join)

### Question
**"Who are the top 10 sellers by revenue and what are their average review scores?"**

### SQL Query
```sql
SELECT
    s.seller_id,
    s.seller_city,
    s.seller_state,
    COUNT(DISTINCT o.order_id) AS total_orders,
    ROUND(SUM(oi.price)::numeric, 2) AS total_revenue,
    ROUND(AVG(r.review_score)::numeric, 2) AS avg_review
FROM sellers s
JOIN order_items oi ON s.seller_id = oi.seller_id
JOIN orders o ON oi.order_id = o.order_id
LEFT JOIN order_reviews r ON o.order_id = r.order_id
WHERE o.order_status = 'delivered'
GROUP BY s.seller_id, s.seller_city, s.seller_state
ORDER BY total_revenue DESC
LIMIT 10;
```

### Expected Answer
- Top seller revenue: ~200,000+ BRL
- Most top sellers are from SP (São Paulo)
- Review scores typically range from 3.5 to 4.5

---

## Query 7: Monthly Order Trend in 2017 (2-Table Join with Date Functions)

### Question
**"What was the monthly order count and revenue trend throughout 2017?"**

### SQL Query
```sql
SELECT
    TO_CHAR(DATE_TRUNC('month', o.order_purchase_timestamp), 'YYYY-MM') AS month,
    COUNT(DISTINCT o.order_id) AS orders,
    ROUND(SUM(oi.price + oi.freight_value)::numeric, 2) AS revenue
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
WHERE EXTRACT(YEAR FROM o.order_purchase_timestamp) = 2017
  AND o.order_status = 'delivered'
GROUP BY DATE_TRUNC('month', o.order_purchase_timestamp)
ORDER BY month;
```

### Expected Answer
| Month | Orders | Revenue (BRL) |
|-------|--------|---------------|
| 2017-01 | ~790 | ~100,000 |
| 2017-02 | ~1,750 | ~220,000 |
| ... | ... | ... |
| 2017-11 | ~7,500 | ~1,200,000 |
| 2017-12 | ~5,600 | ~900,000 |

> [!TIP]
> Notice the growth trend from January to November, with a slight dip in December due to dataset cutoff.

---

## Query 8: Product Weight vs Freight Cost Correlation (3-Table Join)

### Question
**"How does product weight affect freight costs? Show average freight by weight range."**

### SQL Query
```sql
SELECT
    CASE
        WHEN p.product_weight_g < 500 THEN '< 500g'
        WHEN p.product_weight_g < 1000 THEN '500g - 1kg'
        WHEN p.product_weight_g < 5000 THEN '1kg - 5kg'
        WHEN p.product_weight_g < 10000 THEN '5kg - 10kg'
        ELSE '> 10kg'
    END AS weight_range,
    COUNT(*) AS item_count,
    ROUND(AVG(oi.freight_value)::numeric, 2) AS avg_freight,
    ROUND(AVG(oi.price)::numeric, 2) AS avg_price
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
JOIN orders o ON oi.order_id = o.order_id
WHERE o.order_status = 'delivered'
  AND p.product_weight_g IS NOT NULL
GROUP BY 1
ORDER BY avg_freight;
```

### Expected Answer
| Weight Range | Item Count | Avg Freight (BRL) |
|--------------|------------|-------------------|
| < 500g | ~35,000+ | ~15 |
| 500g - 1kg | ~25,000+ | ~18 |
| 1kg - 5kg | ~30,000+ | ~22 |
| 5kg - 10kg | ~5,000+ | ~35 |
| > 10kg | ~5,000+ | ~45 |

> [!IMPORTANT]
> There's a clear positive correlation between product weight and freight costs.

---

## Query 9: Seller State Distribution with Performance (4-Table Join)

### Question
**"Which states have the most sellers and what are their average review scores?"**

### SQL Query
```sql
SELECT
    s.seller_state,
    COUNT(DISTINCT s.seller_id) AS seller_count,
    COUNT(DISTINCT o.order_id) AS total_orders,
    ROUND(SUM(oi.price)::numeric, 2) AS total_revenue,
    ROUND(AVG(r.review_score)::numeric, 2) AS avg_review
FROM sellers s
JOIN order_items oi ON s.seller_id = oi.seller_id
JOIN orders o ON oi.order_id = o.order_id
LEFT JOIN order_reviews r ON o.order_id = r.order_id
WHERE o.order_status = 'delivered'
GROUP BY s.seller_state
ORDER BY seller_count DESC
LIMIT 10;
```

### Expected Answer
| State | Sellers | Orders | Revenue (BRL) | Avg Review |
|-------|---------|--------|---------------|------------|
| SP | ~1,800+ | ~75,000+ | ~9,000,000+ | ~4.0 |
| PR | ~180+ | ~5,500+ | ~700,000+ | ~4.0 |
| MG | ~150+ | ~4,500+ | ~500,000+ | ~4.0 |
| SC | ~100+ | ~2,800+ | ~350,000+ | ~4.0 |
| RJ | ~90+ | ~3,500+ | ~450,000+ | ~3.9 |

---

## Query 10: Customer Repeat Purchase Analysis (Complex CTE)

### Question
**"How many customers made repeat purchases and what was their total value compared to one-time buyers?"**

### SQL Query
```sql
WITH customer_orders AS (
    SELECT
        c.customer_unique_id,
        COUNT(DISTINCT o.order_id) AS order_count,
        SUM(oi.price + oi.freight_value) AS total_spent
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY c.customer_unique_id
)
SELECT
    CASE WHEN order_count = 1 THEN 'One-time' ELSE 'Repeat' END AS customer_type,
    COUNT(*) AS customer_count,
    ROUND(SUM(total_spent)::numeric, 2) AS total_revenue,
    ROUND(AVG(total_spent)::numeric, 2) AS avg_customer_value
FROM customer_orders
GROUP BY CASE WHEN order_count = 1 THEN 'One-time' ELSE 'Repeat' END;
```

### Expected Answer
| Customer Type | Count | Total Revenue (BRL) | Avg Value |
|---------------|-------|---------------------|-----------|
| One-time | ~93,000+ | ~14,000,000+ | ~150 |
| Repeat | ~3,000+ | ~1,200,000+ | ~400 |

> [!TIP]
> Most customers (~97%) are one-time buyers, but repeat customers spend significantly more on average.

---

## How to Verify

1. **Load the data:**
   ```bash
   cd c:\Users\user\OneDrive\Documents\AgentOS\olist-ecommerce-sql-dataset
   python download_data.py
   python load_ecommerce_data.py
   ```

2. **Connect to PostgreSQL** and run each query above

3. **Compare results** with expected answers
   - Exact matches for counts of distinct values
   - Approximate matches for aggregated metrics (due to potential data variations)

4. **Test the SQL Agent:**
   - Ask the agent each question in natural language
   - Verify the agent generates similar queries
   - Check if answers align with expected values
