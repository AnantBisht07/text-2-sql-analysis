"""
Sync Job Manager

Manages background and scheduled sync jobs for MCP data providers (Gmail, Slack, etc.).
Tracks job state, progress, and scheduling in the database.

"""

import os
import uuid
import psycopg2
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv
from agno.utils.log import logger

# Load environment variables
project_root = Path(__file__).parent.parent.parent
load_dotenv(project_root / '.env')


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


# ============================================================================
# Sync Job CRUD Operations
# ============================================================================

def create_sync_jobs_table() -> bool:
    """
    Create sync_jobs table if it doesn't exist.

    Schema:
        - job_id: Unique job identifier
        - user_id: User/session ID
        - table_name: Target table for sync
        - provider: Data provider (gmail, slack, etc.)
        - sync_type: 'backward' or 'forward'
        - status: 'pending', 'running', 'paused', 'completed', 'failed'
        - current_window_start: Current batch start timestamp
        - current_window_end: Current batch end timestamp
        - total_emails_synced: Total count
        - error_message: Error details if failed
        - last_sync_at: Last successful sync time
        - created_at: Job creation time
        - updated_at: Last update time

    Returns:
        True if successful, False otherwise
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        create_table_sql = """
        CREATE TABLE IF NOT EXISTS sync_jobs (
            job_id VARCHAR(255) PRIMARY KEY,
            user_id VARCHAR(255) NOT NULL,
            table_name VARCHAR(255) NOT NULL,
            provider VARCHAR(50) NOT NULL,
            sync_type VARCHAR(50) NOT NULL,
            status VARCHAR(50) NOT NULL DEFAULT 'pending',
            current_window_start TIMESTAMP,
            current_window_end TIMESTAMP,
            total_emails_synced INTEGER DEFAULT 0,
            error_message TEXT,
            last_sync_at TIMESTAMP,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """

        cursor.execute(create_table_sql)
        conn.commit()
        cursor.close()
        conn.close()

        logger.info("[Sync Job Manager] sync_jobs table created/verified")
        return True

    except Exception as e:
        logger.error(f"[Sync Job Manager] Failed to create sync_jobs table: {e}")
        return False


def create_sync_job(
    user_id: str,
    table_name: str,
    provider: str,
    sync_type: str,
    window_start: Optional[datetime] = None,
    window_end: Optional[datetime] = None
) -> Dict[str, Any]:
    """
    Create a new sync job.

    Args:
        user_id: User/session identifier
        table_name: Target table name
        provider: Data provider (gmail, slack, etc.)
        sync_type: 'backward' or 'forward'
        window_start: Optional initial window start
        window_end: Optional initial window end

    Returns:
        {
            "status": "success" | "error",
            "job_id": "uuid-string",
            "message": "..."
        }
    """
    try:
        # Ensure table exists
        create_sync_jobs_table()

        job_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        conn = get_db_connection()
        cursor = conn.cursor()

        insert_sql = """
        INSERT INTO sync_jobs (
            job_id, user_id, table_name, provider, sync_type,
            status, current_window_start, current_window_end,
            created_at, updated_at
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """

        cursor.execute(insert_sql, (
            job_id, user_id, table_name, provider, sync_type,
            'pending',
            window_start.isoformat() if window_start else None,
            window_end.isoformat() if window_end else None,
            now.isoformat(), now.isoformat()
        ))

        conn.commit()
        cursor.close()
        conn.close()

        logger.info(f"[Sync Job Manager] Created sync job: {job_id} ({sync_type} for {provider})")

        return {
            "status": "success",
            "job_id": job_id,
            "message": f"Sync job created: {job_id}"
        }

    except Exception as e:
        logger.error(f"[Sync Job Manager] Failed to create sync job: {e}")
        return {
            "status": "error",
            "job_id": None,
            "message": f"Failed to create sync job: {str(e)}"
        }


def get_sync_job(job_id: str) -> Optional[Dict[str, Any]]:
    """
    Get sync job by ID.

    Args:
        job_id: Job identifier

    Returns:
        Job dict or None if not found
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        select_sql = "SELECT * FROM sync_jobs WHERE job_id = %s"
        cursor.execute(select_sql, (job_id,))

        row = cursor.fetchone()
        cursor.close()
        conn.close()

        if not row:
            return None

        # Convert row to dict (assuming psycopg2 DictCursor or similar)
        # For safety, manually map columns
        job = {
            "job_id": row[0],
            "user_id": row[1],
            "table_name": row[2],
            "provider": row[3],
            "sync_type": row[4],
            "status": row[5],
            "current_window_start": row[6],
            "current_window_end": row[7],
            "total_emails_synced": row[8],
            "error_message": row[9],
            "last_sync_at": row[10],
            "created_at": row[11],
            "updated_at": row[12]
        }

        return job

    except Exception as e:
        logger.error(f"[Sync Job Manager] Failed to get sync job: {e}")
        return None


def update_sync_job(
    job_id: str,
    status: Optional[str] = None,
    window_start: Optional[datetime] = None,
    window_end: Optional[datetime] = None,
    emails_synced: Optional[int] = None,
    error_message: Optional[str] = None
) -> bool:
    """
    Update sync job fields.

    Args:
        job_id: Job identifier
        status: New status (optional)
        window_start: New window start (optional)
        window_end: New window end (optional)
        emails_synced: Total emails synced count (optional)
        error_message: Error message if failed (optional)

    Returns:
        True if successful
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        updates = []
        values = []

        if status:
            updates.append("status = %s")
            values.append(status)

        if window_start:
            updates.append("current_window_start = %s")
            values.append(window_start.isoformat())

        if window_end:
            updates.append("current_window_end = %s")
            values.append(window_end.isoformat())

        if emails_synced is not None:
            updates.append("total_emails_synced = %s")
            values.append(emails_synced)

        if error_message:
            updates.append("error_message = %s")
            values.append(error_message)

        # Always update last_sync_at and updated_at
        now = datetime.now(timezone.utc)
        updates.append("last_sync_at = %s")
        updates.append("updated_at = %s")
        values.extend([now.isoformat(), now.isoformat()])

        # Add job_id for WHERE clause
        values.append(job_id)

        update_sql = f"""
        UPDATE sync_jobs
        SET {', '.join(updates)}
        WHERE job_id = %s
        """

        cursor.execute(update_sql, values)
        conn.commit()
        cursor.close()
        conn.close()

        logger.info(f"[Sync Job Manager] Updated sync job: {job_id}")
        return True

    except Exception as e:
        logger.error(f"[Sync Job Manager] Failed to update sync job: {e}")
        return False


def list_sync_jobs(
    user_id: Optional[str] = None,
    provider: Optional[str] = None,
    sync_type: Optional[str] = None,
    status: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    List sync jobs with optional filters.

    Args:
        user_id: Filter by user ID (optional)
        provider: Filter by provider (optional)
        sync_type: Filter by sync type (optional)
        status: Filter by status (optional)

    Returns:
        List of job dicts
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        where_clauses = []
        values = []

        if user_id:
            where_clauses.append("user_id = %s")
            values.append(user_id)

        if provider:
            where_clauses.append("provider = %s")
            values.append(provider)

        if sync_type:
            where_clauses.append("sync_type = %s")
            values.append(sync_type)

        if status:
            where_clauses.append("status = %s")
            values.append(status)

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        select_sql = f"""
        SELECT * FROM sync_jobs
        WHERE {where_sql}
        ORDER BY created_at DESC
        """

        cursor.execute(select_sql, values)
        rows = cursor.fetchall()
        cursor.close()
        conn.close()

        jobs = []
        for row in rows:
            job = {
                "job_id": row[0],
                "user_id": row[1],
                "table_name": row[2],
                "provider": row[3],
                "sync_type": row[4],
                "status": row[5],
                "current_window_start": row[6],
                "current_window_end": row[7],
                "total_emails_synced": row[8],
                "error_message": row[9],
                "last_sync_at": row[10],
                "created_at": row[11],
                "updated_at": row[12]
            }
            jobs.append(job)

        return jobs

    except Exception as e:
        logger.error(f"[Sync Job Manager] Failed to list sync jobs: {e}")
        return []


def delete_sync_job(job_id: str) -> bool:
    """
    Delete sync job by ID.

    Args:
        job_id: Job identifier

    Returns:
        True if successful
    """
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        delete_sql = "DELETE FROM sync_jobs WHERE job_id = %s"
        cursor.execute(delete_sql, (job_id,))

        conn.commit()
        cursor.close()
        conn.close()

        logger.info(f"[Sync Job Manager] Deleted sync job: {job_id}")
        return True

    except Exception as e:
        logger.error(f"[Sync Job Manager] Failed to delete sync job: {e}")
        return False


# ============================================================================
# Helper Functions
# ============================================================================

def get_active_jobs(user_id: str, provider: str) -> List[Dict[str, Any]]:
    """
    Get all active (running or pending) jobs for a user and provider.

    Args:
        user_id: User identifier
        provider: Provider name

    Returns:
        List of active jobs
    """
    running_jobs = list_sync_jobs(user_id=user_id, provider=provider, status='running')
    pending_jobs = list_sync_jobs(user_id=user_id, provider=provider, status='pending')

    return running_jobs + pending_jobs


def has_active_sync(user_id: str, provider: str, sync_type: str) -> bool:
    """
    Check if user already has an active sync job of this type.

    Args:
        user_id: User identifier
        provider: Provider name
        sync_type: Sync type ('backward' or 'forward')

    Returns:
        True if active job exists
    """
    jobs = list_sync_jobs(user_id=user_id, provider=provider, sync_type=sync_type)

    for job in jobs:
        if job["status"] in ['running', 'pending']:
            return True

    return False


if __name__ == "__main__":
    """Test sync job manager"""

    print("="*80)
    print("SYNC JOB MANAGER - TEST")
    print("="*80)

    # Test 1: Create table
    print("\n[Test 1] Create sync_jobs table:")
    result = create_sync_jobs_table()
    print(f"  Result: {result}")

    # Test 2: Create sync job
    print("\n[Test 2] Create sync job:")
    job_result = create_sync_job(
        user_id="test_user_123",
        table_name="gmail_emails_test_user_123",
        provider="gmail",
        sync_type="backward"
    )
    print(f"  Status: {job_result['status']}")
    print(f"  Job ID: {job_result['job_id']}")

    # Test 3: Get sync job
    if job_result["status"] == "success":
        print("\n[Test 3] Get sync job:")
        job = get_sync_job(job_result["job_id"])
        if job:
            print(f"  Found: {job['job_id']}")
            print(f"  Status: {job['status']}")
            print(f"  Type: {job['sync_type']}")

    # Test 4: Update sync job
    print("\n[Test 4] Update sync job:")
    update_result = update_sync_job(
        job_id=job_result["job_id"],
        status="running",
        emails_synced=50
    )
    print(f"  Updated: {update_result}")

    # Test 5: List sync jobs
    print("\n[Test 5] List sync jobs:")
    jobs = list_sync_jobs(user_id="test_user_123")
    print(f"  Found {len(jobs)} jobs")

    print("\n" + "="*80)
