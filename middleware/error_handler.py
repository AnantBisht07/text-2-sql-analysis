"""
Global Error Handler
Phase: 3.2 - Error Handling & Logging
Purpose: Centralized error handling and structured logging
"""

import os
import sys
import traceback
import logging
from typing import Union, Dict, Any
from datetime import datetime

from fastapi import Request, HTTPException, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)


class ErrorResponse:
    """Standardized error response format"""

    @staticmethod
    def create(
        error_type: str,
        message: str,
        status_code: int,
        details: Dict[str, Any] = None,
        request_id: str = None
    ) -> Dict[str, Any]:
        """
        Create standardized error response.

        Args:
            error_type: Type of error (e.g., "authentication_error", "validation_error")
            message: Human-readable error message
            status_code: HTTP status code
            details: Additional error details
            request_id: Optional request ID for tracing

        Returns:
            Dict with standardized error response
        """
        response = {
            "error": {
                "type": error_type,
                "message": message,
                "status_code": status_code,
                "timestamp": datetime.now().isoformat()
            }
        }

        if details:
            response["error"]["details"] = details

        if request_id:
            response["error"]["request_id"] = request_id

        return response


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """
    Handle HTTPException with standardized error response.

    Args:
        request: FastAPI request object
        exc: HTTPException

    Returns:
        JSONResponse with error details
    """
    request_id = getattr(request.state, "request_id", None)

    # Map status codes to error types
    error_type_map = {
        400: "bad_request",
        401: "authentication_error",
        403: "authorization_error",
        404: "not_found",
        422: "validation_error",
        429: "rate_limit_exceeded",
        500: "internal_server_error",
        502: "bad_gateway",
        503: "service_unavailable",
    }

    error_type = error_type_map.get(exc.status_code, "error")

    # Log the error
    log_level = logging.WARNING if exc.status_code < 500 else logging.ERROR
    logger.log(
        log_level,
        f"{error_type}: {exc.detail} (status={exc.status_code}, path={request.url.path}, request_id={request_id})"
    )

    response = ErrorResponse.create(
        error_type=error_type,
        message=str(exc.detail),
        status_code=exc.status_code,
        request_id=request_id
    )

    # Add headers from exception if present
    headers = getattr(exc, "headers", None)

    return JSONResponse(
        status_code=exc.status_code,
        content=response,
        headers=headers
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """
    Handle RequestValidationError with detailed validation errors.

    Args:
        request: FastAPI request object
        exc: RequestValidationError

    Returns:
        JSONResponse with validation error details
    """
    request_id = getattr(request.state, "request_id", None)

    # Extract validation errors
    validation_errors = []
    for error in exc.errors():
        validation_errors.append({
            "field": " -> ".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"]
        })

    logger.warning(
        f"Validation error: {len(validation_errors)} errors (path={request.url.path}, request_id={request_id})"
    )

    response = ErrorResponse.create(
        error_type="validation_error",
        message="Request validation failed",
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        details={"validation_errors": validation_errors},
        request_id=request_id
    )

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=response
    )


async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    Handle all unhandled exceptions.

    Args:
        request: FastAPI request object
        exc: Exception

    Returns:
        JSONResponse with error details
    """
    request_id = getattr(request.state, "request_id", None)

    # Log full traceback for debugging
    logger.error(
        f"Unhandled exception: {str(exc)} (path={request.url.path}, request_id={request_id})",
        exc_info=True
    )

    # In production, don't expose internal error details
    debug_mode = os.getenv("AGNO_DEBUG", "false").lower() in ("true", "1", "yes")

    if debug_mode:
        details = {
            "exception_type": type(exc).__name__,
            "exception_message": str(exc),
            "traceback": traceback.format_exc()
        }
    else:
        details = None

    response = ErrorResponse.create(
        error_type="internal_server_error",
        message="An internal server error occurred. Please try again later.",
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        details=details,
        request_id=request_id
    )

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=response
    )


async def starlette_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """
    Handle Starlette HTTPException.

    Args:
        request: FastAPI request object
        exc: StarletteHTTPException

    Returns:
        JSONResponse with error details
    """
    # Convert to FastAPI HTTPException and handle
    fastapi_exc = HTTPException(status_code=exc.status_code, detail=exc.detail)
    return await http_exception_handler(request, fastapi_exc)


def setup_exception_handlers(app):
    """
    Register all exception handlers with FastAPI app.

    Usage:
        from middleware.error_handler import setup_exception_handlers
        setup_exception_handlers(app)

    Args:
        app: FastAPI application instance
    """
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(StarletteHTTPException, starlette_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, general_exception_handler)

    logger.info("✅ Exception handlers registered")


class StructuredLogger:
    """Structured logging helper for consistent log format"""

    @staticmethod
    def log_request(
        request: Request,
        user_id: str = None,
        project_id: str = None,
        duration_ms: float = None
    ):
        """Log HTTP request with structured data"""
        log_data = {
            "event": "http_request",
            "method": request.method,
            "path": request.url.path,
            "user_id": user_id,
            "project_id": project_id,
            "user_agent": request.headers.get("user-agent"),
            "request_id": getattr(request.state, "request_id", None)
        }

        if duration_ms:
            log_data["duration_ms"] = round(duration_ms, 2)

        logger.info(f"HTTP {request.method} {request.url.path}", extra=log_data)

    @staticmethod
    def log_authentication(user_id: str, email: str, success: bool, reason: str = None):
        """Log authentication attempt"""
        log_data = {
            "event": "authentication",
            "user_id": user_id,
            "email": email,
            "success": success
        }

        if reason:
            log_data["reason"] = reason

        if success:
            logger.info(f"Authentication successful: {email}", extra=log_data)
        else:
            logger.warning(f"Authentication failed: {email} - {reason}", extra=log_data)

    @staticmethod
    def log_mcp_call(
        action: str,
        user_id: str,
        success: bool,
        duration_ms: float = None,
        error: str = None
    ):
        """Log MCP API call"""
        log_data = {
            "event": "mcp_call",
            "action": action,
            "user_id": user_id,
            "success": success
        }

        if duration_ms:
            log_data["duration_ms"] = round(duration_ms, 2)

        if error:
            log_data["error"] = error

        if success:
            logger.info(f"MCP call: {action}", extra=log_data)
        else:
            logger.error(f"MCP call failed: {action} - {error}", extra=log_data)

    @staticmethod
    def log_database_query(
        query_type: str,
        duration_ms: float,
        success: bool,
        error: str = None
    ):
        """Log database query"""
        log_data = {
            "event": "database_query",
            "query_type": query_type,
            "duration_ms": round(duration_ms, 2),
            "success": success
        }

        if error:
            log_data["error"] = error

        if success:
            logger.debug(f"DB query: {query_type} ({duration_ms:.2f}ms)", extra=log_data)
        else:
            logger.error(f"DB query failed: {query_type} - {error}", extra=log_data)

    @staticmethod
    def log_cache_operation(
        operation: str,
        hit: bool,
        key: str = None
    ):
        """Log cache operation"""
        log_data = {
            "event": "cache_operation",
            "operation": operation,
            "hit": hit
        }

        if key:
            log_data["key"] = key

        logger.debug(f"Cache {operation}: {'HIT' if hit else 'MISS'}", extra=log_data)


# Singleton logger instance
structured_logger = StructuredLogger()
