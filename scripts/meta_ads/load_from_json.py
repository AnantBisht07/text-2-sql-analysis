"""
Load Meta Ads data from JSON files into PostgreSQL.
This script reads from the JSON files created by fetch_to_json.py

Usage:
    python -m scripts.meta_ads.load_from_json
    python -m scripts.meta_ads.load_from_json --only insights
"""

import json
import argparse
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent / "data"


def load_campaigns():
    """Load campaigns from JSON to database."""
    from datasets.meta_ads.loader import insert_campaigns, create_schema
    from db.url import get_db_url
    
    json_file = DATA_DIR / "campaigns.json"
    if not json_file.exists():
        logger.warning(f"No campaigns.json found at {json_file}")
        return 0
    
    with open(json_file) as f:
        data = json.load(f)
    
    logger.info(f"Loading {len(data)} campaigns from {json_file}...")
    
    db_url = get_db_url()
    create_schema(db_url)
    inserted = insert_campaigns(db_url, data)
    
    logger.info(f"✓ Loaded {inserted} campaigns")
    return inserted


def load_adsets():
    """Load adsets from JSON to database."""
    from datasets.meta_ads.loader import insert_adsets
    from db.url import get_db_url
    
    json_file = DATA_DIR / "adsets.json"
    if not json_file.exists():
        logger.warning(f"No adsets.json found at {json_file}")
        return 0
    
    with open(json_file) as f:
        data = json.load(f)
    
    logger.info(f"Loading {len(data)} ad sets from {json_file}...")
    
    db_url = get_db_url()
    inserted = insert_adsets(db_url, data)
    
    logger.info(f"✓ Loaded {inserted} ad sets")
    return inserted


def load_ads():
    """Load ads from JSON to database."""
    from datasets.meta_ads.loader import insert_ads
    from db.url import get_db_url
    
    json_file = DATA_DIR / "ads.json"
    if not json_file.exists():
        logger.warning(f"No ads.json found at {json_file}")
        return 0
    
    with open(json_file) as f:
        data = json.load(f)
    
    logger.info(f"Loading {len(data)} ads from {json_file}...")
    
    db_url = get_db_url()
    inserted = insert_ads(db_url, data)
    
    logger.info(f"✓ Loaded {inserted} ads")
    return inserted


def load_insights():
    """Load insights from JSON to database."""
    from datasets.meta_ads.loader import insert_insights
    from db.url import get_db_url
    
    json_file = DATA_DIR / "insights.json"
    if not json_file.exists():
        logger.warning(f"No insights.json found at {json_file}")
        return 0
    
    with open(json_file) as f:
        data = json.load(f)
    
    logger.info(f"Loading {len(data)} insights from {json_file}...")
    
    db_url = get_db_url()
    inserted = insert_insights(db_url, data)
    
    logger.info(f"✓ Loaded {inserted} insights")
    return inserted


def main():
    parser = argparse.ArgumentParser(description="Load Meta Ads data from JSON to PostgreSQL")
    parser.add_argument("--only", choices=["campaigns", "adsets", "ads", "insights"],
                       help="Load only specific data type")
    args = parser.parse_args()
    
    logger.info("=" * 60)
    logger.info("Loading Meta Ads data from JSON files")
    logger.info(f"Data directory: {DATA_DIR}")
    logger.info("=" * 60)
    
    # List available files
    logger.info("\nAvailable files:")
    for f in DATA_DIR.glob("*.json"):
        size = f.stat().st_size / 1024
        logger.info(f"  {f.name} ({size:.1f} KB)")
    logger.info("")
    
    results = {}
    
    if args.only is None or args.only == "campaigns":
        results["campaigns"] = load_campaigns()
    
    if args.only is None or args.only == "adsets":
        results["adsets"] = load_adsets()
    
    if args.only is None or args.only == "ads":
        results["ads"] = load_ads()
    
    if args.only is None or args.only == "insights":
        results["insights"] = load_insights()
    
    logger.info("\n" + "=" * 60)
    logger.info("Load Complete!")
    logger.info(f"Results: {results}")
    logger.info("=" * 60)
    
    return results


if __name__ == "__main__":
    main()
