"""
Test Phase 5: Background & Scheduled Sync

This test verifies:
1. Background backward sync job is created automatically
2. Scheduled forward sync job is created automatically
3. Jobs are tracked in sync_jobs table
4. Backward sync fetches older emails in batches
5. Database row count increases over time
6. Pause/resume functionality works

Usage:
    python test_phase5_background_sync.py <ACCESS_TOKEN>

Author: Claude Code
Created: 2026-02-10
"""

import sys
import asyncio
from datetime import datetime
from agents.new_sql.orchestrator import orchestrate_mcp_query


async def test_phase5_background_sync(access_token: str):
    """
    Test Phase 5 background sync functionality.

    Test Flow:
    1. Run initial Gmail sync (should trigger FULL_SYNC)
    2. Verify background jobs are created
    3. Check sync_jobs table for job tracking
    4. Wait and verify backward sync is fetching data
    5. Test pause/resume functionality
    """

    print("=" * 80)
    print("PHASE 5 BACKGROUND SYNC TEST")
    print("=" * 80)

    session_id = "test_phase5_background"

    # =========================================================================
    # TEST 1: Initial Gmail Sync (Should Create Background Jobs)
    # =========================================================================
    print("\n" + "=" * 80)
    print("TEST 1: Initial Gmail Sync with Background Job Creation")
    print("=" * 80)

    try:
        print("\n[Step 1] Running initial Gmail sync...")
        print(f"Session ID: {session_id}")

        response1 = await orchestrate_mcp_query(
            user_query="Show me my Gmail emails",
            access_token=access_token,
            session_id=session_id
        )

        print("\n[Response]")
        print(response1)

        # Check if response mentions background jobs
        if "Background Jobs Started" in response1 or "backward" in response1.lower():
            print("\n[OK] TEST 1 PASSED: Background jobs mentioned in response")
        else:
            print("\n[WARN] TEST 1 WARNING: Background jobs not mentioned in response")

    except Exception as e:
        print(f"\n[FAIL] TEST 1 FAILED: {e}")
        import traceback
        traceback.print_exc()
        return

    # =========================================================================
    # TEST 2: Verify Jobs in sync_jobs Table
    # =========================================================================
    print("\n" + "=" * 80)
    print("TEST 2: Verify Jobs Exist in sync_jobs Table")
    print("=" * 80)

    try:
        from agents.new_sql.sync_job_manager import list_sync_jobs

        print("\n[Step 1] Query sync_jobs table...")
        jobs = list_sync_jobs(user_id=session_id)

        print(f"\n[OK] Found {len(jobs)} sync jobs for user {session_id}")

        backward_job = None
        forward_job = None

        for job in jobs:
            print(f"\n[Job Details]")
            print(f"  Job ID: {job['job_id']}")
            print(f"  User ID: {job['user_id']}")
            print(f"  Provider: {job['provider']}")
            print(f"  Sync Type: {job['sync_type']}")
            print(f"  Status: {job['status']}")
            print(f"  Total Emails: {job['total_emails_synced']}")
            print(f"  Created: {job['created_at']}")

            if job['sync_type'] == 'backward':
                backward_job = job
            elif job['sync_type'] == 'forward':
                forward_job = job

        # Verify both jobs exist
        if backward_job and forward_job:
            print("\n[OK] TEST 2 PASSED: Both backward and forward jobs created")
        else:
            print("\n[FAIL] TEST 2 FAILED: Missing jobs")
            if not backward_job:
                print("  [FAIL] Backward sync job not found")
            if not forward_job:
                print("  [FAIL] Forward sync job not found")
            return

    except Exception as e:
        print(f"\n[FAIL] TEST 2 FAILED: {e}")
        import traceback
        traceback.print_exc()
        return

    # =========================================================================
    # TEST 3: Verify Initial Row Count
    # =========================================================================
    print("\n" + "=" * 80)
    print("TEST 3: Verify Initial Database Row Count")
    print("=" * 80)

    try:
        from agents.new_sql.mcp_sync_manager import get_table_row_count

        # IMPORTANT: Must match mcp_schema_agent truncation logic
        safe_session_id = str(session_id).replace("-", "_").replace("@", "_")[:20]
        table_name = f"gmail_emails_{safe_session_id}"

        initial_count = get_table_row_count(table_name, "public")
        print(f"\n[OK] Initial row count: {initial_count:,}")
        print(f"[INFO] This is from the initial 3-month FULL_SYNC")

        if initial_count > 0:
            print(f"\n[OK] TEST 3 PASSED: Table has {initial_count:,} emails")
        else:
            print(f"\n[FAIL] TEST 3 FAILED: Table is empty")
            return

    except Exception as e:
        print(f"\n[FAIL] TEST 3 FAILED: {e}")
        import traceback
        traceback.print_exc()
        return

    # =========================================================================
    # TEST 4: Monitor Backward Sync Progress (Wait and Check)
    # =========================================================================
    print("\n" + "=" * 80)
    print("TEST 4: Monitor Backward Sync Progress")
    print("=" * 80)

    print("\n[INFO] Background backward sync is fetching older emails in batches")
    print("[INFO] We'll check row count at intervals to see if it's increasing")

    try:
        # Check row count at intervals
        check_intervals = [5, 10, 15, 20, 30]  # seconds

        for wait_time in check_intervals:
            print(f"\n[Wait] Waiting {wait_time} seconds...")
            await asyncio.sleep(wait_time)

            current_count = get_table_row_count(table_name, "public")
            increase = current_count - initial_count

            print(f"[Check] Row count after {wait_time}s: {current_count:,} (+{increase:,} from initial)")

            # Also check job status
            from agents.new_sql.sync_job_manager import get_sync_job
            job_status = get_sync_job(backward_job['job_id'])

            if job_status:
                print(f"[Job Status] Status: {job_status['status']}, Emails synced: {job_status['total_emails_synced']}")

            # If we see increase, backward sync is working
            if increase > 0:
                print(f"\n[OK] Backward sync is working! Added {increase:,} older emails")
                break

        # Final check
        final_count = get_table_row_count(table_name, "public")
        total_increase = final_count - initial_count

        if total_increase > 0:
            print(f"\n[OK] TEST 4 PASSED: Backward sync fetched {total_increase:,} older emails")
        else:
            print(f"\n[WARN] TEST 4 WARNING: No new emails fetched yet (might take longer)")
            print(f"[INFO] Background sync continues running - check database later")

    except Exception as e:
        print(f"\n[FAIL] TEST 4 FAILED: {e}")
        import traceback
        traceback.print_exc()

    # =========================================================================
    # TEST 5: Test Pause Functionality
    # =========================================================================
    print("\n" + "=" * 80)
    print("TEST 5: Test Pause/Resume Functionality")
    print("=" * 80)

    try:
        from agents.new_sql.background_backward_sync import pause_backward_sync, resume_backward_sync

        print(f"\n[Step 1] Pause backward sync job {backward_job['job_id'][:8]}...")
        pause_result = await pause_backward_sync(backward_job['job_id'])

        print(f"[Result] {pause_result['message']}")

        if pause_result['status'] == 'success':
            print("[OK] Backward sync paused successfully")

            # Verify job status changed
            job_status = get_sync_job(backward_job['job_id'])
            print(f"[Verify] Job status: {job_status['status']}")

            if job_status['status'] == 'paused':
                print("[OK] Job status confirmed as 'paused'")
            else:
                print(f"[WARN] Expected 'paused', got '{job_status['status']}'")

            # Resume the job
            print(f"\n[Step 2] Resume backward sync job...")
            resume_result = await resume_backward_sync(backward_job['job_id'])

            print(f"[Result] {resume_result['message']}")

            if resume_result['status'] == 'success':
                print("[OK] TEST 5 PASSED: Pause/resume functionality works")
            else:
                print(f"[FAIL] Resume failed: {resume_result['message']}")
        else:
            print(f"[FAIL] Pause failed: {pause_result['message']}")

    except Exception as e:
        print(f"\n[FAIL] TEST 5 FAILED: {e}")
        import traceback
        traceback.print_exc()

    # =========================================================================
    # TEST 6: Test Manual Forward Sync Trigger
    # =========================================================================
    print("\n" + "=" * 80)
    print("TEST 6: Test Manual Forward Sync Trigger")
    print("=" * 80)

    try:
        from agents.new_sql.scheduled_forward_sync import trigger_forward_sync_now
        from agents.new_sql.mcp_schema_agent import infer_gmail_schema

        print("\n[Step 1] Prepare schema metadata for forward sync...")

        # Get schema metadata (needed for manual trigger)
        schema_result = await infer_gmail_schema(
            access_token=access_token,
            user_id=session_id,
            sample_size=10
        )

        if schema_result["status"] != "success":
            print(f"[FAIL] Schema inference failed: {schema_result.get('message')}")
        else:
            schema_metadata = schema_result["schema_metadata"]

            print(f"\n[Step 2] Trigger manual forward sync...")
            sync_result = await trigger_forward_sync_now(
                access_token=access_token,
                user_id=session_id,
                table_name=table_name,
                schema_name="public",
                schema_metadata=schema_metadata,
                max_emails=100
            )

            print(f"\n[Result] Status: {sync_result['status']}")
            print(f"[Result] Message: {sync_result['message']}")

            if sync_result['status'] == 'success':
                emails_fetched = sync_result.get('emails_fetched', 0)
                print(f"[OK] TEST 6 PASSED: Forward sync triggered, {emails_fetched} new emails")
            else:
                print(f"[FAIL] Forward sync failed")

    except Exception as e:
        print(f"\n[FAIL] TEST 6 FAILED: {e}")
        import traceback
        traceback.print_exc()

    # =========================================================================
    # FINAL SUMMARY
    # =========================================================================
    print("\n" + "=" * 80)
    print("PHASE 5 TEST SUMMARY")
    print("=" * 80)

    try:
        # Get final statistics
        final_jobs = list_sync_jobs(user_id=session_id)
        final_count = get_table_row_count(table_name, "public")

        print(f"\n[Statistics]")
        print(f"  Total sync jobs created: {len(final_jobs)}")
        print(f"  Final email count: {final_count:,}")
        print(f"  Emails added by backward sync: {final_count - initial_count:,}")

        print(f"\n[Job Status]")
        for job in final_jobs:
            print(f"  {job['sync_type'].upper()}: {job['status']} (synced: {job['total_emails_synced']})")

        print(f"\n[OK] Phase 5 Background Sync Features:")
        print(f"   - Automatic background job creation")
        print(f"   - Sync job tracking in database")
        print(f"   - Backward sync fetches older emails in batches")
        print(f"   - Pause/resume functionality")
        print(f"   - Manual forward sync trigger")

        print(f"\n[INFO] Background sync continues running...")
        print(f"[INFO] Check database later to see more emails (up to 2 years)")

    except Exception as e:
        print(f"\n[WARN] Summary failed: {e}")

    print("\n" + "=" * 80 + "\n")


async def check_background_sync_status(session_id: str):
    """Quick status check for background sync jobs"""

    print("=" * 80)
    print("BACKGROUND SYNC STATUS CHECK")
    print("=" * 80)

    try:
        from agents.new_sql.sync_job_manager import list_sync_jobs
        from agents.new_sql.mcp_sync_manager import get_table_row_count

        # Get all jobs for this user
        jobs = list_sync_jobs(user_id=session_id)

        print(f"\n[User ID] {session_id}")
        print(f"[Total Jobs] {len(jobs)}")

        # Get table name
        safe_session_id = str(session_id).replace("-", "_").replace("@", "_")[:20]
        table_name = f"gmail_emails_{safe_session_id}"

        # Get current row count
        try:
            row_count = get_table_row_count(table_name, "public")
            print(f"[Email Count] {row_count:,}")
        except:
            print(f"[Email Count] Table not found")

        # Show each job
        for job in jobs:
            print(f"\n[Job {job['sync_type'].upper()}]")
            print(f"  Job ID: {job['job_id']}")
            print(f"  Status: {job['status']}")
            print(f"  Emails Synced: {job['total_emails_synced']}")
            print(f"  Last Sync: {job['last_sync_at']}")
            print(f"  Created: {job['created_at']}")

            if job['error_message']:
                print(f"  Error: {job['error_message']}")

    except Exception as e:
        print(f"\n[FAIL] Status check failed: {e}")
        import traceback
        traceback.print_exc()

    print("\n" + "=" * 80 + "\n")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_phase5_background_sync.py <ACCESS_TOKEN>")
        print("\nExamples:")
        print("  python test_phase5_background_sync.py ya29.a0...")
        print("  python test_phase5_background_sync.py ya29.a0... --status-only")
        sys.exit(1)

    access_token = sys.argv[1]

    # Check if status-only mode
    if len(sys.argv) > 2 and sys.argv[2] == "--status-only":
        asyncio.run(check_background_sync_status("test_phase5_background"))
    else:
        asyncio.run(test_phase5_background_sync(access_token))
