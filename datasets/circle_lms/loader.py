"""
Circle LMS Dataset Loader
Syncs data from Circle.so API to PostgreSQL in the 'circle_lms' schema.
"""

import logging
import os
from pathlib import Path
from typing import Optional, Dict, List, Any
from datetime import datetime
import requests
from sqlalchemy import create_engine, text

from db.url import get_db_url

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

SCHEMA_NAME = "circle_lms"


class CircleLMSLoader:
    """Loader for Circle.so LMS data."""

    def __init__(self, api_token: str = None, community_url: str = None, db_url: str = None):
        """
        Initialize Circle LMS Loader.

        Args:
            api_token: Circle API token (or from CIRCLE_API_TOKEN env)
            community_url: Circle community URL (or from CIRCLE_COMMUNITY_URL env)
            db_url: Database URL (or from DATABASE_URL env)
        """
        self.api_token = api_token or os.getenv("CIRCLE_API_TOKEN")
        self.community_url = community_url or os.getenv("CIRCLE_COMMUNITY_URL")
        self.db_url = db_url or get_db_url()

        if not self.api_token:
            raise ValueError("CIRCLE_API_TOKEN is required")
        if not self.community_url:
            raise ValueError("CIRCLE_COMMUNITY_URL is required")

        # Extract community ID from URL
        self.community_id = self._extract_community_id()

        # Circle API base URL
        self.api_base_url = "https://app.circle.so/api/admin/v2"

        # Headers for API requests
        self.headers = {
            "Authorization": f"Token {self.api_token}",
            "Content-Type": "application/json"
        }

        self.engine = create_engine(self.db_url)

    def _extract_community_id(self) -> str:
        """Extract community ID from URL."""
        # Community URL format: https://community-name.circle.so
        # or https://app.circle.so/c/community-id
        if "app.circle.so/c/" in self.community_url:
            return self.community_url.split("/c/")[-1].strip("/")
        else:
            # Use API to get community ID
            return self.community_url.replace("https://", "").replace("http://", "").split(".")[0]

    def _make_request(self, endpoint: str, params: Dict = None) -> Dict:
        """Make authenticated request to Circle API."""
        url = f"{self.api_base_url}/{endpoint}"
        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"API request failed for {endpoint}: {e}")
            return {}

    def _paginate_request(self, endpoint: str, params: Dict = None) -> List[Dict]:
        """Paginate through Circle API results (Admin v2 format)."""
        params = params or {}
        params["per_page"] = 100
        params["page"] = 1

        all_results = []
        while True:
            response = self._make_request(endpoint, params)
            if not response:
                break
            
            # Admin API v2 returns: {"page": 1, "per_page": 100, "has_next_page": true, "records": [...]}
            if isinstance(response, dict):
                records = response.get("records", [])
                if not records:
                    break
                all_results.extend(records)
                
                # Check if there are more pages
                if not response.get("has_next_page", False):
                    break
            elif isinstance(response, list):
                # Some endpoints might return list directly
                all_results.extend(response)
                if len(response) < params["per_page"]:
                    break
            else:
                break

            params["page"] += 1

        return all_results

    def get_schema_sql(self) -> str:
        """Get the schema SQL content."""
        schema_path = Path(__file__).parent / "create_schema.sql"
        return schema_path.read_text()

    def create_schema(self) -> bool:
        """Create the circle_lms schema and tables."""
        try:
            schema_sql = self.get_schema_sql()
            statements = schema_sql.split(';')

            successful = 0
            for stmt in statements:
                stmt = stmt.strip()
                if stmt and not stmt.startswith('--'):
                    with self.engine.connect() as conn:
                        try:
                            conn.execute(text(stmt))
                            conn.commit()
                            successful += 1
                        except Exception as e:
                            conn.rollback()
                            if 'already exists' not in str(e).lower():
                                pass

            logger.info(f"✓ Schema '{SCHEMA_NAME}' ready ({successful} statements)")
            return True
        except Exception as e:
            logger.error(f"Failed to create schema: {e}")
            return False

    def drop_schema(self) -> bool:
        """Drop the circle_lms schema and all its contents."""
        try:
            with self.engine.connect() as conn:
                conn.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMA_NAME} CASCADE"))
                conn.commit()
                logger.info(f"✓ Schema '{SCHEMA_NAME}' dropped")
                return True
        except Exception as e:
            logger.error(f"Failed to drop schema: {e}")
            return False

    def fetch_members(self) -> List[Dict]:
        """Fetch all community members from Circle API."""
        logger.info("Fetching members from Circle API...")
        members = self._paginate_request(f"community_members")
        logger.info(f"✓ Fetched {len(members)} members")
        return members

    def fetch_spaces(self) -> List[Dict]:
        """Fetch all spaces from Circle API."""
        logger.info("Fetching spaces from Circle API...")
        spaces = self._paginate_request("spaces")
        logger.info(f"✓ Fetched {len(spaces)} spaces")
        return spaces

    def fetch_posts(self, space_id: str = None) -> List[Dict]:
        """Fetch posts from Circle API."""
        logger.info("Fetching posts from Circle API...")
        params = {}
        if space_id:
            params["space_id"] = space_id
        posts = self._paginate_request("posts", params)
        logger.info(f"✓ Fetched {len(posts)} posts")
        return posts

    def fetch_events(self, space_id: str = None) -> List[Dict]:
        """Fetch events from Circle API."""
        logger.info("Fetching events from Circle API...")
        params = {}
        if space_id:
            params["space_id"] = space_id
        events = self._paginate_request("events", params)
        logger.info(f"✓ Fetched {len(events)} events")
        return events

    def insert_members(self, members: List[Dict]) -> int:
        """Insert members into the database."""
        if not members:
            return 0

        inserted = 0
        skipped = 0

        for member in members:
            with self.engine.connect() as conn:
                try:
                    conn.execute(text("""
                        INSERT INTO circle_lms.members
                        (id, email, name, headline, bio, profile_picture_url, joined_at,
                         last_seen_at, status, total_posts, total_comments, reputation_score,
                         community_role, tags, location, timezone)
                        VALUES (:id, :email, :name, :headline, :bio, :profile_picture_url,
                                :joined_at, :last_seen_at, :status, :total_posts, :total_comments,
                                :reputation_score, :community_role, :tags, :location, :timezone)
                        ON CONFLICT (id) DO UPDATE SET
                            name = EXCLUDED.name,
                            headline = EXCLUDED.headline,
                            last_seen_at = EXCLUDED.last_seen_at,
                            status = EXCLUDED.status,
                            total_posts = EXCLUDED.total_posts,
                            total_comments = EXCLUDED.total_comments,
                            reputation_score = EXCLUDED.reputation_score,
                            updated_at = CURRENT_TIMESTAMP
                    """), {
                        "id": str(member.get("id")),
                        "email": member.get("email"),
                        "name": member.get("name"),
                        "headline": member.get("headline"),
                        "bio": member.get("bio"),
                        "profile_picture_url": member.get("profile_picture_url"),
                        "joined_at": member.get("created_at"),
                        "last_seen_at": member.get("last_seen_at"),
                        "status": member.get("status", "active"),
                        "total_posts": member.get("posts_count", 0),
                        "total_comments": member.get("comments_count", 0),
                        "reputation_score": member.get("reputation_points", 0),
                        "community_role": member.get("community_role", "member"),
                        "tags": member.get("tags", []),
                        "location": member.get("location"),
                        "timezone": member.get("timezone")
                    })
                    conn.commit()
                    inserted += 1
                except Exception as e:
                    conn.rollback()
                    skipped += 1
                    if skipped <= 3:
                        logger.warning(f"Skipped member {member.get('id')}: {e}")

        if skipped > 3:
            logger.warning(f"... and {skipped - 3} more members skipped")

        logger.info(f"✓ Inserted {inserted} members ({skipped} skipped)")
        return inserted

    def insert_spaces(self, spaces: List[Dict]) -> int:
        """Insert spaces into the database."""
        if not spaces:
            return 0

        inserted = 0
        skipped = 0

        for space in spaces:
            with self.engine.connect() as conn:
                try:
                    conn.execute(text("""
                        INSERT INTO circle_lms.spaces
                        (id, name, slug, description, space_type, is_private,
                         member_count, post_count, created_at)
                        VALUES (:id, :name, :slug, :description, :space_type, :is_private,
                                :member_count, :post_count, :created_at)
                        ON CONFLICT (id) DO UPDATE SET
                            name = EXCLUDED.name,
                            description = EXCLUDED.description,
                            member_count = EXCLUDED.member_count,
                            post_count = EXCLUDED.post_count,
                            updated_at = CURRENT_TIMESTAMP
                    """), {
                        "id": str(space.get("id")),
                        "name": space.get("name"),
                        "slug": space.get("slug"),
                        "description": space.get("description"),
                        "space_type": space.get("space_type", "discussion"),
                        "is_private": space.get("is_private", False),
                        "member_count": space.get("members_count", 0),
                        "post_count": space.get("posts_count", 0),
                        "created_at": space.get("created_at")
                    })
                    conn.commit()
                    inserted += 1
                except Exception as e:
                    conn.rollback()
                    skipped += 1
                    if skipped <= 3:
                        logger.warning(f"Skipped space {space.get('id')}: {e}")

        if skipped > 3:
            logger.warning(f"... and {skipped - 3} more spaces skipped")

        logger.info(f"✓ Inserted {inserted} spaces ({skipped} skipped)")
        return inserted

    def insert_posts(self, posts: List[Dict]) -> int:
        """Insert posts into the database."""
        if not posts:
            return 0

        inserted = 0
        skipped = 0

        for post in posts:
            with self.engine.connect() as conn:
                try:
                    conn.execute(text("""
                        INSERT INTO circle_lms.posts
                        (id, space_id, author_id, title, body, post_type, is_pinned,
                         likes_count, comments_count, views_count, tags, created_at)
                        VALUES (:id, :space_id, :author_id, :title, :body, :post_type, :is_pinned,
                                :likes_count, :comments_count, :views_count, :tags, :created_at)
                        ON CONFLICT (id) DO UPDATE SET
                            title = EXCLUDED.title,
                            body = EXCLUDED.body,
                            likes_count = EXCLUDED.likes_count,
                            comments_count = EXCLUDED.comments_count,
                            views_count = EXCLUDED.views_count,
                            updated_at = CURRENT_TIMESTAMP
                    """), {
                        "id": str(post.get("id")),
                        "space_id": str(post.get("space_id")),
                        "author_id": str(post.get("user_id")),
                        "title": post.get("name"),
                        "body": post.get("body"),
                        "post_type": post.get("post_type", "discussion"),
                        "is_pinned": post.get("is_pinned", False),
                        "likes_count": post.get("likes_count", 0),
                        "comments_count": post.get("comments_count", 0),
                        "views_count": post.get("views_count", 0),
                        "tags": post.get("tags", []),
                        "created_at": post.get("created_at")
                    })
                    conn.commit()
                    inserted += 1
                except Exception as e:
                    conn.rollback()
                    skipped += 1
                    if skipped <= 3:
                        logger.warning(f"Skipped post {post.get('id')}: {e}")

        if skipped > 3:
            logger.warning(f"... and {skipped - 3} more posts skipped")

        logger.info(f"✓ Inserted {inserted} posts ({skipped} skipped)")
        return inserted

    def insert_events(self, events: List[Dict]) -> int:
        """Insert events into the database."""
        if not events:
            return 0

        inserted = 0
        skipped = 0

        for event in events:
            with self.engine.connect() as conn:
                try:
                    conn.execute(text("""
                        INSERT INTO circle_lms.events
                        (id, space_id, organizer_id, name, description, event_type,
                         start_time, end_time, timezone, location, max_attendees,
                         rsvp_count, status, created_at)
                        VALUES (:id, :space_id, :organizer_id, :name, :description, :event_type,
                                :start_time, :end_time, :timezone, :location, :max_attendees,
                                :rsvp_count, :status, :created_at)
                        ON CONFLICT (id) DO UPDATE SET
                            name = EXCLUDED.name,
                            description = EXCLUDED.description,
                            rsvp_count = EXCLUDED.rsvp_count,
                            status = EXCLUDED.status,
                            updated_at = CURRENT_TIMESTAMP
                    """), {
                        "id": str(event.get("id")),
                        "space_id": str(event.get("space_id")),
                        "organizer_id": str(event.get("user_id")),
                        "name": event.get("name"),
                        "description": event.get("description"),
                        "event_type": event.get("event_type", "webinar"),
                        "start_time": event.get("start_at"),
                        "end_time": event.get("end_at"),
                        "timezone": event.get("timezone"),
                        "location": event.get("location"),
                        "max_attendees": event.get("max_participants"),
                        "rsvp_count": event.get("rsvps_count", 0),
                        "status": event.get("status", "upcoming"),
                        "created_at": event.get("created_at")
                    })
                    conn.commit()
                    inserted += 1
                except Exception as e:
                    conn.rollback()
                    skipped += 1
                    if skipped <= 3:
                        logger.warning(f"Skipped event {event.get('id')}: {e}")

        if skipped > 3:
            logger.warning(f"... and {skipped - 3} more events skipped")

        logger.info(f"✓ Inserted {inserted} events ({skipped} skipped)")
        return inserted

    def sync_all(self) -> Dict[str, int]:
        """
        Sync all data from Circle API to PostgreSQL.

        Returns:
            Dictionary with counts of synced records per entity
        """
        logger.info("=== Starting Circle LMS Data Sync ===\n")

        # Create schema if needed
        self.create_schema()

        counts = {}

        # Sync members first (referenced by other tables)
        members = self.fetch_members()
        counts["members"] = self.insert_members(members)

        # Sync spaces
        spaces = self.fetch_spaces()
        counts["spaces"] = self.insert_spaces(spaces)

        # Sync posts
        posts = self.fetch_posts()
        counts["posts"] = self.insert_posts(posts)

        # Sync events
        events = self.fetch_events()
        counts["events"] = self.insert_events(events)

        # Refresh analytics views
        try:
            with self.engine.connect() as conn:
                conn.execute(text("SELECT circle_lms.refresh_analytics_views()"))
                conn.commit()
                logger.info("✓ Analytics views refreshed")
        except Exception as e:
            logger.warning(f"Failed to refresh analytics views: {e}")

        logger.info(f"\n=== Sync Complete ===")
        logger.info(f"Total synced: {sum(counts.values())} records")

        return counts

    def get_table_counts(self) -> Dict[str, int]:
        """Get row counts for all tables in circle_lms schema."""
        counts = {}

        tables = [
            "members", "spaces", "courses", "lessons", "enrollments",
            "lesson_progress", "posts", "comments", "events", "event_rsvps"
        ]

        with self.engine.connect() as conn:
            for table in tables:
                try:
                    result = conn.execute(text(f"SELECT COUNT(*) FROM {SCHEMA_NAME}.{table}"))
                    counts[table] = result.scalar()
                except Exception:
                    counts[table] = 0

        return counts


def create_schema(db_url: str = None) -> bool:
    """Create the circle_lms schema and tables."""
    loader = CircleLMSLoader(
        api_token=os.getenv("CIRCLE_API_TOKEN", "dummy"),
        community_url=os.getenv("CIRCLE_COMMUNITY_URL", "https://dummy.circle.so"),
        db_url=db_url
    )
    return loader.create_schema()


def drop_schema(db_url: str = None) -> bool:
    """Drop the circle_lms schema."""
    loader = CircleLMSLoader(
        api_token=os.getenv("CIRCLE_API_TOKEN", "dummy"),
        community_url=os.getenv("CIRCLE_COMMUNITY_URL", "https://dummy.circle.so"),
        db_url=db_url
    )
    return loader.drop_schema()


def sync_data(api_token: str = None, community_url: str = None, db_url: str = None) -> Dict[str, int]:
    """Sync Circle data to PostgreSQL."""
    loader = CircleLMSLoader(
        api_token=api_token,
        community_url=community_url,
        db_url=db_url
    )
    return loader.sync_all()


if __name__ == "__main__":
    # Test sync
    loader = CircleLMSLoader()
    counts = loader.sync_all()
    print(f"\nFinal counts: {loader.get_table_counts()}")
