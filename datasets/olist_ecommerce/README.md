# Olist E-Commerce SQL Dataset

A complete SQL Agent dataset using the **Olist Brazilian E-Commerce Public Dataset** - real-world data with ~100,000 orders from 2016-2018.

## 📊 Dataset Overview

| Table | Description | Records |
|-------|-------------|---------|
| `customers` | Customer info and location | ~99,441 |
| `orders` | Order status and timestamps | ~99,441 |
| `order_items` | Items per order with prices | ~112,650 |
| `order_payments` | Payment methods and values | ~103,886 |
| `order_reviews` | Customer reviews (1-5 stars) | ~99,224 |
| `products` | Product catalog | ~32,951 |
| `sellers` | Seller information | ~3,095 |
| `geolocation` | Zip code coordinates | ~1,000,163 |
| `product_category_translation` | Category name translations | ~71 |

## 📁 Folder Structure

```
olist-ecommerce-sql-dataset/
├── data/                              # CSV files (after download)
│   ├── customers.csv
│   ├── orders.csv
│   ├── order_items.csv
│   ├── order_payments.csv
│   ├── order_reviews.csv
│   ├── products.csv
│   ├── sellers.csv
│   ├── geolocation.csv
│   └── product_category_translation.csv
├── knowledge/                         # Knowledge base files
│   ├── customers.json
│   ├── orders.json
│   ├── order_items.json
│   ├── order_payments.json
│   ├── order_reviews.json
│   ├── products.json
│   ├── sellers.json
│   ├── geolocation.json
│   ├── product_category_translation.json
│   └── common_queries.sql
├── download_data.py                   # Downloads CSVs from GitHub
├── load_ecommerce_data.py             # Loads data into PostgreSQL
├── load_ecommerce_knowledge.py        # Loads knowledge into PgVector
├── semantic_model.py                  # Table definitions for SQL Agent
├── verification_queries.md            # Test queries with expected answers
└── README.md                          # This file
```

---

## 🚀 Quick Start

### Step 1: Download the Data

```bash
cd c:\Users\user\OneDrive\Documents\AgentOS\olist-ecommerce-sql-dataset
python download_data.py
```

This downloads all 9 CSV files from GitHub to the `data/` folder.

### Step 2: Load Data into PostgreSQL

Make sure PostgreSQL is running and your `.env` file has the correct database URL.

```bash
# From the agentos-railway folder (to use the existing db module)
cd c:\Users\user\OneDrive\Documents\AgentOS\agentos-railway
python -c "import sys; sys.path.insert(0, '../olist-ecommerce-sql-dataset'); from load_ecommerce_data import load_ecommerce_data; load_ecommerce_data()"
```

Or add this folder to your Python path and run directly.

---

## 🔄 Replace F1 Dataset with Olist Dataset

Follow these steps to switch from the F1 dataset to the Olist e-commerce dataset:

### Option A: Minimal Changes (Recommended for Testing)

#### Step 1: Copy Knowledge Files

```powershell
# Backup existing knowledge
Copy-Item -Path "agentos-railway\agents\sql\knowledge" -Destination "agentos-railway\agents\sql\knowledge_f1_backup" -Recurse

# Replace with Olist knowledge
Remove-Item -Path "agentos-railway\agents\sql\knowledge\*" -Force
Copy-Item -Path "olist-ecommerce-sql-dataset\knowledge\*" -Destination "agentos-railway\agents\sql\knowledge\" -Force
```

#### Step 2: Update sql_agent.py

Open `agentos-railway/agents/sql/sql_agent.py` and replace the semantic model:

```python
# Replace the existing semantic_model dictionary (around line 39-83) with:
from pathlib import Path
import sys

# Add path to import semantic model
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "olist-ecommerce-sql-dataset"))
from semantic_model import semantic_model, semantic_model_str
```

**OR** copy the entire `semantic_model` dictionary from `semantic_model.py` directly.

#### Step 3: Update System Message

In `sql_agent.py`, update the system message (around line 137-138):

```python
# Change this:
system_message = f"""\
You are a self-learning Text-to-SQL Agent with access to a PostgreSQL database containing Formula 1 data from 1950 to 2020.

# To this:
system_message = f"""\
You are a self-learning Text-to-SQL Agent with access to a PostgreSQL database containing Olist Brazilian E-Commerce data from 2016 to 2018. This includes orders, customers, products, sellers, payments, and reviews from a real Brazilian marketplace.
```

#### Step 4: Load the Data

```bash
# Download data
cd c:\Users\user\OneDrive\Documents\AgentOS\olist-ecommerce-sql-dataset
python download_data.py

# Load into PostgreSQL (assuming Docker is running with PostgreSQL)
cd c:\Users\user\OneDrive\Documents\AgentOS\agentos-railway
python -c "
import sys
sys.path.insert(0, '../olist-ecommerce-sql-dataset')
from load_ecommerce_data import load_ecommerce_data
load_ecommerce_data()
"
```

#### Step 5: Reload Knowledge Base

```bash
cd c:\Users\user\OneDrive\Documents\AgentOS\agentos-railway
python agents/sql/load_sql_knowledge.py
```

---

### Option B: Full Replacement

For a cleaner integration, copy the necessary files into the agentos-railway structure:

```powershell
# 1. Backup F1 files
mkdir agentos-railway\agents\sql\backup_f1
Copy-Item agentos-railway\agents\sql\load_f1_data.py agentos-railway\agents\sql\backup_f1\
Copy-Item agentos-railway\agents\sql\knowledge\* agentos-railway\agents\sql\backup_f1\ -Recurse

# 2. Replace data loader
Copy-Item olist-ecommerce-sql-dataset\load_ecommerce_data.py agentos-railway\agents\sql\

# 3. Replace knowledge files
Remove-Item agentos-railway\agents\sql\knowledge\* -Force
Copy-Item olist-ecommerce-sql-dataset\knowledge\* agentos-railway\agents\sql\knowledge\

# 4. Copy data folder
Copy-Item olist-ecommerce-sql-dataset\data agentos-railway\agents\sql\data -Recurse
```

Then update `sql_agent.py` with the new semantic model and system message as described above.

---

## ✅ Verify the Setup

Use the queries in `verification_queries.md` to verify:

1. **Data is loaded correctly:**
   ```sql
   SELECT COUNT(*) FROM orders;  -- Should be ~99,441
   SELECT COUNT(*) FROM order_items;  -- Should be ~112,650
   ```

2. **Test a complex query:**
   Ask the SQL Agent: *"What are the top 5 product categories by revenue?"*
   
   Expected answer should show health_beauty, watches_gifts, bed_bath_table as top categories.

3. **Test multi-table joins:**
   Ask: *"What is the average review score for late deliveries vs on-time deliveries?"*
   
   On-time should be ~4.3, late should be ~2.5.

---

## 📝 Entity Relationships

```
customers ──┐
            ├──> orders ──┬──> order_items ──┬──> products ──> product_category_translation
            │             │                  │
            │             ├──> order_payments └──> sellers
            │             │
            └─────────────└──> order_reviews
```

**Join Keys:**
- `customers.customer_id` = `orders.customer_id`
- `orders.order_id` = `order_items.order_id`
- `orders.order_id` = `order_payments.order_id`
- `orders.order_id` = `order_reviews.order_id`
- `order_items.product_id` = `products.product_id`
- `order_items.seller_id` = `sellers.seller_id`
- `products.product_category_name` = `product_category_translation.product_category_name`

---

## 🔗 Data Source

- **Original Dataset:** [Kaggle - Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce)
- **GitHub Raw Files:** [olist/work-at-olist-data](https://github.com/olist/work-at-olist-data)
- **License:** CC BY-NC-SA 4.0

---

## 📊 Sample Business Questions

The SQL Agent should be able to answer questions like:

1. "What is the total revenue by product category?"
2. "Which sellers have the highest review scores?"
3. "What was the monthly order trend in 2017?"
4. "Which payment method is most popular?"
5. "How does delivery time affect customer satisfaction?"
6. "Which states have the most customers?"
7. "What is the repeat customer rate?"
8. "Which products generate the most revenue?"
9. "What is the average freight cost by product weight?"
10. "How many orders were delivered late?"
