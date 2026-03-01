"""
Circle LMS Toolkit - On-Demand Data Fetching

MCP-style toolkit that fetches Circle.so data on-demand via API.
NO bulk sync to Postgres - data is fetched when needed.

This is a lightweight alternative to the full loader that:
- Fetches only requested data
- Always returns fresh data from Circle API
- No database storage required
- Efficient for targeted queries

Usage:
    toolkit = CircleLMSToolkit(
        api_token="your_token",
        community_url="https://your-community.circle.so"
    )

    # Agent will call these tools on-demand:
    - get_members_list(status='active', limit=10)
    - get_member_by_id(member_id='123')
    - count_members(status='active')
    - get_spaces_list(space_type='course', limit=10)
    - get_posts_list(space_id='xyz', limit=20)
    - search_posts(query='python', limit=10)
    - get_events_list(status='upcoming', limit=10)
    - get_courses_list(limit=10)
    - get_member_enrollments(member_id='123')
"""

import os
import json
import requests
from typing import Optional, Dict, List, Any
from agno.tools import Toolkit
from agno.utils.log import logger


class CircleLMSToolkit(Toolkit):
    """On-demand Circle.so LMS data fetching toolkit."""

    def __init__(
        self,
        api_token: str = None,
        community_url: str = None,
    ):
        """
        Initialize Circle LMS Toolkit.

        Args:
            api_token: Circle API token (or from CIRCLE_API_TOKEN env)
            community_url: Circle community URL (or from CIRCLE_COMMUNITY_URL env)
        """
        super().__init__(name="circle_lms_toolkit")

        self.api_token = api_token or os.getenv("CIRCLE_API_TOKEN")
        self.community_url = community_url or os.getenv("CIRCLE_COMMUNITY_URL")

        if not self.api_token:
            raise ValueError("CIRCLE_API_TOKEN is required")
        if not self.community_url:
            raise ValueError("CIRCLE_COMMUNITY_URL is required")

        # Circle API base URL
        self.api_base_url = "https://app.circle.so/api/admin/v2"

        # Headers for API requests
        self.headers = {
            "Authorization": f"Token {self.api_token}",
            "Content-Type": "application/json"
        }

        # Register all toolkit methods
        self.register(self.get_members_list)
        self.register(self.get_member_by_id)
        self.register(self.count_members)
        self.register(self.get_spaces_list)
        self.register(self.get_space_by_id)
        self.register(self.count_spaces)
        self.register(self.get_posts_list)
        self.register(self.search_posts)
        self.register(self.get_post_by_id)
        self.register(self.count_posts)
        self.register(self.get_events_list)
        self.register(self.get_event_by_id)
        self.register(self.count_events)
        self.register(self.get_comments_for_post)

    def _make_request(self, endpoint: str, params: Dict = None) -> Dict:
        """Make authenticated request to Circle API."""
        url = f"{self.api_base_url}/{endpoint}"
        try:
            response = requests.get(url, headers=self.headers, params=params, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Circle API request failed for {endpoint}: {e}")
            return {"error": str(e)}

    def _paginate_limited(self, endpoint: str, params: Dict = None, max_records: int = 100) -> List[Dict]:
        """
        Paginate through Circle API but limit results to max_records.
        For on-demand fetching, we don't want to load everything.
        """
        params = params or {}
        params["per_page"] = min(100, max_records)
        params["page"] = 1

        all_results = []
        while len(all_results) < max_records:
            response = self._make_request(endpoint, params)
            if not response or "error" in response:
                break

            records = response.get("records", [])
            if not records:
                break

            # Add records but don't exceed max_records
            remaining = max_records - len(all_results)
            all_results.extend(records[:remaining])

            # Stop if no more pages or we hit the limit
            if not response.get("has_next_page", False) or len(all_results) >= max_records:
                break

            params["page"] += 1

        return all_results

    # ========================================================================
    # MEMBERS TOOLS
    # ========================================================================

    def get_members_list(self, status: str = None, limit: int = 10) -> str:
        """
        Fetch a list of community members from Circle.so.

        Args:
            status: Filter by status ('active', 'inactive'). Default: all statuses
            limit: Maximum number of members to return (default: 10, max: 100)

        Returns:
            JSON string with list of members including id, name, email, status, posts_count, joined_at

        Example:
            get_members_list(status='active', limit=5)
        """
        try:
            limit = min(int(limit), 100)  # Cap at 100
            logger.info(f"Fetching {limit} members (status={status or 'all'})...")

            members = self._paginate_limited("community_members", max_records=limit)

            # Filter by status if specified
            if status:
                members = [m for m in members if m.get("status", "").lower() == status.lower()]

            # Simplify response - only include key fields
            simplified = []
            for m in members[:limit]:
                simplified.append({
                    "id": str(m.get("id")),
                    "name": m.get("name"),
                    "email": m.get("email"),
                    "headline": m.get("headline"),
                    "status": m.get("status", "active"),
                    "posts_count": m.get("posts_count", 0),
                    "comments_count": m.get("comments_count", 0),
                    "reputation_points": m.get("reputation_points", 0),
                    "joined_at": m.get("created_at"),
                    "community_role": m.get("community_role", "member")
                })

            return json.dumps({
                "count": len(simplified),
                "members": simplified
            }, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)})

    def get_member_by_id(self, member_id: str) -> str:
        """
        Fetch a specific member by their ID.

        Args:
            member_id: The Circle member ID

        Returns:
            JSON string with detailed member information
        """
        try:
            logger.info(f"Fetching member {member_id}...")
            response = self._make_request(f"community_members/{member_id}")

            if "error" in response:
                return json.dumps({"error": f"Member not found: {member_id}"})

            return json.dumps(response, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)})

    def count_members(self, status: str = None) -> str:
        """
        Count total members in the community.

        Args:
            status: Filter by status ('active', 'inactive'). Default: all

        Returns:
            JSON string with count
        """
        try:
            # Fetch first page to get total count
            params = {"per_page": 1, "page": 1}
            response = self._make_request("community_members", params)

            if "error" in response:
                return json.dumps({"error": "Failed to fetch member count"})

            # Circle API may return total_count in metadata
            # If not, we need to estimate from pagination
            total = response.get("total_count")
            if not total:
                # Estimate: fetch small sample and extrapolate
                params["per_page"] = 100
                sample = self._make_request("community_members", params)
                records = sample.get("records", [])
                has_next = sample.get("has_next_page", False)

                if not has_next:
                    total = len(records)
                else:
                    # Rough estimate: multiply by number of pages
                    total = f"~{len(records) * 10}+ (pagination-based estimate)"

            return json.dumps({
                "total_members": total,
                "status_filter": status or "all"
            }, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)})

    # ========================================================================
    # SPACES TOOLS
    # ========================================================================

    def get_spaces_list(self, space_type: str = None, limit: int = 10) -> str:
        """
        Fetch a list of spaces (communities/groups/courses).

        Args:
            space_type: Filter by type ('course', 'discussion', 'chat'). Default: all
            limit: Maximum number to return (default: 10, max: 100)

        Returns:
            JSON string with list of spaces
        """
        try:
            limit = min(int(limit), 100)
            logger.info(f"Fetching {limit} spaces...")

            spaces = self._paginate_limited("spaces", max_records=limit)

            # Filter by type if specified
            if space_type:
                spaces = [s for s in spaces if s.get("space_type", "").lower() == space_type.lower()]

            # Simplify
            simplified = []
            for s in spaces[:limit]:
                simplified.append({
                    "id": str(s.get("id")),
                    "name": s.get("name"),
                    "slug": s.get("slug"),
                    "space_type": s.get("space_type", "discussion"),
                    "is_private": s.get("is_private", False),
                    "members_count": s.get("members_count", 0),
                    "posts_count": s.get("posts_count", 0),
                    "created_at": s.get("created_at")
                })

            return json.dumps({
                "count": len(simplified),
                "spaces": simplified
            }, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)})

    def get_space_by_id(self, space_id: str) -> str:
        """
        Fetch a specific space by ID.

        Args:
            space_id: The Circle space ID

        Returns:
            JSON string with space details
        """
        try:
            logger.info(f"Fetching space {space_id}...")
            response = self._make_request(f"spaces/{space_id}")

            if "error" in response:
                return json.dumps({"error": f"Space not found: {space_id}"})

            return json.dumps(response, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)})

    def count_spaces(self, space_type: str = None) -> str:
        """
        Count total spaces.

        Args:
            space_type: Filter by type ('course', 'discussion'). Default: all

        Returns:
            JSON string with count
        """
        try:
            params = {"per_page": 100}
            response = self._make_request("spaces", params)

            if "error" in response:
                return json.dumps({"error": "Failed to fetch space count"})

            records = response.get("records", [])

            # Filter by type if needed
            if space_type:
                records = [s for s in records if s.get("space_type", "").lower() == space_type.lower()]

            return json.dumps({
                "total_spaces": len(records),
                "space_type_filter": space_type or "all"
            }, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)})

    # ========================================================================
    # POSTS TOOLS
    # ========================================================================

    def get_posts_list(self, space_id: str = None, limit: int = 10) -> str:
        """
        Fetch posts from Circle community.

        Args:
            space_id: Filter by space ID (optional)
            limit: Maximum number to return (default: 10, max: 100)

        Returns:
            JSON string with list of posts
        """
        try:
            limit = min(int(limit), 100)
            logger.info(f"Fetching {limit} posts...")

            params = {}
            if space_id:
                params["space_id"] = space_id

            posts = self._paginate_limited("posts", params=params, max_records=limit)

            # Simplify
            simplified = []
            for p in posts[:limit]:
                simplified.append({
                    "id": str(p.get("id")),
                    "title": p.get("name"),
                    "body_preview": (p.get("body") or "")[:200],
                    "space_id": str(p.get("space_id")),
                    "author_id": str(p.get("user_id")),
                    "post_type": p.get("post_type", "discussion"),
                    "likes_count": p.get("likes_count", 0),
                    "comments_count": p.get("comments_count", 0),
                    "views_count": p.get("views_count", 0),
                    "is_pinned": p.get("is_pinned", False),
                    "created_at": p.get("created_at")
                })

            return json.dumps({
                "count": len(simplified),
                "posts": simplified
            }, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)})

    def search_posts(self, query: str, limit: int = 10) -> str:
        """
        Search posts by keyword.

        Args:
            query: Search keyword
            limit: Maximum results (default: 10, max: 100)

        Returns:
            JSON string with matching posts
        """
        try:
            limit = min(int(limit), 100)
            logger.info(f"Searching posts for '{query}'...")

            # Fetch posts and filter locally (Circle API may have search endpoint)
            # For now, fetch and filter client-side
            posts = self._paginate_limited("posts", max_records=100)

            # Simple text search in title and body
            query_lower = query.lower()
            matching = []
            for p in posts:
                title = (p.get("name") or "").lower()
                body = (p.get("body") or "").lower()
                if query_lower in title or query_lower in body:
                    matching.append({
                        "id": str(p.get("id")),
                        "title": p.get("name"),
                        "body_preview": (p.get("body") or "")[:200],
                        "relevance": "title_match" if query_lower in title else "body_match",
                        "created_at": p.get("created_at")
                    })
                    if len(matching) >= limit:
                        break

            return json.dumps({
                "query": query,
                "count": len(matching),
                "posts": matching
            }, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)})

    def get_post_by_id(self, post_id: str) -> str:
        """
        Fetch a specific post by ID.

        Args:
            post_id: The Circle post ID

        Returns:
            JSON string with post details
        """
        try:
            logger.info(f"Fetching post {post_id}...")
            response = self._make_request(f"posts/{post_id}")

            if "error" in response:
                return json.dumps({"error": f"Post not found: {post_id}"})

            return json.dumps(response, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)})

    def count_posts(self, space_id: str = None) -> str:
        """
        Count total posts.

        Args:
            space_id: Filter by space (optional)

        Returns:
            JSON string with count
        """
        try:
            params = {"per_page": 100}
            if space_id:
                params["space_id"] = space_id

            response = self._make_request("posts", params)

            if "error" in response:
                return json.dumps({"error": "Failed to fetch post count"})

            records = response.get("records", [])

            return json.dumps({
                "total_posts": len(records),
                "space_filter": space_id or "all"
            }, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)})

    # ========================================================================
    # EVENTS TOOLS
    # ========================================================================

    def get_events_list(self, status: str = None, limit: int = 10) -> str:
        """
        Fetch events (webinars, workshops, etc).

        Args:
            status: Filter by status ('upcoming', 'past', 'ongoing'). Default: all
            limit: Maximum number to return (default: 10, max: 100)

        Returns:
            JSON string with list of events
        """
        try:
            limit = min(int(limit), 100)
            logger.info(f"Fetching {limit} events...")

            events = self._paginate_limited("events", max_records=limit)

            # Filter by status if specified
            if status:
                events = [e for e in events if e.get("status", "").lower() == status.lower()]

            # Simplify
            simplified = []
            for e in events[:limit]:
                simplified.append({
                    "id": str(e.get("id")),
                    "name": e.get("name"),
                    "description": (e.get("description") or "")[:200],
                    "event_type": e.get("event_type", "webinar"),
                    "start_at": e.get("start_at"),
                    "end_at": e.get("end_at"),
                    "timezone": e.get("timezone"),
                    "status": e.get("status", "upcoming"),
                    "rsvps_count": e.get("rsvps_count", 0),
                    "max_participants": e.get("max_participants"),
                    "organizer_id": str(e.get("user_id")),
                    "created_at": e.get("created_at")
                })

            return json.dumps({
                "count": len(simplified),
                "events": simplified
            }, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)})

    def get_event_by_id(self, event_id: str) -> str:
        """
        Fetch a specific event by ID.

        Args:
            event_id: The Circle event ID

        Returns:
            JSON string with event details
        """
        try:
            logger.info(f"Fetching event {event_id}...")
            response = self._make_request(f"events/{event_id}")

            if "error" in response:
                return json.dumps({"error": f"Event not found: {event_id}"})

            return json.dumps(response, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)})

    def count_events(self, status: str = None) -> str:
        """
        Count total events.

        Args:
            status: Filter by status ('upcoming', 'past'). Default: all

        Returns:
            JSON string with count
        """
        try:
            params = {"per_page": 100}
            response = self._make_request("events", params)

            if "error" in response:
                return json.dumps({"error": "Failed to fetch event count"})

            records = response.get("records", [])

            # Filter by status if needed
            if status:
                records = [e for e in records if e.get("status", "").lower() == status.lower()]

            return json.dumps({
                "total_events": len(records),
                "status_filter": status or "all"
            }, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)})

    # ========================================================================
    # COMMENTS TOOLS
    # ========================================================================

    def get_comments_for_post(self, post_id: str, limit: int = 10) -> str:
        """
        Fetch comments for a specific post.

        Args:
            post_id: The Circle post ID
            limit: Maximum comments to return (default: 10, max: 100)

        Returns:
            JSON string with list of comments
        """
        try:
            limit = min(int(limit), 100)
            logger.info(f"Fetching {limit} comments for post {post_id}...")

            # Circle API endpoint for comments
            endpoint = f"posts/{post_id}/comments"
            comments = self._paginate_limited(endpoint, max_records=limit)

            # Simplify
            simplified = []
            for c in comments[:limit]:
                simplified.append({
                    "id": str(c.get("id")),
                    "body": c.get("body"),
                    "author_id": str(c.get("user_id")),
                    "likes_count": c.get("likes_count", 0),
                    "created_at": c.get("created_at")
                })

            return json.dumps({
                "post_id": post_id,
                "count": len(simplified),
                "comments": simplified
            }, indent=2)

        except Exception as e:
            return json.dumps({"error": str(e)})


# Convenience function to create toolkit instance
def create_circle_lms_toolkit(api_token: str = None, community_url: str = None) -> CircleLMSToolkit:
    """Create a Circle LMS Toolkit instance."""
    return CircleLMSToolkit(api_token=api_token, community_url=community_url)
