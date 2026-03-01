-- Meta Ads Schema for Doltgres
-- Facebook/Meta advertising campaign data

CREATE SCHEMA IF NOT EXISTS meta_ads;

-- Campaigns table
CREATE TABLE IF NOT EXISTS meta_ads.campaigns (
    campaign_id VARCHAR PRIMARY KEY,
    campaign_name VARCHAR NOT NULL,
    account_id VARCHAR,
    account_name VARCHAR,
    status VARCHAR, -- ACTIVE, PAUSED, ARCHIVED
    objective VARCHAR, -- REACH, TRAFFIC, CONVERSIONS, etc.
    budget_type VARCHAR, -- DAILY, LIFETIME
    daily_budget DECIMAL(10, 2),
    lifetime_budget DECIMAL(10, 2),
    start_date DATE,
    end_date DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Ad Sets table
CREATE TABLE IF NOT EXISTS meta_ads.ad_sets (
    ad_set_id VARCHAR PRIMARY KEY,
    ad_set_name VARCHAR NOT NULL,
    campaign_id VARCHAR REFERENCES meta_ads.campaigns(campaign_id),
    status VARCHAR,
    optimization_goal VARCHAR,
    billing_event VARCHAR,
    bid_amount DECIMAL(10, 2),
    daily_budget DECIMAL(10, 2),
    lifetime_budget DECIMAL(10, 2),
    targeting JSONB, -- Store targeting criteria as JSON
    start_date TIMESTAMP,
    end_date TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Ads table
CREATE TABLE IF NOT EXISTS meta_ads.ads (
    ad_id VARCHAR PRIMARY KEY,
    ad_name VARCHAR NOT NULL,
    ad_set_id VARCHAR REFERENCES meta_ads.ad_sets(ad_set_id),
    campaign_id VARCHAR REFERENCES meta_ads.campaigns(campaign_id),
    status VARCHAR,
    creative_type VARCHAR, -- IMAGE, VIDEO, CAROUSEL, COLLECTION
    headline VARCHAR,
    description TEXT,
    call_to_action VARCHAR,
    link_url VARCHAR,
    image_url VARCHAR,
    video_url VARCHAR,
    creative_data JSONB, -- Store full creative details as JSON
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Performance Metrics table (daily aggregated)
CREATE TABLE IF NOT EXISTS meta_ads.performance_metrics (
    metric_id SERIAL PRIMARY KEY,
    date DATE NOT NULL,
    campaign_id VARCHAR REFERENCES meta_ads.campaigns(campaign_id),
    ad_set_id VARCHAR REFERENCES meta_ads.ad_sets(ad_set_id),
    ad_id VARCHAR REFERENCES meta_ads.ads(ad_id),

    -- Delivery metrics
    impressions INTEGER DEFAULT 0,
    reach INTEGER DEFAULT 0,
    frequency DECIMAL(10, 2) DEFAULT 0,

    -- Engagement metrics
    clicks INTEGER DEFAULT 0,
    ctr DECIMAL(10, 4) DEFAULT 0, -- Click-through rate
    link_clicks INTEGER DEFAULT 0,

    -- Conversion metrics
    conversions INTEGER DEFAULT 0,
    conversion_value DECIMAL(10, 2) DEFAULT 0,

    -- Cost metrics
    spend DECIMAL(10, 2) DEFAULT 0,
    cpc DECIMAL(10, 4) DEFAULT 0, -- Cost per click
    cpm DECIMAL(10, 4) DEFAULT 0, -- Cost per 1000 impressions
    cost_per_conversion DECIMAL(10, 4) DEFAULT 0,

    -- Video metrics (if applicable)
    video_views INTEGER DEFAULT 0,
    video_completion_rate DECIMAL(10, 4) DEFAULT 0,

    -- Additional metrics
    actions JSONB, -- Store detailed actions as JSON
    metadata JSONB, -- Store additional metadata

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    -- Unique constraint to prevent duplicate metrics
    UNIQUE(date, campaign_id, ad_set_id, ad_id)
);

-- Audience Insights table
CREATE TABLE IF NOT EXISTS meta_ads.audience_insights (
    insight_id SERIAL PRIMARY KEY,
    date DATE NOT NULL,
    campaign_id VARCHAR REFERENCES meta_ads.campaigns(campaign_id),
    age_range VARCHAR,
    gender VARCHAR,
    country VARCHAR,
    region VARCHAR,
    impressions INTEGER DEFAULT 0,
    clicks INTEGER DEFAULT 0,
    spend DECIMAL(10, 2) DEFAULT 0,
    conversions INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for better query performance
CREATE INDEX IF NOT EXISTS idx_campaigns_status ON meta_ads.campaigns(status);
CREATE INDEX IF NOT EXISTS idx_campaigns_dates ON meta_ads.campaigns(start_date, end_date);
CREATE INDEX IF NOT EXISTS idx_ad_sets_campaign ON meta_ads.ad_sets(campaign_id);
CREATE INDEX IF NOT EXISTS idx_ads_campaign ON meta_ads.ads(campaign_id);
CREATE INDEX IF NOT EXISTS idx_ads_ad_set ON meta_ads.ads(ad_set_id);
CREATE INDEX IF NOT EXISTS idx_performance_date ON meta_ads.performance_metrics(date);
CREATE INDEX IF NOT EXISTS idx_performance_campaign ON meta_ads.performance_metrics(campaign_id);
CREATE INDEX IF NOT EXISTS idx_audience_date ON meta_ads.audience_insights(date);

-- Sample data for testing
INSERT INTO meta_ads.campaigns (campaign_id, campaign_name, account_id, account_name, status, objective, budget_type, daily_budget, start_date) VALUES
('camp_001', 'Summer Sale 2024', 'acc_123', 'OpenAnalyst Marketing', 'ACTIVE', 'CONVERSIONS', 'DAILY', 100.00, '2024-06-01'),
('camp_002', 'Product Launch Campaign', 'acc_123', 'OpenAnalyst Marketing', 'ACTIVE', 'REACH', 'DAILY', 150.00, '2024-07-01'),
('camp_003', 'Retargeting Campaign', 'acc_123', 'OpenAnalyst Marketing', 'PAUSED', 'TRAFFIC', 'DAILY', 75.00, '2024-08-01')
ON CONFLICT (campaign_id) DO NOTHING;

INSERT INTO meta_ads.performance_metrics (date, campaign_id, impressions, reach, clicks, spend, conversions) VALUES
('2024-06-15', 'camp_001', 125000, 85000, 3200, 95.50, 45),
('2024-06-16', 'camp_001', 132000, 91000, 3450, 98.20, 52),
('2024-07-10', 'camp_002', 285000, 190000, 8500, 145.00, 120),
('2024-07-11', 'camp_002', 295000, 198000, 8950, 148.75, 135)
ON CONFLICT (date, campaign_id, ad_set_id, ad_id) DO NOTHING;

COMMENT ON SCHEMA meta_ads IS 'Facebook/Meta advertising campaign data with performance metrics';
COMMENT ON TABLE meta_ads.campaigns IS 'Campaign-level configuration and settings';
COMMENT ON TABLE meta_ads.performance_metrics IS 'Daily aggregated performance metrics for campaigns, ad sets, and ads';
