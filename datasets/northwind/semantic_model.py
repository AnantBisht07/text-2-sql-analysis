"""
Northwind Semantic Model

Defines the database schema and relationships for the Northwind Trading database.
"""

import json

# ============================================================================
# Semantic Model for Northwind Trading
# ============================================================================
semantic_model = {
    "database": "Northwind Trading",
    "description": "Classic trading company database with customers, orders, products, employees, and suppliers",
    "schema": "northwind",
    "tables": [
        {
            "table_name": "customers",
            "table_description": "Business clients with contact details, company info, and location",
            "columns": ["customer_id", "company_name", "contact_name", "contact_title", "address", "city", "region", "postal_code", "country", "phone", "fax"]
        },
        {
            "table_name": "orders",
            "table_description": "Customer orders with shipping details and dates",
            "columns": ["order_id", "customer_id", "employee_id", "order_date", "required_date", "shipped_date", "ship_via", "freight", "ship_name", "ship_address", "ship_city", "ship_region", "ship_postal_code", "ship_country"]
        },
        {
            "table_name": "order_details",
            "table_description": "Line items for each order with product, quantity, price, discount",
            "columns": ["order_id", "product_id", "unit_price", "quantity", "discount"]
        },
        {
            "table_name": "products",
            "table_description": "Product catalog with pricing, stock levels, and category",
            "columns": ["product_id", "product_name", "supplier_id", "category_id", "quantity_per_unit", "unit_price", "units_in_stock", "units_on_order", "reorder_level", "discontinued"]
        },
        {
            "table_name": "categories",
            "table_description": "Product categories with descriptions",
            "columns": ["category_id", "category_name", "description", "picture"]
        },
        {
            "table_name": "employees",
            "table_description": "Employee records with personal details and hierarchy",
            "columns": ["employee_id", "last_name", "first_name", "title", "title_of_courtesy", "birth_date", "hire_date", "address", "city", "region", "postal_code", "country", "home_phone", "extension", "photo", "notes", "reports_to", "photo_path"]
        },
        {
            "table_name": "suppliers",
            "table_description": "Product suppliers with contact and location info",
            "columns": ["supplier_id", "company_name", "contact_name", "contact_title", "address", "city", "region", "postal_code", "country", "phone", "fax", "homepage"]
        },
        {
            "table_name": "shippers",
            "table_description": "Shipping companies for product deliveries",
            "columns": ["shipper_id", "company_name", "phone"]
        },
        {
            "table_name": "territories",
            "table_description": "Sales territories within regions",
            "columns": ["territory_id", "territory_description", "region_id"]
        },
        {
            "table_name": "region",
            "table_description": "Geographic regions",
            "columns": ["region_id", "region_description"]
        },
        {
            "table_name": "employee_territories",
            "table_description": "Employee to territory assignments",
            "columns": ["employee_id", "territory_id"]
        }
    ],
    "relationships": [
        {"from": "orders", "to": "customers", "on": "customer_id"},
        {"from": "orders", "to": "employees", "on": "employee_id"},
        {"from": "orders", "to": "shippers", "on": "ship_via = shipper_id"},
        {"from": "order_details", "to": "orders", "on": "order_id"},
        {"from": "order_details", "to": "products", "on": "product_id"},
        {"from": "products", "to": "categories", "on": "category_id"},
        {"from": "products", "to": "suppliers", "on": "supplier_id"},
        {"from": "territories", "to": "region", "on": "region_id"},
        {"from": "employee_territories", "to": "employees", "on": "employee_id"},
        {"from": "employee_territories", "to": "territories", "on": "territory_id"}
    ]
}

# String version for embedding in prompts
semantic_model_str = json.dumps(semantic_model, indent=2)
