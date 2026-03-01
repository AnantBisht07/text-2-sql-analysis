"""
Scheduled Forward Sync Worker

Automatically syncs new emails every N hours (default: 2 hours).
Runs in the background and keeps Gmail data fresh.

How it works:
- Checks last_synced_at timestamp from database
- Fetches new emails since that timestamp
- Uses UPSERT to load new emails
- Updates last_synced_at
- Repeats every N hours

Author: Claude Code
Created: 2026-02-10
"""

import asyncio
from typing import Dict, Any, Optional
from datetime import datetime, timedelta, timezone
from agno.utils.log import logger

from agents.new_sql.mcp_data_fetcher import fetch_gmail_messages_via_mcp
from agents.new_sql.mcp_data_loader import load_gmail_data_to_doltgres
from agents.new_sql.mcp_sync_manager import (
    determine_sync_strategy,
    calculate_incremental_time_window,
    get_last_sync_timestamp
)
from agents.new_sql.sync_job_manager import (
    create_sync_job,
    update_sync_job,
    get_sync_job,
    has_active_sync
)


# ============================================================================
# Configuration
# ============================================================================

DEFAULT_SYNC_INTERVAL_HOURS = 2
DEFAULT_MAX_EMAILS_PER_RUN = 1000


# ============================================================================
# Scheduled Forward Sync
# ============================================================================

async def start_scheduled_forward_sync(
    access_token: str,
    user_id: str,
    table_name: str,
    schema_name: str,
    schema_metadata: Dict[str, Any],
    interval_hours: int = DEFAULT_SYNC_INTERVAL_HOURS,
    max_emails_per_run: int = DEFAULT_MAX_EMAILS_PER_RUN
) -> Dict[str, Any]:
    """
    Start scheduled forward sync (every N hours).

    Args:
        access_token: User's access token
        user_id: User/session identifier
        table_name: Target table name
        schema_name: Schema name (default: "public")
        schema_metadata: Schema metadata for data loading
        interval_hours: Sync interval in hours (default: 2)
        max_emails_per_run: Max emails per sync run (default: 1000)

    Returns:
        {
            "status": "success" | "error",
            "job_id": "...",
            "message": "..."
        }
    """
    try:
        # Check if already has active forward sync
        if has_active_sync(user_id, "gmail", "forward"):
            logger.warning(f"[Forward Sync] User {user_id} already has active forward sync")
            return {
                "status": "error",
                "job_id": None,
                "message": "Forward sync already active for this user"
            }

        # Create sync job
        job_result = create_sync_job(
            user_id=user_id,
            table_name=table_name,
            provider="gmail",
            sync_type="forward"
        )

        if job_result["status"] != "success":
            return job_result

        job_id = job_result["job_id"]

        logger.info(f"[Forward Sync] Starting scheduled sync job {job_id} (every {interval_hours}h)")

        # Start async worker (non-blocking)
        asyncio.create_task(_scheduled_forward_sync_worker(
            job_id=job_id,
            access_token=access_token,
            user_id=user_id,
            table_name=table_name,
            schema_name=schema_name,
            schema_metadata=schema_metadata,
            interval_hours=interval_hours,
            max_emails_per_run=max_emails_per_run
        ))

        return {
            "status": "success",
            "job_id": job_id,
            "message": f"Scheduled forward sync started: {job_id} (every {interval_hours}h)"
        }

    except Exception as e:
        logger.error(f"[Forward Sync] Failed to start: {e}")
        return {
            "status": "error",
            "job_id": None,
            "message": f"Failed to start forward sync: {str(e)}"
        }


async def _scheduled_forward_sync_worker(
    job_id: str,
    access_token: str,
    user_id: str,
    table_name: str,
    schema_name: str,
    schema_metadata: Dict[str, Any],
    interval_hours: int,
    max_emails_per_run: int
):
    """
    Background worker that runs forward sync every N hours.

    This runs continuously until stopped/paused.
    """
    try:
        # Update job status to running
        update_sync_job(job_id, status="running")

        logger.info(f"[Forward Sync Worker] Starting job {job_id} (interval: {interval_hours}h)")

        run_number = 1
        total_synced = 0

        while True:
            # Check if job was paused
            job = get_sync_job(job_id)
            if job and job["status"] == "paused":
                logger.info(f"[Forward Sync Worker] Job {job_id} is paused, stopping worker")
                break

            logger.info(f"[Forward Sync Worker] Run #{run_number}")

            try:
                # Get last sync timestamp from database
                last_sync_timestamp = get_last_sync_timestamp(table_name, schema_name)

                if not last_sync_timestamp:
                    logger.warning(f"[Forward Sync Worker] No last_synced_at found, using 1 hour ago")
                    last_sync_timestamp = datetime.now(timezone.utc) - timedelta(hours=1)

                logger.info(f"[Forward Sync Worker] Fetching emails since {last_sync_timestamp}")

                # Calculate incremental time window
                time_window = calculate_incremental_time_window(
                    last_sync_timestamp=last_sync_timestamp,
                    provider="gmail"
                )

                # Fetch new emails
                fetch_result = await fetch_gmail_messages_via_mcp(
                    access_token=access_token,
                    user_id=user_id,
                    time_window=time_window,
                    max_messages=max_emails_per_run
                )

                if fetch_result["status"] == "error":
                    logger.error(f"[Forward Sync Worker] Fetch failed: {fetch_result.get('message')}")
                    # Don't fail the entire job, just skip this run
                    await asyncio.sleep(interval_hours * 3600)
                    run_number += 1
                    continue

                messages = fetch_result["messages"]
                message_count = fetch_result["count"]

                logger.info(f"[Forward Sync Worker] Fetched {message_count} new emails")

                # Load new emails (always use UPSERT)
                if message_count > 0:
                    load_result = await load_gmail_data_to_doltgres(
                        messages=messages,
                        schema_metadata=schema_metadata,
                        batch_size=100,
                        use_upsert=True  # Always UPSERT for forward sync
                    )

                    if load_result["status"] == "error":
                        logger.error(f"[Forward Sync Worker] Load failed: {load_result.get('message')}")
                        # Don't fail, just skip this run
                        await asyncio.sleep(interval_hours * 3600)
                        run_number += 1
                        continue

                    run_synced = load_result["rows_loaded"]
                    total_synced += run_synced

                    logger.info(f"[Forward Sync Worker] Loaded {run_synced} emails (total: {total_synced})")

                # Update job progress
                now = datetime.now(timezone.utc)
                update_sync_job(
                    job_id=job_id,
                    window_end=now,
                    emails_synced=total_synced
                )

                logger.info(f"[Forward Sync Worker] Run #{run_number} complete. Next run in {interval_hours}h")

            except Exception as e:
                logger.error(f"[Forward Sync Worker] Run #{run_number} error: {e}", exc_info=True)
                # Continue to next run despite error

            # Wait for next interval
            run_number += 1
            await asyncio.sleep(interval_hours * 3600)

    except Exception as e:
        logger.error(f"[Forward Sync Worker] Fatal error: {e}", exc_info=True)
        update_sync_job(
            job_id=job_id,
            status="failed",
            error_message=str(e)
        )


# ============================================================================
# Manual Trigger
# ============================================================================

async def trigger_forward_sync_now(
    access_token: str,
    user_id: str,
    table_name: str,
    schema_name: str,
    schema_metadata: Dict[str, Any],
    max_emails: int = DEFAULT_MAX_EMAILS_PER_RUN
) -> Dict[str, Any]:
    """
    Manually trigger forward sync immediately (one-time).

    This is useful for testing or when user explicitly requests fresh data.

    Args:
        access_token: User's access token
        user_id: User/session identifier
        table_name: Target table name
        schema_name: Schema name
        schema_metadata: Schema metadata
        max_emails: Max emails to fetch

    Returns:
        Status dict with results
    """
    try:
        logger.info(f"[Forward Sync] Manual trigger for user {user_id}")

        # Get last sync timestamp
        last_sync_timestamp = get_last_sync_timestamp(table_name, schema_name)

        if not last_sync_timestamp:
            logger.warning(f"[Forward Sync] No last_synced_at found, using 1 hour ago")
            last_sync_timestamp = datetime.now(timezone.utc) - timedelta(hours=1)

        # Calculate time window
        time_window = calculate_incremental_time_window(
            last_sync_timestamp=last_sync_timestamp,
            provider="gmail"
        )

        # Fetch emails
        fetch_result = await fetch_gmail_messages_via_mcp(
            access_token=access_token,
            user_id=user_id,
            time_window=time_window,
            max_messages=max_emails
        )

        if fetch_result["status"] == "error":
            return {
                "status": "error",
                "message": f"Fetch failed: {fetch_result.get('message')}"
            }

        messages = fetch_result["messages"]
        message_count = fetch_result["count"]

        logger.info(f"[Forward Sync] Fetched {message_count} new emails")

        # Load emails
        if message_count > 0:
            load_result = await load_gmail_data_to_doltgres(
                messages=messages,
                schema_metadata=schema_metadata,
                batch_size=100,
                use_upsert=True
            )

            if load_result["status"] == "error":
                return {
                    "status": "error",
                    "message": f"Load failed: {load_result.get('message')}"
                }

            return {
                "status": "success",
                "emails_fetched": message_count,
                "emails_loaded": load_result["rows_loaded"],
                "message": f"Successfully synced {load_result['rows_loaded']} new emails"
            }
        else:
            return {
                "status": "success",
                "emails_fetched": 0,
                "emails_loaded": 0,
                "message": "No new emails found"
            }

    except Exception as e:
        logger.error(f"[Forward Sync] Manual trigger failed: {e}")
        return {
            "status": "error",
            "message": f"Failed to sync: {str(e)}"
        }


# ============================================================================
# Pause/Stop Functionality
# ============================================================================

async def stop_scheduled_forward_sync(job_id: str) -> Dict[str, Any]:
    """
    Stop a running scheduled forward sync.

    Args:
        job_id: Job identifier

    Returns:
        Status dict
    """
    try:
        job = get_sync_job(job_id)

        if not job:
            return {"status": "error", "message": f"Job {job_id} not found"}

        # Update status to paused (worker will see this and stop)
        update_sync_job(job_id, status="paused")

        logger.info(f"[Forward Sync] Stopped job {job_id}")

        return {"status": "success", "message": f"Forward sync {job_id} stopped"}

    except Exception as e:
        logger.error(f"[Forward Sync] Failed to stop job: {e}")
        return {"status": "error", "message": str(e)}


# ============================================================================
# Status Query
# ============================================================================

def get_forward_sync_status(job_id: str) -> Optional[Dict[str, Any]]:
    """
    Get status of a forward sync job.

    Args:
        job_id: Job identifier

    Returns:
        Job status dict or None
    """
    job = get_sync_job(job_id)

    if not job:
        return None

    # Calculate next run time (approximate)
    next_run = None
    if job["status"] == "running" and job["last_sync_at"]:
        # Assume DEFAULT_SYNC_INTERVAL_HOURS
        next_run = job["last_sync_at"] + timedelta(hours=DEFAULT_SYNC_INTERVAL_HOURS)

    return {
        "job_id": job["job_id"],
        "status": job["status"],
        "total_emails_synced": job["total_emails_synced"],
        "last_sync_at": job["last_sync_at"],
        "next_run_at": next_run,
        "error_message": job["error_message"]
    }


if __name__ == "__main__":
    """Test forward sync timing logic"""

    print("="*80)
    print("SCHEDULED FORWARD SYNC - TEST")
    print("="*80)

    # Test 1: Calculate intervals
    print("\n[Test 1] Sync intervals:")
    interval_hours = 2
    now = datetime.now(timezone.utc)

    for i in range(1, 6):
        sync_time = now + timedelta(hours=interval_hours * (i - 1))
        print(f"  Run #{i}: {sync_time.strftime('%Y-%m-%d %H:%M:%S')}")

    print("\n" + "="*80)
