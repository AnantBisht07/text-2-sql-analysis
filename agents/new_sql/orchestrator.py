"""
New SQL Agent Orchestrator

Main coordinator for the New SQL Agent system.
Routes queries based on intent classification.

Phase 1: Basic routing (INJECTION placeholder, OUTPUT to existing SQL Agent)
Phase 2: Add Schema Agent for INJECTION flow
Phase 3: Add Judge Agent and evaluation loop
"""

import os
import sys
from typing import Optional, Dict, Any
from pathlib import Path
from dotenv import load_dotenv
from agno.utils.log import logger

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')

from agents.new_sql.intent_agent import classify_intent_async
from agents.new_sql.mcp_data_fetcher import check_data_volume_warning
from db.url import get_db_url
# Note: create_sql_agent_with_access_token imported locally in OUTPUT flow
# to avoid loading virtual_db dependencies when only using INJECTION flow


async def new_sql_orchestrator(
    message: str,
    access_token: str,
    session_id: str,
    dataset: Optional[Dict] = None,
    file_data: Optional[Dict] = None
) -> str:
    """
    Main orchestrator for New SQL Agent system.

    5-Step Flow:
    1. User Query Reception
    2. Intent Detection (INJECTION | OUTPUT)
    3. Routing:
       - INJECTION → Schema Agent (Phase 2)
       - OUTPUT → RAG Search → SQL Agent
    4. Judge Agent Evaluation (Phase 3)
    5. Return Response

    Args:
        message: User's natural language query
        access_token: User's authentication token
        session_id: Session ID for conversation context
        dataset: Dataset configuration (optional)
        file_data: Uploaded file data for INJECTION queries (optional)

    Returns:
        str: Agent response

    Example:
        >>> response = await new_sql_orchestrator(
        ...     message="Show me all customers",
        ...     access_token="<token>",
        ...     session_id="<session>"
        ... )
    """

    logger.info(f"[New SQL Orchestrator] Starting query: {message[:50]}...")

    # ========================================================================
    # STEP 1: Intent Detection
    # ========================================================================
    logger.info("[Step 1] Classifying intent...")

    try:
        intent_result = await classify_intent_async(message)
        intent_type = intent_result.get('type')
        confidence = intent_result.get('confidence', 0.0)

        logger.info(f"[Step 1] Intent: {intent_type} (confidence: {confidence:.2f})")

    except Exception as e:
        logger.error(f"[Step 1] Intent classification error: {e}")
        # Default to OUTPUT on error
        intent_type = "OUTPUT"
        confidence = 0.5

    # ========================================================================
    # STEP 2: Route Based on Intent
    # ========================================================================

    if intent_type == "INJECTION":
        # ====================================================================
        # INJECTION FLOW (Phase 2 - Schema Agent + Data Loader)
        # ====================================================================
        logger.info("[Step 2] INJECTION flow detected")

        # Check if file_data is provided
        if not file_data or not file_data.get("file_path"):
            logger.error("[Step 2] No file data provided for INJECTION flow")
            return """[New SQL Agent - Error]

To upload data, please use the /api/v1/chat/upload endpoint with a CSV file.

Example:
```bash
curl -X POST http://localhost:8001/api/v1/chat/upload \\
  -H "Authorization: Bearer <your-token>" \\
  -F "file=@your-data.csv" \\
  -F "message=Load this marketing data" \\
  -F "project_id=your-project-id"
```
"""

        file_path = file_data["file_path"]
        filename = file_data["filename"]
        user_id = file_data["user_id"]

        logger.info(f"[Step 2] Processing file upload: {filename}")

        try:
            # Import agents (local import to avoid circular dependencies)
            from agents.new_sql.schema_evaluation_loop import evaluate_schema_with_retry
            from agents.new_sql.data_loader import load_data
            from agents.new_sql.schema_registry import register_schema

            # Get evaluation configuration
            max_attempts = int(os.getenv("MAX_EVALUATION_ATTEMPTS", "3"))
            confidence_threshold = float(os.getenv("JUDGE_CONFIDENCE_THRESHOLD", "7.0"))

            # ================================================================
            # STEP 3A: Schema Inference with Evaluation
            # ================================================================
            logger.info("[Step 3A] Inferring and evaluating schema from CSV...")
            logger.info(f"[Step 3A] Max attempts: {max_attempts}, Threshold: {confidence_threshold}")

            schema_result = await evaluate_schema_with_retry(
                file_path=file_path,
                table_name=None,  # Auto-generate from filename
                schema_name="public",
                max_attempts=max_attempts,
                confidence_threshold=confidence_threshold
            )

            if schema_result["status"] == "failed":
                logger.error(f"[Step 3A] Schema evaluation failed: {schema_result.get('message')}")
                return f"""[New SQL Agent - Error]

Schema evaluation failed: {schema_result.get('message', 'Unknown error')}

Please check your CSV file format and try again.
"""

            schema_metadata = schema_result["schema_metadata"]
            ddl = schema_result["ddl"]
            evaluation_score = schema_result["score"]
            evaluation_attempts = schema_result["attempts"]

            logger.info(f"[Step 3A] Schema validated: {schema_metadata['table_name']}")
            logger.info(f"[Step 3A] Columns: {len(schema_metadata['columns'])}")
            logger.info(f"[Step 3A] Evaluation: {evaluation_score}/10 (attempts: {evaluation_attempts})")

            # Add warning if schema quality is below threshold but accepted
            schema_warning = ""
            if schema_result["status"] == "partial_success":
                schema_warning = f"\n**Warning:** Schema quality below threshold ({evaluation_score}/10). Proceeding with best available schema.\n"

            # ================================================================
            # STEP 3B: Data Loading
            # ================================================================
            logger.info("[Step 3B] Loading data into database...")

            load_result = await load_data(
                file_path=file_path,
                schema_metadata=schema_metadata,
                batch_size=100
            )

            if load_result["status"] == "error":
                logger.error(f"[Step 3B] Data loading failed: {load_result.get('error')}")
                return f"""[New SQL Agent - Error]

Data loading failed: {load_result.get('message', 'Unknown error')}

Schema was inferred successfully, but data could not be loaded.
"""

            rows_loaded = load_result["rows_loaded"]
            table_name = load_result["table_name"]

            logger.info(f"[Step 3B] Loaded {rows_loaded:,} rows into {table_name}")

            # ================================================================
            # STEP 3C: Register in Schema Registry
            # ================================================================
            logger.info("[Step 3C] Registering schema in registry...")

            registry_result = await register_schema(
                schema_metadata=schema_metadata,
                user_id=user_id,
                row_count=rows_loaded
            )

            if registry_result["status"] == "success":
                logger.info(f"[Step 3C] Schema registered (ID: {registry_result['registry_id']})")
            else:
                logger.warning(f"[Step 3C] Schema registration failed: {registry_result.get('error')}")
                # Continue even if registration fails

            # ================================================================
            # STEP 3D: Create Dolt Commit (Version Control)
            # ================================================================
            logger.info("[Step 3D] Creating Dolt commit for version control...")

            from agents.new_sql.dolt_utils import create_data_load_commit

            commit_result = await create_data_load_commit(
                schema_name=schema_metadata["schema_name"],
                table_name=schema_metadata["table_name"],
                row_count=rows_loaded,
                filename=filename,
                user_id=user_id
            )

            commit_hash = None
            if commit_result["status"] == "success":
                commit_hash = commit_result.get("commit_hash")
                logger.info(f"[Step 3D] Dolt commit created: {commit_hash}")
            else:
                logger.warning(f"[Step 3D] Dolt commit failed: {commit_result.get('error')}")
                # Continue even if commit fails

            # ================================================================
            # STEP 4: Build Success Response
            # ================================================================
            logger.info("[Step 4] Building response...")

            # Build column list for display
            columns_display = "\n".join([
                f"  - {col['name']}: {col['type']}"
                for col in schema_metadata['columns'][:10]  # Show first 10 columns
            ])

            if len(schema_metadata['columns']) > 10:
                columns_display += f"\n  ... and {len(schema_metadata['columns']) - 10} more columns"

            # Add commit info if available
            commit_info = ""
            if commit_hash:
                commit_info = f"\n**Version Control:** Dolt commit {str(commit_hash)[:8] if isinstance(commit_hash, list) else commit_hash[:8]}... created"

            # Add schema evaluation metadata if configured
            schema_eval_info = ""
            if os.getenv("SHOW_EVALUATION_METADATA", "false").lower() == "true":
                schema_eval_info = f"\n\n**Schema Evaluation:**\n"
                schema_eval_info += f"- **Quality Score:** {evaluation_score}/10\n"
                schema_eval_info += f"- **Validation Attempts:** {evaluation_attempts}\n"
                schema_eval_info += f"- **Status:** {'Validated' if schema_result['status'] == 'success' else 'Accepted (below threshold)'}"

            response = f"""[New SQL Agent - Data Upload Successful!]

**File:** {filename}
**Table:** {table_name}
**Rows Loaded:** {rows_loaded:,}
**Columns:** {len(schema_metadata['columns'])}{commit_info}{schema_eval_info}
{schema_warning}
**Schema:**
{columns_display}

**DDL Generated:**
```sql
{ddl}
```

**Status:** [SUCCESS] Data successfully loaded and ready for queries!

**Next Steps:**
You can now query this data using natural language. Try:
- "Show me the first 10 rows from {schema_metadata['table_name']}"
- "How many rows are in {schema_metadata['table_name']}?"
- "What are the column names in {schema_metadata['table_name']}?"
"""

            logger.info("[Step 4] INJECTION flow completed successfully")
            return response

        except Exception as e:
            logger.error(f"[Step 2] INJECTION flow error: {e}", exc_info=True)
            return f"""[New SQL Agent - Error]

An unexpected error occurred during data upload:

{str(e)}

Please try again or contact support if the issue persists.
"""

    elif intent_type == "OUTPUT":
        # ====================================================================
        # OUTPUT FLOW (Phase 3 - With Evaluation Loop)
        # ====================================================================
        logger.info("[Step 2] OUTPUT flow detected")

        # ====================================================================
        # STEP 2A: Smart Dataset Routing
        # ====================================================================
        logger.info("[Step 2A] Routing to best dataset...")

        try:
            from agents.new_sql.dataset_router import route_to_dataset

            routing_result = route_to_dataset(message)

            if routing_result["table"]:
                logger.info(f"[Step 2A] Routed to: {routing_result['full_table_name']} (confidence: {routing_result['confidence']:.2f})")

                # Create semantic model for SQL agent
                # Format columns for semantic model
                columns_desc = []
                for col in routing_result["columns"]:
                    columns_desc.append(f"  - {col['name']} ({col['type']})")

                columns_str = "\n".join(columns_desc)

                semantic_model_str = f"""
Dataset: {routing_result['full_table_name']}
Schema: {routing_result['schema']}

Tables:
- {routing_result['table']}

Columns in {routing_result['table']}:
{columns_str}

IMPORTANT: This is the primary table you should query. Use {routing_result['full_table_name']} in your SQL queries.
"""

                # Create dataset object for SQL agent
                dataset = {
                    "name": routing_result['full_table_name'],
                    "semantic_model": {
                        "tables": [routing_result['table']],
                        "schema": routing_result['schema']
                    },
                    "semantic_model_str": semantic_model_str,
                    "_routed": True,
                    "_confidence": routing_result["confidence"]
                }

                logger.info(f"[Step 2A] Created semantic model for {routing_result['full_table_name']}")
            else:
                logger.warning("[Step 2A] No matching dataset found, using default")
                # Keep original dataset if routing fails

        except Exception as e:
            logger.error(f"[Step 2A] Dataset routing error: {e}")
            # Continue with original dataset if routing fails

        # ====================================================================
        # STEP 3: Execute Query with Evaluation Loop
        # ====================================================================
        logger.info("[Step 3] Executing query with evaluation loop...")

        try:
            # Import evaluation loop
            from agents.new_sql.evaluation_loop import evaluate_with_retry

            # Get configuration from environment
            max_attempts = int(os.getenv("MAX_EVALUATION_ATTEMPTS", "3"))
            confidence_threshold = float(os.getenv("JUDGE_CONFIDENCE_THRESHOLD", "7.0"))

            logger.info(f"[Step 3] Starting evaluation loop (max_attempts={max_attempts}, threshold={confidence_threshold})")

            # Execute query with evaluation and retry logic
            result = await evaluate_with_retry(
                message=message,
                access_token=access_token,
                session_id=session_id,
                dataset=dataset,
                max_attempts=max_attempts,
                confidence_threshold=confidence_threshold
            )

            # Extract response based on result status
            if result["status"] in ["success", "partial_success"]:
                response = result["response"]

                # Add evaluation metadata to response if configured
                if os.getenv("SHOW_EVALUATION_METADATA", "false").lower() == "true":
                    metadata = f"\n\n---\n**Phase 3 Evaluation:**\n"
                    metadata += f"- **Judge Score:** {result['score']}/10\n"
                    metadata += f"- **Attempts:** {result['attempts']}\n"
                    metadata += f"- **Status:** {result['status']}\n"
                    if result['score'] >= confidence_threshold:
                        metadata += f"- **Saved to Knowledge Base:** [OK] Yes (for future learning)\n"
                    else:
                        metadata += f"- **Saved to Knowledge Base:** [WARN] No (score below threshold)\n"
                    response += metadata

                logger.info(f"[Step 3] Query completed successfully (score: {result['score']}/10, attempts: {result['attempts']})")
                return response
            else:
                logger.error(f"[Step 3] Query execution failed: {result.get('message', 'Unknown error')}")
                return result.get("response", "Error: Failed to execute query after multiple attempts.")

        except Exception as e:
            logger.error(f"[Step 3] Evaluation loop error: {e}", exc_info=True)
            return f"Error executing query: {str(e)}"

    elif intent_type == "MCP_QUERY":
        # ====================================================================
        # MCP_QUERY FLOW (Multi-Provider: Gmail, Google Analytics)
        # ====================================================================
        logger.info("[Step 2] MCP_QUERY flow detected")

        # Extract provider from intent classification
        mcp_provider = intent_result.get('entities', {}).get('provider', 'gmail')
        logger.info(f"[Step 2] MCP provider detected: {mcp_provider}")

        # Check for Google Analytics Intent
        message_lower = message.lower()

        # Priority 1: Check provider from intent result
        is_ga_query = mcp_provider == "google_analytics"

        # Priority 2: Check message keywords if provider not detected
        if not is_ga_query:
            is_ga_query = any(keyword in message_lower for keyword in [
                " ga ", "ga data", "google analytics", "ga4", "website traffic",
                "pageviews", "bounce rate", "user sessions", "analytics data"
            ])

        # Check for BigQuery Intent
        is_bq_query = any(keyword in message_lower for keyword in [
            "bigquery", "google bigquery", "bq", "run query", "select * from"
        ])

        if is_ga_query:
            logger.info("[Orchestrator] Detected Google Analytics intent")
            # ====================================================================
            # GOOGLE ANALYTICS FLOW
            # ====================================================================
            logger.info("[Step 2] Routing to Google Analytics pipeline")

            try:
                # Import GA components
                from agents.new_sql.mcp_sync_manager import determine_sync_strategy, calculate_incremental_time_window, update_sync_metadata
                from agents.new_sql.ga_data_fetcher import fetch_ga_reports_via_mcp, calculate_ga_time_window, calculate_ga_resync_time_window
                from agents.new_sql.ga_schema_agent import infer_schema_from_ga_data, generate_ga_create_table_ddl
                from agents.new_sql.ga_data_loader import load_ga_data_to_doltgres, transform_ga_row_to_db_row
                from agents.new_sql.bigquery_data_fetcher import fetch_bigquery_data_via_mcp
                from agents.new_sql.bigquery_schema_agent import infer_schema_from_bigquery_data, generate_bq_create_table_ddl
                from agents.new_sql.bigquery_data_loader import load_bigquery_data_to_doltgres

                # Import State Management
                from agents.new_sql.state_manager import (
                    SessionStateManager,
                    create_workflow_state_from_session,
                    update_session_from_workflow
                )

                # ============================================================
                # GA STEP 2A: Load/Create Session State
                # ============================================================
                logger.info("[GA Step 2A] Loading session state...")

                session_state = SessionStateManager.load_or_create(session_id)
                workflow_state = create_workflow_state_from_session(
                    session_state=session_state,
                    user_query=message
                )
                logger.info(f"[GA Step 2A] Session state loaded: {session_state.session_id}")

                # ============================================================
                # GA STEP 2B: Determine Sync Strategy (with 3-day resync)
                # ============================================================
                logger.info("[GA Step 2B] Determining GA sync strategy...")

                if session_state.table_name and session_state.table_name.startswith("ga_"):
                    table_name = session_state.table_name
                    logger.info(f"[GA Step 2B] Using existing table: {table_name}")
                else:
                    safe_session_id = str(session_id).replace("-", "_").replace("@", "_")[:20]
                    table_name = f"ga_report_{safe_session_id}"
                    logger.info(f"[GA Step 2B] Generated new table name: {table_name}")

                schema_name = "public"
                workflow_state.table_name = table_name
                workflow_state.schema_name = schema_name

                sync_strategy = determine_sync_strategy(
                    table_name=table_name,
                    schema_name=schema_name,
                    provider="google_analytics" # Use the new provider argument
                )

                strategy_type = sync_strategy["strategy"]
                workflow_state.sync_strategy = strategy_type
                workflow_state.has_existing_table = sync_strategy.get("has_existing_table", False)

                logger.info(f"[GA Step 2B] Sync strategy: {strategy_type} - {sync_strategy['reason']}")

                # Calculate time window based on strategy
                if strategy_type == "INCREMENTAL_SYNC":
                    last_sync_timestamp = sync_strategy["fetch_since"]
                    time_window = calculate_ga_resync_time_window( # Use the new GA specific resync window
                        resync_days=sync_strategy.get("resync_days", 3)
                    )
                    use_upsert = True
                    workflow_state.use_upsert = True
                    logger.info(f"[GA Step 2B] Incremental sync (3-day resync window)")
                else:
                    time_window = calculate_ga_time_window(days=90)
                    use_upsert = True  # Always upsert for GA (handles duplicates)
                    workflow_state.use_upsert = True
                    logger.info(f"[GA Step 2B] Full sync: 90 days of data")

                workflow_state.fetch_time_window = time_window

                # ============================================================
                # GA STEP 2C: Fetch GA4 Data
                # ============================================================
                logger.info("[GA Step 2C] Fetching GA4 data...")

                # Extract property_id, metrics, dimensions from intent
                entities = intent_result.get('entities', {})
                ga_property_id = entities.get('property_id', None)
                ga_metrics = entities.get('metrics', None)
                ga_dimensions = entities.get('dimensions', None)

                # Property ID priority: Intent (from user query) > Session State (from previous query)
                # NOTE: Property ID MUST come from user - not from .env in production
                if not ga_property_id:
                    # Try session state (if user already specified property ID in earlier query)
                    ga_property_id = session_state.ga_property_id if hasattr(session_state, 'ga_property_id') else None
                    if ga_property_id:
                        logger.info(f"[GA Step 2C] Using property ID from session state: {ga_property_id}")
                    else:
                        # Check if .env has a property ID (for local testing ONLY)
                        env_property_id = os.getenv("GA_PROPERTY_ID")
                        if env_property_id:
                            logger.warning(f"[GA Step 2C] Using .env property ID for local testing: {env_property_id}")
                            logger.warning("[GA Step 2C] WARNING: .env property ID should NOT be used in production!")
                            ga_property_id = env_property_id
                        else:
                            # No property ID found - user must specify it
                            pass
                else:
                    logger.info(f"[GA Step 2C] Using property ID from user query: {ga_property_id}")
                    # Save to session state for subsequent queries in same session
                    session_state.ga_property_id = ga_property_id

                # If still no property ID, return error with helpful message
                if not ga_property_id:
                    return """[New SQL Agent - GA Error]

**Google Analytics Property ID Required**

You need to specify your GA4 property ID in the query.

**How to find your Property ID:**
1. Go to Google Analytics 4: https://analytics.google.com
2. Click Admin (gear icon) → Property Settings
3. Copy the Property ID (e.g., "123456789")

**Example queries:**
- "Load GA data from property 123456789 for last 30 days"
- "Show me traffic from GA property 123456789 last week"
- "Get analytics data from property 123456789"

After you specify the property ID once, you can ask follow-up questions without repeating it:
- "Show me sessions by device"
- "What's my bounce rate?"

Or configure it in your user settings.
"""

                fetch_result = await fetch_ga_reports_via_mcp(
                    access_token=access_token,
                    user_id=session_id,
                    metrics=ga_metrics,
                    dimensions=ga_dimensions,
                    time_window=time_window,
                    property_id=ga_property_id
                )

                if fetch_result["status"] == "error":
                    logger.error(f"[GA Step 2C] GA4 fetch failed: {fetch_result.get('message')}")

                    # Check if user needs to connect GA first
                    if fetch_result.get("needs_connection"):
                        connect_link = fetch_result.get("connect_link", "")
                        return f"""[New SQL Agent - Google Analytics Not Connected]

Your Google Analytics account is not connected yet. To get started:

1. **Click the link below** to connect your Google Analytics account:
   {connect_link}

2. Sign in with the Google account that has access to your GA property
3. Authorize the connection
4. Then try your query again!

Note: You need at least Viewer access on the GA property you want to query.
"""

                    return f"""[New SQL Agent - GA Error]

Failed to fetch Google Analytics data: {fetch_result.get('message', 'Unknown error')}

Please check your Google Analytics connection and try again.
"""

                ga_rows = fetch_result["rows"]
                row_count = fetch_result["count"]
                metrics_used = fetch_result["metrics"]
                dimensions_used = fetch_result["dimensions"]

                logger.info(f"[GA Step 2C] Fetched {row_count} GA4 rows")

                # Check for volume warnings
                volume_warning = check_data_volume_warning(row_count) # Use generic check_data_volume_warning

                if row_count == 0:
                    return f"""[New SQL Agent - GA Report]

No Google Analytics data found for the specified period ({time_window['start_date']} to {time_window['end_date']}).

This could mean:
- Your website had no traffic in this period
- The Google Analytics property is not configured correctly
- The metrics/dimensions requested are not available

Please verify your GA4 property is active and connected via ComposeIO.
"""

                # ============================================================
                # GA STEP 2D: Infer Schema from GA4 Data
                # ============================================================
                logger.info("[GA Step 2D] Inferring schema from GA4 data...")

                schema_metadata = await infer_schema_from_ga_data(
                    ga_rows=ga_rows,
                    user_id=session_id,
                    metrics=metrics_used,
                    dimensions=dimensions_used,
                    table_name=table_name,
                    schema_name=schema_name
                )

                ddl = generate_ga_create_table_ddl(schema_metadata)

                workflow_state.schema_metadata = schema_metadata
                workflow_state.table_name = schema_metadata['table_name']

                logger.info(f"[GA Step 2D] Schema inferred: {schema_metadata['table_name']}")
                logger.info(f"[GA Step 2D] Composite PK: {schema_metadata['primary_key']}")

                # ============================================================
                # GA STEP 2E: Load GA4 Data into Doltgres
                # ============================================================
                logger.info(f"[GA Step 2E] Loading GA4 data (use_upsert={use_upsert})...")

                load_result = await load_ga_data_to_doltgres(
                    rows=ga_rows,
                    schema_metadata=schema_metadata,
                    batch_size=100,
                    use_upsert=use_upsert
                )

                if load_result["status"] == "error":
                    logger.error(f"[GA Step 2E] Data loading failed: {load_result.get('error')}")
                    return f"""[New SQL Agent - GA Loading Error]

GA4 data was fetched successfully ({row_count} rows), but loading into database failed:

**Error:** {load_result.get('message', 'Unknown error')}

Please check the database connection and try again.
"""

                rows_loaded = load_result["rows_loaded"]
                rows_failed = load_result.get("rows_failed", 0)

                workflow_state.rows_loaded = rows_loaded

                logger.info(f"[GA Step 2E] Loaded {rows_loaded:,} rows ({rows_failed} failed)")

                # ============================================================
                # GA STEP 2G: Update Session State
                # ============================================================
                logger.info("[GA Step 2G] Updating session state...")

                session_state = update_session_from_workflow(session_state, workflow_state)
                SessionStateManager.save(session_state)
                logger.info(f"[GA Step 2G] Session state saved")

                # ============================================================
                # GA STEP 2H: Build Success Response
                # ============================================================
                logger.info("[GA Step 2H] Building response...")

                columns_display = "\n".join([
                    f"  - {col['name']}: {col['type']}"
                    for col in schema_metadata['columns'][:15]
                ])

                volume_warning_display = ""
                if volume_warning:
                    volume_warning_display = f"\n[WARN] **{volume_warning}**\n"

                sync_display = ""
                if strategy_type == "INCREMENTAL_SYNC":
                    sync_display = f"\n**Sync Type:** [INCREMENTAL] 3-day resync window (GA data is mutable for ~48h)\n"
                else:
                    sync_display = f"\n**Sync Type:** [FULL] Initial 90-day sync\n"

                response = f"""[New SQL Agent - Google Analytics Data Loaded!]

**Provider:** Google Analytics 4 (via MCP)
**Connected via:** ComposeIO OAuth (per-user)
**Rows Fetched:** {row_count:,}
**Rows Loaded:** {rows_loaded:,}{volume_warning_display}{sync_display}
**Table:** {schema_metadata['table_name']}
**Database:** Doltgres (version controlled)

**Metrics:** {', '.join(metrics_used)}
**Dimensions:** {', '.join(dimensions_used)}
**Primary Key:** {', '.join(schema_metadata['primary_key'])}

**Schema:**
{columns_display}

**DDL:**
```sql
{ddl}
```

**Status:** [SUCCESS] GA4 data successfully loaded into Doltgres!

**You can now query your analytics data with SQL:**
- "What's my total traffic by source?"
- "Show daily active users for the last week"
- "Which device category has the most sessions?"
- "Compare organic vs paid traffic"
"""

                logger.info(f"[GA Step 2H] GA pipeline completed successfully")

                # ============================================================
                # GA STEP 3: Execute SQL Query on Loaded Data
                # ============================================================
                logger.info("[GA Step 3] Executing SQL query on GA data...")

                # ============================================================
                # STEP 3A: Get Analysis Mode (From Intent Agent Classification)
                # ============================================================
                from agents.new_sql.deep_analysis_agent import DeepAnalysisAgent

                # Intent agent already classified analysis depth in Step 1
                analysis_mode = intent_result.get('analysis_mode', 'NORMAL')

                logger.info(f"[GA Step 3A] Analysis mode from intent agent: {analysis_mode}")

                # Optional: Allow user override from request payload
                # TODO: Extract from request if provided
                # if request.get('analysis_mode'):
                #     analysis_mode = request['analysis_mode']
                #     logger.info(f"[GA Step 3A] User override: {analysis_mode}")

                # ============================================================
                # STEP 3B: Route Based on Analysis Mode
                # ============================================================

                if analysis_mode == "DEEP_ANALYSIS":
                    # ========================================================
                    # DEEP ANALYSIS FLOW
                    # ========================================================
                    logger.info("[GA Step 3B] 🔬 Deep Analysis Mode Activated")
                    logger.info("[GA Step 3B] Will run multi-dimensional analysis...")

                    try:
                        deep_agent = DeepAnalysisAgent()

                        deep_results = await deep_agent.generate_comprehensive_insights(
                            table_name=schema_metadata['table_name'],
                            user_query=message,
                            schema_metadata=schema_metadata,
                            db_url=get_db_url()
                        )

                        insights_report = deep_results['insights']
                        queries_run = deep_results['queries_run']
                        dimensions = deep_results['dimensions_analyzed']

                        logger.info(f"[GA Step 3B] Deep analysis complete: {queries_run} queries, {len(dimensions)} dimensions")

                        # Build response with sync summary
                        sync_summary = f"""[GA4 Data Synced & Deep Analysis Complete!]

**Data Sync:**
- Provider: Google Analytics 4
- Rows Fetched: {row_count:,}
- Rows Loaded: {rows_loaded:,}
- Sync Type: {workflow_state.sync_strategy}
- Table: {schema_metadata['table_name']}

**Deep Analysis:**
- Mode: Multi-dimensional Analysis 🔬
- Queries Executed: {queries_run}
- Dimensions Analyzed: {len(dimensions)}
- Dimensions: {', '.join(dimensions)}

**Comprehensive Insights:**
{insights_report}
"""
                        return sync_summary

                    except Exception as e:
                        logger.error(f"[GA Step 3B] Deep analysis failed: {e}")
                        logger.info("[GA Step 3B] Falling back to normal query mode...")
                        # Fall through to normal mode

                # ========================================================
                # NORMAL QUERY FLOW (Default or fallback)
                # ========================================================
                logger.info("[GA Step 3B] ⚡ Normal Query Mode")

                try:
                    from agents.new_sql.evaluation_loop import evaluate_with_retry

                    max_attempts = int(os.getenv("MAX_EVALUATION_ATTEMPTS", "3"))
                    confidence_threshold = float(os.getenv("JUDGE_CONFIDENCE_THRESHOLD", "7.0"))

                    dataset_config = {
                        "table_name": schema_metadata['table_name'],
                        "schema_name": schema_metadata.get('schema_name', 'public'),
                        "database": "doltgres"
                    }

                    table_context = f"""
IMPORTANT: Your Google Analytics data is already loaded in the table: {schema_metadata['table_name']}
Query this table directly using standard SQL. Do NOT use virtual tables or make API calls.

Available columns: {', '.join([c['name'] for c in schema_metadata['columns']])}
Primary key: {', '.join(schema_metadata['primary_key'])}

User's question: {message}
""".strip()

                    result = await evaluate_with_retry(
                        message=table_context,
                        access_token=access_token,
                        session_id=session_id,
                        dataset=dataset_config,
                        max_attempts=max_attempts,
                        confidence_threshold=confidence_threshold
                    )

                    # Check for both "success" and "partial_success" (retry succeeded)
                    if result["status"] in ["success", "partial_success"]:
                        sql_response = result.get("response", "")
                        sync_summary = f"""[GA4 Data Synced & Query Executed!]

**Data Sync:**
- Provider: Google Analytics 4 (10x.in)
- Rows Fetched: {row_count:,}
- Rows Loaded: {rows_loaded:,}
- Sync Type: {workflow_state.sync_strategy}
- Table: {schema_metadata['table_name']}

**Query Result:**
{sql_response}
"""
                        logger.info(f"[GA Step 3] SQL query completed (score: {result['score']}/10)")
                        return sync_summary
                    else:
                        logger.warning(f"[GA Step 3] SQL execution failed, returning data load response")
                        return response

                except Exception as e:
                    logger.error(f"[GA Step 3] SQL execution error: {e}", exc_info=True)
                    return response

            except Exception as e:
                logger.error(f"[Step 2] GA pipeline error: {e}", exc_info=True)
                return f"""[New SQL Agent - GA Error]

An unexpected error occurred during Google Analytics data fetch:

{str(e)}

Please try again or contact support if the issue persists.
"""

        elif is_bq_query:
            # ============================================================================
            # BIGQUERY PIPELINE
            # ============================================================================
            logger.info("[Step 2] Routing to BigQuery pipeline")

            # 1. Extract query from message (simplified for now)
            # In a real scenario, an LLM would extract the exact SQL.
            # Here we assume the user might provide it or we ask for it.
            # For this MVP, if they say "Run query: SELECT...", we extract it.
            bq_query = None
            if "select" in message.lower() and "from" in message.lower():
                # Naive extraction: find first SELECT...
                try:
                    import re
                    match = re.search(r"(select\s+.*)", message, re.IGNORECASE | re.DOTALL)
                    if match:
                        bq_query = match.group(1).strip()
                except:
                    pass

            if not bq_query:
                # Provide a helpful prompt to the user
                return "To run a BigQuery query, please provide the SQL starting with 'SELECT'. Example: 'Run BigQuery: SELECT * FROM `my-project.dataset.table` LIMIT 10'"

            logger.info(f"[BQ Step 1] Query detected: {bq_query[:50]}...")

            # 2. Fetch Data
            from agents.new_sql.bigquery_data_fetcher import fetch_bigquery_data_via_mcp

            bq_result = await fetch_bigquery_data_via_mcp(
                access_token=access_token,
                user_id=session_id, # Use session_id as user_id
                query=bq_query
            )

            if bq_result["status"] == "error":
                 return f"BigQuery Execution Failed: {bq_result['message']}"

            rows = bq_result["rows"]
            if not rows:
                 return "BigQuery executed successfully but returned no rows."

            # 3. Infer Schema & Load to Doltgres
            from agents.new_sql.bigquery_schema_agent import infer_schema_from_bigquery_data
            from agents.new_sql.bigquery_data_loader import load_bigquery_data_to_doltgres

            # Generate a table name based on query hash or timestamp
            # For now, we rely on schema agent to generate a unique one
            schema_metadata = await infer_schema_from_bigquery_data(
                bq_rows=rows,
                user_id=session_id, # Use session_id as user_id
                table_name=None # Agent will generate one
            )

            load_result = await load_bigquery_data_to_doltgres(
                rows=rows,
                schema_metadata=schema_metadata
            )

            if load_result["status"] == "error":
                 return f"Fetched BigQuery data but failed to load into local DB: {load_result['message']}"

            # 4. Analyze with SQL Agent (RAG)
            table_name = load_result["table_name"]
            schema_name = "public" # Default

            # Register table in system (mock RAG update)
            logger.info(f"[BQ Step 3] Data loaded to {schema_name}.{table_name}, passing to SQL Agent")

            # Placeholder for SQL agent integration - for now, just return success
            # In a full implementation, you'd pass this table to the SQL agent
            # to answer follow-up questions.
            # For this MVP, we'll just confirm the load.
            # sql_agent = create_sql_agent(
            #     query=f"Analyze the data in {table_name}",
            #     schema=schema, # Assuming 'schema' is available or passed
            #     access_token=access_token,
            #     dataset=dataset, # Assuming 'dataset' is available or passed
            #     session_id=session_id
            # )

            response = f"Successfully executed BigQuery query and loaded {len(rows)} rows into `{table_name}`.\n\n"
            # We could run a summary query here using the sql_agent if desired
            response += "You can now ask questions about this data."
            return response

        # ====================================================================
        # GMAIL FLOW (default MCP provider)
        # ====================================================================
        else:
            logger.info("[Step 2] Routing to Gmail pipeline (default)")

            try:
                # Import MCP components
                from agents.new_sql.mcp_data_fetcher import (
                    fetch_gmail_messages_via_mcp,
                    calculate_gmail_time_window
                )
                from agents.new_sql.mcp_schema_agent import (
                    infer_schema_from_gmail_data,
                    generate_mcp_create_table_ddl
                )
                from agents.new_sql.mcp_sync_manager import (
                    determine_sync_strategy,
                    calculate_incremental_time_window
                )
                from agents.new_sql.data_loader import load_data
                from agents.new_sql.schema_registry import register_schema

                # Import State Management (NEW - Phase 6)
                from agents.new_sql.state_manager import (
                    SessionStateManager,
                    create_workflow_state_from_session,
                    update_session_from_workflow
                )

                # ================================================================
                # STEP 2A: Load/Create Session State & Create Workflow State
                # ================================================================
                logger.info("[Step 2A] Loading session state and creating workflow state...")

                # Load or create persistent session state
                session_state = SessionStateManager.load_or_create(session_id)
                logger.info(f"[Step 2A] Session state loaded: {session_state.session_id} (has_initial_sync={session_state.has_initial_sync})")

                # Create fresh workflow state for this request
                workflow_state = create_workflow_state_from_session(
                    session_state=session_state,
                    user_query=message
                )
                logger.info(f"[Step 2A] Workflow state created: {workflow_state.get_context_summary()}")

                # ================================================================
                # STEP 2B: Determine Sync Strategy (Phase 4 - Incremental Sync)
                # ================================================================
                logger.info("[Step 2B] Determining sync strategy...")

                # Generate table name for this user (use from session if exists)
                if session_state.table_name:
                    table_name = session_state.table_name
                    logger.info(f"[Step 2B] Using existing table name from session: {table_name}")
                else:
                    # IMPORTANT: Must match mcp_schema_agent truncation logic ([:20] for user_id)
                    safe_session_id = str(session_id).replace("-", "_").replace("@", "_")[:20]
                    table_name = f"gmail_emails_{safe_session_id}"
                    logger.info(f"[Step 2B] Generated new table name: {table_name}")

                schema_name = "public"
                workflow_state.table_name = table_name
                workflow_state.schema_name = schema_name

                # Determine if we need full sync or incremental sync
                sync_strategy = determine_sync_strategy(
                    table_name=table_name,
                    schema_name=schema_name,
                    provider="gmail"
                )

                strategy_type = sync_strategy["strategy"]
                workflow_state.sync_strategy = strategy_type
                workflow_state.has_existing_table = sync_strategy.get("has_existing_table", False)

                logger.info(f"[Step 2B] Sync strategy: {strategy_type} - {sync_strategy['reason']}")
                workflow_state.update_step("sync_strategy_determined")

                # Calculate time window based on strategy
                if strategy_type == "INCREMENTAL_SYNC":
                    # Incremental sync: fetch only new emails since last sync
                    last_sync_timestamp = sync_strategy["fetch_since"]
                    time_window = calculate_incremental_time_window(
                        last_sync_timestamp=last_sync_timestamp,
                        provider="gmail"
                    )
                    use_upsert = True  # Use UPSERT to handle potential duplicates
                    workflow_state.use_upsert = True
                    workflow_state.last_sync_timestamp = last_sync_timestamp
                    logger.info(f"[Step 2B] Incremental sync from {last_sync_timestamp}")
                else:
                    # Full sync: fetch 3 months of data
                    time_window = calculate_gmail_time_window(months=3)
                    use_upsert = False  # Use regular INSERT for initial load
                    workflow_state.use_upsert = False
                    workflow_state.should_create_background_jobs = True  # Create background jobs on first sync
                    logger.info(f"[Step 2B] Full sync: 3 months of data")

                workflow_state.fetch_time_window = time_window

                # ================================================================
                # STEP 2C: Fetch Gmail Data
                # ================================================================
                logger.info("[Step 2C] Fetching Gmail data...")

                # Fetch Gmail messages via ComposeIO MCP
                fetch_result = await fetch_gmail_messages_via_mcp(
                    access_token=access_token,
                    user_id=session_id,  # Use session_id as user identifier
                    time_window=time_window,
                    max_messages=int(os.getenv("MCP_MAX_EMAILS_PER_WINDOW", "10000"))
                )

                if fetch_result["status"] == "error":
                    workflow_state.add_error("fetch", fetch_result.get('message', 'Unknown error'))
                    logger.error(f"[Step 2C] Gmail fetch failed: {fetch_result.get('message')}")
                    return f"""[New SQL Agent - MCP Error]

    Failed to fetch Gmail data: {fetch_result.get('message', 'Unknown error')}

    Please check your Gmail connection and try again.
    """

                gmail_messages = fetch_result["messages"]
                message_count = fetch_result["count"]

                # Store in workflow state
                workflow_state.raw_messages = gmail_messages
                workflow_state.message_count = message_count
                workflow_state.update_step("fetch")

                logger.info(f"[Step 2C] Fetched {message_count} Gmail messages")

                # Check for volume warnings
                volume_warning = check_data_volume_warning(message_count)
                if volume_warning:
                    workflow_state.add_warning(volume_warning)
                    logger.warning(f"[Step 2C] {volume_warning}")

                # ================================================================
                # STEP 2D: Infer Schema from Gmail Data
                # ================================================================
                logger.info("[Step 2D] Inferring schema from Gmail data...")

                schema_metadata = await infer_schema_from_gmail_data(
                    gmail_messages=gmail_messages,
                    user_id=session_id,
                    schema_name="public"
                )

                ddl = generate_mcp_create_table_ddl(schema_metadata)

                # Store in workflow state
                workflow_state.schema_metadata = schema_metadata
                workflow_state.table_name = schema_metadata['table_name']
                workflow_state.update_step("schema")

                logger.info(f"[Step 2D] Schema inferred: {schema_metadata['table_name']}")
                logger.info(f"[Step 2D] Columns: {len(schema_metadata['columns'])}")

                # ================================================================
                # STEP 2E: Load Gmail Data into Database (with UPSERT for incremental sync)
                # ================================================================
                logger.info(f"[Step 2E] Loading Gmail data into database (use_upsert={workflow_state.use_upsert})...")

                # Load MCP data loader
                from agents.new_sql.mcp_data_loader import load_gmail_data_to_doltgres

                load_result = await load_gmail_data_to_doltgres(
                    messages=fetch_result["messages"],
                    schema_metadata=schema_metadata,
                    batch_size=100,
                    use_upsert=workflow_state.use_upsert  # Phase 4: UPSERT for incremental sync
                )

                if load_result["status"] == "error":
                    workflow_state.add_error("load", load_result.get('message', 'Unknown error'))
                    logger.error(f"[Step 2E] Data loading failed: {load_result.get('error')}")
                    return f"""[New SQL Agent - Gmail Loading Error]

    Gmail data was fetched successfully ({message_count} messages), but loading into database failed:

    **Error:** {load_result.get('message', 'Unknown error')}

    Please check the database connection and try again.
    """

                rows_loaded = load_result["rows_loaded"]
                rows_failed = load_result.get("rows_failed", 0)

                # Store in workflow state
                workflow_state.rows_loaded = rows_loaded
                workflow_state.update_step("load")

                logger.info(f"[Step 2E] Loaded {rows_loaded:,} rows ({rows_failed} failed)")

                # ================================================================
                # STEP 2F: Start Background Sync Jobs (Phase 5)
                # ================================================================
                logger.info("[Step 2F] Starting background sync jobs...")

                background_jobs = []

                # Only start background jobs on FULL_SYNC (initial load)
                if workflow_state.should_create_background_jobs:
                    # Import background sync modules
                    from agents.new_sql.background_backward_sync import start_backward_sync
                    from agents.new_sql.scheduled_forward_sync import start_scheduled_forward_sync

                    # Start backward sync (fetch older emails)
                    logger.info("[Step 2F] Starting backward sync for older emails...")
                    backward_result = await start_backward_sync(
                        access_token=access_token,
                        user_id=session_id,
                        table_name=schema_metadata["table_name"],
                        schema_metadata=schema_metadata,
                        initial_window_end=time_window["start_utc"],  # Start from where initial sync began
                        batch_months=3,
                        max_years=2
                    )

                    if backward_result["status"] == "success":
                        logger.info(f"[Step 2F] Backward sync started: {backward_result['job_id']}")
                        background_jobs.append({
                            "type": "backward",
                            "sync_type": "backward",
                            "job_id": backward_result["job_id"]
                        })
                        workflow_state.background_jobs_created.append({
                            "sync_type": "backward",
                            "job_id": backward_result["job_id"]
                        })
                    else:
                        logger.warning(f"[Step 2F] Backward sync failed: {backward_result['message']}")

                    # Start scheduled forward sync (auto-sync every 2 hours)
                    logger.info("[Step 2F] Starting scheduled forward sync (every 2 hours)...")
                    forward_result = await start_scheduled_forward_sync(
                        access_token=access_token,
                        user_id=session_id,
                        table_name=schema_metadata["table_name"],
                        schema_name=schema_metadata["schema_name"],
                        schema_metadata=schema_metadata,
                        interval_hours=int(os.getenv("SCHEDULED_SYNC_INTERVAL_HOURS", "2"))
                    )

                    if forward_result["status"] == "success":
                        logger.info(f"[Step 2F] Forward sync started: {forward_result['job_id']}")
                        background_jobs.append({
                            "type": "forward",
                            "sync_type": "forward",
                            "job_id": forward_result["job_id"]
                        })
                        workflow_state.background_jobs_created.append({
                            "sync_type": "forward",
                            "job_id": forward_result["job_id"]
                        })
                    else:
                        logger.warning(f"[Step 2F] Forward sync failed: {forward_result['message']}")

                    workflow_state.update_step("background_jobs")

                # ================================================================
                # STEP 2G: Update Session State from Workflow (Persist Context)
                # ================================================================
                logger.info("[Step 2G] Updating session state from workflow...")

                # Update session state with workflow results
                session_state = update_session_from_workflow(session_state, workflow_state)

                # Save session state to DB for next request
                SessionStateManager.save(session_state)
                logger.info(f"[Step 2G] Session state saved (total_emails={session_state.total_emails})")

                # ================================================================
                # STEP 2H: Build Success Response
                # ================================================================
                logger.info("[Step 2H] Building response...")

                # Build column list for display
                columns_display = "\n".join([
                    f"  - {col['name']}: {col['type']}"
                    for col in schema_metadata['columns'][:10]
                ])

                if len(schema_metadata['columns']) > 10:
                    columns_display += f"\n  ... and {len(schema_metadata['columns']) - 10} more columns"

                # Volume warning display
                volume_warning_display = ""
                if workflow_state.warnings:
                    volume_warning_display = f"\n[WARN] **{workflow_state.warnings[0]}**\n"

                # Sync strategy display
                sync_strategy_display = ""
                if workflow_state.sync_strategy == "INCREMENTAL_SYNC":
                    sync_strategy_display = f"\n**Sync Type:** [INCREMENTAL] Incremental Sync (fetched new emails since {sync_strategy['fetch_since'].strftime('%Y-%m-%d %H:%M:%S')})\n"
                else:
                    sync_strategy_display = f"\n**Sync Type:** [FULL] Full Sync (3 months of data)\n"

                # Background jobs display (Phase 5)
                background_jobs_display = ""
                if background_jobs:
                    background_jobs_display = "\n**Background Jobs Started:**\n"
                    for job in background_jobs:
                        if job["type"] == "backward":
                            background_jobs_display += f"  - Backward Sync (fetching older emails): Job {job['job_id'][:8]}...\n"
                        elif job["type"] == "forward":
                            background_jobs_display += f"  - Scheduled Sync (every 2 hours): Job {job['job_id'][:8]}...\n"

                # State tracking display (for debugging - can be hidden in production)
                state_display = ""
                if os.getenv("SHOW_STATE_METADATA", "false").lower() == "true":
                    state_display = f"\n**Workflow State:** {workflow_state.get_context_summary()}\n"
                    state_display += f"**Session State:** Total emails={session_state.total_emails}, Has sync={session_state.has_initial_sync}\n"

                response = f"""[New SQL Agent - Gmail Data Loaded!]

    **Provider:** Gmail (via MCP)
    **Messages Fetched:** {message_count:,}
    **Rows Loaded:** {rows_loaded:,}{volume_warning_display}{sync_strategy_display}{background_jobs_display}
    **Table:** {schema_metadata['table_name']}
    **Database:** Doltgres (version controlled){state_display}

    **Schema:**
    {columns_display}

    **DDL:**
    ```sql
    {ddl}
    ```

    **Status:** [SUCCESS] Data successfully loaded into Doltgres!

    **You can now query your emails with SQL:**
    - "Show me unread emails from last week"
    - "Count emails from my boss"
    - "Find emails about project X"
    - "Summarize emails from yesterday"

    **Phase 4 Status:**
    [OK] Incremental sync enabled (only fetches new emails on subsequent queries)
    [OK] UPSERT logic handles duplicate detection
    [OK] Doltgres compatibility layer (prevents schema errors)

    **Phase 5 Status:**
    [OK] Background backward sync (automatically fetching older emails in batches)
    [OK] Scheduled forward sync (auto-syncs new emails every 2 hours)

    **Coming Soon:**
    - Multi-provider support (Slack, HubSpot, Google Analytics, etc.)
    - Sync status dashboard
    - Custom sync schedules per user
    """

                logger.info(f"[Step 2F] MCP_QUERY flow completed successfully (Phase 5 - Background Sync: {len(background_jobs)} jobs started)")

                # ================================================================
                # STEP 3: Execute SQL Query on Loaded Data
                # ================================================================
                # After loading Gmail data, execute the actual SQL query to answer user's question
                logger.info("[Step 3] Data loaded successfully, now executing SQL query to answer user's question...")

                try:
                    # Import evaluation loop
                    from agents.new_sql.evaluation_loop import evaluate_with_retry

                    # Execute query with evaluation loop
                    max_attempts = int(os.getenv("MAX_EVALUATION_ATTEMPTS", "3"))
                    confidence_threshold = float(os.getenv("JUDGE_CONFIDENCE_THRESHOLD", "7.0"))

                    logger.info(f"[Step 3] Starting SQL execution (max_attempts={max_attempts}, threshold={confidence_threshold})")

                    # Create dataset config with actual table information
                    # This tells the SQL agent to query the loaded table in Doltgres
                    # instead of the virtual table (which would trigger slow Gmail API calls)
                    dataset_config = {
                        "table_name": schema_metadata['table_name'],
                        "schema_name": schema_metadata.get('schema_name', 'public'),
                        "database": "doltgres"
                    }

                    logger.info(f"[Step 3] Using dataset config: {dataset_config}")

                    # Modify the user's query to explicitly reference the actual table
                    # This prevents the SQL agent from routing to virtual tables
                    table_context = f"""
    IMPORTANT: Your Gmail data is already loaded in the table: {schema_metadata['table_name']}
    Query this table directly using standard SQL. Do NOT use virtual tables or make API calls.

    User's question: {message}
    """.strip()

                    logger.info(f"[Step 3] Modified query with explicit table context")

                    # Execute query with evaluation and retry logic
                    # Note: evaluate_with_retry creates the SQL agent internally
                    result = await evaluate_with_retry(
                        message=table_context,  # Modified message with table context
                        access_token=access_token,
                        session_id=session_id,
                        dataset=dataset_config,
                        max_attempts=max_attempts,
                        confidence_threshold=confidence_threshold
                    )

                    # Check for both "success" and "partial_success" (retry succeeded)
                    if result["status"] in ["success", "partial_success"]:
                        # Combine data load info with SQL result
                        sql_response = result.get("response", "")

                        # Prepend data sync summary
                        sync_summary = f"""[Gmail Data Synced & Query Executed!]

    **Data Sync:**
    - Provider: Gmail (via MCP)
    - Messages Fetched: {message_count:,}
    - Rows Loaded: {rows_loaded:,}
    - Sync Type: {workflow_state.sync_strategy}
    - Table: {schema_metadata['table_name']}

    **Query Result:**
    {sql_response}
    """

                        logger.info(f"[Step 3] SQL query completed successfully (score: {result['score']}/10)")
                        return sync_summary
                    else:
                        # If SQL execution fails, return the data load response
                        logger.warning(f"[Step 3] SQL execution failed, returning data load response: {result.get('message')}")
                        return response

                except Exception as e:
                    logger.error(f"[Step 3] SQL execution error: {e}", exc_info=True)
                    # If SQL execution fails, return the original data load response
                    logger.warning(f"[Step 3] Falling back to data load response due to error")
                    return response

            except Exception as e:
                logger.error(f"[Step 2] MCP_QUERY flow error: {e}", exc_info=True)
                return f"""[New SQL Agent - MCP Error]

    An unexpected error occurred during Gmail data fetch:

    {str(e)}

    Please try again or contact support if the issue persists.
    """

    else:
        # Unknown intent type (shouldn't happen)
        logger.error(f"[Step 2] Unknown intent type: {intent_type}")
        return f"Error: Unknown query intent type: {intent_type}"


# Test function
async def test_orchestrator():
    """Test the orchestrator with sample queries"""
    print("\n" + "="*80)
    print("TESTING NEW SQL ORCHESTRATOR")
    print("="*80)

    test_cases = [
        ("Upload this CSV file", "INJECTION"),
        ("Show me all customers", "OUTPUT"),
        ("Show me my Gmail emails", "MCP_QUERY"),
    ]

    for message, expected_flow in test_cases:
        print(f"\nTest Query: {message}")
        print(f"Expected Flow: {expected_flow}")

        try:
            # Note: This will fail without proper credentials
            # Just testing the routing logic
            response = await new_sql_orchestrator(
                message=message,
                access_token="test-token",
                session_id="test-session"
            )

            print(f"Response Preview: {response[:100]}...")

        except Exception as e:
            print(f"Error (expected in test): {e}")

    print("\n" + "="*80)


if __name__ == "__main__":
    """Test the orchestrator"""
    import asyncio

    asyncio.run(test_orchestrator())
