"""
Chat API Endpoint
Phase: 1.6 - Chat Endpoint with Authentication
Purpose: Main API endpoint for authenticated chat with project isolation
"""

import os
import logging
from datetime import datetime
from typing import Optional, Dict, Any
from pathlib import Path
import tempfile
import shutil

from fastapi import APIRouter, Request, HTTPException, status, Depends, File, UploadFile, Form
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session

from middleware.auth import validate_token_cached, extract_token_from_header
from agents.sql.sql_agent import create_sql_agent_with_access_token
from services.project_service import get_project_service
from services.integration_service import get_integration_service

# Try to import dataset_manager, but it's optional
try:
    from integrations.dataset_manager import get_current_dataset
except ImportError:
    def get_current_dataset():
        """Fallback if dataset_manager doesn't exist"""
        return None

# Configure logging
logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/api/v1", tags=["chat"])


# ============================================================================
# Request/Response Models
# ============================================================================

class ChatRequest(BaseModel):
    """Chat request model"""
    message: str = Field(..., description="User message/query")
    project_id: Optional[str] = Field(None, description="Project ID (can also come from header)")
    session_id: Optional[str] = Field(None, description="Optional session ID for continuity")

    class Config:
        schema_extra = {
            "example": {
                "message": "Show me my latest 5 emails from Bob",
                "project_id": "proj_abc123",
                "session_id": "sess_xyz789"
            }
        }


class ChatResponse(BaseModel):
    """Chat response model with optional OAuth action"""
    project_id: str = Field(..., description="Project ID used for this request")
    user_id: str = Field(..., description="User ID from authentication")
    message: str = Field(..., description="Original user message")
    response: str = Field(..., description="Agent response")
    timestamp: str = Field(..., description="Response timestamp (ISO 8601)")
    session_id: Optional[str] = Field(None, description="Session ID if provided")
    action_required: Optional[Dict[str, Any]] = Field(
        None,
        description="Action required from user (e.g., OAuth connection)"
    )

    class Config:
        schema_extra = {
            "example": {
                "project_id": "proj_abc123",
                "user_id": "user_xyz",
                "message": "Show me my latest 5 emails",
                "response": "Here are your latest 5 emails:\n\n| Subject | From | Date |\n|---------|------|------|\n| Weekly Report | team@company.com | 2026-01-27 |",
                "timestamp": "2026-01-27T10:30:00Z",
                "session_id": "sess_xyz789",
                "action_required": {
                    "type": "oauth_connect",
                    "provider": "gmail",
                    "provider_name": "Gmail",
                    "auth_url": "https://connect.composio.dev/link/lk_abc123",
                    "instructions": "Click 'Connect Gmail' to authorize access"
                }
            }
        }


class ErrorResponse(BaseModel):
    """Error response model"""
    error: str = Field(..., description="Error message")
    detail: Optional[str] = Field(None, description="Detailed error information")
    timestamp: str = Field(..., description="Error timestamp (ISO 8601)")


# ============================================================================
# Database Session Management
# ============================================================================

def get_db_engine():
    """Get database engine from environment"""
    db_url = os.getenv("DB_URL")
    if not db_url:
        # Construct from individual env vars
        db_host = os.getenv("DB_HOST", "localhost")
        db_port = os.getenv("DB_PORT", "5432")
        db_user = os.getenv("DB_USER", "ai")
        db_pass = os.getenv("DB_PASS", "ai")
        db_name = os.getenv("DB_DATABASE", "ai")
        db_url = f"postgresql+psycopg://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}"

    return create_engine(db_url)


def get_db_session() -> Session:
    """Dependency to get database session"""
    engine = get_db_engine()
    SessionLocal = sessionmaker(bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


# ============================================================================
# Helper Functions
# ============================================================================

def extract_project_id(request: Request, body: ChatRequest) -> str:
    """
    Extract project_id from request (header or body).

    Priority:
    1. X-Project-ID header
    2. project_id in request body
    3. Raise error if neither provided

    Args:
        request: FastAPI request object
        body: Parsed request body

    Returns:
        project_id string

    Raises:
        HTTPException: If project_id not found
    """
    project_id = request.headers.get("X-Project-ID") or body.project_id

    if not project_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="project_id is required (provide via X-Project-ID header or request body)"
        )

    return project_id


def setup_project_context(session: Session, project_id: str, user_id: str, user_email: str) -> Dict[str, Any]:
    """
    Setup project context in database using ProjectService.

    This function:
    1. Creates project if it doesn't exist
    2. Verifies user has access to project
    3. Sets tenant context for RLS (Row-Level Security)

    Args:
        session: Database session
        project_id: Project identifier
        user_id: User identifier from authentication
        user_email: User email from authentication

    Returns:
        Project metadata dict

    Raises:
        HTTPException: If project access denied
    """
    try:
        # Get project service
        project_service = get_project_service()

        # Step 1: Get or create project
        project_data = project_service.get_or_create_project(
            project_id=project_id,
            user_id=user_id,
            user_email=user_email,
            session=session
        )

        logger.info(f"Project {'created' if project_data['is_new'] else 'found'}: {project_id}")

        # Step 2: Verify project access
        has_access = project_service.verify_project_access(
            project_id=project_id,
            user_id=user_id,
            session=session
        )

        if not has_access:
            logger.warning(f"❌ Access denied: User {user_id} tried to access project {project_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied to project {project_id}"
            )

        # Step 3: Set tenant context for RLS
        project_service.set_tenant_context(
            project_id=project_id,
            user_id=user_id,
            session=session
        )

        session.commit()

        logger.info(f"✅ Project context set: {project_id} (user: {user_id})")

        return project_data

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ Error setting up project context: {e}", exc_info=True)
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to setup project context: {str(e)}"
        )


# ============================================================================
# Chat Endpoint
# ============================================================================

@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: Request,
    body: ChatRequest,
    db_session: Session = Depends(get_db_session)
):
    """
    Main chat endpoint with authentication and project isolation.

    Flow:
    1. Extract and validate access token
    2. Extract project_id (from header or body)
    3. Verify project access and set context
    4. Create SQL agent with access_token
    5. Execute user query
    6. Return response

    Args:
        request: FastAPI request object
        body: Chat request body
        db_session: Database session (injected)

    Returns:
        ChatResponse with agent's answer

    Raises:
        HTTPException: On authentication or authorization errors
    """
    start_time = datetime.now()

    try:
        # Step 1: Extract and validate token
        auth_header = request.headers.get("Authorization")
        access_token = extract_token_from_header(auth_header)

        logger.info(f"🔐 Validating token: {access_token[-8:]}...")
        user_data = validate_token_cached(access_token)

        user_id = user_data.get("userId")
        user_email = user_data.get("email")

        logger.info(f"✅ Authenticated: {user_email} (ID: {user_id})")

        # Step 2: Extract project_id
        project_id = extract_project_id(request, body)
        logger.info(f"📂 Project ID: {project_id}")

        # Step 3: Setup project context (verify access + set RLS context)
        project_meta = setup_project_context(db_session, project_id, user_id, user_email)

        if project_meta.get("is_new"):
            logger.info(f"🆕 Created new project: {project_id}")

        # Step 4: Session Management (Phase 1.7)
        # Generate session_id for conversation memory if not provided
        import uuid
        session_id = body.session_id if body.session_id else str(uuid.uuid4())
        logger.info(f"🗣️ Session ID: {session_id}")

        # Create SQL agent with access_token and session_id
        # This ensures MCP calls use the user's actual credentials
        # and conversation context is maintained across requests
        logger.info("🤖 Creating SQL agent...")

        try:
            dataset = get_current_dataset()

            # Feature flag for New SQL Agent (Phase 1)
            use_new_sql_agent = os.getenv("ENABLE_NEW_SQL_AGENT", "false").lower() == "true"

            if use_new_sql_agent:
                # Use New SQL Agent with orchestration
                logger.info("🆕 Using New SQL Agent (multi-agent orchestration)")
                from agents.new_sql.orchestrator import new_sql_orchestrator

                # Call orchestrator (handles intent detection and routing)
                agent_response = await new_sql_orchestrator(
                    message=body.message,
                    access_token=access_token,
                    session_id=session_id,
                    dataset=dataset,
                    file_data=None  # TODO: Phase 2 - Handle file uploads
                )
                response_content = str(agent_response)

            else:
                # Use existing SQL Agent (default)
                logger.info("📊 Using existing SQL Agent")
                sql_agent = create_sql_agent_with_access_token(
                    dataset=dataset,
                    access_token=access_token,
                    session_id=session_id  # Pass session_id for memory
                )

                # Step 5: Execute query
                logger.info(f"💬 User query: {body.message}")
                agent_response = await sql_agent.arun(body.message)
                response_content = agent_response.content if hasattr(agent_response, 'content') else str(agent_response)

        except Exception as e:
            logger.error(f"❌ Failed to create/execute SQL agent: {e}", exc_info=True)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to initialize or execute agent: {str(e)}"
            )

        # Step 6: Check if integration is required (OAuth)
        action_required = None
        integration_service = get_integration_service()

        # Check if user is explicitly asking for connection/auth link
        user_message_lower = body.message.lower()
        asking_for_connection = any([
            "connection link" in user_message_lower,
            "connect link" in user_message_lower,
            "oauth link" in user_message_lower,
            "auth link" in user_message_lower,
            "authorization link" in user_message_lower,
            "how to connect" in user_message_lower,
            "how do i connect" in user_message_lower,
            "give me the link" in user_message_lower and ("connect" in user_message_lower or "oauth" in user_message_lower),
            "show me the link" in user_message_lower and ("connect" in user_message_lower or "oauth" in user_message_lower),
        ])

        if asking_for_connection:
            # User is explicitly asking for connection link
            logger.info(f"🔗 User requesting connection link directly")
            required_provider = integration_service.detect_required_integration(body.message)

            # If provider not detected in current message, check common providers
            if not required_provider:
                logger.info("Provider not detected in message, checking all common providers")
                # Try common providers in order of likelihood
                for provider in ["gmail", "slack", "google_calendar", "google_analytics_4", "googlebigquery"]:
                    try:
                        status_check = integration_service.check_integration_status(
                            provider=provider,
                            access_token=access_token
                        )
                        if status_check.get("status") in ["not_connected", "pending"]:
                            required_provider = provider
                            logger.info(f"Found unconnected provider: {provider}")
                            break
                    except:
                        continue

            if required_provider:
                try:
                    integration_status = integration_service.check_integration_status(
                        provider=required_provider,
                        access_token=access_token
                    )
                    logger.info(f"📊 Integration status for {required_provider}: {integration_status}")

                    int_status = integration_status.get("status")
                    if int_status in ["not_connected", "pending"]:
                        logger.info(f"🔗 Generating OAuth URL for {required_provider}")
                        action_required = integration_service.create_oauth_action(
                            provider=required_provider,
                            access_token=access_token
                        )

                        # Override agent response with direct OAuth link
                        if action_required and action_required.get("auth_url"):
                            response_content = f"Here's your {required_provider.title()} connection link:\n\n{action_required['auth_url']}\n\nClick this link to authorize access to your {required_provider.title()} account."
                            logger.info(f"✅ Direct OAuth URL provided to user")
                    else:
                        logger.info(f"ℹ️ Integration {required_provider} already connected (status: {int_status})")
                        response_content = f"Your {required_provider.title()} account is already connected! You can start querying your data."

                except Exception as e:
                    logger.error(f"❌ Error generating OAuth link: {e}", exc_info=True)

        # Detect if response indicates missing integration
        response_lower = response_content.lower()

        # Check for various "not connected" patterns in response
        connection_keywords = [
            "not connected",
            "connect your",
            "please connect",
            "no connected",
            "connection needs",
            "authenticate",
            "authorization required",
            "may need authentication",
            "might not have access",
            "no actual email data",
            "no actual data",
            "table structure exists but contains no",
            "gmail api connection",
            "proper permissions",
            "verify that the",
            "integration has proper",
            "virtual table appears to be empty",
            "not properly connected"
        ]

        if any(keyword in response_lower for keyword in connection_keywords):
            # Detect which integration is needed from the query
            required_provider = integration_service.detect_required_integration(body.message)

            if required_provider:
                logger.info(f"🔌 Detected missing integration: {required_provider}")

                try:
                    # Check integration status
                    integration_status = integration_service.check_integration_status(
                        provider=required_provider,
                        access_token=access_token
                    )
                    logger.info(f"📊 Integration status for {required_provider}: {integration_status}")

                    # If not connected or pending, generate OAuth URL
                    int_status = integration_status.get("status")
                    if int_status in ["not_connected", "pending"]:
                        logger.info(f"🔗 Generating OAuth URL for {required_provider} (status: {int_status})")
                        action_required = integration_service.create_oauth_action(
                            provider=required_provider,
                            access_token=access_token
                        )

                        if action_required:
                            if action_required.get("type") == "oauth_connect":
                                logger.info(f"✅ OAuth URL generated successfully: {action_required.get('auth_url', '')[:50]}...")
                            else:
                                logger.warning(f"⚠️ OAuth action creation returned: {action_required}")
                        else:
                            logger.error(f"❌ OAuth action creation returned None")
                    else:
                        logger.info(f"ℹ️ Integration {required_provider} status: {int_status} - no OAuth needed")

                except Exception as e:
                    logger.error(f"❌ Error handling integration {required_provider}: {e}", exc_info=True)

        # Step 7: Build response
        elapsed = (datetime.now() - start_time).total_seconds()
        logger.info(f"✅ Query completed in {elapsed:.2f}s")

        return ChatResponse(
            project_id=project_id,
            user_id=user_id,
            message=body.message,
            response=response_content,
            timestamp=datetime.now().isoformat(),
            session_id=session_id,  # Return the session_id (generated or provided)
            action_required=action_required
        )

    except HTTPException:
        raise

    except Exception as e:
        logger.error(f"❌ Unexpected error in chat endpoint: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


# ============================================================================
# Chat Upload Endpoint (Phase 2 - INJECTION Flow)
# ============================================================================

@router.post("/chat/upload", response_model=ChatResponse)
async def chat_upload(
    request: Request,
    file: UploadFile = File(..., description="CSV file to upload"),
    message: str = Form(..., description="User message describing the data"),
    project_id: Optional[str] = Form(None, description="Project ID (can also come from header)"),
    session_id: Optional[str] = Form(None, description="Optional session ID for continuity"),
    db_session: Session = Depends(get_db_session)
):
    """
    Chat endpoint with file upload support for INJECTION flow.

    This endpoint accepts CSV files and routes them through the Schema Agent
    for automatic schema inference and data loading.

    Flow:
    1. Extract and validate access token
    2. Extract project_id (from header or form)
    3. Verify project access and set context
    4. Save uploaded file temporarily
    5. Route to New SQL Agent orchestrator (INJECTION flow)
    6. Return response

    Args:
        request: FastAPI request object
        file: Uploaded CSV file
        message: User's message describing the data
        project_id: Project identifier (form or header)
        session_id: Optional session ID
        db_session: Database session (injected)

    Returns:
        ChatResponse with Schema Agent's result

    Raises:
        HTTPException: On authentication, validation, or processing errors
    """
    start_time = datetime.now()
    temp_file_path = None

    try:
        # Step 1: Validate file type
        if not file.filename.endswith('.csv'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only CSV files are supported. Please upload a .csv file."
            )

        logger.info(f"📁 File upload: {file.filename} ({file.content_type})")

        # Step 2: Extract and validate token
        auth_header = request.headers.get("Authorization")
        access_token = extract_token_from_header(auth_header)

        logger.info(f"🔐 Validating token: {access_token[-8:]}...")
        user_data = validate_token_cached(access_token)

        user_id = user_data.get("userId")
        user_email = user_data.get("email")

        logger.info(f"✅ Authenticated: {user_email} (ID: {user_id})")

        # Step 3: Extract project_id (from header or form)
        project_id_value = request.headers.get("X-Project-ID") or project_id

        if not project_id_value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="project_id is required (provide via X-Project-ID header or form field)"
            )

        logger.info(f"📂 Project ID: {project_id_value}")

        # Step 4: Setup project context
        project_meta = setup_project_context(db_session, project_id_value, user_id, user_email)

        if project_meta.get("is_new"):
            logger.info(f"🆕 Created new project: {project_id_value}")

        # Step 5: Generate session_id if not provided
        import uuid
        session_id_value = session_id if session_id else str(uuid.uuid4())
        logger.info(f"🗣️ Session ID: {session_id_value}")

        # Step 6: Save uploaded file to temp directory
        temp_dir = Path(tempfile.gettempdir()) / "text2sql_uploads"
        temp_dir.mkdir(exist_ok=True)

        # Create unique filename to avoid conflicts
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_filename = f"{user_id}_{timestamp}_{file.filename}"
        temp_file_path = temp_dir / safe_filename

        logger.info(f"💾 Saving file to: {temp_file_path}")

        # Save file
        with temp_file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        file_size_mb = temp_file_path.stat().st_size / (1024 * 1024)
        logger.info(f"✅ File saved: {file_size_mb:.2f} MB")

        # Validate file size (max 50MB)
        if file_size_mb > 50:
            temp_file_path.unlink()  # Delete the file
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="File too large. Maximum size is 50MB."
            )

        # Step 7: Prepare file_data for orchestrator
        file_data = {
            "file_path": str(temp_file_path),
            "filename": file.filename,
            "size_mb": file_size_mb,
            "user_id": user_id
        }

        # Step 8: Route to New SQL Agent orchestrator
        # The orchestrator will detect INJECTION intent and route to Schema Agent
        logger.info("🤖 Routing to New SQL Agent (INJECTION flow)...")

        try:
            dataset = get_current_dataset()

            # Import orchestrator
            from agents.new_sql.orchestrator import new_sql_orchestrator

            # Call orchestrator with file_data
            agent_response = await new_sql_orchestrator(
                message=message,
                access_token=access_token,
                session_id=session_id_value,
                dataset=dataset,
                file_data=file_data
            )

            response_content = str(agent_response)

        except Exception as e:
            logger.error(f"❌ Failed to process file upload: {e}", exc_info=True)
            # Clean up temp file on error
            if temp_file_path and temp_file_path.exists():
                temp_file_path.unlink()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to process file: {str(e)}"
            )

        # Step 9: Clean up temp file after processing
        # Note: In Phase 2, we might want to keep the file until data is loaded
        # For now, we'll delete it after the agent processes it
        if temp_file_path and temp_file_path.exists():
            logger.info(f"🗑️ Cleaning up temp file: {temp_file_path}")
            temp_file_path.unlink()

        # Step 10: Build response
        elapsed = (datetime.now() - start_time).total_seconds()
        logger.info(f"✅ File upload processed in {elapsed:.2f}s")

        return ChatResponse(
            project_id=project_id_value,
            user_id=user_id,
            message=message,
            response=response_content,
            timestamp=datetime.now().isoformat(),
            session_id=session_id_value,
            action_required=None
        )

    except HTTPException:
        # Clean up temp file on HTTP errors
        if temp_file_path and temp_file_path.exists():
            temp_file_path.unlink()
        raise

    except Exception as e:
        logger.error(f"❌ Unexpected error in chat upload endpoint: {e}", exc_info=True)
        # Clean up temp file on unexpected errors
        if temp_file_path and temp_file_path.exists():
            temp_file_path.unlink()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal server error: {str(e)}"
        )


# ============================================================================
# Health Check Endpoints
# ============================================================================

@router.get("/health")
async def health_check():
    """Basic health check"""
    return {
        "status": "healthy",
        "service": "text-2-sql-agent",
        "timestamp": datetime.now().isoformat()
    }


@router.get("/health/auth")
async def auth_health_check():
    """Health check for authentication system"""
    from middleware.auth import get_cache_stats

    try:
        cache_stats = get_cache_stats()

        return {
            "status": "healthy",
            "cache_status": cache_stats.get("status"),
            "cache_hit_rate": cache_stats.get("hit_rate", 0),
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        return {
            "status": "degraded",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }


# ============================================================================
# Debug Endpoint (Remove in production)
# ============================================================================

@router.get("/debug/project/{project_id}")
async def debug_project(
    project_id: str,
    request: Request,
    db_session: Session = Depends(get_db_session)
):
    """
    Debug endpoint to check project info.
    REMOVE THIS IN PRODUCTION - for development only!
    """
    try:
        # Extract token
        auth_header = request.headers.get("Authorization")
        access_token = extract_token_from_header(auth_header)
        user_data = validate_token_cached(access_token)

        # Get project info
        result = db_session.execute(
            text("SELECT * FROM ai.projects WHERE project_id = :pid"),
            {"pid": project_id}
        )
        project = result.fetchone()

        if not project:
            return {"error": "Project not found"}

        return {
            "project_id": project[0],
            "owner_user_id": project[1],
            "owner_email": project[2],
            "created_at": project[3].isoformat(),
            "last_active_at": project[4].isoformat(),
            "authenticated_user": user_data.get("userId"),
            "has_access": project[1] == user_data.get("userId")
        }

    except Exception as e:
        return {"error": str(e)}
