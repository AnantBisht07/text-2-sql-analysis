-- ============================================================================
-- OpenAnalyst API Usage Analytics Schema
-- Purpose: Store and analyze API key usage, user behavior, and cost metrics
-- Created: 2026-01-31
-- ============================================================================

-- Create analytics schema
CREATE SCHEMA IF NOT EXISTS analytics;

-- ============================================================================
-- Table: daily_usage
-- Purpose: Daily aggregated usage statistics (requests and credits)
-- ============================================================================
CREATE TABLE IF NOT EXISTS analytics.daily_usage (
    id SERIAL PRIMARY KEY,
    date DATE NOT NULL UNIQUE,
    total_requests INTEGER NOT NULL,
    total_credits DECIMAL(10, 2) NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Add index for date-based queries
CREATE INDEX IF NOT EXISTS idx_daily_usage_date ON analytics.daily_usage(date DESC);

-- ============================================================================
-- Table: api_keys
-- Purpose: API key performance and cost tracking
-- ============================================================================
CREATE TABLE IF NOT EXISTS analytics.api_keys (
    id SERIAL PRIMARY KEY,
    key_number INTEGER NOT NULL,
    key_name VARCHAR(255) NOT NULL,
    key_prefix VARCHAR(50) NOT NULL,
    status VARCHAR(50) NOT NULL,
    usage_dollars DECIMAL(10, 4) DEFAULT 0,
    limit_dollars VARCHAR(50),
    balance_dollars VARCHAR(50),
    is_free_tier VARCHAR(10),
    rate_limit VARCHAR(50),
    snapshot_date DATE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(key_name, snapshot_date)
);

-- Add indexes
CREATE INDEX IF NOT EXISTS idx_api_keys_status ON analytics.api_keys(status);
CREATE INDEX IF NOT EXISTS idx_api_keys_snapshot_date ON analytics.api_keys(snapshot_date DESC);

-- ============================================================================
-- Table: top_users
-- Purpose: Track power users and their usage patterns
-- ============================================================================
CREATE TABLE IF NOT EXISTS analytics.top_users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    total_requests INTEGER NOT NULL,
    total_credits DECIMAL(10, 2) NOT NULL,
    snapshot_date DATE NOT NULL,
    rank INTEGER,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(email, snapshot_date)
);

-- Add indexes
CREATE INDEX IF NOT EXISTS idx_top_users_email ON analytics.top_users(email);
CREATE INDEX IF NOT EXISTS idx_top_users_snapshot_date ON analytics.top_users(snapshot_date DESC);
CREATE INDEX IF NOT EXISTS idx_top_users_rank ON analytics.top_users(rank);

-- ============================================================================
-- Table: user_breakdown
-- Purpose: User segmentation (test vs genuine users)
-- ============================================================================
CREATE TABLE IF NOT EXISTS analytics.user_breakdown (
    id SERIAL PRIMARY KEY,
    metric VARCHAR(100) NOT NULL,
    total INTEGER,
    test_users INTEGER,
    genuine_users INTEGER,
    snapshot_date DATE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(metric, snapshot_date)
);

-- Add index
CREATE INDEX IF NOT EXISTS idx_user_breakdown_snapshot_date ON analytics.user_breakdown(snapshot_date DESC);

-- ============================================================================
-- Create materialized view: weekly_aggregates
-- Purpose: Pre-compute weekly statistics for faster queries
-- ============================================================================
CREATE MATERIALIZED VIEW IF NOT EXISTS analytics.weekly_aggregates AS
SELECT
    DATE_TRUNC('week', date) as week_start,
    COUNT(*) as days_in_week,
    SUM(total_requests) as weekly_requests,
    SUM(total_credits) as weekly_credits,
    AVG(total_requests) as avg_daily_requests,
    AVG(total_credits) as avg_daily_credits,
    MAX(total_requests) as peak_daily_requests,
    MIN(total_requests) as min_daily_requests,
    STDDEV(total_requests) as stddev_requests
FROM analytics.daily_usage
GROUP BY DATE_TRUNC('week', date)
ORDER BY week_start DESC;

-- Add index on materialized view
CREATE INDEX IF NOT EXISTS idx_weekly_agg_week ON analytics.weekly_aggregates(week_start DESC);

-- ============================================================================
-- Helpful functions for analytics
-- ============================================================================

-- Function to refresh weekly aggregates
CREATE OR REPLACE FUNCTION analytics.refresh_weekly_aggregates()
RETURNS void AS $$
BEGIN
    REFRESH MATERIALIZED VIEW analytics.weekly_aggregates;
END;
$$ LANGUAGE plpgsql;

-- Function to calculate cost efficiency (credits per request)
CREATE OR REPLACE FUNCTION analytics.cost_efficiency(
    p_credits DECIMAL,
    p_requests INTEGER
)
RETURNS DECIMAL AS $$
BEGIN
    IF p_requests = 0 THEN
        RETURN 0;
    END IF;
    RETURN ROUND(p_credits / p_requests, 4);
END;
$$ LANGUAGE plpgsql IMMUTABLE;

-- ============================================================================
-- Grant permissions (adjust as needed)
-- ============================================================================
-- GRANT USAGE ON SCHEMA analytics TO your_user;
-- GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA analytics TO your_user;
-- GRANT SELECT ON ALL SEQUENCES IN SCHEMA analytics TO your_user;

-- ============================================================================
-- Success message
-- ============================================================================
DO $$
BEGIN
    RAISE NOTICE '✅ Analytics schema created successfully';
    RAISE NOTICE '📊 Tables: daily_usage, api_keys, top_users, user_breakdown';
    RAISE NOTICE '📈 Materialized View: weekly_aggregates';
    RAISE NOTICE '🔧 Functions: refresh_weekly_aggregates(), cost_efficiency()';
END $$;
