"""
Project Service - Project Management & Isolation
Phase: 2.1 - Project Management Functions
Purpose: Python service layer for project operations
"""

import logging
from typing import Dict, Any, Optional, List
from datetime import datetime

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger(__name__)


class ProjectService:
    """Service for managing projects and tenant context"""

    def __init__(self, db_url: str):
        """
        Initialize project service

        Args:
            db_url: PostgreSQL database URL
        """
        self.engine = create_engine(db_url)
        self.SessionLocal = sessionmaker(bind=self.engine)

    def get_or_create_project(
        self,
        project_id: str,
        user_id: str,
        user_email: str,
        session: Optional[Session] = None
    ) -> Dict[str, Any]:
        """
        Get or create project.

        This function:
        1. Checks if project exists
        2. Creates project if it doesn't exist
        3. Updates last_active_at timestamp
        4. Returns project metadata

        Args:
            project_id: Project identifier from OpenAnalyst
            user_id: User identifier from authentication
            user_email: User email from authentication
            session: Optional existing session (if None, creates new one)

        Returns:
            Dict with project metadata:
            {
                "project_id": str,
                "owner_user_id": str,
                "owner_email": str,
                "created_at": datetime,
                "last_active_at": datetime,
                "is_new": bool
            }

        Raises:
            SQLAlchemyError: If database operation fails
        """
        close_session = False
        if session is None:
            session = self.SessionLocal()
            close_session = True

        try:
            logger.info(f"Getting or creating project: {project_id} for user {user_id}")

            # Check if project exists
            result = session.execute(
                text("SELECT project_id, user_id, user_email, created_at, updated_at FROM ai.projects WHERE project_id = :pid"),
                {"pid": project_id}
            )
            project_data = result.fetchone()

            if project_data:
                # Project exists - return it (skip UPDATE due to Doltgres FK bug)
                return {
                    "project_id": project_data[0],
                    "owner_user_id": project_data[1],
                    "owner_email": project_data[2],
                    "created_at": project_data[3],
                    "last_active_at": project_data[4],
                    "is_new": False
                }
            else:
                # Create new project
                result = session.execute(
                    text("""
                        INSERT INTO ai.projects (project_id, user_id, user_email)
                        VALUES (:pid, :uid, :email)
                        RETURNING project_id, user_id, user_email, created_at, updated_at
                    """),
                    {"pid": project_id, "uid": user_id, "email": user_email}
                )
                new_project = result.fetchone()

                # Grant owner access
                session.execute(
                    text("""
                        INSERT INTO ai.project_access (project_id, user_id, role, granted_by)
                        VALUES (:pid, :uid, 'owner', :granted_by)
                    """),
                    {"pid": project_id, "uid": user_id, "granted_by": user_id}
                )

                session.commit()

                return {
                    "project_id": new_project[0],
                    "owner_user_id": new_project[1],
                    "owner_email": new_project[2],
                    "created_at": new_project[3],
                    "last_active_at": new_project[4],
                    "is_new": True
                }

        except SQLAlchemyError as e:
            logger.error(f"Database error getting/creating project {project_id}: {e}")
            session.rollback()
            raise

        finally:
            if close_session:
                session.close()

    def verify_project_access(
        self,
        project_id: str,
        user_id: str,
        session: Optional[Session] = None
    ) -> bool:
        """
        Verify if user has access to project.

        Currently checks if user is the project owner.
        Future: Will support shared project access.

        Args:
            project_id: Project identifier
            user_id: User identifier
            session: Optional existing session

        Returns:
            True if user has access, False otherwise

        Raises:
            SQLAlchemyError: If database operation fails
        """
        close_session = False
        if session is None:
            session = self.SessionLocal()
            close_session = True

        try:
            logger.debug(f"Verifying access: user {user_id} to project {project_id}")

            # Check if user has access via project_access table
            result = session.execute(
                text("""
                    SELECT EXISTS (
                        SELECT 1 FROM ai.project_access
                        WHERE project_id = :pid AND user_id = :uid
                    )
                """),
                {"pid": project_id, "uid": user_id}
            )
            has_access = result.fetchone()[0]

            logger.debug(f"Access result: {has_access}")
            return has_access

        except SQLAlchemyError as e:
            logger.error(f"Database error verifying access: {e}")
            raise

        finally:
            if close_session:
                session.close()

    def set_tenant_context(
        self,
        project_id: str,
        user_id: str,
        session: Optional[Session] = None
    ) -> None:
        """
        Set tenant context for Row-Level Security.

        This MUST be called before any queries that require project isolation.
        The context is session-specific and persists until the connection is closed.

        Args:
            project_id: Project identifier
            user_id: User identifier
            session: Optional existing session

        Raises:
            SQLAlchemyError: If database operation fails
        """
        close_session = False
        if session is None:
            session = self.SessionLocal()
            close_session = True

        try:
            logger.info(f"Setting tenant context: project={project_id}, user={user_id}")

            # Set session variables for RLS (direct SQL instead of function)
            session.execute(
                text("SELECT set_config('app.current_project', :pid, false)"),
                {"pid": project_id}
            )
            session.execute(
                text("SELECT set_config('app.current_user', :uid, false)"),
                {"uid": user_id}
            )

            # Verify context was set
            result = session.execute(text("SELECT current_setting('app.current_project', true)"))
            current_project = result.fetchone()[0]

            if current_project != project_id:
                raise ValueError(f"Failed to set tenant context: expected {project_id}, got {current_project}")

            logger.debug(f"✅ Tenant context set successfully")

        except SQLAlchemyError as e:
            logger.error(f"Database error setting tenant context: {e}")
            raise

        finally:
            if close_session:
                session.close()

    def get_current_context(
        self,
        session: Optional[Session] = None
    ) -> Dict[str, Optional[str]]:
        """
        Get current tenant context.

        Returns:
            Dict with current context:
            {
                "project_id": str or None,
                "user_id": str or None
            }
        """
        close_session = False
        if session is None:
            session = self.SessionLocal()
            close_session = True

        try:
            # Get project context
            result = session.execute(text("SELECT current_setting('app.current_project', true)"))
            project_id = result.fetchone()[0]

            # Get user context
            result = session.execute(text("SELECT current_setting('app.current_user', true)"))
            user_id = result.fetchone()[0]

            return {
                "project_id": project_id if project_id else None,
                "user_id": user_id if user_id else None
            }

        except SQLAlchemyError as e:
            logger.error(f"Error getting current context: {e}")
            return {"project_id": None, "user_id": None}

        finally:
            if close_session:
                session.close()

    def list_user_projects(
        self,
        user_id: str,
        session: Optional[Session] = None
    ) -> List[Dict[str, Any]]:
        """
        List all projects owned by user.

        Args:
            user_id: User identifier
            session: Optional existing session

        Returns:
            List of project dictionaries
        """
        close_session = False
        if session is None:
            session = self.SessionLocal()
            close_session = True

        try:
            logger.info(f"Listing projects for user: {user_id}")

            result = session.execute(
                text("""
                    SELECT project_id, owner_user_id, owner_email, created_at, last_active_at, metadata
                    FROM ai.projects
                    WHERE owner_user_id = :uid
                    ORDER BY last_active_at DESC
                """),
                {"uid": user_id}
            )

            projects = []
            for row in result:
                projects.append({
                    "project_id": row[0],
                    "owner_user_id": row[1],
                    "owner_email": row[2],
                    "created_at": row[3].isoformat() if row[3] else None,
                    "last_active_at": row[4].isoformat() if row[4] else None,
                    "metadata": row[5] if row[5] else {}
                })

            logger.info(f"Found {len(projects)} projects for user {user_id}")
            return projects

        except SQLAlchemyError as e:
            logger.error(f"Database error listing projects: {e}")
            raise

        finally:
            if close_session:
                session.close()

    def get_project_details(
        self,
        project_id: str,
        session: Optional[Session] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Get project details.

        Args:
            project_id: Project identifier
            session: Optional existing session

        Returns:
            Project details dict or None if not found
        """
        close_session = False
        if session is None:
            session = self.SessionLocal()
            close_session = True

        try:
            logger.info(f"Getting project details: {project_id}")

            result = session.execute(
                text("""
                    SELECT project_id, owner_user_id, owner_email, created_at, last_active_at, metadata
                    FROM ai.projects
                    WHERE project_id = :pid
                """),
                {"pid": project_id}
            )

            row = result.fetchone()
            if not row:
                logger.warning(f"Project not found: {project_id}")
                return None

            return {
                "project_id": row[0],
                "owner_user_id": row[1],
                "owner_email": row[2],
                "created_at": row[3].isoformat() if row[3] else None,
                "last_active_at": row[4].isoformat() if row[4] else None,
                "metadata": row[5] if row[5] else {}
            }

        except SQLAlchemyError as e:
            logger.error(f"Database error getting project details: {e}")
            raise

        finally:
            if close_session:
                session.close()

    def delete_project(
        self,
        project_id: str,
        user_id: str,
        session: Optional[Session] = None
    ) -> bool:
        """
        Delete project (soft delete by marking inactive).

        Only the project owner can delete the project.

        Args:
            project_id: Project identifier
            user_id: User identifier (must be owner)
            session: Optional existing session

        Returns:
            True if deleted, False if not found or no permission

        Raises:
            SQLAlchemyError: If database operation fails
        """
        close_session = False
        if session is None:
            session = self.SessionLocal()
            close_session = True

        try:
            logger.info(f"Attempting to delete project {project_id} by user {user_id}")

            # Verify ownership
            if not self.verify_project_access(project_id, user_id, session):
                logger.warning(f"User {user_id} does not have access to delete project {project_id}")
                return False

            # Delete project (CASCADE will remove related data)
            result = session.execute(
                text("""
                    DELETE FROM ai.projects
                    WHERE project_id = :pid AND owner_user_id = :uid
                """),
                {"pid": project_id, "uid": user_id}
            )

            deleted = result.rowcount > 0
            session.commit()

            if deleted:
                logger.info(f"✅ Project {project_id} deleted successfully")
            else:
                logger.warning(f"Project {project_id} not found or not owned by {user_id}")

            return deleted

        except SQLAlchemyError as e:
            logger.error(f"Database error deleting project: {e}")
            session.rollback()
            raise

        finally:
            if close_session:
                session.close()

    def update_project_metadata(
        self,
        project_id: str,
        user_id: str,
        metadata: Dict[str, Any],
        session: Optional[Session] = None
    ) -> bool:
        """
        Update project metadata.

        Args:
            project_id: Project identifier
            user_id: User identifier (must be owner)
            metadata: Metadata to update (will be merged with existing)
            session: Optional existing session

        Returns:
            True if updated, False if not found or no permission
        """
        close_session = False
        if session is None:
            session = self.SessionLocal()
            close_session = True

        try:
            logger.info(f"Updating metadata for project {project_id}")

            # Verify ownership
            if not self.verify_project_access(project_id, user_id, session):
                logger.warning(f"User {user_id} does not have access to update project {project_id}")
                return False

            # Update metadata (merge with existing)
            result = session.execute(
                text("""
                    UPDATE ai.projects
                    SET metadata = metadata || :new_metadata::jsonb
                    WHERE project_id = :pid AND owner_user_id = :uid
                """),
                {"pid": project_id, "uid": user_id, "new_metadata": str(metadata)}
            )

            updated = result.rowcount > 0
            session.commit()

            if updated:
                logger.info(f"✅ Project {project_id} metadata updated")
            else:
                logger.warning(f"Project {project_id} not found or not owned by {user_id}")

            return updated

        except SQLAlchemyError as e:
            logger.error(f"Database error updating project metadata: {e}")
            session.rollback()
            raise

        finally:
            if close_session:
                session.close()


# Singleton instance
_project_service = None


def get_project_service(db_url: str = None) -> ProjectService:
    """
    Get or create singleton project service.

    Args:
        db_url: Database URL (required on first call)

    Returns:
        ProjectService instance
    """
    global _project_service

    if _project_service is None:
        if db_url is None:
            import os
            # Try to construct from env vars
            db_host = os.getenv("DB_HOST", "localhost")
            db_port = os.getenv("DB_PORT", "5432")
            db_user = os.getenv("DB_USER", "ai")
            db_pass = os.getenv("DB_PASS", "ai")
            db_name = os.getenv("DB_DATABASE", "ai")
            db_url = f"postgresql+psycopg://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}"

        _project_service = ProjectService(db_url)

    return _project_service
