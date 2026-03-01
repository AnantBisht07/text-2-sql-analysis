"""
Project Management API Endpoints
Phase: 2.4 - Project Management Endpoints
Purpose: REST API for project management operations
"""

import logging
from typing import List, Optional
from datetime import datetime

from fastapi import APIRouter, Request, HTTPException, status, Depends
from pydantic import BaseModel, Field

from middleware.auth import validate_token_cached, extract_token_from_header
from services.project_service import get_project_service

# Configure logging
logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/api/v1/projects", tags=["projects"])


# ============================================================================
# Request/Response Models
# ============================================================================

class ProjectResponse(BaseModel):
    """Project response model"""
    project_id: str
    owner_user_id: str
    owner_email: str
    created_at: str
    last_active_at: str
    metadata: dict = Field(default_factory=dict)

    class Config:
        schema_extra = {
            "example": {
                "project_id": "proj_abc123",
                "owner_user_id": "user_xyz",
                "owner_email": "user@example.com",
                "created_at": "2026-01-27T10:00:00Z",
                "last_active_at": "2026-01-27T15:30:00Z",
                "metadata": {}
            }
        }


class ProjectListResponse(BaseModel):
    """Project list response model"""
    projects: List[ProjectResponse]
    total: int

    class Config:
        schema_extra = {
            "example": {
                "projects": [
                    {
                        "project_id": "proj_abc123",
                        "owner_user_id": "user_xyz",
                        "owner_email": "user@example.com",
                        "created_at": "2026-01-27T10:00:00Z",
                        "last_active_at": "2026-01-27T15:30:00Z",
                        "metadata": {}
                    }
                ],
                "total": 1
            }
        }


class DeleteProjectResponse(BaseModel):
    """Delete project response model"""
    success: bool
    message: str
    project_id: str

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "message": "Project deleted successfully",
                "project_id": "proj_abc123"
            }
        }


class UpdateProjectMetadataRequest(BaseModel):
    """Update project metadata request"""
    metadata: dict

    class Config:
        schema_extra = {
            "example": {
                "metadata": {
                    "name": "My Project",
                    "description": "Project description",
                    "tags": ["analytics", "production"]
                }
            }
        }


# ============================================================================
# Helper Functions
# ============================================================================

def get_authenticated_user(request: Request) -> dict:
    """
    Extract and validate user from request.

    Args:
        request: FastAPI request object

    Returns:
        User data dict with userId and email

    Raises:
        HTTPException: If authentication fails
    """
    auth_header = request.headers.get("Authorization")
    access_token = extract_token_from_header(auth_header)
    user_data = validate_token_cached(access_token)
    return user_data


# ============================================================================
# Project Management Endpoints
# ============================================================================

@router.get("", response_model=ProjectListResponse)
async def list_projects(request: Request):
    """
    List all projects owned by the authenticated user.

    Returns list of projects sorted by last_active_at (most recent first).

    Args:
        request: FastAPI request object

    Returns:
        ProjectListResponse with list of projects

    Raises:
        HTTPException: On authentication or database errors
    """
    try:
        # Authenticate user
        user_data = get_authenticated_user(request)
        user_id = user_data.get("userId")

        logger.info(f"Listing projects for user: {user_id}")

        # Get project service
        project_service = get_project_service()

        # List projects
        projects = project_service.list_user_projects(user_id)

        logger.info(f"Found {len(projects)} projects for user {user_id}")

        return ProjectListResponse(
            projects=[ProjectResponse(**p) for p in projects],
            total=len(projects)
        )

    except HTTPException:
        raise

    except Exception as e:
        logger.error(f"Error listing projects: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list projects: {str(e)}"
        )


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(project_id: str, request: Request):
    """
    Get details of a specific project.

    User must be the project owner to access.

    Args:
        project_id: Project identifier
        request: FastAPI request object

    Returns:
        ProjectResponse with project details

    Raises:
        HTTPException: If not found, no access, or other errors
    """
    try:
        # Authenticate user
        user_data = get_authenticated_user(request)
        user_id = user_data.get("userId")

        logger.info(f"Getting project {project_id} for user {user_id}")

        # Get project service
        project_service = get_project_service()

        # Verify access
        has_access = project_service.verify_project_access(project_id, user_id)
        if not has_access:
            logger.warning(f"User {user_id} denied access to project {project_id}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied to project {project_id}"
            )

        # Get project details
        project = project_service.get_project_details(project_id)

        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project {project_id} not found"
            )

        return ProjectResponse(**project)

    except HTTPException:
        raise

    except Exception as e:
        logger.error(f"Error getting project {project_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get project: {str(e)}"
        )


@router.delete("/{project_id}", response_model=DeleteProjectResponse)
async def delete_project(project_id: str, request: Request):
    """
    Delete a project.

    Only the project owner can delete the project.
    This will CASCADE delete all related data (sessions, knowledge entries, etc.).

    Args:
        project_id: Project identifier
        request: FastAPI request object

    Returns:
        DeleteProjectResponse with success status

    Raises:
        HTTPException: If not found, no access, or other errors
    """
    try:
        # Authenticate user
        user_data = get_authenticated_user(request)
        user_id = user_data.get("userId")

        logger.info(f"Deleting project {project_id} by user {user_id}")

        # Get project service
        project_service = get_project_service()

        # Delete project
        deleted = project_service.delete_project(project_id, user_id)

        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project {project_id} not found or access denied"
            )

        logger.info(f"✅ Project {project_id} deleted by user {user_id}")

        return DeleteProjectResponse(
            success=True,
            message="Project deleted successfully",
            project_id=project_id
        )

    except HTTPException:
        raise

    except Exception as e:
        logger.error(f"Error deleting project {project_id}: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete project: {str(e)}"
        )


@router.patch("/{project_id}/metadata", response_model=ProjectResponse)
async def update_project_metadata(
    project_id: str,
    body: UpdateProjectMetadataRequest,
    request: Request
):
    """
    Update project metadata.

    Metadata is merged with existing metadata (not replaced).
    Only the project owner can update metadata.

    Args:
        project_id: Project identifier
        body: Update request with new metadata
        request: FastAPI request object

    Returns:
        ProjectResponse with updated project details

    Raises:
        HTTPException: If not found, no access, or other errors
    """
    try:
        # Authenticate user
        user_data = get_authenticated_user(request)
        user_id = user_data.get("userId")

        logger.info(f"Updating metadata for project {project_id} by user {user_id}")

        # Get project service
        project_service = get_project_service()

        # Update metadata
        updated = project_service.update_project_metadata(
            project_id,
            user_id,
            body.metadata
        )

        if not updated:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project {project_id} not found or access denied"
            )

        # Get updated project details
        project = project_service.get_project_details(project_id)

        logger.info(f"✅ Project {project_id} metadata updated")

        return ProjectResponse(**project)

    except HTTPException:
        raise

    except Exception as e:
        logger.error(f"Error updating project {project_id} metadata: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to update project metadata: {str(e)}"
        )


# ============================================================================
# Statistics Endpoint
# ============================================================================

@router.get("/stats/summary")
async def get_project_stats(request: Request):
    """
    Get project statistics for authenticated user.

    Returns summary information about user's projects.

    Args:
        request: FastAPI request object

    Returns:
        Dict with project statistics
    """
    try:
        # Authenticate user
        user_data = get_authenticated_user(request)
        user_id = user_data.get("userId")

        logger.info(f"Getting project stats for user: {user_id}")

        # Get project service
        project_service = get_project_service()

        # Get user's projects
        projects = project_service.list_user_projects(user_id)

        # Calculate stats
        total_projects = len(projects)

        if total_projects > 0:
            # Most recently active project
            most_recent = max(projects, key=lambda p: p["last_active_at"])

            # Oldest project
            oldest = min(projects, key=lambda p: p["created_at"])
        else:
            most_recent = None
            oldest = None

        stats = {
            "total_projects": total_projects,
            "most_recent_project": most_recent["project_id"] if most_recent else None,
            "oldest_project": oldest["project_id"] if oldest else None,
            "user_id": user_id,
            "user_email": user_data.get("email")
        }

        return stats

    except HTTPException:
        raise

    except Exception as e:
        logger.error(f"Error getting project stats: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get project stats: {str(e)}"
        )
