# Phase 2: Project Management & Isolation - Implementation Guide

**Status:** ✅ Implemented
**Date:** 2026-01-27
**Phase:** 2 of 3

---

## Overview

Phase 2 implements project management functions and comprehensive Row-Level Security (RLS) testing to ensure proper data isolation between projects.

### What's Implemented

1. **Project Service Layer** - Python service for project operations
2. **Row-Level Security Tests** - Comprehensive RLS testing suite
3. **Project Management APIs** - REST APIs for project CRUD operations
4. **Integration Testing** - End-to-end flow validation

---

## Files Created/Modified

### Created Files

```
services/__init__.py
services/project_service.py         # Project management service layer
tests/test_rls.py                   # RLS testing suite
api/v1/projects.py                  # Project management REST APIs
scripts/test_phase2_projects.py     # Phase 2 test runner
docs/PHASE2_README.md              # This file
```

### Modified Files

```
api/v1/__init__.py                  # Added projects_router
```

---

## Architecture

### Project Service Layer

The `ProjectService` class provides a clean Python API for project operations:

```python
from services.project_service import get_project_service

service = get_project_service()

# Get or create project
project = service.get_or_create_project(project_id, user_id, email)

# Verify access
has_access = service.verify_project_access(project_id, user_id)

# Set tenant context (for RLS)
service.set_tenant_context(project_id, user_id)

# List user's projects
projects = service.list_user_projects(user_id)

# Delete project
service.delete_project(project_id, user_id)
```

### Project Management APIs

New REST endpoints for project management:

- `GET /api/v1/projects` - List user's projects
- `GET /api/v1/projects/{id}` - Get project details
- `DELETE /api/v1/projects/{id}` - Delete project
- `PATCH /api/v1/projects/{id}/metadata` - Update metadata
- `GET /api/v1/projects/stats/summary` - Get project statistics

---

## Prerequisites

**Phase 1 must be completed:**
- ✅ Database migration applied
- ✅ Redis running
- ✅ Authentication middleware working

---

## Testing

### Test 1: Project Service Functions

Tests the Python service layer:

```bash
python scripts/test_phase2_projects.py
```

Expected output:
```
TEST 1: Project Service Functions
✅ Initialize Service: PASS
✅ Create Project: PASS
✅ Get Existing Project: PASS
✅ Verify Owner Access: PASS
✅ Deny Non-Owner Access: PASS
✅ List Projects: PASS
✅ Get Project Details: PASS
✅ Update Metadata: PASS
✅ Delete Project: PASS
```

### Test 2: Row-Level Security

Tests RLS policies and data isolation:

```bash
python tests/test_rls.py
```

Expected output:
```
TEST 1: Basic RLS Isolation
✅ Create Test Projects: PASS
✅ Query Own Project: PASS
✅ Context Switch: PASS

TEST 2: Access Verification
✅ Create Test Project: PASS
✅ Owner Access: PASS
✅ Non-Owner Access: PASS

TEST 3: Context Persistence
✅ Set Context: PASS
✅ Context Persistence: PASS

TEST 4: RLS on Knowledge Tables
✅ Insert Knowledge (Project A): PASS
✅ Knowledge Isolation: PASS

TEST 5: RLS Enabled Check
✅ RLS Enabled: PASS
✅ RLS Policies: PASS
```

### Test 3: Project Management APIs

Test REST APIs (requires running server):

```bash
# Start server
uvicorn app.main:app --host 0.0.0.0 --port 8000

# In another terminal, set test token
export TEST_TOKEN="your_access_token_here"

# Run API tests
python scripts/test_phase2_projects.py
```

**Manual API Testing:**

```bash
# Set environment variables
export API_URL="http://localhost:8000"
export ACCESS_TOKEN="your_token_here"

# List projects
curl -X GET "$API_URL/api/v1/projects" \
  -H "Authorization: Bearer $ACCESS_TOKEN"

# Get project details
curl -X GET "$API_URL/api/v1/projects/proj_abc123" \
  -H "Authorization: Bearer $ACCESS_TOKEN"

# Update project metadata
curl -X PATCH "$API_URL/api/v1/projects/proj_abc123/metadata" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"metadata": {"name": "My Project", "tags": ["production"]}}'

# Delete project
curl -X DELETE "$API_URL/api/v1/projects/proj_abc123" \
  -H "Authorization: Bearer $ACCESS_TOKEN"

# Get project stats
curl -X GET "$API_URL/api/v1/projects/stats/summary" \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

---

## Integration with FastAPI

Update your main FastAPI application to include the projects router:

**In `app/main.py`:**

```python
from fastapi import FastAPI
from api.v1.chat import router as chat_router
from api.v1.projects import router as projects_router

app = FastAPI()

# Include routers
app.include_router(chat_router)
app.include_router(projects_router)  # NEW
```

---

## Usage Examples

### Python Service Layer

```python
from services.project_service import get_project_service

# Get service instance
service = get_project_service()

# Example 1: Create project on first request
project = service.get_or_create_project(
    project_id="proj_abc123",
    user_id="user_xyz",
    user_email="user@example.com"
)
print(f"Project created: {project['is_new']}")

# Example 2: Set tenant context for RLS
service.set_tenant_context("proj_abc123", "user_xyz")
# Now all queries are isolated to this project

# Example 3: List all user's projects
projects = service.list_user_projects("user_xyz")
for proj in projects:
    print(f"- {proj['project_id']}: {proj['last_active_at']}")

# Example 4: Verify access before operation
if service.verify_project_access("proj_abc123", "user_xyz"):
    # User has access, proceed
    details = service.get_project_details("proj_abc123")
else:
    # Access denied
    print("Access denied")

# Example 5: Update project metadata
service.update_project_metadata(
    project_id="proj_abc123",
    user_id="user_xyz",
    metadata={
        "environment": "production",
        "tags": ["analytics", "reporting"],
        "version": "1.0.0"
    }
)

# Example 6: Delete project
service.delete_project("proj_abc123", "user_xyz")
```

### REST API Usage

```python
import requests

base_url = "http://localhost:8000"
headers = {
    "Authorization": "Bearer your_token_here",
    "Content-Type": "application/json"
}

# List projects
response = requests.get(f"{base_url}/api/v1/projects", headers=headers)
projects = response.json()
print(f"Total projects: {projects['total']}")

# Get specific project
response = requests.get(
    f"{base_url}/api/v1/projects/proj_abc123",
    headers=headers
)
project = response.json()
print(f"Project: {project['project_id']}")

# Update metadata
response = requests.patch(
    f"{base_url}/api/v1/projects/proj_abc123/metadata",
    headers=headers,
    json={"metadata": {"status": "active"}}
)
updated_project = response.json()

# Delete project
response = requests.delete(
    f"{base_url}/api/v1/projects/proj_abc123",
    headers=headers
)
result = response.json()
print(f"Deleted: {result['success']}")
```

---

## Understanding Row-Level Security (RLS)

### What is RLS?

Row-Level Security is a PostgreSQL feature that restricts which rows users can see in a table based on policies.

**Without RLS:**
```sql
-- User A sees ALL rows (including User B's data)
SELECT * FROM ai.agno_sessions;
-- Returns: User A's sessions + User B's sessions + User C's sessions
```

**With RLS:**
```sql
-- Set context to User A's project
SELECT ai.set_tenant_context('proj_a', 'user_a');

-- Now User A only sees their own data
SELECT * FROM ai.agno_sessions;
-- Returns: Only User A's sessions
```

### How RLS Works in Our System

1. **Policy Creation** (in migration):
   ```sql
   CREATE POLICY project_isolation_sessions ON ai.agno_sessions
       USING (project_id = current_setting('app.current_project', true)::text);
   ```

2. **Setting Context** (before queries):
   ```python
   service.set_tenant_context(project_id, user_id)
   ```

3. **Automatic Filtering** (PostgreSQL does this):
   - All SELECT queries automatically filtered by `project_id`
   - No code changes needed in queries
   - Enforced at database level (can't be bypassed)

### RLS Tables

These tables have RLS enabled:
- `ai.agno_sessions` - Chat sessions
- `ai.gmail_integration_knowledge` - Gmail knowledge entries
- `ai.slack_integration_knowledge` - Slack knowledge entries

The `ai.projects` table itself does NOT have RLS (projects are globally visible but access is controlled by ownership).

---

## Troubleshooting

### Issue 1: "Project not found" errors

**Debug:**
```sql
-- Check if project exists
SELECT * FROM ai.projects WHERE project_id = 'your_project_id';

-- Check ownership
SELECT * FROM ai.projects WHERE project_id = 'your_project_id' AND owner_user_id = 'your_user_id';
```

**Solution:**
- Ensure project was created with correct `project_id`
- Verify `user_id` matches authenticated user

### Issue 2: RLS tests failing

**Debug:**
```bash
# Check RLS is enabled
psql $DB_URL -c "
SELECT tablename, rowsecurity
FROM pg_tables
WHERE schemaname = 'ai';
"

# Check policies exist
psql $DB_URL -c "
SELECT tablename, policyname
FROM pg_policies
WHERE schemaname = 'ai';
"
```

**Solution:**
- Run migration if RLS not enabled: `python scripts/run_migration_001.py`
- Verify all critical tables have RLS policies

### Issue 3: Users see wrong data

**Debug:**
```python
from services.project_service import get_project_service

service = get_project_service()

# Check current context
context = service.get_current_context()
print(f"Current project: {context['project_id']}")
print(f"Current user: {context['user_id']}")
```

**Solution:**
- Always call `set_tenant_context()` before queries
- Verify context is set correctly
- Check RLS policies are working (run RLS tests)

### Issue 4: API returns 403 Forbidden

**Causes:**
- User trying to access project they don't own
- Token validation failed
- project_id mismatch

**Debug:**
```bash
# Check project ownership
curl -X GET "http://localhost:8000/api/v1/projects" \
  -H "Authorization: Bearer $TOKEN"

# Verify which projects user owns
```

**Solution:**
- Ensure user is accessing their own project
- Verify `project_id` in request matches user's project

### Issue 5: Metadata not updating

**Debug:**
```sql
-- Check current metadata
SELECT project_id, metadata FROM ai.projects WHERE project_id = 'your_project_id';
```

**Solution:**
- Metadata is merged, not replaced
- Ensure metadata is valid JSON
- Verify user has ownership

---

## Performance Considerations

### Service Layer Caching

The `ProjectService` creates a singleton instance to reuse database connections:

```python
# Good: Reuses service instance
service = get_project_service()

# Avoid: Creates new service every time (slow)
for i in range(100):
    service = ProjectService(db_url)  # Don't do this
```

### RLS Performance Impact

- **Overhead:** ~5-10ms per query (minimal)
- **Benefit:** Complete data isolation at database level
- **Optimization:** Indexes on `project_id` columns (already created in migration)

### API Response Times

Expected response times:
- List projects: <100ms
- Get project: <50ms
- Create/Update: <100ms
- Delete: <150ms (CASCADE operations)

---

## Security Best Practices

### 1. Always Verify Access

```python
# Good: Verify access before operations
if service.verify_project_access(project_id, user_id):
    # Proceed with operation
    pass
else:
    raise HTTPException(403, "Access denied")
```

### 2. Set Tenant Context

```python
# Good: Set context before queries
service.set_tenant_context(project_id, user_id)
# Now all queries are isolated

# Bad: Queries without context (might see other users' data)
session.execute(text("SELECT * FROM ai.agno_sessions"))
```

### 3. Validate Project Ownership

```python
# The chat endpoint already does this:
project_meta = setup_project_context(db_session, project_id, user_id, user_email)
# - Creates project if needed
# - Verifies ownership
# - Sets tenant context
```

---

## Next Steps

### Phase 3: Production Ready (Week 3)

Phase 3 will add:
- Rate limiting (per user and per project)
- Enhanced error handling
- Performance monitoring
- Load testing
- Production deployment guide

**Continue to:** [Phase 3 Implementation](PHASE3_README.md) (when ready)

---

## Summary

Phase 2 delivers:
- ✅ Complete project management service layer
- ✅ Comprehensive RLS testing
- ✅ REST APIs for project operations
- ✅ Integration testing
- ✅ Production-grade data isolation

**Key Achievement:** Multi-tenant data isolation is now fully functional and tested. Each project's data is completely isolated at the database level.

---

**Phase 2 Status:** ✅ Complete
**Last Updated:** 2026-01-27
**Next Phase:** Production Ready (Rate Limiting, Monitoring, Deployment)
