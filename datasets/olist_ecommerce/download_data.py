"""
Olist E-Commerce Dataset Downloader
Downloads all 9 CSV files from GitHub to local data/ folder
"""

import os
from pathlib import Path

import requests
from tqdm import tqdm

# Base URL for Olist dataset on GitHub
GITHUB_BASE_URL = "https://raw.githubusercontent.com/olist/work-at-olist-data/master/datasets"

# Files to download with their local names
FILES_TO_DOWNLOAD = {
    "olist_customers_dataset.csv": "customers.csv",
    "olist_geolocation_dataset.csv": "geolocation.csv",
    "olist_order_items_dataset.csv": "order_items.csv",
    "olist_order_payments_dataset.csv": "order_payments.csv",
    "olist_order_reviews_dataset.csv": "order_reviews.csv",
    "olist_orders_dataset.csv": "orders.csv",
    "olist_products_dataset.csv": "products.csv",
    "olist_sellers_dataset.csv": "sellers.csv",
    "product_category_name_translation.csv": "product_category_translation.csv",
}

# Path to data folder
DATA_DIR = Path(__file__).parent / "data"


def download_file(url: str, local_path: Path) -> bool:
    """Download a file from URL to local path."""
    try:
        response = requests.get(url, stream=True, timeout=30)
        response.raise_for_status()
        
        with open(local_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)
        return True
    except Exception as e:
        print(f"  Error downloading: {e}")
        return False


def download_all_data():
    """Download all Olist dataset files."""
    print("=" * 60)
    print("Olist E-Commerce Dataset Downloader")
    print("=" * 60)
    
    # Create data directory if it doesn't exist
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    success_count = 0
    failed_count = 0
    
    for remote_name, local_name in FILES_TO_DOWNLOAD.items():
        url = f"{GITHUB_BASE_URL}/{remote_name}"
        local_path = DATA_DIR / local_name
        
        print(f"\nDownloading: {remote_name}")
        print(f"  -> {local_path}")
        
        if download_file(url, local_path):
            file_size = local_path.stat().st_size / 1024  # KB
            print(f"  ✓ Success ({file_size:.1f} KB)")
            success_count += 1
        else:
            print(f"  ✗ Failed")
            failed_count += 1
    
    print("\n" + "=" * 60)
    print(f"Download Complete: {success_count} succeeded, {failed_count} failed")
    print("=" * 60)
    
    if success_count == len(FILES_TO_DOWNLOAD):
        print("\n✓ All files downloaded successfully!")
        print(f"  Data location: {DATA_DIR.absolute()}")
        print("\nNext steps:")
        print("  1. Run: python load_ecommerce_data.py")
        print("     (This will load data into PostgreSQL)")
    else:
        print("\n⚠ Some files failed to download. Please check your internet connection.")
    
    return success_count, failed_count


if __name__ == "__main__":
    download_all_data()
