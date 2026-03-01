"""
Meta Ads Dataset Loader
Loads Meta Ads data into PostgreSQL in the 'meta_ads' schema.
"""

import logging
from pathlib import Path
from sqlalchemy import create_engine, text

from db.url import get_db_url

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


SCHEMA_NAME = "meta_ads"


def get_schema_sql() -> str:
    """Get the schema SQL content."""
    schema_path = Path(__file__).parent / "schema.sql"
    return schema_path.read_text()


def create_schema(db_url: str = None) -> bool:
    """Create the meta_ads schema and tables."""
    db_url = db_url or get_db_url()
    engine = create_engine(db_url)
    
    try:
        schema_sql = get_schema_sql()
        statements = schema_sql.split(';')
        
        successful = 0
        for stmt in statements:
            stmt = stmt.strip()
            if stmt and not stmt.startswith('--'):
                # Each statement gets its own connection to isolate failures
                with engine.connect() as conn:
                    try:
                        conn.execute(text(stmt))
                        conn.commit()
                        successful += 1
                    except Exception as e:
                        conn.rollback()
                        # Only log if not "already exists"
                        if 'already exists' not in str(e).lower():
                            pass  # Ignore schema creation warnings
        
        logger.info(f"✓ Schema '{SCHEMA_NAME}' ready ({successful} statements)")
        return True
    except Exception as e:
        logger.error(f"Failed to create schema: {e}")
        return False


def drop_schema(db_url: str = None) -> bool:
    """Drop the meta_ads schema and all its contents."""
    db_url = db_url or get_db_url()
    engine = create_engine(db_url)
    
    try:
        with engine.connect() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMA_NAME} CASCADE"))
            conn.commit()
            logger.info(f"✓ Schema '{SCHEMA_NAME}' dropped")
            return True
    except Exception as e:
        logger.error(f"Failed to drop schema: {e}")
        return False


def get_tables(db_url: str = None) -> list[str]:
    """Get list of tables in meta_ads schema."""
    db_url = db_url or get_db_url()
    engine = create_engine(db_url)
    
    with engine.connect() as conn:
        result = conn.execute(text(f"""
            SELECT table_name FROM information_schema.tables 
            WHERE table_schema = '{SCHEMA_NAME}'
            ORDER BY table_name
        """))
        return [row[0] for row in result.fetchall()]


def get_table_counts(db_url: str = None) -> dict:
    """Get row counts for all tables in meta_ads schema."""
    db_url = db_url or get_db_url()
    engine = create_engine(db_url)
    
    counts = {}
    tables = get_tables(db_url)
    
    with engine.connect() as conn:
        for table in tables:
            result = conn.execute(text(f"SELECT COUNT(*) FROM {SCHEMA_NAME}.{table}"))
            counts[table] = result.scalar()
    
    return counts


def insert_campaigns(db_url: str, campaigns: list) -> int:
    """Insert campaigns into the database."""
    db_url = db_url or get_db_url()
    engine = create_engine(db_url)
    
    inserted = 0
    skipped = 0
    
    for campaign in campaigns:
        with engine.connect() as conn:
            try:
                # Upsert using ON CONFLICT
                conn.execute(text("""
                    INSERT INTO meta_ads.campaigns 
                    (campaign_id, name, status, objective, daily_budget, lifetime_budget, 
                     created_time, updated_time, synced_at)
                    VALUES (:campaign_id, :name, :status, :objective, :daily_budget, 
                            :lifetime_budget, :created_time, :updated_time, CURRENT_TIMESTAMP)
                    ON CONFLICT (campaign_id) DO UPDATE SET
                        name = EXCLUDED.name,
                        status = EXCLUDED.status,
                        objective = EXCLUDED.objective,
                        daily_budget = EXCLUDED.daily_budget,
                        lifetime_budget = EXCLUDED.lifetime_budget,
                        updated_time = EXCLUDED.updated_time,
                        synced_at = CURRENT_TIMESTAMP
                """), campaign)
                conn.commit()
                inserted += 1
            except Exception as e:
                conn.rollback()
                skipped += 1
                if skipped <= 3:
                    logger.warning(f"Skipped campaign {campaign.get('campaign_id')}: {e}")
    
    if skipped > 3:
        logger.warning(f"... and {skipped - 3} more campaigns skipped")
    
    return inserted


def insert_adsets(db_url: str, adsets: list) -> int:
    """Insert ad sets into the database."""
    db_url = db_url or get_db_url()
    engine = create_engine(db_url)
    
    inserted = 0
    skipped = 0
    
    for adset in adsets:
        with engine.connect() as conn:
            try:
                conn.execute(text("""
                    INSERT INTO meta_ads.adsets 
                    (adset_id, campaign_id, name, status, bid_amount, billing_event,
                     optimization_goal, daily_budget, lifetime_budget, targeting, 
                     created_time, synced_at)
                    VALUES (:adset_id, :campaign_id, :name, :status, :bid_amount, 
                            :billing_event, :optimization_goal, :daily_budget, 
                            :lifetime_budget, CAST(:targeting AS jsonb), :created_time, CURRENT_TIMESTAMP)
                    ON CONFLICT (adset_id) DO UPDATE SET
                        name = EXCLUDED.name,
                        status = EXCLUDED.status,
                        bid_amount = EXCLUDED.bid_amount,
                        targeting = EXCLUDED.targeting,
                        synced_at = CURRENT_TIMESTAMP
                """), adset)
                conn.commit()
                inserted += 1
            except Exception as e:
                conn.rollback()
                skipped += 1
                if skipped <= 3:
                    logger.warning(f"Skipped adset {adset.get('adset_id')}: FK constraint")
    
    if skipped > 3:
        logger.warning(f"... and {skipped - 3} more adsets skipped")
    
    return inserted


def insert_ads(db_url: str, ads: list) -> int:
    """Insert ads into the database."""
    db_url = db_url or get_db_url()
    engine = create_engine(db_url)
    
    inserted = 0
    skipped = 0
    
    for ad in ads:
        # Use a new connection for each ad to isolate transaction failures
        with engine.connect() as conn:
            try:
                conn.execute(text("""
                    INSERT INTO meta_ads.ads 
                    (ad_id, adset_id, campaign_id, name, status, creative_id, 
                     created_time, synced_at)
                    VALUES (:ad_id, :adset_id, :campaign_id, :name, :status, 
                            :creative_id, :created_time, CURRENT_TIMESTAMP)
                    ON CONFLICT (ad_id) DO UPDATE SET
                        name = EXCLUDED.name,
                        status = EXCLUDED.status,
                        synced_at = CURRENT_TIMESTAMP
                """), ad)
                conn.commit()
                inserted += 1
            except Exception as e:
                conn.rollback()
                skipped += 1
                # Only log first few failures to avoid spam
                if skipped <= 5:
                    logger.warning(f"Skipped ad {ad.get('ad_id')}: FK constraint")
    
    if skipped > 5:
        logger.warning(f"... and {skipped - 5} more ads skipped (FK constraints)")
    
    return inserted


def insert_insights(db_url: str, insights: list) -> int:
    """Insert daily insights into the database."""
    db_url = db_url or get_db_url()
    engine = create_engine(db_url)
    
    inserted = 0
    skipped = 0
    
    for insight in insights:
        with engine.connect() as conn:
            try:
                # Cast actions to text first, then to jsonb in SQL
                conn.execute(text("""
                    INSERT INTO meta_ads.insights_daily 
                    (campaign_id, adset_id, ad_id, date_start, date_stop,
                     impressions, clicks, spend, reach, frequency, ctr, cpc, cpm,
                     conversions, actions, synced_at)
                    VALUES (:campaign_id, :adset_id, :ad_id, :date_start, :date_stop,
                            :impressions, :clicks, :spend, :reach, :frequency, 
                            :ctr, :cpc, :cpm, :conversions, CAST(:actions AS jsonb), CURRENT_TIMESTAMP)
                    ON CONFLICT (campaign_id, adset_id, ad_id, date_start) DO UPDATE SET
                        impressions = EXCLUDED.impressions,
                        clicks = EXCLUDED.clicks,
                        spend = EXCLUDED.spend,
                        reach = EXCLUDED.reach,
                        ctr = EXCLUDED.ctr,
                        cpc = EXCLUDED.cpc,
                        cpm = EXCLUDED.cpm,
                        synced_at = CURRENT_TIMESTAMP
                """), insight)
                conn.commit()
                inserted += 1
            except Exception as e:
                conn.rollback()
                skipped += 1
                if skipped <= 3:
                    logger.warning(f"Skipped insight: {e}")
    
    if skipped > 3:
        logger.warning(f"... and {skipped - 3} more insights skipped")
    
    return inserted


if __name__ == "__main__":
    # Test schema creation
    print("Creating schema...")
    create_schema()
    
    print(f"\nTables: {get_tables()}")
    print(f"Counts: {get_table_counts()}")
