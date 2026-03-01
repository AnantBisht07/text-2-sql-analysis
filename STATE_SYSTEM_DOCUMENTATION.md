# State Management System Documentation

## Overview

The State Management System provides a **LangGraph-style** shared state architecture where context flows through all agents, enabling them to make informed decisions based on previous steps and session history.

**Created:** 2026-02-10
**Phase:** Phase 6 - State System Implementation

---

## Architecture

### Two-Layer State System

```
┌─────────────────────────────────────────────────────────┐
│                    SESSION STATE                         │
│                 (Persistent in Database)                 │
│                                                          │
│  - session_id, provider, table_name                     │
│  - has_initial_sync, total_emails                       │
│  - background_job_ids                                   │
│  - Survives across requests                             │
└─────────────────────────────────────────────────────────┘
                           │
                           │ Load on request start
                           ▼
┌─────────────────────────────────────────────────────────┐
│                   WORKFLOW STATE                         │
│                  (Per-Request, In-Memory)                │
│                                                          │
│  - Inherits context from SessionState                   │
│  - Tracks current workflow steps                        │
│  - Stores artifacts (raw_data, schema, etc.)            │
│  - Decision context for routing/judge agents            │
│  - Discarded after response                             │
└─────────────────────────────────────────────────────────┘
```

---

## State Classes

### SessionState (Persistent)

**Purpose:** Persists user context across multiple requests

**Stored in:** Database table `session_state`

**Key Fields:**
```python
@dataclass
class SessionState:
    session_id: str
    provider: str = "gmail"           # 'gmail', 'slack', 'hubspot'
    data_source: str = "mcp"          # 'mcp', 'csv', 'api'
    table_name: Optional[str] = None
    has_initial_sync: bool = False
    total_emails: int = 0
    backward_job_id: Optional[str] = None
    forward_job_id: Optional[str] = None
```

**Lifecycle:**
1. **Load:** `SessionStateManager.load_or_create(session_id)` at request start
2. **Update:** Modified based on workflow results
3. **Save:** `SessionStateManager.save(session_state)` at request end

**Use Cases:**
- ✅ Remember which provider user is using (Gmail vs Slack)
- ✅ Track table name across requests
- ✅ Know if initial sync completed
- ✅ Background jobs can update total email count
- ✅ Scheduled sync can check last_sync_at

---

### WorkflowState (Per-Request)

**Purpose:** Tracks current request workflow

**Stored in:** Memory only (not persisted)

**Key Fields:**
```python
@dataclass
class WorkflowState:
    session_id: str
    workflow_id: str
    provider: str                      # Inherited from SessionState
    user_query: str
    current_step: Optional[str]
    steps_completed: List[str]

    # Artifacts
    raw_messages: Optional[List[Dict]]
    schema_metadata: Optional[Dict]
    sync_strategy: Optional[str]
    rows_loaded: int = 0

    # Decision context
    is_first_sync: bool
    should_create_background_jobs: bool
    use_upsert: bool

    # Error tracking
    errors: List[Dict]
    warnings: List[str]
```

**Lifecycle:**
1. **Create:** `create_workflow_state_from_session(session_state, user_query)`
2. **Update:** `workflow.update_step("fetch")` after each step
3. **Transfer:** `update_session_from_workflow(session, workflow)` at end
4. **Discard:** Not saved to DB

**Use Cases:**
- ✅ Track workflow progress (Step 1, 2, 3...)
- ✅ Store step artifacts (fetched data, schema, etc.)
- ✅ Provide context for routing decisions
- ✅ Error tracking with full context
- ✅ Enable retry with state preservation

---

## State Flow in Orchestrator

### Request Lifecycle

```
1. User Query Arrives
   ↓
2. Load SessionState from DB
   SessionState = SessionStateManager.load_or_create(session_id)
   ↓
3. Create WorkflowState from Session
   WorkflowState = create_workflow_state_from_session(session, query)
   ↓
4. Pass WorkflowState to Agents
   fetch_result = fetch_data(..., state=workflow)
   workflow.update_step("fetch")
   ↓
   schema_result = infer_schema(..., state=workflow)
   workflow.update_step("schema")
   ↓
   load_result = load_data(..., state=workflow)
   workflow.update_step("load")
   ↓
5. Update SessionState from Workflow
   session = update_session_from_workflow(session, workflow)
   ↓
6. Save SessionState to DB
   SessionStateManager.save(session)
   ↓
7. Return Response
   (SessionState persists, WorkflowState discarded)
```

---

## Benefits of State System

### 1. **Multi-Provider Support**

```python
# State indicates which provider
workflow.provider = "gmail"  # vs "slack", "hubspot"

# Schema agent uses provider-specific logic
if workflow.provider == "gmail":
    schema = GmailSchemaTemplate
elif workflow.provider == "slack":
    schema = SlackSchemaTemplate
```

### 2. **Judge/Routing Agents**

```python
# Judge agent routes based on state
if workflow.data_source == "csv":
    route_to_csv_handler()
elif workflow.data_source == "mcp":
    route_to_mcp_handler()
```

### 3. **Incremental Sync Decision**

```python
# Sync manager uses session state
if session.has_initial_sync:
    workflow.sync_strategy = "INCREMENTAL_SYNC"
    workflow.use_upsert = True
else:
    workflow.sync_strategy = "FULL_SYNC"
    workflow.should_create_background_jobs = True
```

### 4. **Background Job Coordination**

```python
# Background worker updates session state
session = SessionStateManager.load_or_create(session_id)
session.total_emails += batch_count
session.last_sync_at = datetime.now()
SessionStateManager.save(session)
```

### 5. **Error Recovery with Context**

```python
# Full error context available
workflow.add_error("schema", "Invalid column type", error_type="validation")

# Can inspect state to debug
print(workflow.steps_completed)  # ['fetch', 'schema']
print(workflow.errors)  # All errors with timestamps
```

---

## Database Schema

### session_state Table

```sql
CREATE TABLE session_state (
    session_id VARCHAR(255) PRIMARY KEY,
    provider VARCHAR(50) NOT NULL DEFAULT 'gmail',
    data_source VARCHAR(50) NOT NULL DEFAULT 'mcp',
    table_name VARCHAR(255),
    schema_name VARCHAR(255) DEFAULT 'public',
    has_initial_sync BOOLEAN DEFAULT FALSE,
    last_sync_at TIMESTAMP,
    total_emails INTEGER DEFAULT 0,
    backward_job_id VARCHAR(255),
    forward_job_id VARCHAR(255),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
)
```

**Indexes:**
- PRIMARY KEY on `session_id`
- Index on `provider` for filtering by provider type

---

## Usage Examples

### Example 1: First User Request (No Session State)

```python
# User: "Show me my Gmail emails"

# Load session (doesn't exist yet)
session = SessionStateManager.load_or_create("user_123")
# Returns: SessionState(session_id="user_123", has_initial_sync=False)

# Create workflow
workflow = create_workflow_state_from_session(session, "Show me emails")
# workflow.is_first_sync = True (because session.has_initial_sync=False)

# Fetch data
fetch_result = fetch_gmail_data(..., state=workflow)
workflow.update_step("fetch")
workflow.message_count = 179

# Load data
load_result = load_data(..., state=workflow)
workflow.rows_loaded = 179
workflow.update_step("load")

# Create background jobs (because is_first_sync=True)
if workflow.should_create_background_jobs:
    create_background_jobs(...)

# Update session
session = update_session_from_workflow(session, workflow)
# session.has_initial_sync = True
# session.total_emails = 179
# session.table_name = "gmail_emails_user_123"

# Save session
SessionStateManager.save(session)
```

### Example 2: Second User Request (Session Exists)

```python
# User: "Show me my Gmail emails" (again, 2 hours later)

# Load session (exists now!)
session = SessionStateManager.load_or_create("user_123")
# Returns: SessionState(session_id="user_123", has_initial_sync=True, total_emails=179)

# Create workflow
workflow = create_workflow_state_from_session(session, "Show me emails")
# workflow.is_first_sync = False (because session.has_initial_sync=True)
# workflow.table_name = "gmail_emails_user_123" (inherited from session)

# Determine sync strategy
if workflow.is_first_sync:
    # Won't happen this time
else:
    workflow.sync_strategy = "INCREMENTAL_SYNC"
    workflow.use_upsert = True

# Fetch only new emails
fetch_result = fetch_gmail_data(..., since=session.last_sync_at, state=workflow)
workflow.message_count = 15  # Only new emails

# Load with UPSERT
load_result = load_data(..., use_upsert=True, state=workflow)
workflow.rows_loaded = 15

# NO background jobs created (not first sync)

# Update session
session = update_session_from_workflow(session, workflow)
# session.total_emails = 194 (179 + 15)
# session.last_sync_at = now()

# Save session
SessionStateManager.save(session)
```

### Example 3: Background Job Updates Session

```python
# Background backward sync worker running

async def _backward_sync_worker(job_id, ...):
    while batches_remaining:
        # Fetch batch
        batch_emails = fetch_batch(...)

        # Load batch
        load_batch(...)

        # Update session state (NOT workflow state)
        session = SessionStateManager.load_or_create(session_id)
        session.total_emails += len(batch_emails)
        SessionStateManager.save(session)

        # Next user query will see updated total_emails!
```

---

## Configuration

### Environment Variables

```env
# Show state metadata in response (for debugging)
SHOW_STATE_METADATA=false  # Set to 'true' to see state info in responses
```

When enabled, responses include:
```
**Workflow State:** Workflow abc123 | Session user_123 | Provider: gmail | Steps: 3/load
**Session State:** Total emails=179, Has sync=True
```

---

## Testing State System

### Test SessionState Persistence

```python
python agents/new_sql/state_manager.py
```

Expected output:
```
[Test 1] Create session_state table: True
[Test 2] Create and save session state: Saved: True
[Test 3] Load session state: Loaded: test_user_123
[Test 4] Create workflow state from session
[Test 5] Update workflow steps: Steps completed: ['fetch', 'schema', 'load']
[Test 6] Update session from workflow: Total emails: 179
[Test 7] Save updated session: Saved: True
```

### Test Orchestrator Integration

```python
# First request
response1 = await orchestrate_mcp_query(
    "Show me my Gmail emails",
    access_token="...",
    session_id="test_user"
)
# Should show: Sync Type: [FULL] Full Sync

# Second request (same session)
response2 = await orchestrate_mcp_query(
    "Show me my Gmail emails",
    access_token="...",
    session_id="test_user"  # Same session!
)
# Should show: Sync Type: [INCREMENTAL] Incremental Sync
```

---

## Comparison: Metadata Dict vs State Classes

| Feature | Metadata Dict | State Classes |
|---------|--------------|---------------|
| Implementation | `metadata = {"key": "value"}` | `state = WorkflowState(...)` |
| Type Safety | ❌ None | ✅ Full |
| IDE Support | ❌ No autocomplete | ✅ Autocomplete |
| Access | `metadata["provider"]` | `state.provider` |
| Validation | ❌ Runtime errors | ✅ Compile-time checks |
| Persistence | ❌ Must implement manually | ✅ Built-in with StateManager |
| Methods | ❌ No methods | ✅ `.update_step()`, `.add_error()` |
| Documentation | ❌ Comments only | ✅ Dataclass fields auto-documented |
| Extensibility | ❌ Hard to extend | ✅ Easy to add fields |

**Winner:** State Classes 🏆

---

## Future Enhancements

### Phase 7 Possibilities

1. **Graph-Based Workflows (LangGraph Integration)**
   ```python
   from langgraph.graph import StateGraph

   workflow = StateGraph(WorkflowState)
   workflow.add_node("fetch", fetch_node)
   workflow.add_node("schema", schema_node)
   workflow.add_conditional_edges("fetch", routing_function)
   ```

2. **State History Tracking**
   ```sql
   CREATE TABLE workflow_history (
       workflow_id VARCHAR PRIMARY KEY,
       session_id VARCHAR,
       state_snapshots JSONB[],  -- Array of state snapshots
       created_at TIMESTAMP
   )
   ```

3. **Multi-User State Sharing**
   ```python
   # Team-level state
   team_state = TeamStateManager.load("team_123")
   # User can access team's shared data sources
   ```

4. **State-Based Caching**
   ```python
   # Cache results based on state hash
   state_hash = hash(workflow.to_dict())
   if cached_result := cache.get(state_hash):
       return cached_result
   ```

---

## Summary

✅ **SessionState** = Persistent context across requests (Database)
✅ **WorkflowState** = Current request workflow tracking (In-Memory)
✅ **StateManager** = Load/save session state (CRUD operations)
✅ **Helper Functions** = Bridge between session and workflow

**Impact:**
- 🎯 Judge agents can route intelligently
- 🎯 Schema agents use provider-specific logic
- 🎯 Background jobs coordinate via session state
- 🎯 Multi-provider support enabled
- 🎯 Error recovery with full context
- 🎯 Clean, type-safe API

**Total Implementation:** ~650 lines of code (state_manager.py) + orchestrator integration

**Next Steps:** Test with Phase 5 background sync system!
