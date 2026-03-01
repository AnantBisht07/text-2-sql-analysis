"""
Health Check Endpoints
Phase: 3.4 - Health Checks & Monitoring
Purpose: Monitor system health and component availability
"""

import os
import time
import logging
import requests
from typing import Dict, Any, Optional
from datetime import datetime

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import text

from middleware.auth import get_auth_validator, get_token_cache
from middleware.rate_limiter import get_rate_limiter
from middleware.metrics import get_metrics_collector
from db.session import get_db

logger = logging.getLogger(__name__)

# Create router
router = APIRouter(prefix="/health", tags=["health"])


# ============================================================================
# Response Models
# ============================================================================

class HealthStatus(BaseModel):
    """Health check status response"""
    status: str = Field(description="Status: healthy, degraded, or unhealthy")
    timestamp: str = Field(description="ISO timestamp of health check")
    checks: Dict[str, Any] = Field(description="Individual component checks")

    class Config:
        schema_extra = {
            "example": {
                "status": "healthy",
                "timestamp": "2026-01-27T10:00:00Z",
                "checks": {
                    "service": "healthy",
                    "database": "healthy",
                    "cache": "healthy"
                }
            }
        }


class ComponentHealth(BaseModel):
    """Individual component health"""
    status: str
    message: str
    latency_ms: Optional[float] = None
    details: Optional[Dict[str, Any]] = None


# ============================================================================
# Health Check Functions
# ============================================================================

def check_service_health() -> ComponentHealth:
    """
    Check basic service health.

    Returns:
        ComponentHealth with service status
    """
    try:
        return ComponentHealth(
            status="healthy",
            message="Service is running",
            details={
                "version": os.getenv("APP_VERSION", "unknown"),
                "environment": os.getenv("AGNO_ENV", "development")
            }
        )
    except Exception as e:
        logger.error(f"Service health check failed: {e}")
        return ComponentHealth(
            status="unhealthy",
            message=f"Service error: {str(e)}"
        )


def check_database_health() -> ComponentHealth:
    """
    Check database connectivity and RLS.

    Returns:
        ComponentHealth with database status
    """
    start_time = time.time()

    session = None
    try:
        # Test database connection
        session = next(get_db())
        # Simple query to verify connectivity
        result = session.execute(text("SELECT 1 as health_check"))
        row = result.fetchone()

        if row and row[0] == 1:
            latency_ms = (time.time() - start_time) * 1000

            # Check if RLS policies exist
            rls_check = session.execute(text("""
                SELECT COUNT(*)
                FROM pg_policies
                WHERE schemaname = 'ai'
                AND policyname LIKE 'tenant_%'
            """))
            rls_count = rls_check.fetchone()[0]

            return ComponentHealth(
                status="healthy",
                message="Database connection successful",
                latency_ms=round(latency_ms, 2),
                details={
                    "rls_policies": rls_count,
                    "rls_enabled": rls_count > 0
                }
            )
        else:
            return ComponentHealth(
                status="unhealthy",
                message="Database query returned unexpected result"
            )

    except Exception as e:
        # If error is about autocommit in transaction, database is still functional
        # This can happen with psycopg3 when HybridDBClient has open connections
        error_msg = str(e)
        if "can't change 'autocommit' now" in error_msg or "connection in transaction status" in error_msg:
            # This is expected during normal operations - log as debug, not error
            logger.debug(f"Database health check: Connection in transaction (expected): {e}")
            return ComponentHealth(
                status="healthy",
                message="Database connection active (in transaction)",
                details={
                    "note": "HybridDBClient active connection detected"
                }
            )

        # Only log as error for actual database failures
        logger.error(f"Database health check failed: {e}")
        return ComponentHealth(
            status="unhealthy",
            message=f"Database error: {str(e)}"
        )
    finally:
        if session:
            try:
                session.close()
            except:
                pass  # Ignore close errors


def check_cache_health() -> ComponentHealth:
    """
    Check Redis cache availability.

    Returns:
        ComponentHealth with Redis status
    """
    start_time = time.time()

    try:
        # Check token cache
        token_cache = get_token_cache()
        cache_stats = token_cache.get_stats()

        latency_ms = (time.time() - start_time) * 1000

        return ComponentHealth(
            status="healthy",
            message="Cache is available",
            latency_ms=round(latency_ms, 2),
            details={
                "size": cache_stats.get("size", 0),
                "hits": cache_stats.get("hits", 0),
                "misses": cache_stats.get("misses", 0),
                "hit_rate": cache_stats.get("hit_rate", 0.0)
            }
        )

    except Exception as e:
        logger.error(f"Cache health check failed: {e}")
        return ComponentHealth(
            status="degraded",
            message=f"Cache unavailable (system continues with degraded performance): {str(e)}"
        )


def check_rate_limiter_health() -> ComponentHealth:
    """
    Check rate limiter (Redis) availability.

    Returns:
        ComponentHealth with rate limiter status
    """
    start_time = time.time()

    try:
        rate_limiter = get_rate_limiter()

        if rate_limiter.redis_client is None:
            return ComponentHealth(
                status="degraded",
                message="Rate limiter Redis unavailable (fail-open mode active)"
            )

        # Test Redis connection
        rate_limiter.redis_client.ping()

        latency_ms = (time.time() - start_time) * 1000

        return ComponentHealth(
            status="healthy",
            message="Rate limiter is operational",
            latency_ms=round(latency_ms, 2),
            details={
                "user_limit": rate_limiter.user_limit,
                "user_window": rate_limiter.user_window,
                "project_limit": rate_limiter.project_limit,
                "project_window": rate_limiter.project_window
            }
        )

    except Exception as e:
        logger.error(f"Rate limiter health check failed: {e}")
        return ComponentHealth(
            status="degraded",
            message=f"Rate limiter error (fail-open mode active): {str(e)}"
        )


def check_metrics_health() -> ComponentHealth:
    """
    Check metrics collector availability.

    Returns:
        ComponentHealth with metrics status
    """
    start_time = time.time()

    try:
        metrics = get_metrics_collector()
        summary = metrics.get_summary()

        latency_ms = (time.time() - start_time) * 1000

        return ComponentHealth(
            status="healthy",
            message="Metrics collector is operational",
            latency_ms=round(latency_ms, 2),
            details={
                "uptime_seconds": summary["uptime"]["seconds"],
                "total_requests": summary["requests"]["total"],
                "error_rate": summary["errors"]["rate"]
            }
        )

    except Exception as e:
        logger.error(f"Metrics health check failed: {e}")
        return ComponentHealth(
            status="degraded",
            message=f"Metrics collector error: {str(e)}"
        )


def check_auth_health() -> ComponentHealth:
    """
    Check authentication system health.

    Returns:
        ComponentHealth with auth status
    """
    start_time = time.time()

    try:
        # Check if OA Web URL is configured
        oa_web_url = os.getenv("OA_WEB_URL")

        if not oa_web_url:
            return ComponentHealth(
                status="unhealthy",
                message="OA_WEB_URL not configured"
            )

        # Get auth validator (checks cache connectivity)
        validator = get_auth_validator()

        latency_ms = (time.time() - start_time) * 1000

        return ComponentHealth(
            status="healthy",
            message="Authentication system is operational",
            latency_ms=round(latency_ms, 2),
            details={
                "oa_web_url": oa_web_url,
                "cache_enabled": True
            }
        )

    except Exception as e:
        logger.error(f"Auth health check failed: {e}")
        return ComponentHealth(
            status="unhealthy",
            message=f"Authentication error: {str(e)}"
        )


def check_mcp_health() -> ComponentHealth:
    """
    Check MCP server connectivity.

    Returns:
        ComponentHealth with MCP status
    """
    start_time = time.time()

    try:
        # Check if MCP Server URL is configured (ComposeIO Gateway)
        compose_url = os.getenv("MCP_SERVER_URL")

        if not compose_url:
            return ComponentHealth(
                status="degraded",
                message="MCP_SERVER_URL not configured"
            )

        # Test actual connectivity to ComposeIO Gateway
        try:
            # Try to reach the MCP server (timeout 5 seconds)
            response = requests.get(
                compose_url,
                timeout=5,
                headers={"User-Agent": "OpenAnalyst-HealthCheck"}
            )
            latency_ms = (time.time() - start_time) * 1000

            # Any response (even 404 or 401) means the server is reachable
            return ComponentHealth(
                status="healthy",
                message="MCP Gateway is reachable",
                latency_ms=round(latency_ms, 2),
                details={
                    "gateway_url": compose_url,
                    "status_code": response.status_code,
                    "reachable": True
                }
            )
        except requests.exceptions.Timeout:
            latency_ms = (time.time() - start_time) * 1000
            return ComponentHealth(
                status="degraded",
                message="MCP Gateway timeout (>5s)",
                latency_ms=round(latency_ms, 2),
                details={
                    "gateway_url": compose_url,
                    "error": "Connection timeout"
                }
            )
        except requests.exceptions.ConnectionError:
            latency_ms = (time.time() - start_time) * 1000
            return ComponentHealth(
                status="degraded",
                message="Cannot connect to MCP Gateway",
                latency_ms=round(latency_ms, 2),
                details={
                    "gateway_url": compose_url,
                    "error": "Connection refused or unreachable"
                }
            )
        except Exception as conn_error:
            latency_ms = (time.time() - start_time) * 1000
            return ComponentHealth(
                status="degraded",
                message=f"MCP Gateway connection error: {str(conn_error)}",
                latency_ms=round(latency_ms, 2),
                details={
                    "gateway_url": compose_url,
                    "error": str(conn_error)
                }
            )

    except Exception as e:
        logger.error(f"MCP health check failed: {e}")
        return ComponentHealth(
            status="degraded",
            message=f"MCP configuration error: {str(e)}"
        )


def determine_overall_status(checks: Dict[str, ComponentHealth]) -> str:
    """
    Determine overall system status from component checks.

    Args:
        checks: Dictionary of component health checks

    Returns:
        Overall status: healthy, degraded, or unhealthy
    """
    statuses = [check.status for check in checks.values()]

    if "unhealthy" in statuses:
        return "unhealthy"
    elif "degraded" in statuses:
        return "degraded"
    else:
        return "healthy"


# ============================================================================
# Health Check Endpoints
# ============================================================================

@router.get("", response_model=HealthStatus)
async def health_check():
    """
    Overall system health check.

    Checks all critical components and returns comprehensive status.

    Returns:
        HealthStatus with all component statuses
    """
    checks = {
        "service": check_service_health(),
        "database": check_database_health(),
        "cache": check_cache_health(),
        "rate_limiter": check_rate_limiter_health(),
        "metrics": check_metrics_health(),
        "auth": check_auth_health(),
        "mcp": check_mcp_health()
    }

    overall_status = determine_overall_status(checks)

    # Convert ComponentHealth to dict
    checks_dict = {
        name: {
            "status": check.status,
            "message": check.message,
            "latency_ms": check.latency_ms,
            "details": check.details
        }
        for name, check in checks.items()
    }

    # Determine HTTP status code
    status_code = status.HTTP_200_OK
    if overall_status == "unhealthy":
        status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    elif overall_status == "degraded":
        status_code = status.HTTP_200_OK  # Return 200 but indicate degraded

    response = HealthStatus(
        status=overall_status,
        timestamp=datetime.now().isoformat(),
        checks=checks_dict
    )

    return JSONResponse(
        status_code=status_code,
        content=response.dict()
    )


@router.get("/service")
async def health_service():
    """
    Basic service liveness check.

    Returns:
        Service health status
    """
    check = check_service_health()

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "component": "service",
            "status": check.status,
            "message": check.message,
            "timestamp": datetime.now().isoformat(),
            "details": check.details
        }
    )


@router.get("/db")
async def health_database():
    """
    Database connectivity and RLS check.

    Returns:
        Database health status
    """
    check = check_database_health()

    status_code = status.HTTP_200_OK if check.status == "healthy" else status.HTTP_503_SERVICE_UNAVAILABLE

    return JSONResponse(
        status_code=status_code,
        content={
            "component": "database",
            "status": check.status,
            "message": check.message,
            "latency_ms": check.latency_ms,
            "timestamp": datetime.now().isoformat(),
            "details": check.details
        }
    )


@router.get("/cache")
async def health_cache():
    """
    Redis cache availability check.

    Returns:
        Cache health status
    """
    check = check_cache_health()

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "component": "cache",
            "status": check.status,
            "message": check.message,
            "latency_ms": check.latency_ms,
            "timestamp": datetime.now().isoformat(),
            "details": check.details
        }
    )


@router.get("/rate-limiter")
async def health_rate_limiter():
    """
    Rate limiter availability check.

    Returns:
        Rate limiter health status
    """
    check = check_rate_limiter_health()

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "component": "rate_limiter",
            "status": check.status,
            "message": check.message,
            "latency_ms": check.latency_ms,
            "timestamp": datetime.now().isoformat(),
            "details": check.details
        }
    )


@router.get("/auth")
async def health_auth():
    """
    Authentication system health check.

    Returns:
        Auth health status
    """
    check = check_auth_health()

    status_code = status.HTTP_200_OK if check.status == "healthy" else status.HTTP_503_SERVICE_UNAVAILABLE

    return JSONResponse(
        status_code=status_code,
        content={
            "component": "auth",
            "status": check.status,
            "message": check.message,
            "latency_ms": check.latency_ms,
            "timestamp": datetime.now().isoformat(),
            "details": check.details
        }
    )


@router.get("/mcp")
async def health_mcp():
    """
    MCP server connectivity check.

    Returns:
        MCP health status
    """
    check = check_mcp_health()

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "component": "mcp",
            "status": check.status,
            "message": check.message,
            "latency_ms": check.latency_ms,
            "timestamp": datetime.now().isoformat(),
            "details": check.details
        }
    )


@router.get("/metrics")
async def health_metrics():
    """
    Get comprehensive system metrics.

    Returns performance metrics and health statistics.

    Returns:
        Metrics summary
    """
    try:
        metrics = get_metrics_collector()
        summary = metrics.get_summary()

        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "status": "healthy",
                "timestamp": datetime.now().isoformat(),
                "metrics": summary
            }
        )

    except Exception as e:
        logger.error(f"Error getting metrics: {e}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "status": "error",
                "message": f"Failed to get metrics: {str(e)}",
                "timestamp": datetime.now().isoformat()
            }
        )
