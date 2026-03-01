-- Meta Ads PostgreSQL Schema
-- Creates tables to store Meta Ads data for Text-to-SQL agent

-- Create schema
CREATE SCHEMA IF NOT EXISTS meta_ads;

-- ============================================================================
-- Campaigns Table
-- ============================================================================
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
);

COMMENT ON TABLE meta_ads.campaigns IS 'Meta Ads campaigns - top level container for ad sets and ads';
COMMENT ON COLUMN meta_ads.campaigns.campaign_id IS 'Unique campaign ID from Meta';
COMMENT ON COLUMN meta_ads.campaigns.objective IS 'Campaign objective: OUTCOME_LEADS, OUTCOME_TRAFFIC, OUTCOME_SALES, etc.';
COMMENT ON COLUMN meta_ads.campaigns.daily_budget IS 'Daily budget in account currency (in cents, divide by 100 for dollars)';

-- ============================================================================
-- Ad Sets Table
-- ============================================================================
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
);

COMMENT ON TABLE meta_ads.adsets IS 'Ad sets - groups of ads with shared targeting and budget';
COMMENT ON COLUMN meta_ads.adsets.targeting IS 'JSON object containing targeting criteria (age, location, interests, etc.)';
COMMENT ON COLUMN meta_ads.adsets.optimization_goal IS 'What the ad set optimizes for: LEAD_GENERATION, LINK_CLICKS, etc.';

-- ============================================================================
-- Ads Table  
-- ============================================================================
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
);

COMMENT ON TABLE meta_ads.ads IS 'Individual ads with creative content';

-- ============================================================================
-- Daily Insights Table
-- ============================================================================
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
);

COMMENT ON TABLE meta_ads.insights_daily IS 'Daily performance metrics for campaigns, adsets, and ads';
COMMENT ON COLUMN meta_ads.insights_daily.spend IS 'Amount spent in account currency';
COMMENT ON COLUMN meta_ads.insights_daily.ctr IS 'Click-through rate (clicks / impressions)';
COMMENT ON COLUMN meta_ads.insights_daily.cpc IS 'Cost per click';
COMMENT ON COLUMN meta_ads.insights_daily.cpm IS 'Cost per 1000 impressions';
COMMENT ON COLUMN meta_ads.insights_daily.actions IS 'JSON array of action types and counts (leads, purchases, etc.)';

-- ============================================================================
-- Indexes for common queries
-- ============================================================================
CREATE INDEX IF NOT EXISTS idx_campaigns_status ON meta_ads.campaigns(status);
CREATE INDEX IF NOT EXISTS idx_campaigns_objective ON meta_ads.campaigns(objective);
CREATE INDEX IF NOT EXISTS idx_adsets_campaign ON meta_ads.adsets(campaign_id);
CREATE INDEX IF NOT EXISTS idx_ads_adset ON meta_ads.ads(adset_id);
CREATE INDEX IF NOT EXISTS idx_ads_campaign ON meta_ads.ads(campaign_id);
CREATE INDEX IF NOT EXISTS idx_insights_date ON meta_ads.insights_daily(date_start);
CREATE INDEX IF NOT EXISTS idx_insights_campaign_date ON meta_ads.insights_daily(campaign_id, date_start);
