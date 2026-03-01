# Phase 5: Background & Scheduled Sync - Implementation Plan

## Overview

Phase 5 adds automated background sync capabilities to keep Gmail data fresh without user intervention.

## Components

### 1. Background Backward Sync Worker
**Purpose:** Fetch older emails beyond the initial 3-month window

**How it works:**
```
Initial sync: Last 3 months (Nov 11, 2025 - Feb 10, 2026)
                    ↓
Background worker: Goes backwards in time
    - Batch 1: Aug 11 - Nov 11, 2025 (3 months)
    - Batch 2: May 11 - Aug 11, 2025 (3 months)
    - Batch 3: Feb 11 - May 11, 2025 (3 months)
    - Continue until: All emails fetched OR user-defined limit
```

**Key Features:**
- Non-blocking (runs in background)
- Pause/resume capability
- Configurable batch size (default: 3 months per batch)
- Configurable total limit (default: 2 years max)
- Progress tracking

### 2. Scheduled Forward Sync Worker
**Purpose:** Automatically fetch new emails every N hours

**How it works:**
```
Every 2 hours:
    1. Check last_synced_at timestamp
    2. Fetch emails since that timestamp
    3. Use UPSERT to load new emails
    4. Update last_synced_at
```

**Key Features:**
- Configurable schedule (default: every 2 hours)
- Cron-like scheduling
- Per-user sync (each user syncs independently)
- Error handling and retry logic

## Architecture

### Background Worker Manager
```python
class BackgroundSyncManager:
    - start_backward_sync(user_id, table_name)
    - start_forward_sync(user_id, table_name, interval_hours=2)
    - pause_sync(user_id)
    - resume_sync(user_id)
    - get_sync_status(user_id)
```

### Database Schema for Sync State
```sql
CREATE TABLE sync_jobs (
    job_id VARCHAR(255) PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    table_name VARCHAR(255) NOT NULL,
    sync_type VARCHAR(50) NOT NULL,  -- 'backward' or 'forward'
    status VARCHAR(50) NOT NULL,      -- 'running', 'paused', 'completed', 'failed'
    current_batch_start TIMESTAMP,
    current_batch_end TIMESTAMP,
    total_emails_synced INTEGER DEFAULT 0,
    last_sync_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

## Implementation Steps

### Step 1: Create Sync Job Manager
- `agents/new_sql/sync_job_manager.py`
- CRUD operations for sync jobs
- Status tracking

### Step 2: Create Background Sync Worker
- `agents/new_sql/background_sync_worker.py`
- Backward sync logic (fetch older emails)
- Batch processing with time windows

### Step 3: Create Scheduled Sync Worker
- `agents/new_sql/scheduled_sync_worker.py`
- Forward sync logic (fetch new emails)
- Cron-like scheduling using `apscheduler` or similar

### Step 4: Integrate with Orchestrator
- Add sync job creation after initial data load
- Provide endpoints to check sync status

### Step 5: Add Configuration
- Environment variables for sync settings
- User preferences (optional)

## Configuration

```env
# Background Sync Settings
BACKGROUND_SYNC_ENABLED=true
BACKGROUND_SYNC_BATCH_MONTHS=3
BACKGROUND_SYNC_MAX_YEARS=2
BACKGROUND_SYNC_MAX_EMAILS_PER_BATCH=10000

# Scheduled Sync Settings
SCHEDULED_SYNC_ENABLED=true
SCHEDULED_SYNC_INTERVAL_HOURS=2
SCHEDULED_SYNC_MAX_EMAILS_PER_RUN=1000
```

## User Experience Flow

### Initial Query
```
User: "Show me my Gmail emails"
    ↓
1. Fetch last 3 months (179 emails) → DONE ✓
2. Load into database → DONE ✓
3. [NEW] Start background backward sync job
4. [NEW] Schedule forward sync (every 2 hours)
    ↓
Response: "Gmail data loaded! Background sync started for older emails."
```

### Status Check
```
User: "What's the status of my Gmail sync?"
    ↓
System checks sync_jobs table
    ↓
Response:
- Initial sync: 179 emails (last 3 months)
- Background sync: Running (currently at Aug 2025, 450 total emails)
- Scheduled sync: Active (next run in 1h 23m)
```

## Technical Considerations

### 1. Concurrency
- Use async workers (asyncio or celery)
- Prevent multiple syncs for same user
- Handle database locks gracefully

### 2. Error Handling
- Retry logic for API failures
- Exponential backoff for rate limits
- Graceful degradation

### 3. Performance
- Batch processing (don't load all emails at once)
- Connection pooling
- Efficient database queries

### 4. Monitoring
- Log sync progress
- Track errors and failures
- Alert on critical issues

## Testing Plan

### Test 1: Background Backward Sync
1. Create table with 3 months of data
2. Start backward sync
3. Verify older emails are fetched in batches
4. Check database row count increases

### Test 2: Scheduled Forward Sync
1. Wait for scheduled time (or trigger manually)
2. Verify new emails are fetched
3. Check last_synced_at is updated

### Test 3: Pause/Resume
1. Start background sync
2. Pause it mid-batch
3. Resume and verify it continues correctly

## Next Steps After Phase 5

1. Multi-provider support (Slack, HubSpot, etc.)
2. User-configurable sync preferences
3. Webhook-based sync (real-time updates)
4. Sync analytics and insights
