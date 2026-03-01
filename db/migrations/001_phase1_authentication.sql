-- ============================================================================
-- Phase 1 Migration: Authentication & Project Isolation
-- ============================================================================
-- Purpose: Add multi-tenancy support with project-based isolation
-- Author: Phase 1 Implementation
-- Date: 2026-01-27
-- ============================================================================

BEGIN;

-- Create ai schema if it doesn't exist
CREATE SCHEMA IF NOT EXISTS ai;

-- ============================================================================
-- 1. Projects Table
-- ============================================================================
-- Stores project metadata and owner information
CREATE TABLE IF NOT EXISTS ai.projects (
    id SERIAL PRIMARY KEY,
    project_id VARCHAR(255) UNIQUE NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    user_email VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    metadata JSONB DEFAULT '{}'::jsonb,
    
    -- Indexes for fast lookups
    CONSTRAINT unique_project_id UNIQUE (project_id)
);

CREATE INDEX IF NOT EXISTS idx_projects_user_id ON ai.projects(user_id);
CREATE INDEX IF NOT EXISTS idx_projects_project_id ON ai.projects(project_id);

-- ============================================================================
-- 2. Project Access Control
-- ============================================================================
-- Stores which users have access to which projects
CREATE TABLE IF NOT EXISTS ai.project_access (
    id SERIAL PRIMARY KEY,
    project_id VARCHAR(255) NOT NULL,
    user_id VARCHAR(255) NOT NULL,
    role VARCHAR(50) DEFAULT 'viewer',
    granted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    granted_by VARCHAR(255),
    
    -- Foreign key to projects table
    CONSTRAINT fk_project FOREIGN KEY (project_id) 
        REFERENCES ai.projects(project_id) ON DELETE CASCADE,
    
    -- Ensure unique user-project combination
    CONSTRAINT unique_user_project UNIQUE (project_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_project_access_user ON ai.project_access(user_id);
CREATE INDEX IF NOT EXISTS idx_project_access_project ON ai.project_access(project_id);

-- ============================================================================
-- 3. Helper Functions
-- ============================================================================

-- Function: Get or create a project
CREATE OR REPLACE FUNCTION ai.get_or_create_project(
    p_project_id VARCHAR(255),
    p_user_id VARCHAR(255),
    p_user_email VARCHAR(255)
)
RETURNS TABLE (
    id INTEGER,
    project_id VARCHAR(255),
    user_id VARCHAR(255),
    user_email VARCHAR(255),
    created_at TIMESTAMP,
    is_new BOOLEAN
) AS $$
DECLARE
    v_project_exists BOOLEAN;
    v_project_record RECORD;
BEGIN
    -- Check if project exists
    SELECT EXISTS (
        SELECT 1 FROM ai.projects WHERE ai.projects.project_id = p_project_id
    ) INTO v_project_exists;

    IF v_project_exists THEN
        -- Return existing project
        RETURN QUERY
        SELECT 
            p.id,
            p.project_id,
            p.user_id,
            p.user_email,
            p.created_at,
            FALSE as is_new
        FROM ai.projects p
        WHERE p.project_id = p_project_id;
    ELSE
        -- Create new project
        INSERT INTO ai.projects (project_id, user_id, user_email)
        VALUES (p_project_id, p_user_id, p_user_email)
        RETURNING 
            ai.projects.id,
            ai.projects.project_id,
            ai.projects.user_id,
            ai.projects.user_email,
            ai.projects.created_at,
            TRUE as is_new
        INTO v_project_record;

        -- Grant owner access
        INSERT INTO ai.project_access (project_id, user_id, role, granted_by)
        VALUES (p_project_id, p_user_id, 'owner', p_user_id);

        RETURN QUERY SELECT 
            v_project_record.id,
            v_project_record.project_id,
            v_project_record.user_id,
            v_project_record.user_email,
            v_project_record.created_at,
            v_project_record.is_new;
    END IF;
END;
$$ LANGUAGE plpgsql;

-- Function: Set tenant context (for Row-Level Security)
CREATE OR REPLACE FUNCTION ai.set_tenant_context(
    p_project_id VARCHAR(255),
    p_user_id VARCHAR(255)
)
RETURNS VOID AS $$
BEGIN
    -- Set session variables for RLS
    PERFORM set_config('app.current_project', p_project_id, false);
    PERFORM set_config('app.current_user', p_user_id, false);
END;
$$ LANGUAGE plpgsql;

-- Function: Verify project access
CREATE OR REPLACE FUNCTION ai.verify_project_access(
    p_project_id VARCHAR(255),
    p_user_id VARCHAR(255)
)
RETURNS BOOLEAN AS $$
DECLARE
    v_has_access BOOLEAN;
BEGIN
    SELECT EXISTS (
        SELECT 1 FROM ai.project_access
        WHERE project_id = p_project_id AND user_id = p_user_id
    ) INTO v_has_access;

    RETURN v_has_access;
END;
$$ LANGUAGE plpgsql;

-- ============================================================================
-- 4. Row-Level Security Policies (Optional - for future use)
-- ============================================================================
-- These policies ensure that queries automatically filter by project_id
-- when the session variable app.current_project is set

-- Enable RLS on projects table
ALTER TABLE ai.projects ENABLE ROW LEVEL SECURITY;

-- Policy: Users can only see their own projects
CREATE POLICY project_isolation ON ai.projects
    FOR ALL
    USING (
        project_id = current_setting('app.current_project', true)
        OR user_id = current_setting('app.current_user', true)
    );

-- Policy: Users can see projects they have access to
CREATE POLICY project_access_isolation ON ai.project_access
    FOR ALL
    USING (
        user_id = current_setting('app.current_user', true)
        OR project_id = current_setting('app.current_project', true)
    );

COMMIT;

-- ============================================================================
-- Migration Complete
-- ============================================================================
-- To verify, run:
--   SELECT * FROM ai.projects;
--   SELECT * FROM ai.project_access;
--   SELECT ai.get_or_create_project('test_proj', 'test_user', 'test@example.com');
-- ============================================================================
