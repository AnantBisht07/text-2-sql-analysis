"""
Northwind Dataset Downloader
Downloads the Northwind database SQL dump from GitHub.
"""

import os
import requests
from pathlib import Path

from agno.utils.log import logger


# Northwind SQL dump URLs
NORTHWIND_URLS = {
    "main": "https://raw.githubusercontent.com/pthom/northwind_psql/master/northwind.sql",
    "backup": "https://raw.githubusercontent.com/Microsoft/sql-server-samples/master/samples/databases/northwind-pubs/instnwnd.sql"
}

# Local path to store downloaded SQL
DOWNLOAD_DIR = Path(__file__).parent / "data"
SQL_FILE = DOWNLOAD_DIR / "northwind.sql"


def download_northwind(force: bool = False) -> Path:
    """
    Download Northwind SQL dump.
    
    Args:
        force: Re-download even if file exists
        
    Returns:
        Path to downloaded SQL file
    """
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    
    if SQL_FILE.exists() and not force:
        logger.info(f"Northwind SQL already exists: {SQL_FILE}")
        return SQL_FILE
    
    logger.info("Downloading Northwind SQL dump...")
    
    # Try main URL first
    try:
        response = requests.get(NORTHWIND_URLS["main"], timeout=60)
        response.raise_for_status()
        
        with open(SQL_FILE, "w", encoding="utf-8") as f:
            f.write(response.text)
        
        logger.info(f"✓ Downloaded Northwind SQL ({len(response.text):,} bytes)")
        return SQL_FILE
        
    except Exception as e:
        logger.error(f"Download failed: {e}")
        raise


def get_sql_content() -> str:
    """Get the SQL content, downloading if needed."""
    if not SQL_FILE.exists():
        download_northwind()
    
    with open(SQL_FILE, "r", encoding="utf-8") as f:
        return f.read()


if __name__ == "__main__":
    path = download_northwind(force=True)
    print(f"Downloaded to: {path}")
