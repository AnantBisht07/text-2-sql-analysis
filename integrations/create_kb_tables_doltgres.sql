-- Integration Knowledge Base Tables (Doltgres + Qdrant Hybrid)
-- Vectors stored in Qdrant, metadata in Doltgres
-- Date: 2026-02-16

-- =============================================================================
-- Gmail Integration Knowledge Base
-- =============================================================================

CREATE TABLE IF NOT EXISTS gmail_integration_knowledge (
    id SERIAL PRIMARY KEY,

    -- Action Information
    action TEXT NOT NULL,                   -- Action name (e.g., 'GMAIL_FETCH_EMAILS')
    use_case TEXT NOT NULL,                 -- Natural language description

    -- Parameters
    params JSONB NOT NULL,                  -- Successful parameters used

    -- Results
    result_summary TEXT,                    -- Brief summary of what was returned
    full_result TEXT,                       -- Full result content (for deep analysis) [NEW!]
    expected_result TEXT,                   -- What kind of result to expect

    -- Performance Metrics
    success_count INT DEFAULT 1,            -- How many times this has worked
    failure_count INT DEFAULT 0,            -- How many times this has failed
    avg_response_time_ms INT,               -- Average response time in milliseconds
    last_success_at TIMESTAMP,              -- Last successful execution

    -- Learning Metadata
    user_id TEXT,                           -- User who validated this
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    -- Notes and context
    notes TEXT,                             -- Additional notes or context
    categories TEXT[],                      -- Categories: ['read', 'search', 'unread']

    -- Qdrant Link
    qdrant_point_id TEXT                    -- Link to Qdrant vector (stores embedding)
);

-- Indexes for Gmail KB
CREATE INDEX IF NOT EXISTS idx_gmail_kb_action ON gmail_integration_knowledge(action);
CREATE INDEX IF NOT EXISTS idx_gmail_kb_success_count ON gmail_integration_knowledge(success_count DESC);
CREATE INDEX IF NOT EXISTS idx_gmail_kb_qdrant_point ON gmail_integration_knowledge(qdrant_point_id);

-- =============================================================================
-- Slack Integration Knowledge Base
-- =============================================================================

CREATE TABLE IF NOT EXISTS slack_integration_knowledge (
    id SERIAL PRIMARY KEY,
    action TEXT NOT NULL,
    use_case TEXT NOT NULL,
    params JSONB NOT NULL,
    result_summary TEXT,
    full_result TEXT,
    expected_result TEXT,
    success_count INT DEFAULT 1,
    failure_count INT DEFAULT 0,
    avg_response_time_ms INT,
    last_success_at TIMESTAMP,
    user_id TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    notes TEXT,
    categories TEXT[],
    qdrant_point_id TEXT
);

CREATE INDEX IF NOT EXISTS idx_slack_kb_action ON slack_integration_knowledge(action);
CREATE INDEX IF NOT EXISTS idx_slack_kb_success_count ON slack_integration_knowledge(success_count DESC);
CREATE INDEX IF NOT EXISTS idx_slack_kb_qdrant_point ON slack_integration_knowledge(qdrant_point_id);

-- =============================================================================
-- Google Docs Integration Knowledge Base
-- =============================================================================

CREATE TABLE IF NOT EXISTS googledocs_integration_knowledge (
    id SERIAL PRIMARY KEY,
    action TEXT NOT NULL,
    use_case TEXT NOT NULL,
    params JSONB NOT NULL,
    result_summary TEXT,
    full_result TEXT,
    expected_result TEXT,
    success_count INT DEFAULT 1,
    failure_count INT DEFAULT 0,
    avg_response_time_ms INT,
    last_success_at TIMESTAMP,
    user_id TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    notes TEXT,
    categories TEXT[],
    qdrant_point_id TEXT
);

CREATE INDEX IF NOT EXISTS idx_googledocs_kb_action ON googledocs_integration_knowledge(action);
CREATE INDEX IF NOT EXISTS idx_googledocs_kb_success_count ON googledocs_integration_knowledge(success_count DESC);
CREATE INDEX IF NOT EXISTS idx_googledocs_kb_qdrant_point ON googledocs_integration_knowledge(qdrant_point_id);

-- =============================================================================
-- Google Analytics 4 Integration Knowledge Base
-- =============================================================================

CREATE TABLE IF NOT EXISTS google_analytics_4_integration_knowledge (
    id SERIAL PRIMARY KEY,
    action TEXT NOT NULL,
    use_case TEXT NOT NULL,
    params JSONB NOT NULL,
    result_summary TEXT,
    full_result TEXT,
    success_count INT DEFAULT 1,
    failure_count INT DEFAULT 0,
    avg_response_time_ms INT,
    last_success_at TIMESTAMP,
    categories TEXT[],
    qdrant_point_id TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_google_analytics_4_action ON google_analytics_4_integration_knowledge(action);
CREATE INDEX IF NOT EXISTS idx_google_analytics_4_success_count ON google_analytics_4_integration_knowledge(success_count DESC);
CREATE INDEX IF NOT EXISTS idx_google_analytics_4_qdrant_point ON google_analytics_4_integration_knowledge(qdrant_point_id);

-- =============================================================================
-- Helper Views
-- =============================================================================

CREATE OR REPLACE VIEW all_integration_knowledge AS
SELECT
    'gmail' as integration,
    id,
    action,
    use_case,
    params,
    result_summary,
    full_result,
    success_count,
    avg_response_time_ms,
    last_success_at,
    created_at,
    categories,
    qdrant_point_id
FROM gmail_integration_knowledge
UNION ALL
SELECT
    'slack' as integration,
    id,
    action,
    use_case,
    params,
    result_summary,
    full_result,
    success_count,
    avg_response_time_ms,
    last_success_at,
    created_at,
    categories,
    qdrant_point_id
FROM slack_integration_knowledge
UNION ALL
SELECT
    'googledocs' as integration,
    id,
    action,
    use_case,
    params,
    result_summary,
    full_result,
    success_count,
    avg_response_time_ms,
    last_success_at,
    created_at,
    categories,
    qdrant_point_id
FROM googledocs_integration_knowledge
UNION ALL
SELECT
    'google_analytics_4' as integration,
    id,
    action,
    use_case,
    params,
    result_summary,
    full_result,
    success_count,
    avg_response_time_ms,
    last_success_at,
    created_at,
    categories,
    qdrant_point_id
FROM google_analytics_4_integration_knowledge;

-- =============================================================================
-- Comments
-- =============================================================================

COMMENT ON TABLE gmail_integration_knowledge IS 'Knowledge base for Gmail integration - stores learned examples of successful actions (vectors in Qdrant)';
COMMENT ON TABLE slack_integration_knowledge IS 'Knowledge base for Slack integration - stores learned examples of successful actions (vectors in Qdrant)';
COMMENT ON TABLE googledocs_integration_knowledge IS 'Knowledge base for Google Docs integration - stores learned examples of successful actions (vectors in Qdrant)';
COMMENT ON TABLE google_analytics_4_integration_knowledge IS 'Knowledge base for Google Analytics 4 integration - stores learned examples of successful analytics queries (vectors in Qdrant)';

COMMENT ON COLUMN gmail_integration_knowledge.action IS 'Action name (e.g., GMAIL_FETCH_EMAILS)';
COMMENT ON COLUMN gmail_integration_knowledge.use_case IS 'Natural language description of what this example does';
COMMENT ON COLUMN gmail_integration_knowledge.params IS 'JSON parameters that worked for this action';
COMMENT ON COLUMN gmail_integration_knowledge.success_count IS 'Number of times this pattern has been successful';
COMMENT ON COLUMN gmail_integration_knowledge.full_result IS 'Full result content for deep analysis (embeddings generated from this)';
COMMENT ON COLUMN gmail_integration_knowledge.qdrant_point_id IS 'Link to vector embedding stored in Qdrant collection';
