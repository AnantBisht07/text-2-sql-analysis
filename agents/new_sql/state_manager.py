"""
State Manager - Shared State System for All Agents

This module implements a LangGraph-style state system where:
1. SessionState - Persists across requests (stored in DB)
2. WorkflowState - Fresh per request (tracks current workflow)

Benefits:
- All agents can see context and make informed decisions
- Judge/routing agents can route based on provider/data_source
- Schema agents can use provider-specific templates
- Background jobs can update session state
- Multi-provider support (Gmail, Slack, HubSpot, etc.)

Author: Claude Code
Created: 2026-02-10
"""

import os
import sys
import psycopg2
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
import uuid
import json
from dotenv import load_dotenv

# Add project root to path for imports
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')

from agno.utils.log import logger


# =============================================================================
# Database Connection
# =============================================================================

def get_db_connection():
    """
    Get database connection from environment variables.

    Returns:
        psycopg2 connection object

    Raises:
        Exception: If connection fails
    """
    return psycopg2.connect(
        host=os.getenv('DB_HOST', 'localhost'),
        port=int(os.getenv('DB_PORT', 5433)),
        database=os.getenv('DB_DATABASE', 'postgres'),
        user=os.getenv('DB_USER', 'postgres'),
        password=os.getenv('DB_PASS', 'password')
    )


# =============================================================================
# Session State (Persistent Across Requests)
# =============================================================================

@dataclass
class SessionState:
    """
    Persistent state for a user session.

    This state survives across multiple requests and is stored in the database.
    Background jobs can update this state.

    Use this for:
    - User's provider (Gmail, Slack, etc.)
    - Table name (persists across requests)
    - Whether initial sync happened
    - Background job tracking
    - Total email count
    """

    # Identity
    session_id: str

    # Provider context (critical for multi-provider)
    provider: str = "gmail"  # 'gmail', 'slack', 'hubspot', 'user_upload'
    data_source: str = "mcp"  # 'mcp', 'csv', 'api', 'manual'

    # Database context
    table_name: Optional[str] = None
    schema_name: str = "public"

    # Sync status
    has_initial_sync: bool = False
    last_sync_at: Optional[datetime] = None
    total_emails: int = 0

    # Background jobs (job IDs)
    backward_job_id: Optional[str] = None
    forward_job_id: Optional[str] = None

    # Metadata
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict for DB storage"""
        data = asdict(self)
        # Convert datetime to ISO string for JSON storage
        if self.last_sync_at:
            data['last_sync_at'] = self.last_sync_at.isoformat()
        if self.created_at:
            data['created_at'] = self.created_at.isoformat()
        if self.updated_at:
            data['updated_at'] = self.updated_at.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SessionState':
        """Create from dict (load from DB)"""
        # Convert ISO strings back to datetime
        if data.get('last_sync_at'):
            data['last_sync_at'] = datetime.fromisoformat(data['last_sync_at'])
        if data.get('created_at'):
            data['created_at'] = datetime.fromisoformat(data['created_at'])
        if data.get('updated_at'):
            data['updated_at'] = datetime.fromisoformat(data['updated_at'])
        return cls(**data)


# =============================================================================
# Workflow State (Per-Request)
# =============================================================================

@dataclass
class WorkflowState:
    """
    State for current request workflow.

    This state is fresh for each request and tracks the current workflow.
    It inherits context from SessionState but doesn't persist to DB.

    Use this for:
    - Current request tracking
    - Step completion tracking
    - Artifacts from each step (raw data, schema, etc.)
    - Decision context (first sync vs incremental)
    - Error tracking
    """

    # =========================================================================
    # Identity
    # =========================================================================
    session_id: str
    workflow_id: str = field(default_factory=lambda: str(uuid.uuid4()))

    # =========================================================================
    # Provider Context (inherited from SessionState)
    # =========================================================================
    provider: str = "gmail"  # 'gmail', 'slack', 'hubspot', 'user_upload'
    data_source: str = "mcp"  # 'mcp', 'csv', 'api', 'manual'

    # =========================================================================
    # User Query Context
    # =========================================================================
    user_query: Optional[str] = None

    # =========================================================================
    # Workflow Tracking
    # =========================================================================
    current_step: Optional[str] = None
    steps_completed: List[str] = field(default_factory=list)

    # =========================================================================
    # Artifacts (Data from each step)
    # =========================================================================

    # Step 1: Fetch
    raw_messages: Optional[List[Dict]] = None
    message_count: int = 0
    fetch_time_window: Optional[Dict] = None

    # Step 2: Schema
    schema_metadata: Optional[Dict] = None
    table_name: Optional[str] = None
    schema_name: str = "public"

    # Step 3: Sync Strategy
    sync_strategy: Optional[str] = None  # 'FULL_SYNC' or 'INCREMENTAL_SYNC'
    is_first_sync: Optional[bool] = None
    has_existing_table: Optional[bool] = None
    last_sync_timestamp: Optional[datetime] = None

    # Step 4: Load
    rows_loaded: int = 0
    use_upsert: bool = False

    # Step 5: Background Jobs
    background_jobs_created: List[Dict] = field(default_factory=list)

    # =========================================================================
    # Decision Context (for Judge/Routing agents)
    # =========================================================================
    route_decision: Optional[str] = None  # 'mcp', 'csv', 'sql_direct', etc.
    should_create_background_jobs: bool = False

    # =========================================================================
    # Error Tracking
    # =========================================================================
    errors: List[Dict] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    # =========================================================================
    # Timing
    # =========================================================================
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # =========================================================================
    # Methods
    # =========================================================================

    def update_step(self, step_name: str, data: Optional[Dict] = None):
        """
        Mark step as completed and optionally store data.

        Args:
            step_name: Name of the step (e.g., 'fetch', 'schema', 'load')
            data: Optional data from this step
        """
        if step_name not in self.steps_completed:
            self.steps_completed.append(step_name)
        self.current_step = step_name
        self.updated_at = datetime.now(timezone.utc)

        logger.info(f"[Workflow {self.workflow_id[:8]}] Step completed: {step_name}")

    def add_error(self, step: str, error: str, error_type: str = "error"):
        """Record error with context"""
        error_entry = {
            "step": step,
            "error": error,
            "error_type": error_type,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        self.errors.append(error_entry)
        logger.error(f"[Workflow {self.workflow_id[:8]}] Error in {step}: {error}")

    def add_warning(self, warning: str):
        """Add warning message"""
        self.warnings.append(warning)
        logger.warning(f"[Workflow {self.workflow_id[:8]}] Warning: {warning}")

    def get_context_summary(self) -> str:
        """Human-readable summary for logging"""
        return (
            f"Workflow {self.workflow_id[:8]} | "
            f"Session {self.session_id} | "
            f"Provider: {self.provider} | "
            f"Steps: {len(self.steps_completed)}/{self.current_step or 'none'}"
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dict for serialization"""
        data = asdict(self)
        # Convert datetime to ISO string
        if self.last_sync_timestamp:
            data['last_sync_timestamp'] = self.last_sync_timestamp.isoformat()
        if self.created_at:
            data['created_at'] = self.created_at.isoformat()
        if self.updated_at:
            data['updated_at'] = self.updated_at.isoformat()
        return data


# =============================================================================
# Session State Manager (Database Persistence)
# =============================================================================

class SessionStateManager:
    """
    Manages persistent session state in the database.

    Session state survives across requests and can be updated by:
    - Main orchestrator (after each request)
    - Background workers (when they make progress)
    - Scheduled sync jobs (when they run)
    """

    @staticmethod
    def create_session_state_table() -> bool:
        """
        Create session_state table if it doesn't exist.

        Returns:
            True if successful
        """
        try:
            conn = get_db_connection()
            cursor = conn.cursor()

            create_table_sql = """
            CREATE TABLE IF NOT EXISTS session_state (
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
            """

            cursor.execute(create_table_sql)
            conn.commit()
            cursor.close()
            conn.close()

            logger.info("[SessionStateManager] session_state table created/verified")
            return True

        except Exception as e:
            logger.error(f"[SessionStateManager] Failed to create table: {e}")
            return False

    @staticmethod
    def load_or_create(session_id: str) -> SessionState:
        """
        Load existing session state or create new one.

        Args:
            session_id: User session identifier

        Returns:
            SessionState object
        """
        try:
            # Ensure table exists
            SessionStateManager.create_session_state_table()

            conn = get_db_connection()
            cursor = conn.cursor()

            # Try to load existing state
            select_sql = "SELECT * FROM session_state WHERE session_id = %s"
            cursor.execute(select_sql, (session_id,))
            row = cursor.fetchone()

            cursor.close()
            conn.close()

            if row:
                # Load from DB
                state = SessionState(
                    session_id=row[0],
                    provider=row[1],
                    data_source=row[2],
                    table_name=row[3],
                    schema_name=row[4],
                    has_initial_sync=row[5],
                    last_sync_at=row[6],
                    total_emails=row[7],
                    backward_job_id=row[8],
                    forward_job_id=row[9],
                    created_at=row[10],
                    updated_at=row[11]
                )
                logger.info(f"[SessionStateManager] Loaded state for {session_id}")
                return state
            else:
                # Create new state
                state = SessionState(session_id=session_id)
                logger.info(f"[SessionStateManager] Created new state for {session_id}")
                return state

        except Exception as e:
            logger.error(f"[SessionStateManager] Failed to load/create state: {e}")
            # Return new state as fallback
            return SessionState(session_id=session_id)

    @staticmethod
    def save(state: SessionState) -> bool:
        """
        Save session state to database (UPSERT).

        Uses Doltgres-compatible two-step approach:
        1. Try INSERT
        2. If fails (duplicate key), UPDATE instead

        Args:
            state: SessionState to save

        Returns:
            True if successful
        """
        try:
            conn = get_db_connection()
            cursor = conn.cursor()

            # Update timestamp
            state.updated_at = datetime.now(timezone.utc)

            # Try INSERT first
            insert_sql = """
            INSERT INTO session_state (
                session_id, provider, data_source, table_name, schema_name,
                has_initial_sync, last_sync_at, total_emails,
                backward_job_id, forward_job_id,
                created_at, updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """

            values = (
                state.session_id,
                state.provider,
                state.data_source,
                state.table_name,
                state.schema_name,
                state.has_initial_sync,
                state.last_sync_at.isoformat() if state.last_sync_at else None,
                state.total_emails,
                state.backward_job_id,
                state.forward_job_id,
                state.created_at.isoformat(),
                state.updated_at.isoformat()
            )

            try:
                cursor.execute(insert_sql, values)
                conn.commit()
                logger.info(f"[SessionStateManager] Inserted new state for {state.session_id}")
            except (psycopg2.IntegrityError, psycopg2.DatabaseError) as insert_error:
                # Record already exists (duplicate key), do UPDATE instead
                conn.rollback()

                update_sql = """
                UPDATE session_state SET
                    provider = %s,
                    data_source = %s,
                    table_name = %s,
                    schema_name = %s,
                    has_initial_sync = %s,
                    last_sync_at = %s,
                    total_emails = %s,
                    backward_job_id = %s,
                    forward_job_id = %s,
                    updated_at = %s
                WHERE session_id = %s
                """

                update_values = (
                    state.provider,
                    state.data_source,
                    state.table_name,
                    state.schema_name,
                    state.has_initial_sync,
                    state.last_sync_at.isoformat() if state.last_sync_at else None,
                    state.total_emails,
                    state.backward_job_id,
                    state.forward_job_id,
                    state.updated_at.isoformat(),
                    state.session_id  # WHERE clause
                )

                cursor.execute(update_sql, update_values)
                conn.commit()
                logger.info(f"[SessionStateManager] Updated existing state for {state.session_id}")

            cursor.close()
            conn.close()

            return True

        except Exception as e:
            logger.error(f"[SessionStateManager] Failed to save state: {e}")
            return False

    @staticmethod
    def delete(session_id: str) -> bool:
        """
        Delete session state.

        Args:
            session_id: Session identifier

        Returns:
            True if successful
        """
        try:
            conn = get_db_connection()
            cursor = conn.cursor()

            delete_sql = "DELETE FROM session_state WHERE session_id = %s"
            cursor.execute(delete_sql, (session_id,))

            conn.commit()
            cursor.close()
            conn.close()

            logger.info(f"[SessionStateManager] Deleted state for {session_id}")
            return True

        except Exception as e:
            logger.error(f"[SessionStateManager] Failed to delete state: {e}")
            return False


# =============================================================================
# Helper Functions
# =============================================================================

def create_workflow_state_from_session(
    session_state: SessionState,
    user_query: str
) -> WorkflowState:
    """
    Create a fresh WorkflowState from SessionState.

    This is the bridge between persistent session state and per-request workflow.

    Args:
        session_state: Loaded SessionState
        user_query: Current user query

    Returns:
        New WorkflowState with inherited context
    """
    workflow = WorkflowState(
        session_id=session_state.session_id,
        provider=session_state.provider,
        data_source=session_state.data_source,
        user_query=user_query,
        table_name=session_state.table_name,
        schema_name=session_state.schema_name,
        is_first_sync=not session_state.has_initial_sync,
        last_sync_timestamp=session_state.last_sync_at
    )

    logger.info(f"[StateManager] Created workflow state: {workflow.get_context_summary()}")
    return workflow


def update_session_from_workflow(
    session_state: SessionState,
    workflow_state: WorkflowState
) -> SessionState:
    """
    Update SessionState with results from WorkflowState.

    After a workflow completes, update the persistent session state
    with new information learned during the workflow.

    Args:
        session_state: SessionState to update
        workflow_state: Completed WorkflowState

    Returns:
        Updated SessionState
    """
    # Update table name if this was first sync
    if workflow_state.is_first_sync and workflow_state.table_name:
        session_state.table_name = workflow_state.table_name
        session_state.has_initial_sync = True

    # Update email count
    if workflow_state.rows_loaded > 0:
        session_state.total_emails += workflow_state.rows_loaded
        session_state.last_sync_at = datetime.now(timezone.utc)

    # Update background job IDs
    for job in workflow_state.background_jobs_created:
        if job.get('sync_type') == 'backward':
            session_state.backward_job_id = job.get('job_id')
        elif job.get('sync_type') == 'forward':
            session_state.forward_job_id = job.get('job_id')

    session_state.updated_at = datetime.now(timezone.utc)

    logger.info(f"[StateManager] Updated session state from workflow: {session_state.session_id}")
    return session_state


if __name__ == "__main__":
    """Test state manager"""

    print("=" * 80)
    print("STATE MANAGER - TEST")
    print("=" * 80)

    # Test 1: Create table
    print("\n[Test 1] Create session_state table:")
    result = SessionStateManager.create_session_state_table()
    print(f"  Result: {result}")

    # Test 2: Create and save session state
    print("\n[Test 2] Create and save session state:")
    session = SessionState(
        session_id="test_user_123",
        provider="gmail",
        data_source="mcp"
    )
    save_result = SessionStateManager.save(session)
    print(f"  Saved: {save_result}")

    # Test 3: Load session state
    print("\n[Test 3] Load session state:")
    loaded_session = SessionStateManager.load_or_create("test_user_123")
    print(f"  Loaded: {loaded_session.session_id}")
    print(f"  Provider: {loaded_session.provider}")
    print(f"  Has initial sync: {loaded_session.has_initial_sync}")

    # Test 4: Create workflow state from session
    print("\n[Test 4] Create workflow state from session:")
    workflow = create_workflow_state_from_session(
        session_state=loaded_session,
        user_query="Show me my Gmail emails"
    )
    print(f"  Workflow ID: {workflow.workflow_id[:8]}")
    print(f"  Summary: {workflow.get_context_summary()}")

    # Test 5: Update workflow
    print("\n[Test 5] Update workflow steps:")
    workflow.update_step("fetch", {"count": 179})
    workflow.message_count = 179
    workflow.update_step("schema")
    workflow.table_name = "gmail_emails_test_user_123"
    workflow.update_step("load")
    workflow.rows_loaded = 179

    print(f"  Steps completed: {workflow.steps_completed}")
    print(f"  Current step: {workflow.current_step}")

    # Test 6: Update session from workflow
    print("\n[Test 6] Update session from workflow:")
    updated_session = update_session_from_workflow(loaded_session, workflow)
    print(f"  Table name: {updated_session.table_name}")
    print(f"  Total emails: {updated_session.total_emails}")
    print(f"  Has initial sync: {updated_session.has_initial_sync}")

    # Test 7: Save updated session
    print("\n[Test 7] Save updated session:")
    save_result = SessionStateManager.save(updated_session)
    print(f"  Saved: {save_result}")

    print("\n" + "=" * 80 + "\n")
