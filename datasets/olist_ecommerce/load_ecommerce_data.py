"""
Olist E-Commerce Data Loader
Loads CSV files from local data/ folder into PostgreSQL database
"""

import os
from pathlib import Path

import pandas as pd
from agno.utils.log import logger

from db.session import db_engine

# Path to data folder
DATA_DIR = Path(__file__).parent / "data"

# Mapping of CSV files to PostgreSQL table names
FILES_TO_TABLES = {
    "customers.csv": "customers",
    "geolocation.csv": "geolocation",
    "order_items.csv": "order_items",
    "order_payments.csv": "order_payments",
    "order_reviews.csv": "order_reviews",
    "orders.csv": "orders",
    "products.csv": "products",
    "sellers.csv": "sellers",
    "product_category_translation.csv": "product_category_translation",
}


def load_ecommerce_data():
    """Load Olist e-commerce data from local CSV files into PostgreSQL."""
    
    logger.info("=" * 60)
    logger.info("Olist E-Commerce Data Loader")
    logger.info("=" * 60)
    
    if not DATA_DIR.exists():
        logger.error(f"Data directory not found: {DATA_DIR}")
        logger.error("Please run 'python download_data.py' first to download the data.")
        return
    
    success_count = 0
    failed_count = 0
    
    for csv_file, table_name in FILES_TO_TABLES.items():
        file_path = DATA_DIR / csv_file
        
        if not file_path.exists():
            logger.warning(f"File not found: {file_path}")
            logger.warning(f"  Skipping table: {table_name}")
            failed_count += 1
            continue
        
        logger.info(f"Loading {csv_file} into '{table_name}' table...")
        
        try:
            # Read CSV file
            df = pd.read_csv(file_path)
            
            # Load into PostgreSQL (replace if exists)
            df.to_sql(table_name, db_engine, if_exists="replace", index=False)
            
            row_count = len(df)
            logger.info(f"  ✓ Loaded {row_count:,} rows into '{table_name}'")
            success_count += 1
            
        except Exception as e:
            logger.error(f"  ✗ Failed to load {csv_file}: {e}")
            failed_count += 1
    
    logger.info("=" * 60)
    logger.info(f"Load Complete: {success_count} tables loaded, {failed_count} failed")
    logger.info("=" * 60)
    
    if success_count == len(FILES_TO_TABLES):
        logger.info("")
        logger.info("✓ All tables loaded successfully!")
        logger.info("")
        logger.info("Tables created:")
        for table_name in FILES_TO_TABLES.values():
            logger.info(f"  - {table_name}")
    
    return success_count, failed_count


if __name__ == "__main__":
    load_ecommerce_data()
