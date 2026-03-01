-- Migration: Add full_result column to integration knowledge tables
-- Date: 2026-02-16
-- Purpose: Store full result content (not just summary) for deep analysis

-- Add full_result column to gmail_integration_knowledge
ALTER TABLE gmail_integration_knowledge
ADD COLUMN IF NOT EXISTS full_result TEXT;

COMMENT ON COLUMN gmail_integration_knowledge.full_result IS 'Full result content for deep analysis (stores complete data instead of just summary)';

-- Add full_result column to slack_integration_knowledge
ALTER TABLE slack_integration_knowledge
ADD COLUMN IF NOT EXISTS full_result TEXT;

COMMENT ON COLUMN slack_integration_knowledge.full_result IS 'Full result content for deep analysis (stores complete data instead of just summary)';

-- Add full_result column to googledocs_integration_knowledge
ALTER TABLE googledocs_integration_knowledge
ADD COLUMN IF NOT EXISTS full_result TEXT;

COMMENT ON COLUMN googledocs_integration_knowledge.full_result IS 'Full result content for deep analysis (stores complete data instead of just summary)';

-- Add full_result column to google_analytics_4_integration_knowledge
ALTER TABLE google_analytics_4_integration_knowledge
ADD COLUMN IF NOT EXISTS full_result TEXT;

COMMENT ON COLUMN google_analytics_4_integration_knowledge.full_result IS 'Full result content for deep analysis (stores complete data instead of just summary)';

-- Update full-text search index for Google Analytics 4 to include full_result
DROP INDEX IF EXISTS idx_google_analytics_4_fts;
CREATE INDEX idx_google_analytics_4_fts ON google_analytics_4_integration_knowledge
USING GIN(to_tsvector('english', use_case || ' ' || COALESCE(result_summary, '') || ' ' || COALESCE(full_result, '')));

-- Verify migration
SELECT
    'gmail_integration_knowledge' as table_name,
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_name = 'gmail_integration_knowledge'
AND column_name = 'full_result'

UNION ALL

SELECT
    'slack_integration_knowledge' as table_name,
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_name = 'slack_integration_knowledge'
AND column_name = 'full_result'

UNION ALL

SELECT
    'googledocs_integration_knowledge' as table_name,
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_name = 'googledocs_integration_knowledge'
AND column_name = 'full_result'

UNION ALL

SELECT
    'google_analytics_4_integration_knowledge' as table_name,
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_name = 'google_analytics_4_integration_knowledge'
AND column_name = 'full_result';
