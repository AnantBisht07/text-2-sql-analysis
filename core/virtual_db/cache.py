"""
Virtual Query Cache Manager

Provides caching for virtual query results to reduce MCP API calls.
Phase 3 Implementation.
"""

import time
import hashlib
import json
import logging
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """Represents a cached query result."""
    query: str
    result: str
    mcp_action: str
    mcp_params: Dict[str, Any]
    timestamp: float
    hit_count: int = 0
    last_access: float = field(default_factory=time.time)

    def is_expired(self, ttl_seconds: int) -> bool:
        """Check if cache entry has expired."""
        age = time.time() - self.timestamp
        return age > ttl_seconds

    def touch(self):
        """Update access time and increment hit count."""
        self.hit_count += 1
        self.last_access = time.time()


class VirtualQueryCache:
    """
    Simple in-memory cache for virtual query results.

    Features:
    - TTL (time-to-live) based expiration
    - LRU eviction when cache is full
    - Query normalization for better hit rates
    - Statistics tracking

    Phase 3 Implementation - can be extended to use Redis or other backends.
    """

    def __init__(self, max_size: int = 100, default_ttl: int = 300):
        """
        Initialize cache.

        Args:
            max_size: Maximum number of entries to cache
            default_ttl: Default time-to-live in seconds (default: 5 minutes)
        """
        self.max_size = max_size
        self.default_ttl = default_ttl
        self.cache: Dict[str, CacheEntry] = {}

        # Statistics
        self.hits = 0
        self.misses = 0
        self.evictions = 0

        logger.info(f"Initialized VirtualQueryCache (max_size={max_size}, ttl={default_ttl}s)")

    def _normalize_query(self, query: str) -> str:
        """
        Normalize SQL query for consistent cache keys.

        Args:
            query: SQL query string

        Returns:
            Normalized query (lowercase, extra whitespace removed)
        """
        # Convert to lowercase and normalize whitespace
        normalized = ' '.join(query.lower().split())
        return normalized

    def _generate_key(self, query: str) -> str:
        """
        Generate cache key from query.

        Args:
            query: SQL query string

        Returns:
            SHA256 hash of normalized query
        """
        normalized = self._normalize_query(query)
        return hashlib.sha256(normalized.encode()).hexdigest()

    def get(self, query: str, ttl: Optional[int] = None) -> Optional[str]:
        """
        Retrieve cached result if available and not expired.

        Args:
            query: SQL query string
            ttl: Optional TTL override (seconds)

        Returns:
            Cached result string or None if not found/expired
        """
        key = self._generate_key(query)
        entry = self.cache.get(key)

        if entry is None:
            self.misses += 1
            logger.debug(f"Cache MISS for query: {query[:50]}...")
            return None

        # Check expiration
        ttl_seconds = ttl if ttl is not None else self.default_ttl
        if entry.is_expired(ttl_seconds):
            # Remove expired entry
            del self.cache[key]
            self.misses += 1
            logger.debug(f"Cache EXPIRED for query: {query[:50]}...")
            return None

        # Cache hit
        entry.touch()
        self.hits += 1
        logger.info(f"Cache HIT for query: {query[:50]}... (hit_count={entry.hit_count})")
        return entry.result

    def put(
        self,
        query: str,
        result: str,
        mcp_action: str,
        mcp_params: Dict[str, Any],
        ttl: Optional[int] = None
    ):
        """
        Store query result in cache.

        Args:
            query: SQL query string
            result: Query result to cache
            mcp_action: MCP action name
            mcp_params: MCP parameters used
            ttl: Optional TTL override (seconds)
        """
        key = self._generate_key(query)

        # Evict if cache is full
        if len(self.cache) >= self.max_size and key not in self.cache:
            self._evict_lru()

        entry = CacheEntry(
            query=query,
            result=result,
            mcp_action=mcp_action,
            mcp_params=mcp_params,
            timestamp=time.time()
        )

        self.cache[key] = entry
        logger.info(f"Cached result for query: {query[:50]}... (cache_size={len(self.cache)})")

    def _evict_lru(self):
        """Evict least recently used entry."""
        if not self.cache:
            return

        # Find LRU entry
        lru_key = min(self.cache.keys(), key=lambda k: self.cache[k].last_access)
        del self.cache[lru_key]
        self.evictions += 1
        logger.debug(f"Evicted LRU entry (eviction_count={self.evictions})")

    def invalidate(self, query: Optional[str] = None):
        """
        Invalidate cache entries.

        Args:
            query: Specific query to invalidate, or None to clear all
        """
        if query is None:
            # Clear all
            count = len(self.cache)
            self.cache.clear()
            logger.info(f"Cleared all cache entries (cleared={count})")
        else:
            # Clear specific query
            key = self._generate_key(query)
            if key in self.cache:
                del self.cache[key]
                logger.info(f"Invalidated cache for query: {query[:50]}...")

    def invalidate_by_action(self, mcp_action: str):
        """
        Invalidate all cache entries for a specific MCP action.

        Args:
            mcp_action: MCP action name (e.g., 'GMAIL_FETCH_EMAILS')
        """
        keys_to_remove = [
            key for key, entry in self.cache.items()
            if entry.mcp_action == mcp_action
        ]

        for key in keys_to_remove:
            del self.cache[key]

        if keys_to_remove:
            logger.info(f"Invalidated {len(keys_to_remove)} cache entries for action: {mcp_action}")

    def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.

        Returns:
            Dictionary with cache metrics
        """
        total_requests = self.hits + self.misses
        hit_rate = (self.hits / total_requests * 100) if total_requests > 0 else 0

        return {
            "size": len(self.cache),
            "max_size": self.max_size,
            "hits": self.hits,
            "misses": self.misses,
            "hit_rate": f"{hit_rate:.1f}%",
            "evictions": self.evictions,
            "total_requests": total_requests
        }

    def get_entry_info(self, query: str) -> Optional[Dict[str, Any]]:
        """
        Get information about a cached entry.

        Args:
            query: SQL query string

        Returns:
            Entry metadata or None if not found
        """
        key = self._generate_key(query)
        entry = self.cache.get(key)

        if entry is None:
            return None

        age = time.time() - entry.timestamp
        ttl_remaining = self.default_ttl - age

        return {
            "query": entry.query[:100],
            "mcp_action": entry.mcp_action,
            "age_seconds": int(age),
            "ttl_remaining_seconds": int(max(0, ttl_remaining)),
            "hit_count": entry.hit_count,
            "last_access": datetime.fromtimestamp(entry.last_access).isoformat(),
            "is_expired": entry.is_expired(self.default_ttl)
        }


# Global cache instance (can be configured per application)
_global_cache: Optional[VirtualQueryCache] = None


def get_global_cache(
    max_size: int = 100,
    default_ttl: int = 300
) -> VirtualQueryCache:
    """
    Get or create global cache instance.

    Args:
        max_size: Maximum cache size
        default_ttl: Default TTL in seconds

    Returns:
        Global cache instance
    """
    global _global_cache
    if _global_cache is None:
        _global_cache = VirtualQueryCache(max_size=max_size, default_ttl=default_ttl)
    return _global_cache


def reset_global_cache():
    """Reset global cache instance."""
    global _global_cache
    _global_cache = None
