"""
Meta Ads Sync Script
Syncs data from Meta Ads API to PostgreSQL.

Usage:
    python -m scripts.meta_ads.sync_to_postgres
    python -m scripts.meta_ads.sync_to_postgres --days 90
    python -m scripts.meta_ads.sync_to_postgres --dry-run
"""

import os
import sys
import json
import argparse
import logging
from pathlib import Path
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


# Load environment variables from meta_ads .env
env_path = Path(__file__).parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    logger.error(f"No .env file found at {env_path}")
    logger.error("Copy .env.example to .env and fill in your credentials")
    sys.exit(1)


def get_credentials():
    """Get Meta API credentials from environment."""
    app_id = os.getenv("META_APP_ID")
    app_secret = os.getenv("META_APP_SECRET")
    access_token = os.getenv("META_ACCESS_TOKEN")
    ad_account_id = os.getenv("META_AD_ACCOUNT_ID")
    
    missing = []
    if not app_id: missing.append("META_APP_ID")
    if not app_secret: missing.append("META_APP_SECRET")
    if not access_token: missing.append("META_ACCESS_TOKEN")
    if not ad_account_id: missing.append("META_AD_ACCOUNT_ID")
    
    if missing:
        logger.error(f"Missing credentials: {', '.join(missing)}")
        sys.exit(1)
    
    # Ensure act_ prefix
    if not ad_account_id.startswith("act_"):
        ad_account_id = f"act_{ad_account_id}"
    
    return {
        "app_id": app_id,
        "app_secret": app_secret,
        "access_token": access_token,
        "ad_account_id": ad_account_id
    }


def init_api(credentials: dict):
    """Initialize Meta Ads API."""
    try:
        from facebook_business.api import FacebookAdsApi
        FacebookAdsApi.init(
            credentials["app_id"],
            credentials["app_secret"],
            credentials["access_token"]
        )
        logger.info("✓ Meta API initialized")
        return True
    except ImportError:
        logger.error("facebook-business package not installed")
        logger.error("Run: pip install facebook-business")
        sys.exit(1)


def fetch_campaigns(ad_account_id: str) -> list:
    """Fetch all campaigns from Meta Ads."""
    from facebook_business.adobjects.adaccount import AdAccount
    
    account = AdAccount(ad_account_id)
    campaigns = account.get_campaigns(fields=[
        'id', 'name', 'status', 'objective',
        'daily_budget', 'lifetime_budget',
        'created_time', 'updated_time',
        'start_time', 'stop_time'
    ])
    
    result = []
    for camp in campaigns:
        result.append({
            "campaign_id": camp.get("id"),
            "name": camp.get("name"),
            "status": camp.get("status"),
            "objective": camp.get("objective"),
            "daily_budget": float(camp.get("daily_budget") or 0) / 100,  # Convert cents to dollars
            "lifetime_budget": float(camp.get("lifetime_budget") or 0) / 100,
            "created_time": camp.get("created_time"),
            "updated_time": camp.get("updated_time"),
            "start_time": camp.get("start_time"),
            "stop_time": camp.get("stop_time"),
        })
    
    logger.info(f"✓ Fetched {len(result)} campaigns")
    return result


def fetch_adsets(ad_account_id: str) -> list:
    """Fetch all ad sets from Meta Ads."""
    from facebook_business.adobjects.adaccount import AdAccount
    
    account = AdAccount(ad_account_id)
    adsets = account.get_ad_sets(fields=[
        'id', 'campaign_id', 'name', 'status',
        'bid_amount', 'billing_event', 'optimization_goal',
        'daily_budget', 'lifetime_budget', 'targeting',
        'created_time', 'updated_time'
    ])
    
    result = []
    for adset in adsets:
        targeting = adset.get("targeting")
        # Convert Targeting object to dict if it's not None
        if targeting is not None:
            try:
                # Try to export as dict (Meta SDK objects have this)
                targeting_dict = dict(targeting) if hasattr(targeting, '__iter__') else str(targeting)
                targeting_json = json.dumps(targeting_dict, default=str)
            except:
                targeting_json = None
        else:
            targeting_json = None
            
        result.append({
            "adset_id": adset.get("id"),
            "campaign_id": adset.get("campaign_id"),
            "name": adset.get("name"),
            "status": adset.get("status"),
            "bid_amount": float(adset.get("bid_amount") or 0) / 100,
            "billing_event": adset.get("billing_event"),
            "optimization_goal": adset.get("optimization_goal"),
            "daily_budget": float(adset.get("daily_budget") or 0) / 100,
            "lifetime_budget": float(adset.get("lifetime_budget") or 0) / 100,
            "targeting": targeting_json,
            "created_time": adset.get("created_time"),
        })
    
    logger.info(f"✓ Fetched {len(result)} ad sets")
    return result


def fetch_ads(ad_account_id: str) -> list:
    """Fetch all ads from Meta Ads."""
    from facebook_business.adobjects.adaccount import AdAccount
    
    account = AdAccount(ad_account_id)
    ads = account.get_ads(fields=[
        'id', 'adset_id', 'campaign_id', 'name', 'status',
        'creative', 'created_time', 'updated_time'
    ])
    
    result = []
    for ad in ads:
        creative = ad.get("creative")
        result.append({
            "ad_id": ad.get("id"),
            "adset_id": ad.get("adset_id"),
            "campaign_id": ad.get("campaign_id"),
            "name": ad.get("name"),
            "status": ad.get("status"),
            "creative_id": creative.get("id") if creative else None,
            "created_time": ad.get("created_time"),
        })
    
    logger.info(f"✓ Fetched {len(result)} ads")
    return result


def fetch_insights(ad_account_id: str, days: int = 30) -> list:
    """Fetch campaign insights for the specified period."""
    from facebook_business.adobjects.adaccount import AdAccount
    
    account = AdAccount(ad_account_id)
    
    # Calculate date range
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)
    
    insights = account.get_insights(
        params={
            'time_range': {
                'since': start_date.strftime('%Y-%m-%d'),
                'until': end_date.strftime('%Y-%m-%d')
            },
            'level': 'campaign',
            'time_increment': 1,  # Daily breakdown
        },
        fields=[
            'campaign_id', 'campaign_name',
            'date_start', 'date_stop',
            'impressions', 'clicks', 'spend',
            'reach', 'frequency',
            'ctr', 'cpc', 'cpm',
            'actions', 'conversions',
        ]
    )
    
    result = []
    for insight in insights:
        # Extract conversions from actions
        actions = insight.get("actions")
        conversions = 0
        if actions:
            for action in actions:
                if action.get("action_type") in ["lead", "purchase", "complete_registration"]:
                    conversions += int(action.get("value", 0))
        
        result.append({
            "campaign_id": insight.get("campaign_id"),
            "adset_id": None,  # Account level
            "ad_id": None,
            "date_start": insight.get("date_start"),
            "date_stop": insight.get("date_stop"),
            "impressions": int(insight.get("impressions") or 0),
            "clicks": int(insight.get("clicks") or 0),
            "spend": float(insight.get("spend") or 0),
            "reach": int(insight.get("reach") or 0),
            "frequency": float(insight.get("frequency") or 0),
            "ctr": float(insight.get("ctr") or 0),
            "cpc": float(insight.get("cpc") or 0),
            "cpm": float(insight.get("cpm") or 0),
            "conversions": conversions,
            "actions": json.dumps(actions) if actions else None,
        })
    
    logger.info(f"✓ Fetched {len(result)} insight records (last {days} days)")
    return result


def sync_all(days: int = 30, dry_run: bool = False) -> dict:
    """
    Sync all Meta Ads data to PostgreSQL.
    
    Args:
        days: Number of days of insights to fetch
        dry_run: If True, fetch data but don't save to database
        
    Returns:
        dict with sync results
    """
    logger.info("=" * 60)
    logger.info("Meta Ads Sync")
    logger.info("=" * 60)
    
    results = {
        "started_at": datetime.now().isoformat(),
        "campaigns": 0,
        "adsets": 0,
        "ads": 0,
        "insights": 0,
        "dry_run": dry_run,
        "success": False,
    }
    
    # Get credentials and init API
    credentials = get_credentials()
    init_api(credentials)
    ad_account_id = credentials["ad_account_id"]
    
    # Fetch data from API
    logger.info("\n[1/4] Fetching campaigns...")
    campaigns = fetch_campaigns(ad_account_id)
    results["campaigns"] = len(campaigns)
    
    logger.info("\n[2/4] Fetching ad sets...")
    try:
        adsets = fetch_adsets(ad_account_id)
        results["adsets"] = len(adsets)
    except Exception as e:
        logger.warning(f"Could not fetch ad sets: {e}")
        adsets = []
    
    logger.info("\n[3/4] Fetching ads...")
    try:
        ads = fetch_ads(ad_account_id)
        results["ads"] = len(ads)
    except Exception as e:
        logger.warning(f"Could not fetch ads: {e}")
        ads = []
    
    logger.info(f"\n[4/4] Fetching insights (last {days} days)...")
    try:
        insights = fetch_insights(ad_account_id, days)
        results["insights"] = len(insights)
    except Exception as e:
        logger.warning(f"Could not fetch insights: {e}")
        insights = []
    
    # Save to database (unless dry run)
    if not dry_run:
        logger.info("\n[5/5] Saving to PostgreSQL...")
        
        from datasets.meta_ads.loader import (
            create_schema, insert_campaigns, insert_adsets, 
            insert_ads, insert_insights, get_db_url
        )
        from db.url import get_db_url
        
        db_url = get_db_url()
        
        # Create schema
        create_schema(db_url)
        
        # Insert data
        if campaigns:
            inserted = insert_campaigns(db_url, campaigns)
            logger.info(f"  ✓ Inserted {inserted} campaigns")
        
        if adsets:
            inserted = insert_adsets(db_url, adsets)
            logger.info(f"  ✓ Inserted {inserted} ad sets")
        
        if ads:
            inserted = insert_ads(db_url, ads)
            logger.info(f"  ✓ Inserted {inserted} ads")
        
        if insights:
            inserted = insert_insights(db_url, insights)
            logger.info(f"  ✓ Inserted {inserted} insight records")
    else:
        logger.info("\n[DRY RUN] Skipping database insert")
        logger.info(f"  Would insert {len(campaigns)} campaigns")
        logger.info(f"  Would insert {len(adsets)} ad sets")
        logger.info(f"  Would insert {len(ads)} ads")
        logger.info(f"  Would insert {len(insights)} insights")
    
    results["completed_at"] = datetime.now().isoformat()
    results["success"] = True
    
    logger.info("\n" + "=" * 60)
    logger.info("Sync Complete!")
    logger.info("=" * 60)
    
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Sync Meta Ads data to PostgreSQL"
    )
    parser.add_argument(
        "--days",
        type=int,
        default=30,
        help="Number of days of insights to fetch (default: 30)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch data but don't save to database"
    )
    
    args = parser.parse_args()
    
    results = sync_all(days=args.days, dry_run=args.dry_run)
    print(f"\nResults: {json.dumps(results, indent=2)}")


if __name__ == "__main__":
    main()
