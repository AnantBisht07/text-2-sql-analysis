"""
Background Backward Sync Worker

Fetches older emails beyond the initial 3-month window in the background.
Runs asynchronously without blocking user queries.

How it works:
- Initial sync: Last 3 months (e.g., Nov 2025 - Feb 2026)
- Backward sync: Goes backwards in 3-month batches
  - Batch 1: Aug 2025 - Nov 2025
  - Batch 2: May 2025 - Aug 2025
  - Batch 3: Feb 2025 - May 2025
  - Continue until limit reached (default: 2 years)

Author: Claude Code
Created: 2026-02-10
"""

import asyncio
from typing import Dict, Any, Optional
from datetime import datetime, timedelta, timezone
from agno.utils.log import logger

from agents.new_sql.mcp_data_fetcher import fetch_gmail_messages_via_mcp
from agents.new_sql.mcp_data_loader import load_gmail_data_to_doltgres
from agents.new_sql.sync_job_manager import (
    create_sync_job,
    update_sync_job,
    get_sync_job
)


# ============================================================================
# Configuration
# ============================================================================

DEFAULT_BATCH_MONTHS = 3  # Fetch 3 months per batch
DEFAULT_MAX_YEARS = 2     # Go back maximum 2 years
DEFAULT_MAX_EMAILS_PER_BATCH = 10000


# ============================================================================
# Background Backward Sync
# ============================================================================

async def start_backward_sync(
    access_token: str,
    user_id: str,
    table_name: str,
    schema_metadata: Dict[str, Any],
    initial_window_end: datetime,
    batch_months: int = DEFAULT_BATCH_MONTHS,
    max_years: int = DEFAULT_MAX_YEARS,
    max_emails_per_batch: int = DEFAULT_MAX_EMAILS_PER_BATCH
) -> Dict[str, Any]:
    """
    Start background backward sync to fetch older emails.

    Args:
        access_token: User's access token
        user_id: User/session identifier
        table_name: Target table name
        schema_metadata: Schema metadata for data loading
        initial_window_end: End of initial sync window (start going backward from here)
        batch_months: Months per batch (default: 3)
        max_years: Maximum years to go back (default: 2)
        max_emails_per_batch: Max emails per batch (default: 10000)

    Returns:
        {
            "status": "success" | "error",
            "job_id": "...",
            "message": "..."
        }
    """
    try:
        # Create sync job
        job_result = create_sync_job(
            user_id=user_id,
            table_name=table_name,
            provider="gmail",
            sync_type="backward"
        )

        if job_result["status"] != "success":
            return job_result

        job_id = job_result["job_id"]

        logger.info(f"[Backward Sync] Starting job {job_id} for user {user_id}")

        # Start async worker (non-blocking)
        asyncio.create_task(_backward_sync_worker(
            job_id=job_id,
            access_token=access_token,
            user_id=user_id,
            table_name=table_name,
            schema_metadata=schema_metadata,
            initial_window_end=initial_window_end,
            batch_months=batch_months,
            max_years=max_years,
            max_emails_per_batch=max_emails_per_batch
        ))

        return {
            "status": "success",
            "job_id": job_id,
            "message": f"Background backward sync started: {job_id}"
        }

    except Exception as e:
        logger.error(f"[Backward Sync] Failed to start: {e}")
        return {
            "status": "error",
            "job_id": None,
            "message": f"Failed to start backward sync: {str(e)}"
        }


async def _backward_sync_worker(
    job_id: str,
    access_token: str,
    user_id: str,
    table_name: str,
    schema_metadata: Dict[str, Any],
    initial_window_end: datetime,
    batch_months: int,
    max_years: int,
    max_emails_per_batch: int
):
    """
    Background worker that fetches older emails in batches.

    This runs asynchronously and updates the sync job status as it progresses.
    """
    try:
        # Update job status to running
        update_sync_job(job_id, status="running")

        logger.info(f"[Backward Sync Worker] Starting job {job_id}")

        total_synced = 0
        current_window_end = initial_window_end
        max_window_start = current_window_end - timedelta(days=max_years * 365)

        batch_number = 1

        while True:
            # Calculate batch window
            batch_window_start = current_window_end - timedelta(days=batch_months * 30)

            # Check if we've reached the limit
            if batch_window_start < max_window_start:
                batch_window_start = max_window_start
                logger.info(f"[Backward Sync Worker] Reached max limit ({max_years} years)")

            logger.info(f"[Backward Sync Worker] Batch {batch_number}: {batch_window_start} to {current_window_end}")

            # Update job with current batch window
            update_sync_job(
                job_id=job_id,
                window_start=batch_window_start,
                window_end=current_window_end
            )

            # Create Gmail time window
            time_window = {
                "start_utc": batch_window_start,
                "end_utc": current_window_end,
                "gmail_query": f"after:{batch_window_start.strftime('%Y/%m/%d')} before:{current_window_end.strftime('%Y/%m/%d')}"
            }

            # Fetch emails for this batch
            fetch_result = await fetch_gmail_messages_via_mcp(
                access_token=access_token,
                user_id=user_id,
                time_window=time_window,
                max_messages=max_emails_per_batch
            )

            if fetch_result["status"] == "error":
                logger.error(f"[Backward Sync Worker] Fetch failed: {fetch_result.get('message')}")
                update_sync_job(
                    job_id=job_id,
                    status="failed",
                    error_message=fetch_result.get("message")
                )
                return

            messages = fetch_result["messages"]
            message_count = fetch_result["count"]

            logger.info(f"[Backward Sync Worker] Fetched {message_count} emails for batch {batch_number}")

            # Load emails into database (always use UPSERT for backward sync)
            if message_count > 0:
                load_result = await load_gmail_data_to_doltgres(
                    messages=messages,
                    schema_metadata=schema_metadata,
                    batch_size=100,
                    use_upsert=True  # Always UPSERT for backward sync
                )

                if load_result["status"] == "error":
                    logger.error(f"[Backward Sync Worker] Load failed: {load_result.get('message')}")
                    update_sync_job(
                        job_id=job_id,
                        status="failed",
                        error_message=load_result.get("message")
                    )
                    return

                total_synced += load_result["rows_loaded"]

                logger.info(f"[Backward Sync Worker] Loaded {load_result['rows_loaded']} emails (total: {total_synced})")

            # Update job progress
            update_sync_job(
                job_id=job_id,
                emails_synced=total_synced
            )

            # Check if we've reached the limit or no more emails
            if batch_window_start <= max_window_start or message_count == 0:
                logger.info(f"[Backward Sync Worker] Completed! Total synced: {total_synced}")
                update_sync_job(job_id=job_id, status="completed", emails_synced=total_synced)
                break

            # Move to next batch
            current_window_end = batch_window_start
            batch_number += 1

            # Optional: Add delay between batches to avoid rate limiting
            await asyncio.sleep(2)

    except Exception as e:
        logger.error(f"[Backward Sync Worker] Error: {e}", exc_info=True)
        update_sync_job(
            job_id=job_id,
            status="failed",
            error_message=str(e)
        )


# ============================================================================
# Pause/Resume Functionality
# ============================================================================

async def pause_backward_sync(job_id: str) -> Dict[str, Any]:
    """
    Pause a running backward sync job.

    Args:
        job_id: Job identifier

    Returns:
        Status dict
    """
    try:
        job = get_sync_job(job_id)

        if not job:
            return {"status": "error", "message": f"Job {job_id} not found"}

        if job["status"] != "running":
            return {"status": "error", "message": f"Job {job_id} is not running"}

        # Update status to paused
        update_sync_job(job_id, status="paused")

        logger.info(f"[Backward Sync] Paused job {job_id}")

        return {"status": "success", "message": f"Job {job_id} paused"}

    except Exception as e:
        logger.error(f"[Backward Sync] Failed to pause job: {e}")
        return {"status": "error", "message": str(e)}


async def resume_backward_sync(
    job_id: str,
    access_token: str,
    schema_metadata: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Resume a paused backward sync job.

    Args:
        job_id: Job identifier
        access_token: User's access token
        schema_metadata: Schema metadata

    Returns:
        Status dict
    """
    try:
        job = get_sync_job(job_id)

        if not job:
            return {"status": "error", "message": f"Job {job_id} not found"}

        if job["status"] != "paused":
            return {"status": "error", "message": f"Job {job_id} is not paused"}

        # Resume from where it left off
        current_window_end = job["current_window_end"]

        if not current_window_end:
            return {"status": "error", "message": "No checkpoint found to resume from"}

        logger.info(f"[Backward Sync] Resuming job {job_id} from {current_window_end}")

        # Restart worker from last checkpoint
        asyncio.create_task(_backward_sync_worker(
            job_id=job_id,
            access_token=access_token,
            user_id=job["user_id"],
            table_name=job["table_name"],
            schema_metadata=schema_metadata,
            initial_window_end=current_window_end,
            batch_months=DEFAULT_BATCH_MONTHS,
            max_years=DEFAULT_MAX_YEARS,
            max_emails_per_batch=DEFAULT_MAX_EMAILS_PER_BATCH
        ))

        return {"status": "success", "message": f"Job {job_id} resumed"}

    except Exception as e:
        logger.error(f"[Backward Sync] Failed to resume job: {e}")
        return {"status": "error", "message": str(e)}


# ============================================================================
# Status Query
# ============================================================================

def get_backward_sync_status(job_id: str) -> Optional[Dict[str, Any]]:
    """
    Get status of a backward sync job.

    Args:
        job_id: Job identifier

    Returns:
        Job status dict or None
    """
    job = get_sync_job(job_id)

    if not job:
        return None

    return {
        "job_id": job["job_id"],
        "status": job["status"],
        "total_emails_synced": job["total_emails_synced"],
        "current_window_start": job["current_window_start"],
        "current_window_end": job["current_window_end"],
        "last_sync_at": job["last_sync_at"],
        "error_message": job["error_message"]
    }


if __name__ == "__main__":
    """Test backward sync logic (without actual API calls)"""

    print("="*80)
    print("BACKGROUND BACKWARD SYNC - TEST")
    print("="*80)

    # Test 1: Calculate batch windows
    print("\n[Test 1] Calculate batch windows:")
    initial_end = datetime(2026, 2, 10, tzinfo=timezone.utc)
    batch_months = 3
    max_years = 2

    current_end = initial_end
    max_start = current_end - timedelta(days=max_years * 365)

    for i in range(1, 9):
        batch_start = current_end - timedelta(days=batch_months * 30)

        if batch_start < max_start:
            batch_start = max_start

        print(f"  Batch {i}: {batch_start.date()} to {current_end.date()}")

        if batch_start <= max_start:
            print("  Reached limit!")
            break

        current_end = batch_start

    print("\n" + "="*80)
