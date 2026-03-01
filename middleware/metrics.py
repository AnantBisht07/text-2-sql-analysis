"""
Performance Monitoring & Metrics
Phase: 3.3 - Performance Monitoring
Purpose: Track and monitor application performance metrics
"""

import time
import os
import logging
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
from collections import defaultdict, deque

from fastapi import Request
import redis

logger = logging.getLogger(__name__)


class MetricsCollector:
    """
    Collects and aggregates performance metrics.

    Metrics tracked:
    - Request duration
    - Cache hit/miss rate
    - MCP call latency
    - Error rates
    - Active users/projects
    """

    def __init__(self, redis_url: str = None):
        """
        Initialize metrics collector.

        Args:
            redis_url: Optional Redis URL for distributed metrics
        """
        # In-memory metrics (for current instance)
        self.request_durations = deque(maxlen=1000)  # Last 1000 requests
        self.cache_hits = 0
        self.cache_misses = 0
        self.mcp_calls = deque(maxlen=100)  # Last 100 MCP calls
        self.errors_by_type = defaultdict(int)
        self.requests_by_endpoint = defaultdict(int)
        self.active_users = set()
        self.active_projects = set()

        # Start time for uptime calculation
        self.start_time = datetime.now()

        # Redis for distributed metrics (optional)
        self.redis_client = None
        if redis_url:
            try:
                self.redis_client = redis.from_url(redis_url, decode_responses=True)
                self.redis_client.ping()
                logger.info("✅ Metrics collector connected to Redis")
            except Exception as e:
                logger.warning(f"⚠️  Metrics collector Redis unavailable: {e}")

    def record_request(
        self,
        endpoint: str,
        duration_ms: float,
        status_code: int,
        user_id: str = None,
        project_id: str = None
    ):
        """
        Record HTTP request metrics.

        Args:
            endpoint: Request endpoint path
            duration_ms: Request duration in milliseconds
            status_code: HTTP status code
            user_id: Optional user ID
            project_id: Optional project ID
        """
        self.request_durations.append(duration_ms)
        self.requests_by_endpoint[endpoint] += 1

        if user_id:
            self.active_users.add(user_id)

        if project_id:
            self.active_projects.add(project_id)

        # Track errors
        if status_code >= 400:
            error_type = f"{status_code // 100}xx"
            self.errors_by_type[error_type] += 1

        # Store in Redis if available
        if self.redis_client:
            try:
                # Increment request counter
                date_key = datetime.now().strftime("%Y-%m-%d")
                self.redis_client.hincrby(f"metrics:requests:{date_key}", endpoint, 1)

                # Store duration sample
                self.redis_client.lpush(f"metrics:durations:{endpoint}", duration_ms)
                self.redis_client.ltrim(f"metrics:durations:{endpoint}", 0, 99)  # Keep last 100
                self.redis_client.expire(f"metrics:durations:{endpoint}", 86400)  # 24h TTL

            except Exception as e:
                logger.debug(f"Failed to store request metrics in Redis: {e}")

    def record_cache_hit(self, hit: bool):
        """
        Record cache operation result.

        Args:
            hit: True if cache hit, False if miss
        """
        if hit:
            self.cache_hits += 1
        else:
            self.cache_misses += 1

    def record_mcp_call(
        self,
        action: str,
        duration_ms: float,
        success: bool
    ):
        """
        Record MCP API call metrics.

        Args:
            action: MCP action name
            duration_ms: Call duration in milliseconds
            success: Whether call succeeded
        """
        self.mcp_calls.append({
            "action": action,
            "duration_ms": duration_ms,
            "success": success,
            "timestamp": datetime.now()
        })

        # Store in Redis if available
        if self.redis_client:
            try:
                date_key = datetime.now().strftime("%Y-%m-%d")
                self.redis_client.hincrby(f"metrics:mcp:{date_key}", action, 1)

                if success:
                    self.redis_client.lpush(f"metrics:mcp_durations:{action}", duration_ms)
                    self.redis_client.ltrim(f"metrics:mcp_durations:{action}", 0, 99)
                    self.redis_client.expire(f"metrics:mcp_durations:{action}", 86400)

            except Exception as e:
                logger.debug(f"Failed to store MCP metrics in Redis: {e}")

    def get_cache_hit_rate(self) -> float:
        """
        Calculate cache hit rate.

        Returns:
            Hit rate as percentage (0-100)
        """
        total = self.cache_hits + self.cache_misses
        if total == 0:
            return 0.0
        return round((self.cache_hits / total) * 100, 2)

    def get_average_duration(self) -> float:
        """
        Calculate average request duration.

        Returns:
            Average duration in milliseconds
        """
        if not self.request_durations:
            return 0.0
        return round(sum(self.request_durations) / len(self.request_durations), 2)

    def get_percentile_duration(self, percentile: int = 95) -> float:
        """
        Calculate percentile request duration.

        Args:
            percentile: Percentile to calculate (default: 95)

        Returns:
            Duration at percentile in milliseconds
        """
        if not self.request_durations:
            return 0.0

        sorted_durations = sorted(self.request_durations)
        index = int(len(sorted_durations) * (percentile / 100))
        return round(sorted_durations[index], 2)

    def get_error_rate(self) -> float:
        """
        Calculate error rate.

        Returns:
            Error rate as percentage (0-100)
        """
        total_requests = len(self.request_durations)
        if total_requests == 0:
            return 0.0

        total_errors = sum(self.errors_by_type.values())
        return round((total_errors / total_requests) * 100, 2)

    def get_mcp_stats(self) -> Dict[str, Any]:
        """
        Get MCP call statistics.

        Returns:
            Dict with MCP stats
        """
        if not self.mcp_calls:
            return {
                "total_calls": 0,
                "avg_duration_ms": 0,
                "success_rate": 0,
                "by_action": {}
            }

        total_calls = len(self.mcp_calls)
        successful_calls = sum(1 for call in self.mcp_calls if call["success"])
        avg_duration = sum(call["duration_ms"] for call in self.mcp_calls) / total_calls

        # Group by action
        by_action = defaultdict(lambda: {"count": 0, "success": 0, "total_duration": 0})
        for call in self.mcp_calls:
            action = call["action"]
            by_action[action]["count"] += 1
            if call["success"]:
                by_action[action]["success"] += 1
            by_action[action]["total_duration"] += call["duration_ms"]

        # Calculate averages per action
        action_stats = {}
        for action, stats in by_action.items():
            action_stats[action] = {
                "count": stats["count"],
                "success_rate": round((stats["success"] / stats["count"]) * 100, 2),
                "avg_duration_ms": round(stats["total_duration"] / stats["count"], 2)
            }

        return {
            "total_calls": total_calls,
            "avg_duration_ms": round(avg_duration, 2),
            "success_rate": round((successful_calls / total_calls) * 100, 2),
            "by_action": action_stats
        }

    def get_summary(self) -> Dict[str, Any]:
        """
        Get comprehensive metrics summary.

        Returns:
            Dict with all metrics
        """
        uptime = datetime.now() - self.start_time

        return {
            "uptime": {
                "seconds": int(uptime.total_seconds()),
                "started_at": self.start_time.isoformat()
            },
            "requests": {
                "total": len(self.request_durations),
                "avg_duration_ms": self.get_average_duration(),
                "p95_duration_ms": self.get_percentile_duration(95),
                "p99_duration_ms": self.get_percentile_duration(99),
                "by_endpoint": dict(self.requests_by_endpoint)
            },
            "cache": {
                "hits": self.cache_hits,
                "misses": self.cache_misses,
                "hit_rate": self.get_cache_hit_rate()
            },
            "errors": {
                "total": sum(self.errors_by_type.values()),
                "rate": self.get_error_rate(),
                "by_type": dict(self.errors_by_type)
            },
            "mcp": self.get_mcp_stats(),
            "active": {
                "users": len(self.active_users),
                "projects": len(self.active_projects)
            }
        }

    def reset(self):
        """Reset all metrics (for testing)"""
        self.request_durations.clear()
        self.cache_hits = 0
        self.cache_misses = 0
        self.mcp_calls.clear()
        self.errors_by_type.clear()
        self.requests_by_endpoint.clear()
        self.active_users.clear()
        self.active_projects.clear()
        self.start_time = datetime.now()


# Global metrics collector
_metrics_collector = None


def get_metrics_collector() -> MetricsCollector:
    """Get or create singleton metrics collector"""
    global _metrics_collector
    if _metrics_collector is None:
        redis_url = os.getenv("REDIS_URL")
        _metrics_collector = MetricsCollector(redis_url)
    return _metrics_collector


async def metrics_middleware(request: Request, call_next):
    """
    FastAPI middleware for performance monitoring.

    Tracks request duration and other metrics.

    Usage:
        app.middleware("http")(metrics_middleware)
    """
    start_time = time.time()

    # Process request
    response = await call_next(request)

    # Calculate duration
    duration_ms = (time.time() - start_time) * 1000

    # Extract user/project info if available
    user_id = getattr(request.state, "user_id", None)
    project_id = getattr(request.state, "project_id", None)

    # Record metrics
    collector = get_metrics_collector()
    collector.record_request(
        endpoint=request.url.path,
        duration_ms=duration_ms,
        status_code=response.status_code,
        user_id=user_id,
        project_id=project_id
    )

    # Add performance headers
    response.headers["X-Response-Time"] = f"{duration_ms:.2f}ms"

    return response


class MetricsContext:
    """Context manager for tracking operation duration"""

    def __init__(self, operation: str):
        self.operation = operation
        self.start_time = None
        self.duration_ms = None

    def __enter__(self):
        self.start_time = time.time()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.duration_ms = (time.time() - self.start_time) * 1000
        logger.debug(f"{self.operation} took {self.duration_ms:.2f}ms")


def track_cache_operation(hit: bool):
    """Helper to record cache operation"""
    collector = get_metrics_collector()
    collector.record_cache_hit(hit)


def track_mcp_call(action: str, duration_ms: float, success: bool):
    """Helper to record MCP call"""
    collector = get_metrics_collector()
    collector.record_mcp_call(action, duration_ms, success)
