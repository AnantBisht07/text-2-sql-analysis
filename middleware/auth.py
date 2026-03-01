"""
Authentication Middleware
Phase: 1.3 - Authentication Middleware
Purpose: Token validation with Redis caching and sliding expiration
"""

import os
import json
import hashlib
import logging
import jwt
from typing import Optional, Dict, Any
from datetime import datetime, timedelta

import redis
import requests
from fastapi import HTTPException, status

# Configure logging
logger = logging.getLogger(__name__)


class AuthenticationError(Exception):
    """Custom exception for authentication errors"""
    pass


class TokenCache:
    """Redis-based token cache with sliding expiration"""

    def __init__(self):
        """Initialize Redis connection"""
        redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self.cache_ttl = int(os.getenv("TOKEN_CACHE_TTL", "600"))  # Default: 10 minutes

        try:
            self.redis_client = redis.from_url(
                redis_url,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5
            )
            # Test connection
            self.redis_client.ping()
            logger.info(f"✅ Redis connected: {redis_url} (TTL: {self.cache_ttl}s)")
        except Exception as e:
            logger.error(f"❌ Redis connection failed: {e}")
            self.redis_client = None

    def _get_cache_key(self, token: str) -> str:
        """Generate cache key from token hash"""
        # Use SHA256 hash to avoid storing raw tokens as keys
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        return f"auth:token:{token_hash}"

    def get(self, token: str) -> Optional[Dict[str, Any]]:
        """
        Get cached user data with sliding expiration

        Args:
            token: Access token from OpenAnalyst

        Returns:
            User data dict if cached, None if cache miss or error
        """
        if not self.redis_client:
            return None

        try:
            cache_key = self._get_cache_key(token)
            cached_data = self.redis_client.get(cache_key)

            if cached_data:
                logger.debug(f"✅ Cache HIT for token {token[-8:]}")
                user_data = json.loads(cached_data)

                # 🔥 SLIDING EXPIRATION: Reset TTL on every access
                # This ensures active users don't get logged out
                self.redis_client.expire(cache_key, self.cache_ttl)
                logger.debug(f"⏱️  TTL reset to {self.cache_ttl}s (sliding expiration)")

                return user_data
            else:
                logger.debug(f"❌ Cache MISS for token {token[-8:]}")
                return None

        except Exception as e:
            logger.error(f"❌ Cache get error: {e}")
            return None

    def set(self, token: str, user_data: Dict[str, Any]) -> bool:
        """
        Cache user data with TTL

        Args:
            token: Access token from OpenAnalyst
            user_data: User data from OA Web API

        Returns:
            True if cached successfully, False otherwise
        """
        if not self.redis_client:
            return False

        try:
            cache_key = self._get_cache_key(token)
            serialized = json.dumps(user_data)

            # Set with expiration
            self.redis_client.setex(cache_key, self.cache_ttl, serialized)
            logger.debug(f"✅ Cached user data for token {token[-8:]} (TTL: {self.cache_ttl}s)")

            return True

        except Exception as e:
            logger.error(f"❌ Cache set error: {e}")
            return False

    def delete(self, token: str) -> bool:
        """
        Delete cached token (e.g., on logout)

        Args:
            token: Access token to invalidate

        Returns:
            True if deleted, False otherwise
        """
        if not self.redis_client:
            return False

        try:
            cache_key = self._get_cache_key(token)
            deleted = self.redis_client.delete(cache_key)
            logger.debug(f"🗑️  Deleted cache for token {token[-8:]}")
            return deleted > 0

        except Exception as e:
            logger.error(f"❌ Cache delete error: {e}")
            return False

    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        if not self.redis_client:
            return {"status": "disconnected"}

        try:
            info = self.redis_client.info("stats")
            keys = self.redis_client.keys("auth:token:*")

            return {
                "status": "connected",
                "total_keys": len(keys),
                "keyspace_hits": info.get("keyspace_hits", 0),
                "keyspace_misses": info.get("keyspace_misses", 0),
                "hit_rate": self._calculate_hit_rate(
                    info.get("keyspace_hits", 0),
                    info.get("keyspace_misses", 0)
                )
            }
        except Exception as e:
            logger.error(f"❌ Failed to get cache stats: {e}")
            return {"status": "error", "error": str(e)}

    @staticmethod
    def _calculate_hit_rate(hits: int, misses: int) -> float:
        """Calculate cache hit rate percentage"""
        total = hits + misses
        if total == 0:
            return 0.0
        return round((hits / total) * 100, 2)


# Global cache instance
_token_cache = None


def get_token_cache() -> TokenCache:
    """Get or create singleton token cache"""
    global _token_cache
    if _token_cache is None:
        _token_cache = TokenCache()
    return _token_cache


class OpenAnalystAuthValidator:
    """Validates tokens with OpenAnalyst Web API"""

    def __init__(self):
        """Initialize validator"""
        self.oa_web_url = os.getenv("OA_WEB_URL")

        if not self.oa_web_url:
            logger.warning("⚠️  OA_WEB_URL not set - token validation will fail")

        self.cache = get_token_cache()

    def validate_token(self, token: str) -> Dict[str, Any]:
        """
        Validate access token with caching

        Flow:
        1. Check Redis cache (with sliding expiration)
        2. If cache miss, validate with OA Web API
        3. Cache result and return

        Args:
            token: Access token from Authorization header

        Returns:
            User data dict with userId, email, accountType

        Raises:
            AuthenticationError: If token is invalid or validation fails
        """
        if not token:
            raise AuthenticationError("No token provided")

        # Step 1: Check cache (with sliding expiration)
        cached_user_data = self.cache.get(token)
        if cached_user_data:
            logger.info(f"✅ Token validated from cache: {cached_user_data.get('email')}")
            return cached_user_data

        # Step 2: Cache miss - validate with OA Web
        logger.info("🔍 Cache miss - validating with OA Web API")
        user_data = self._validate_with_oa_web(token)

        # Step 3: Cache result
        self.cache.set(token, user_data)

        logger.info(f"✅ Token validated with OA Web: {user_data.get('email')}")
        return user_data

    def _validate_with_oa_web(self, token: str) -> Dict[str, Any]:
        """
        Validate token by calling OA Web /api/v1/userAccount/me endpoint

        Args:
            token: Access token

        Returns:
            User data from OA Web

        Raises:
            AuthenticationError: If validation fails
        """
        if not self.oa_web_url:
            raise AuthenticationError("OA_WEB_URL not configured")

        endpoint = f"{self.oa_web_url}/api/v1/userAccount/me"

        try:
            logger.debug(f"🌐 Calling OA Web: {endpoint}")

            response = requests.get(
                endpoint,
                headers={
                    "Authorization": f"Bearer {token}",
                    "x-auth-source": "desktop"  # Required by OA Web
                },
                timeout=5  # 5 second timeout
            )

            # Check status code
            if response.status_code == 401:
                logger.warning("❌ Token validation failed: 401 Unauthorized")
                raise AuthenticationError("Invalid or expired token")

            if response.status_code == 403:
                logger.warning("❌ Token validation failed: 403 Forbidden")
                raise AuthenticationError("Access forbidden")

            if response.status_code != 200:
                logger.error(f"❌ OA Web returned {response.status_code}: {response.text}")
                raise AuthenticationError(f"Token validation failed: {response.status_code}")

            # Parse response
            user_data = response.json()

            # OA Web API doesn't return email in response, so decode JWT to get it
            if "email" not in user_data:
                try:
                    # Decode JWT without verification (we already validated with API)
                    decoded = jwt.decode(token, options={"verify_signature": False})
                    if "email" in decoded:
                        user_data["email"] = decoded["email"]
                        logger.debug(f"📧 Extracted email from JWT: {decoded['email']}")
                    else:
                        logger.warning("⚠️ No email in JWT token")
                        user_data["email"] = f"user-{user_data.get('userId', 'unknown')}@openanalyst.com"
                except Exception as e:
                    logger.warning(f"⚠️ Failed to decode JWT: {e}")
                    user_data["email"] = f"user-{user_data.get('userId', 'unknown')}@openanalyst.com"

            # Validate required fields
            if "userId" not in user_data:
                logger.error(f"❌ Missing required field in response: userId")
                raise AuthenticationError(f"Invalid response from OA Web: missing userId")

            return user_data

        except requests.Timeout:
            logger.error("❌ OA Web API timeout")
            raise AuthenticationError("Token validation timeout")

        except requests.RequestException as e:
            logger.error(f"❌ OA Web API error: {e}")
            raise AuthenticationError(f"Token validation failed: {str(e)}")

        except json.JSONDecodeError:
            logger.error("❌ Invalid JSON response from OA Web")
            raise AuthenticationError("Invalid response from authentication service")

    def invalidate_token(self, token: str) -> bool:
        """
        Invalidate cached token (e.g., on logout)

        Args:
            token: Access token to invalidate

        Returns:
            True if invalidated, False otherwise
        """
        return self.cache.delete(token)


# Global validator instance
_auth_validator = None


def get_auth_validator() -> OpenAnalystAuthValidator:
    """Get or create singleton auth validator"""
    global _auth_validator
    if _auth_validator is None:
        _auth_validator = OpenAnalystAuthValidator()
    return _auth_validator


def validate_token_cached(token: str) -> Dict[str, Any]:
    """
    Convenience function for token validation with caching

    This is the main entry point used by FastAPI endpoints.

    Args:
        token: Access token from Authorization header

    Returns:
        User data dict with userId, email, accountType

    Raises:
        HTTPException: If authentication fails
    """
    try:
        validator = get_auth_validator()
        return validator.validate_token(token)

    except AuthenticationError as e:
        logger.warning(f"❌ Authentication failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"}
        )

    except Exception as e:
        logger.error(f"❌ Unexpected authentication error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal authentication error"
        )


def extract_token_from_header(authorization_header: Optional[str]) -> str:
    """
    Extract token from Authorization header

    Args:
        authorization_header: Authorization header value (e.g., "Bearer <token>")

    Returns:
        Extracted token

    Raises:
        HTTPException: If header is missing or malformed
    """
    if not authorization_header:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Authorization header",
            headers={"WWW-Authenticate": "Bearer"}
        )

    parts = authorization_header.split()

    if len(parts) != 2:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Authorization header format (expected: Bearer <token>)",
            headers={"WWW-Authenticate": "Bearer"}
        )

    scheme, token = parts

    if scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication scheme (expected: Bearer)",
            headers={"WWW-Authenticate": "Bearer"}
        )

    return token


def get_cache_stats() -> Dict[str, Any]:
    """Get cache statistics for monitoring"""
    cache = get_token_cache()
    return cache.get_stats()
