"""
Olist E-Commerce Semantic Model
Defines table structures, relationships, and use cases for the SQL Agent

To use this in sql_agent.py:
1. Import: from semantic_model import semantic_model, semantic_model_str
2. Replace the existing semantic_model variable
"""

import json

# ============================================================================
# Semantic Model for Olist E-Commerce Database
# ============================================================================
semantic_model = {
    "database": "Olist Brazilian E-Commerce",
    "description": "Real-world e-commerce data with ~100,000 orders from 2016-2018, including customers, products, sellers, payments, and reviews.",
    "tables": [
        {
            "table_name": "customers",
            "table_description": "Customer information including unique identifiers and location. Each order has a unique customer_id, but customer_unique_id identifies repeat customers.",
            "use_cases": [
                "Customer location analysis by state/city",
                "Identifying repeat customers",
                "Customer demographics and geography",
            ],
        },
        {
            "table_name": "orders",
            "table_description": "Core order data with status, timestamps for purchase, approval, delivery, and estimated delivery. This is the central table linking customers to their purchases.",
            "use_cases": [
                "Order status tracking",
                "Delivery time analysis",
                "Order volume trends over time",
                "Late delivery analysis",
            ],
        },
        {
            "table_name": "order_items",
            "table_description": "Individual items within each order, linking orders to products and sellers. Includes price and freight value for each item.",
            "use_cases": [
                "Revenue calculations",
                "Product sales analysis",
                "Seller performance metrics",
                "Freight cost analysis",
            ],
        },
        {
            "table_name": "order_payments",
            "table_description": "Payment information for orders including payment type (credit card, boleto, voucher, debit card), installments, and value.",
            "use_cases": [
                "Payment method analysis",
                "Installment trends",
                "Revenue by payment type",
            ],
        },
        {
            "table_name": "order_reviews",
            "table_description": "Customer reviews and ratings (1-5 stars) for orders. Includes optional review comments in Portuguese.",
            "use_cases": [
                "Customer satisfaction analysis",
                "Review score trends",
                "Correlating delivery time with satisfaction",
            ],
        },
        {
            "table_name": "products",
            "table_description": "Product catalog with category names (in Portuguese), dimensions, weight, and photo count. Use product_category_translation for English names.",
            "use_cases": [
                "Product category analysis",
                "Product dimensions and shipping",
                "Category performance",
            ],
        },
        {
            "table_name": "sellers",
            "table_description": "Seller information including location (city, state, zip code). Sellers fulfill orders placed on Olist marketplace.",
            "use_cases": [
                "Seller geographic distribution",
                "Seller performance by region",
                "Seller concentration analysis",
            ],
        },
        {
            "table_name": "geolocation",
            "table_description": "Brazilian zip code prefixes with latitude/longitude coordinates, city, and state. Can be joined with customers or sellers on zip code prefix.",
            "use_cases": [
                "Geographic visualization",
                "Distance calculations",
                "Regional market analysis",
            ],
        },
        {
            "table_name": "product_category_translation",
            "table_description": "Translates Portuguese product category names to English. Join with products table on product_category_name.",
            "use_cases": [
                "Getting English category names",
                "Category-based reporting in English",
            ],
        },
    ],
    "relationships": [
        {
            "from_table": "orders",
            "to_table": "customers",
            "join_key": "customer_id",
            "relationship": "many-to-one",
            "description": "Each order belongs to one customer"
        },
        {
            "from_table": "order_items",
            "to_table": "orders",
            "join_key": "order_id",
            "relationship": "many-to-one",
            "description": "Each order can have multiple items"
        },
        {
            "from_table": "order_items",
            "to_table": "products",
            "join_key": "product_id",
            "relationship": "many-to-one",
            "description": "Each order item references one product"
        },
        {
            "from_table": "order_items",
            "to_table": "sellers",
            "join_key": "seller_id",
            "relationship": "many-to-one",
            "description": "Each order item is fulfilled by one seller"
        },
        {
            "from_table": "order_payments",
            "to_table": "orders",
            "join_key": "order_id",
            "relationship": "many-to-one",
            "description": "Each order can have multiple payment methods"
        },
        {
            "from_table": "order_reviews",
            "to_table": "orders",
            "join_key": "order_id",
            "relationship": "one-to-one",
            "description": "Each order has at most one review"
        },
        {
            "from_table": "products",
            "to_table": "product_category_translation",
            "join_key": "product_category_name",
            "relationship": "many-to-one",
            "description": "Product category names can be translated to English"
        },
        {
            "from_table": "customers",
            "to_table": "geolocation",
            "join_key": "customer_zip_code_prefix = geolocation_zip_code_prefix",
            "relationship": "many-to-one",
            "description": "Customer location can be georeferenced (note: zip code has multiple coordinates)"
        },
        {
            "from_table": "sellers",
            "to_table": "geolocation",
            "join_key": "seller_zip_code_prefix = geolocation_zip_code_prefix",
            "relationship": "many-to-one",
            "description": "Seller location can be georeferenced (note: zip code has multiple coordinates)"
        },
    ],
}

# String version for embedding in prompts
semantic_model_str = json.dumps(semantic_model, indent=2)


if __name__ == "__main__":
    print("Olist E-Commerce Semantic Model")
    print("=" * 60)
    print(f"Tables: {len(semantic_model['tables'])}")
    for table in semantic_model["tables"]:
        print(f"  - {table['table_name']}: {table['table_description'][:50]}...")
    print(f"\nRelationships: {len(semantic_model['relationships'])}")
    for rel in semantic_model["relationships"]:
        print(f"  - {rel['from_table']} -> {rel['to_table']} ({rel['join_key']})")
