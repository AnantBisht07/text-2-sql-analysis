"""
Rate Limiting Middleware
Phase: 3.1 - Rate Limiting
Purpose: Redis-based rate limiting for user and project level controls
"""

import os
import time
import logging
from typing import Optional, Tuple
from datetime import datetime

import redis
from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


class RateLimitExceeded(Exception):
    """Custom exception for rate limit exceeded"""
    def __init__(self, limit_type: str, limit: int, window: int, retry_after: int):
        self.limit_type = limit_type
        self.limit = limit
        self.window = window
        self.retry_after = retry_after
        super().__init__(f"{limit_type} rate limit exceeded: {limit} requests per {window}s")


class RateLimiter:
    """
    Redis-based rate limiter with sliding window algorithm.

    Supports multiple rate limit types:
    - Per-user limits (global across all projects)
    - Per-project limits (specific to a project)
    - Per-endpoint limits (optional)
    """

    def __init__(
        self,
        redis_url: str = None,
        user_limit: int = 100,
        user_window: int = 60,
        project_limit: int = 50,
        project_window: int = 60
    ):
        """
        Initialize rate limiter.

        Args:
            redis_url: Redis connection URL
            user_limit: Max requests per user per window (default: 100)
            user_window: Time window in seconds for user limit (default: 60)
            project_limit: Max requests per project per window (default: 50)
            project_window: Time window in seconds for project limit (default: 60)
        """
        if redis_url is None:
            redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")

        self.user_limit = user_limit
        self.user_window = user_window
        self.project_limit = project_limit
        self.project_window = project_window

        try:
            self.redis_client = redis.from_url(
                redis_url,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5
            )
            self.redis_client.ping()
            logger.info(f"✅ Rate limiter initialized: user={user_limit}/{user_window}s, project={project_limit}/{project_window}s")
        except Exception as e:
            logger.error(f"❌ Redis connection failed for rate limiter: {e}")
            self.redis_client = None

    def _get_user_key(self, user_id: str) -> str:
        """Generate Redis key for user rate limit"""
        return f"rate_limit:user:{user_id}"

    def _get_project_key(self, project_id: str) -> str:
        """Generate Redis key for project rate limit"""
        return f"rate_limit:project:{project_id}"

    def _check_limit(
        self,
        key: str,
        limit: int,
        window: int
    ) -> Tuple[bool, int, int]:
        """
        Check if request is within rate limit using sliding window.

        Args:
            key: Redis key for this rate limit
            limit: Maximum requests allowed
            window: Time window in seconds

        Returns:
            Tuple of (allowed, current_count, retry_after_seconds)
        """
        if not self.redis_client:
            # If Redis unavailable, allow request (fail open)
            logger.warning("Rate limiter Redis unavailable - allowing request")
            return True, 0, 0

        try:
            now = time.time()
            window_start = now - window

            # Remove old entries outside the window
            self.redis_client.zremrangebyscore(key, 0, window_start)

            # Count requests in current window
            current_count = self.redis_client.zcard(key)

            if current_count >= limit:
                # Rate limit exceeded
                # Calculate retry_after based on oldest request in window
                oldest = self.redis_client.zrange(key, 0, 0, withscores=True)
                if oldest:
                    oldest_timestamp = oldest[0][1]
                    retry_after = int(window - (now - oldest_timestamp)) + 1
                else:
                    retry_after = window

                logger.warning(f"Rate limit exceeded: {key} ({current_count}/{limit})")
                return False, current_count, retry_after

            # Add current request
            self.redis_client.zadd(key, {str(now): now})

            # Set expiration on the key (cleanup)
            self.redis_client.expire(key, window + 10)

            return True, current_count + 1, 0

        except Exception as e:
            logger.error(f"Rate limit check error: {e}")
            # Fail open - allow request if Redis error
            return True, 0, 0

    def check_user_limit(self, user_id: str) -> Tuple[bool, int, int]:
        """
        Check user rate limit.

        Args:
            user_id: User identifier

        Returns:
            Tuple of (allowed, current_count, retry_after_seconds)
        """
        key = self._get_user_key(user_id)
        return self._check_limit(key, self.user_limit, self.user_window)

    def check_project_limit(self, project_id: str) -> Tuple[bool, int, int]:
        """
        Check project rate limit.

        Args:
            project_id: Project identifier

        Returns:
            Tuple of (allowed, current_count, retry_after_seconds)
        """
        key = self._get_project_key(project_id)
        return self._check_limit(key, self.project_limit, self.project_window)

    def check_limits(
        self,
        user_id: str,
        project_id: Optional[str] = None
    ) -> Tuple[bool, str, int]:
        """
        Check all applicable rate limits.

        Args:
            user_id: User identifier
            project_id: Optional project identifier

        Returns:
            Tuple of (allowed, limit_type, retry_after_seconds)

        Raises:
            RateLimitExceeded: If any rate limit is exceeded
        """
        # Check user limit first
        allowed, count, retry_after = self.check_user_limit(user_id)
        if not allowed:
            raise RateLimitExceeded("user", self.user_limit, self.user_window, retry_after)

        # Check project limit if project_id provided
        if project_id:
            allowed, count, retry_after = self.check_project_limit(project_id)
            if not allowed:
                raise RateLimitExceeded("project", self.project_limit, self.project_window, retry_after)

        return True, "none", 0

    def get_stats(self, user_id: str = None, project_id: str = None) -> dict:
        """
        Get rate limit statistics.

        Args:
            user_id: Optional user ID to get stats for
            project_id: Optional project ID to get stats for

        Returns:
            Dict with rate limit stats
        """
        if not self.redis_client:
            return {"status": "unavailable"}

        stats = {
            "status": "active",
            "limits": {
                "user": {"limit": self.user_limit, "window": self.user_window},
                "project": {"limit": self.project_limit, "window": self.project_window}
            }
        }

        try:
            if user_id:
                key = self._get_user_key(user_id)
                count = self.redis_client.zcard(key)
                stats["user"] = {
                    "user_id": user_id,
                    "current_count": count,
                    "remaining": max(0, self.user_limit - count)
                }

            if project_id:
                key = self._get_project_key(project_id)
                count = self.redis_client.zcard(key)
                stats["project"] = {
                    "project_id": project_id,
                    "current_count": count,
                    "remaining": max(0, self.project_limit - count)
                }

            return stats

        except Exception as e:
            logger.error(f"Error getting rate limit stats: {e}")
            return {"status": "error", "error": str(e)}

    def reset_limits(self, user_id: str = None, project_id: str = None) -> bool:
        """
        Reset rate limits (for testing or administrative purposes).

        Args:
            user_id: Optional user ID to reset
            project_id: Optional project ID to reset

        Returns:
            True if reset successful
        """
        if not self.redis_client:
            return False

        try:
            if user_id:
                key = self._get_user_key(user_id)
                self.redis_client.delete(key)
                logger.info(f"Reset rate limit for user: {user_id}")

            if project_id:
                key = self._get_project_key(project_id)
                self.redis_client.delete(key)
                logger.info(f"Reset rate limit for project: {project_id}")

            return True

        except Exception as e:
            logger.error(f"Error resetting rate limits: {e}")
            return False


# Global rate limiter instance
_rate_limiter = None


def get_rate_limiter() -> RateLimiter:
    """Get or create singleton rate limiter"""
    global _rate_limiter
    if _rate_limiter is None:
        user_limit = int(os.getenv("RATE_LIMIT_USER", "100"))
        project_limit = int(os.getenv("RATE_LIMIT_PROJECT", "50"))
        _rate_limiter = RateLimiter(
            user_limit=user_limit,
            project_limit=project_limit
        )
    return _rate_limiter


async def rate_limit_middleware(request: Request, call_next):
    """
    FastAPI middleware for rate limiting.

    Apply rate limits to all requests with authentication.

    Usage:
        app.middleware("http")(rate_limit_middleware)
    """
    # Skip rate limiting for health checks
    if request.url.path.startswith("/health") or request.url.path == "/":
        return await call_next(request)

    # Extract user_id and project_id if available
    # Note: These should be set by authentication middleware
    user_id = getattr(request.state, "user_id", None)
    project_id = getattr(request.state, "project_id", None)

    if user_id:
        try:
            rate_limiter = get_rate_limiter()
            rate_limiter.check_limits(user_id, project_id)

        except RateLimitExceeded as e:
            logger.warning(f"Rate limit exceeded: {e.limit_type} for user {user_id}")

            # Return 429 Too Many Requests with Retry-After header
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": "rate_limit_exceeded",
                    "message": str(e),
                    "limit_type": e.limit_type,
                    "limit": e.limit,
                    "window": e.window,
                    "retry_after": e.retry_after
                },
                headers={
                    "Retry-After": str(e.retry_after),
                    "X-RateLimit-Limit": str(e.limit),
                    "X-RateLimit-Window": str(e.window)
                }
            )

    # Continue with request
    response = await call_next(request)

    # Add rate limit headers to response
    if user_id:
        try:
            rate_limiter = get_rate_limiter()
            stats = rate_limiter.get_stats(user_id, project_id)

            if "user" in stats:
                response.headers["X-RateLimit-Limit-User"] = str(rate_limiter.user_limit)
                response.headers["X-RateLimit-Remaining-User"] = str(stats["user"]["remaining"])

            if "project" in stats:
                response.headers["X-RateLimit-Limit-Project"] = str(rate_limiter.project_limit)
                response.headers["X-RateLimit-Remaining-Project"] = str(stats["project"]["remaining"])

        except Exception as e:
            logger.error(f"Error adding rate limit headers: {e}")

    return response


def check_rate_limit(user_id: str, project_id: Optional[str] = None):
    """
    Dependency for manual rate limit checking in endpoints.

    Usage:
        @app.post("/api/v1/chat")
        async def chat(request: Request, _: None = Depends(check_rate_limit)):
            ...
    """
    try:
        rate_limiter = get_rate_limiter()
        rate_limiter.check_limits(user_id, project_id)
    except RateLimitExceeded as e:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(e),
            headers={"Retry-After": str(e.retry_after)}
        )
