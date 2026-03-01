"""
Text-2-SQL OpenAnalyst Application
Main application entry point with Phase 3 middleware
"""

import os
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Import Phase 3 middleware
from middleware.rate_limiter import rate_limit_middleware
from middleware.metrics import metrics_middleware
from middleware.error_handler import setup_exception_handlers

# Import API routers
from api.v1 import chat, projects, health

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(
    title="OpenAnalyst Text-2-SQL",
    description="Text-to-SQL agent with multi-tenant support, knowledge base, and MCP integrations",
    version="3.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("ALLOWED_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add Phase 3 Middleware (ORDER MATTERS!)
# 1. Metrics middleware tracks ALL requests (including rate-limited ones)
app.middleware("http")(metrics_middleware)

# 2. Rate limit middleware blocks excessive requests
app.middleware("http")(rate_limit_middleware)

# Setup global exception handlers
setup_exception_handlers(app)

# Include API routers
app.include_router(health.router, tags=["health"])
app.include_router(chat.router, tags=["chat"])
app.include_router(projects.router, tags=["projects"])

# Root endpoint
@app.get("/", tags=["root"])
async def root():
    """Root endpoint with API information"""
    return {
        "name": "OpenAnalyst Text-2-SQL",
        "version": "3.0.0",
        "description": "Text-to-SQL agent with multi-tenant support",
        "features": [
            "SQL Agent with Knowledge Base (RAG)",
            "Semantic Model for query generation",
            "Multi-tenant project isolation (RLS)",
            "Rate limiting (Phase 3)",
            "Performance metrics (Phase 3)",
            "Health monitoring (Phase 3)",
            "MCP integrations (Gmail, Slack, GA4)"
        ],
        "endpoints": {
            "docs": "/docs",
            "health": "/health",
            "chat": "/api/v1/chat",
            "projects": "/api/v1/projects",
            "metrics": "/health/metrics"
        },
        "agent_components": {
            "sql_agent": "Generates SQL queries from natural language",
            "knowledge_base": "PgVector-based RAG for query examples",
            "semantic_model": "E-commerce data model",
            "virtual_tables": "Query external data via MCP (Gmail, Slack)",
            "learning": "Saves validated queries for future reference"
        }
    }


@app.on_event("startup")
async def startup_event():
    """Application startup"""
    logger.info("=" * 80)
    logger.info("🚀 OpenAnalyst Text-2-SQL Starting")
    logger.info("=" * 80)
    logger.info(f"Environment: {os.getenv('AGNO_ENV', 'development')}")
    logger.info(f"Database: {os.getenv('DB_HOST', 'localhost')}:{os.getenv('DB_PORT', '5432')}")
    logger.info(f"Redis: {os.getenv('REDIS_HOST', 'localhost')}:{os.getenv('REDIS_PORT', '6379')}")
    logger.info(f"Rate Limiting: User={os.getenv('RATE_LIMIT_USER', '100')}/min, Project={os.getenv('RATE_LIMIT_PROJECT', '50')}/min")
    logger.info("=" * 80)
    logger.info("✅ Phase 3 Features Active:")
    logger.info("   - Rate Limiting ✅")
    logger.info("   - Performance Metrics ✅")
    logger.info("   - Error Handling ✅")
    logger.info("   - Health Checks ✅")
    logger.info("=" * 80)
    logger.info("🧠 SQL Agent Components:")
    logger.info("   - Knowledge Base (RAG) ✅")
    logger.info("   - Semantic Model ✅")
    logger.info("   - Virtual Tables (MCP) ✅")
    logger.info("   - Learning Pipeline ✅")
    logger.info("=" * 80)


@app.on_event("shutdown")
async def shutdown_event():
    """Application shutdown"""
    logger.info("👋 OpenAnalyst Text-2-SQL Shutting Down")


# For development: python main.py
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
