"""
Quick script to create meta_ads schema and tables.
Run directly: python datasets/meta_ads/create_schema.py
"""

import os
from sqlalchemy import create_engine, text
from db.url import get_db_url

def create_meta_ads_tables():
    """Create meta_ads schema and tables."""
    db_url = get_db_url()
    engine = create_engine(db_url)
    
    with engine.connect() as conn:
        # Create schema
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS meta_ads"))
        conn.commit()
        print("✓ Schema created")
        
        # Campaigns table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS meta_ads.campaigns (
                campaign_id VARCHAR(50) PRIMARY KEY,
                name VARCHAR(500),
                status VARCHAR(50),
                objective VARCHAR(100),
                daily_budget DECIMAL(15,2),
                lifetime_budget DECIMAL(15,2),
                budget_remaining DECIMAL(15,2),
                created_time TIMESTAMP,
                updated_time TIMESTAMP,
                start_time TIMESTAMP,
                stop_time TIMESTAMP,
                synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        conn.commit()
        print("✓ Campaigns table created")
        
        # Adsets table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS meta_ads.adsets (
                adset_id VARCHAR(50) PRIMARY KEY,
                campaign_id VARCHAR(50) REFERENCES meta_ads.campaigns(campaign_id),
                name VARCHAR(500),
                status VARCHAR(50),
                bid_amount DECIMAL(15,2),
                billing_event VARCHAR(50),
                optimization_goal VARCHAR(100),
                daily_budget DECIMAL(15,2),
                lifetime_budget DECIMAL(15,2),
                targeting JSONB,
                created_time TIMESTAMP,
                updated_time TIMESTAMP,
                synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        conn.commit()
        print("✓ Adsets table created")
        
        # Ads table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS meta_ads.ads (
                ad_id VARCHAR(50) PRIMARY KEY,
                adset_id VARCHAR(50) REFERENCES meta_ads.adsets(adset_id),
                campaign_id VARCHAR(50) REFERENCES meta_ads.campaigns(campaign_id),
                name VARCHAR(500),
                status VARCHAR(50),
                creative_id VARCHAR(50),
                created_time TIMESTAMP,
                updated_time TIMESTAMP,
                synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """))
        conn.commit()
        print("✓ Ads table created")
        
        # Insights table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS meta_ads.insights_daily (
                id SERIAL PRIMARY KEY,
                campaign_id VARCHAR(50) REFERENCES meta_ads.campaigns(campaign_id),
                adset_id VARCHAR(50),
                ad_id VARCHAR(50),
                date_start DATE,
                date_stop DATE,
                impressions BIGINT DEFAULT 0,
                clicks BIGINT DEFAULT 0,
                spend DECIMAL(15,4) DEFAULT 0,
                reach BIGINT DEFAULT 0,
                frequency DECIMAL(10,4),
                ctr DECIMAL(10,6),
                cpc DECIMAL(10,4),
                cpm DECIMAL(10,4),
                cpp DECIMAL(10,4),
                conversions INTEGER DEFAULT 0,
                cost_per_conversion DECIMAL(10,4),
                actions JSONB,
                synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(campaign_id, adset_id, ad_id, date_start)
            )
        """))
        conn.commit()
        print("✓ Insights table created")
        
        # Check tables
        result = conn.execute(text("""
            SELECT table_name FROM information_schema.tables 
            WHERE table_schema = 'meta_ads'
            ORDER BY table_name
        """))
        tables = [row[0] for row in result.fetchall()]
        print(f"\n✓ Tables in meta_ads: {tables}")


if __name__ == "__main__":
    create_meta_ads_tables()
