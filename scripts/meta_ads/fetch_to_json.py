"""
Meta Ads Data Fetcher
Fetches data from Meta Ads API and saves to JSON files locally.
Separate from database loading to avoid rate limit issues.

Usage:
    python -m scripts.meta_ads.fetch_to_json
    python -m scripts.meta_ads.fetch_to_json --days 180
    python -m scripts.meta_ads.fetch_to_json --only insights
"""

import os
import sys
import json
import argparse
import logging
from pathlib import Path
from datetime import datetime, timedelta
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

# Load environment variables
env_path = Path(__file__).parent / ".env"
if env_path.exists():
    load_dotenv(env_path)

# Output directory for JSON files
DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)


def get_credentials():
    """Get Meta API credentials."""
    app_id = os.getenv("META_APP_ID")
    app_secret = os.getenv("META_APP_SECRET")
    access_token = os.getenv("META_ACCESS_TOKEN")
    ad_account_id = os.getenv("META_AD_ACCOUNT_ID")
    
    if not all([app_id, app_secret, access_token, ad_account_id]):
        logger.error("Missing credentials in .env file")
        sys.exit(1)
    
    if not ad_account_id.startswith("act_"):
        ad_account_id = f"act_{ad_account_id}"
    
    return app_id, app_secret, access_token, ad_account_id


def init_api():
    """Initialize Meta Ads API."""
    from facebook_business.api import FacebookAdsApi
    app_id, app_secret, access_token, ad_account_id = get_credentials()
    FacebookAdsApi.init(app_id, app_secret, access_token)
    logger.info("✓ API initialized")
    return ad_account_id


def fetch_and_save_campaigns(ad_account_id: str) -> int:
    """Fetch campaigns and save to JSON."""
    from facebook_business.adobjects.adaccount import AdAccount
    
    logger.info("Fetching campaigns...")
    account = AdAccount(ad_account_id)
    campaigns = account.get_campaigns(fields=[
        'id', 'name', 'status', 'objective',
        'daily_budget', 'lifetime_budget',
        'created_time', 'updated_time'
    ])
    
    data = []
    for camp in campaigns:
        data.append({
            "campaign_id": camp.get("id"),
            "name": camp.get("name"),
            "status": camp.get("status"),
            "objective": camp.get("objective"),
            "daily_budget": float(camp.get("daily_budget") or 0) / 100,
            "lifetime_budget": float(camp.get("lifetime_budget") or 0) / 100,
            "created_time": camp.get("created_time"),
            "updated_time": camp.get("updated_time"),
        })
    
    out_file = DATA_DIR / "campaigns.json"
    with open(out_file, "w") as f:
        json.dump(data, f, indent=2)
    
    logger.info(f"✓ Saved {len(data)} campaigns to {out_file}")
    return len(data)


def fetch_and_save_adsets(ad_account_id: str) -> int:
    """Fetch ad sets and save to JSON."""
    from facebook_business.adobjects.adaccount import AdAccount
    
    logger.info("Fetching ad sets...")
    account = AdAccount(ad_account_id)
    adsets = account.get_ad_sets(fields=[
        'id', 'campaign_id', 'name', 'status',
        'bid_amount', 'billing_event', 'optimization_goal',
        'daily_budget', 'lifetime_budget', 'targeting',
        'created_time'
    ])
    
    data = []
    for adset in adsets:
        targeting = adset.get("targeting")
        try:
            targeting_json = json.dumps(dict(targeting)) if targeting else None
        except:
            targeting_json = None
            
        data.append({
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
    
    out_file = DATA_DIR / "adsets.json"
    with open(out_file, "w") as f:
        json.dump(data, f, indent=2)
    
    logger.info(f"✓ Saved {len(data)} ad sets to {out_file}")
    return len(data)


def fetch_and_save_ads(ad_account_id: str) -> int:
    """Fetch ads and save to JSON."""
    from facebook_business.adobjects.adaccount import AdAccount
    
    logger.info("Fetching ads...")
    account = AdAccount(ad_account_id)
    ads = account.get_ads(fields=[
        'id', 'adset_id', 'campaign_id', 'name', 'status',
        'creative', 'created_time'
    ])
    
    data = []
    for ad in ads:
        creative = ad.get("creative")
        data.append({
            "ad_id": ad.get("id"),
            "adset_id": ad.get("adset_id"),
            "campaign_id": ad.get("campaign_id"),
            "name": ad.get("name"),
            "status": ad.get("status"),
            "creative_id": creative.get("id") if creative else None,
            "created_time": ad.get("created_time"),
        })
    
    out_file = DATA_DIR / "ads.json"
    with open(out_file, "w") as f:
        json.dump(data, f, indent=2)
    
    logger.info(f"✓ Saved {len(data)} ads to {out_file}")
    return len(data)


def fetch_and_save_insights(ad_account_id: str, days: int = 180) -> int:
    """Fetch insights and save to JSON."""
    from facebook_business.adobjects.adaccount import AdAccount
    
    logger.info(f"Fetching insights (last {days} days)...")
    account = AdAccount(ad_account_id)
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=days)
    
    insights = account.get_insights(
        params={
            'time_range': {
                'since': start_date.strftime('%Y-%m-%d'),
                'until': end_date.strftime('%Y-%m-%d')
            },
            'level': 'campaign',
            'time_increment': 1,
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
    
    data = []
    for insight in insights:
        actions = insight.get("actions")
        conversions = 0
        if actions:
            for action in actions:
                if action.get("action_type") in ["lead", "purchase", "complete_registration"]:
                    conversions += int(action.get("value", 0))
        
        data.append({
            "campaign_id": insight.get("campaign_id"),
            "campaign_name": insight.get("campaign_name"),
            "adset_id": None,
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
    
    out_file = DATA_DIR / "insights.json"
    with open(out_file, "w") as f:
        json.dump(data, f, indent=2)
    
    logger.info(f"✓ Saved {len(data)} insight records to {out_file}")
    return len(data)


def main():
    parser = argparse.ArgumentParser(description="Fetch Meta Ads data to JSON files")
    parser.add_argument("--days", type=int, default=180, help="Days of insights (default: 180)")
    parser.add_argument("--only", choices=["campaigns", "adsets", "ads", "insights"], 
                       help="Fetch only specific data type")
    args = parser.parse_args()
    
    logger.info("=" * 60)
    logger.info("Meta Ads Data Fetcher")
    logger.info(f"Output directory: {DATA_DIR}")
    logger.info("=" * 60)
    
    ad_account_id = init_api()
    
    results = {}
    
    if args.only is None or args.only == "campaigns":
        try:
            results["campaigns"] = fetch_and_save_campaigns(ad_account_id)
        except Exception as e:
            logger.error(f"✗ Campaigns failed: {e}")
    
    if args.only is None or args.only == "adsets":
        try:
            results["adsets"] = fetch_and_save_adsets(ad_account_id)
        except Exception as e:
            logger.error(f"✗ Ad sets failed: {e}")
    
    if args.only is None or args.only == "ads":
        try:
            results["ads"] = fetch_and_save_ads(ad_account_id)
        except Exception as e:
            logger.error(f"✗ Ads failed: {e}")
    
    if args.only is None or args.only == "insights":
        try:
            results["insights"] = fetch_and_save_insights(ad_account_id, args.days)
        except Exception as e:
            logger.error(f"✗ Insights failed: {e}")
    
    logger.info("\n" + "=" * 60)
    logger.info("Complete! Files saved to:")
    for f in DATA_DIR.glob("*.json"):
        logger.info(f"  {f}")
    logger.info("=" * 60)
    
    return results


if __name__ == "__main__":
    main()
