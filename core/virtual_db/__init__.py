"""
Virtual Database Layer

This package provides a translation layer that allows SQL queries on virtual tables
to be executed via MCP tools, without storing external data locally.

Key Components:
- VirtualSQLTools: Query router that detects virtual vs real tables
- VirtualQueryExecutor: Translates SQL to MCP parameters and executes
- WhereClauseParser: Extracts WHERE conditions from SQL queries
- ResultFormatter: Formats MCP JSON results as SQL-like tables
- Schema: Virtual table definitions and column mappings

Usage:
    from core.virtual_db import VirtualSQLTools
    from tools.compose_io_toolkit import ComposeIOToolkit
    from db.url import get_db_url

    # Create tools
    compose_toolkit = ComposeIOToolkit()
    virtual_tools = VirtualSQLTools(get_db_url(), compose_toolkit)

    # Use in SQL Agent
    agent = Agent(
        tools=[virtual_tools, ...],
        ...
    )
"""

from core.virtual_db.virtual_sql_tools import VirtualSQLTools, create_virtual_sql_tools
from core.virtual_db.executor import VirtualQueryExecutor, UnsupportedQueryError
from core.virtual_db.parser import WhereClauseParser, parse_where
from core.virtual_db.formatter import ResultFormatter, format_as_sql_result
from core.virtual_db.cache import VirtualQueryCache, get_global_cache, reset_global_cache
from core.virtual_db.schema import (
    VirtualTable,
    Column,
    VIRTUAL_REGISTRY,
    GMAIL_EMAILS,
    SLACK_MESSAGES,
    get_schema_markdown
)

__all__ = [
    # Main components
    'VirtualSQLTools',
    'VirtualQueryExecutor',
    'WhereClauseParser',
    'ResultFormatter',
    'VirtualQueryCache',

    # Schema
    'VirtualTable',
    'Column',
    'VIRTUAL_REGISTRY',
    'GMAIL_EMAILS',
    'SLACK_MESSAGES',
    'get_schema_markdown',

    # Convenience functions
    'create_virtual_sql_tools',
    'parse_where',
    'format_as_sql_result',
    'get_global_cache',
    'reset_global_cache',

    # Exceptions
    'UnsupportedQueryError',
]
