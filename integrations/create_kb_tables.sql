-- Integration Knowledge Base Tables
-- Phase 2: Integration KB System
--
-- Creates knowledge base tables for each integration (Gmail, Slack, Google Docs)
-- Each table stores learned examples of successful integration actions
-- with vector embeddings for semantic search.

-- =============================================================================
-- Gmail Integration Knowledge Base
-- =============================================================================

CREATE TABLE IF NOT EXISTS gmail_integration_knowledge (
    id SERIAL PRIMARY KEY,

    -- Action Information
    action TEXT NOT NULL,                   -- Action name (e.g., 'GMAIL_FETCH_EMAILS')
    use_case TEXT NOT NULL,                 -- Natural language description (e.g., 'fetch latest sent email')

    -- Parameters
    params JSONB NOT NULL,                  -- Successful parameters used (e.g., {"q": "in:sent", "max_results": 1})

    -- Results
    result_summary TEXT,                    -- Brief summary of what was returned
    full_result TEXT,                       -- Full result content (for deep analysis)
    expected_result TEXT,                   -- What kind of result to expect

    -- Performance Metrics
    success_count INT DEFAULT 1,            -- How many times this has worked
    failure_count INT DEFAULT 0,            -- How many times this has failed
    avg_response_time_ms INT,               -- Average response time in milliseconds
    last_success_at TIMESTAMP,              -- Last successful execution

    -- Learning Metadata
    user_id TEXT,                           -- User who validated this (optional)
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    -- Notes and context
    notes TEXT,                             -- Additional notes or context
    categories TEXT[],                      -- Categories: ['read', 'search', 'unread']

    -- Vector Embedding for Semantic Search
    embedding vector(1536)                  -- OpenAI text-embedding-3-small dimension
);

-- Indexes for Gmail KB
CREATE INDEX IF NOT EXISTS idx_gmail_kb_action ON gmail_integration_knowledge(action);
CREATE INDEX IF NOT EXISTS idx_gmail_kb_use_case ON gmail_integration_knowledge USING gin(to_tsvector('english', use_case));
CREATE INDEX IF NOT EXISTS idx_gmail_kb_success_count ON gmail_integration_knowledge(success_count DESC);
CREATE INDEX IF NOT EXISTS idx_gmail_kb_embedding ON gmail_integration_knowledge USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
CREATE INDEX IF NOT EXISTS idx_gmail_kb_categories ON gmail_integration_knowledge USING gin(categories);

-- =============================================================================
-- Slack Integration Knowledge Base
-- =============================================================================

CREATE TABLE IF NOT EXISTS slack_integration_knowledge (
    id SERIAL PRIMARY KEY,

    -- Action Information
    action TEXT NOT NULL,
    use_case TEXT NOT NULL,

    -- Parameters
    params JSONB NOT NULL,

    -- Results
    result_summary TEXT,
    full_result TEXT,
    expected_result TEXT,

    -- Performance Metrics
    success_count INT DEFAULT 1,
    failure_count INT DEFAULT 0,
    avg_response_time_ms INT,
    last_success_at TIMESTAMP,

    -- Learning Metadata
    user_id TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    -- Notes and context
    notes TEXT,
    categories TEXT[],

    -- Vector Embedding
    embedding vector(1536)
);

-- Indexes for Slack KB
CREATE INDEX IF NOT EXISTS idx_slack_kb_action ON slack_integration_knowledge(action);
CREATE INDEX IF NOT EXISTS idx_slack_kb_use_case ON slack_integration_knowledge USING gin(to_tsvector('english', use_case));
CREATE INDEX IF NOT EXISTS idx_slack_kb_success_count ON slack_integration_knowledge(success_count DESC);
CREATE INDEX IF NOT EXISTS idx_slack_kb_embedding ON slack_integration_knowledge USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
CREATE INDEX IF NOT EXISTS idx_slack_kb_categories ON slack_integration_knowledge USING gin(categories);

-- =============================================================================
-- Google Docs Integration Knowledge Base
-- =============================================================================

CREATE TABLE IF NOT EXISTS googledocs_integration_knowledge (
    id SERIAL PRIMARY KEY,

    -- Action Information
    action TEXT NOT NULL,
    use_case TEXT NOT NULL,

    -- Parameters
    params JSONB NOT NULL,

    -- Results
    result_summary TEXT,
    full_result TEXT,
    expected_result TEXT,

    -- Performance Metrics
    success_count INT DEFAULT 1,
    failure_count INT DEFAULT 0,
    avg_response_time_ms INT,
    last_success_at TIMESTAMP,

    -- Learning Metadata
    user_id TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),

    -- Notes and context
    notes TEXT,
    categories TEXT[],

    -- Vector Embedding
    embedding vector(1536)
);

-- Indexes for Google Docs KB
CREATE INDEX IF NOT EXISTS idx_googledocs_kb_action ON googledocs_integration_knowledge(action);
CREATE INDEX IF NOT EXISTS idx_googledocs_kb_use_case ON googledocs_integration_knowledge USING gin(to_tsvector('english', use_case));
CREATE INDEX IF NOT EXISTS idx_googledocs_kb_success_count ON googledocs_integration_knowledge(success_count DESC);
CREATE INDEX IF NOT EXISTS idx_googledocs_kb_embedding ON googledocs_integration_knowledge USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
CREATE INDEX IF NOT EXISTS idx_googledocs_kb_categories ON googledocs_integration_knowledge USING gin(categories);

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
    embedding vector(1536),
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Indexes for Google Analytics 4
CREATE INDEX IF NOT EXISTS idx_google_analytics_4_action ON google_analytics_4_integration_knowledge(action);
CREATE INDEX IF NOT EXISTS idx_google_analytics_4_use_case ON google_analytics_4_integration_knowledge(use_case);
CREATE INDEX IF NOT EXISTS idx_google_analytics_4_categories ON google_analytics_4_integration_knowledge USING GIN(categories);
CREATE INDEX IF NOT EXISTS idx_google_analytics_4_success_count ON google_analytics_4_integration_knowledge(success_count DESC);
CREATE INDEX IF NOT EXISTS idx_google_analytics_4_embedding ON google_analytics_4_integration_knowledge USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- Full-text search index for Google Analytics 4
CREATE INDEX IF NOT EXISTS idx_google_analytics_4_fts ON google_analytics_4_integration_knowledge USING GIN(to_tsvector('english', use_case || ' ' || COALESCE(result_summary, '')));


-- =============================================================================
-- Helper Views
-- =============================================================================

-- View: All Integration Knowledge (Union of all tables)
CREATE OR REPLACE VIEW all_integration_knowledge AS
SELECT
    'gmail' as integration,
    id,
    action,
    use_case,
    params,
    result_summary,
    success_count,
    avg_response_time_ms,
    last_success_at,
    created_at,
    categories
FROM gmail_integration_knowledge
UNION ALL
SELECT
    'slack' as integration,
    id,
    action,
    use_case,
    params,
    result_summary,
    success_count,
    avg_response_time_ms,
    last_success_at,
    created_at,
    categories
FROM slack_integration_knowledge
UNION ALL
SELECT
    'googledocs' as integration,
    id,
    action,
    use_case,
    params,
    result_summary,
    success_count,
    avg_response_time_ms,
    last_success_at,
    created_at,
    categories
FROM googledocs_integration_knowledge
UNION ALL
SELECT
    'google_analytics_4' as integration,
    id,
    action,
    use_case,
    params,
    result_summary,
    success_count,
    avg_response_time_ms,
    last_success_at,
    created_at,
    categories
FROM google_analytics_4_integration_knowledge;

-- =============================================================================
-- Comments
-- =============================================================================

COMMENT ON TABLE gmail_integration_knowledge IS 'Knowledge base for Gmail integration - stores learned examples of successful actions';
COMMENT ON TABLE slack_integration_knowledge IS 'Knowledge base for Slack integration - stores learned examples of successful actions';
COMMENT ON TABLE googledocs_integration_knowledge IS 'Knowledge base for Google Docs integration - stores learned examples of successful actions';
COMMENT ON TABLE google_analytics_4_integration_knowledge IS 'Knowledge base for Google Analytics 4 integration - stores learned examples of successful analytics queries and event tracking';

COMMENT ON COLUMN gmail_integration_knowledge.action IS 'Action name (e.g., GMAIL_FETCH_EMAILS)';
COMMENT ON COLUMN gmail_integration_knowledge.use_case IS 'Natural language description of what this example does';
COMMENT ON COLUMN gmail_integration_knowledge.params IS 'JSON parameters that worked for this action';
COMMENT ON COLUMN gmail_integration_knowledge.success_count IS 'Number of times this pattern has been successful';
COMMENT ON COLUMN gmail_integration_knowledge.embedding IS 'Vector embedding for semantic search (1536 dimensions from OpenAI)';
