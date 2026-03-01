"""
Virtual SQL Tools - Query Router for Virtual and Real Databases

This module provides a drop-in replacement for agno's SQLTools that intelligently
routes queries to either the real PostgreSQL database or virtual tables via MCP.
"""

import logging
from typing import Optional

from agno.tools.sql import SQLTools
from agno.tools.toolkit import Toolkit

from core.virtual_db.parser import WhereClauseParser
from core.virtual_db.executor import VirtualQueryExecutor
from core.virtual_db.schema import VIRTUAL_REGISTRY
from tools.compose_io_toolkit import ComposeIOToolkit

logger = logging.getLogger(__name__)


class VirtualSQLTools(Toolkit):
    """
    Drop-in replacement for SQLTools that routes queries to virtual or real databases.

    This class:
    1. Detects if a query targets virtual tables or real database tables
    2. Routes virtual queries to VirtualQueryExecutor (MCP execution)
    3. Routes real queries to SQLTools (PostgreSQL execution)
    4. Provides the same interface as SQLTools for seamless integration
    """

    def __init__(
        self,
        db_url: str,
        compose_toolkit: Optional[ComposeIOToolkit] = None,
        access_token: Optional[str] = None,  # Phase 1.5: Add access_token parameter
        llm_generate_fn: Optional[callable] = None  # Phase 2.0: LLM for content summarization
    ):
        """
        Initialize virtual SQL tools.

        Args:
            db_url: PostgreSQL database URL for real queries
            compose_toolkit: ComposeIO toolkit for MCP execution (optional, created if not provided)
            access_token: OpenAnalyst access token for MCP auth (Phase 1.5)
            llm_generate_fn: Optional function to call LLM for content summarization (Phase 2.0)
        """
        super().__init__(name="virtual_sql_tools")

        # Real database tools
        # Phase 4.1: Add error handling for Doltgres schema introspection limitations
        try:
            self.real_db = SQLTools(db_url=db_url)
        except Exception as e:
            logger.warning(f"SQLTools initialization warning (Doltgres schema introspection): {e}")
            # Retry with simpler initialization
            try:
                self.real_db = SQLTools(db_url=db_url)
            except Exception as retry_error:
                logger.error(f"SQLTools initialization failed: {retry_error}")
                raise

        # Virtual database executor
        # Phase 1.5: Pass access_token to ComposeIOToolkit when creating
        if compose_toolkit is None:
            compose_toolkit = ComposeIOToolkit(access_token=access_token)
        self.virtual_exec = VirtualQueryExecutor(
            compose_toolkit,
            llm_generate_fn=llm_generate_fn  # Phase 2.0: Pass LLM function
        )

        # Parser for table extraction
        self.parser = WhereClauseParser()

        # Registry of virtual tables
        self.virtual_registry = VIRTUAL_REGISTRY

        # CRITICAL FIX: Register functions as callable for the agent
        # Without this, the agent can't see or call these methods!
        self.register(self.run_sql_query)

        # Copy over the already-registered functions from SQLTools
        # Don't re-register, just copy the Function objects
        try:
            for func_name, func in self.real_db.functions.items():
                if func_name != 'run_sql_query':  # We override this one
                    self.functions[func_name] = func
        except Exception as e:
            logger.warning(f"Error copying SQLTools functions: {e}")

        logger.info(f"VirtualSQLTools initialized with {len(self.virtual_registry)} virtual tables")
        logger.info(f"Registered functions: {list(self.functions.keys())}")

    def run_sql_query(self, query: str, **kwargs) -> str:
        """
        Execute SQL query on virtual or real database.

        This is the main entry point called by the SQL Agent.
        It detects if the query targets virtual tables and routes accordingly.

        Args:
            query: SQL query string
            **kwargs: Additional arguments passed to underlying tools

        Returns:
            Query results as formatted string

        Example:
            >>> tools = VirtualSQLTools(db_url)
            >>> # Virtual query
            >>> tools.run_sql_query("SELECT * FROM gmail_emails WHERE sender = 'bob@example.com' LIMIT 5")
            >>> # Real query
            >>> tools.run_sql_query("SELECT * FROM customers LIMIT 10")
        """
        try:
            # Extract table names from query
            tables = self.parser.extract_tables(query)

            if not tables:
                logger.warning("No tables found in query, passing to real DB")
                return self.real_db.run_sql_query(query)

            # Determine routing
            is_virtual = self._is_virtual_query(tables)
            is_real = self._is_real_query(tables)
            is_hybrid = is_virtual and is_real

            logger.info(f"Query routing - Tables: {tables}, Virtual: {is_virtual}, Real: {is_real}, Hybrid: {is_hybrid}")

            if is_hybrid:
                # Hybrid queries not supported in Phase 1
                return self._format_hybrid_error(tables)

            if is_virtual:
                # Route to virtual executor
                logger.info(f"Routing to virtual executor for tables: {tables}")
                return self.virtual_exec.execute(query)

            # Route to real database
            logger.info(f"Routing to real database for tables: {tables}")
            return self.real_db.run_sql_query(query)

        except Exception as e:
            logger.error(f"Error in run_sql_query: {e}", exc_info=True)
            return f"Error executing query: {str(e)}"

    def _is_virtual_query(self, tables: list[str]) -> bool:
        """
        Check if ALL tables in query are virtual tables.

        Args:
            tables: List of table names extracted from query

        Returns:
            True if all tables are virtual
        """
        if not tables:
            return False
        return all(table in self.virtual_registry for table in tables)

    def _is_real_query(self, tables: list[str]) -> bool:
        """
        Check if ANY tables in query are real database tables.

        Args:
            tables: List of table names extracted from query

        Returns:
            True if any table is NOT in virtual registry
        """
        if not tables:
            return True  # Default to real
        return any(table not in self.virtual_registry for table in tables)

    def _format_hybrid_error(self, tables: list[str]) -> str:
        """
        Format error message for hybrid queries (mix of virtual and real tables).

        Args:
            tables: List of table names from query

        Returns:
            Formatted error message
        """
        virtual_tables = [t for t in tables if t in self.virtual_registry]
        real_tables = [t for t in tables if t not in self.virtual_registry]

        return f"""Error: Hybrid queries not supported yet.

Your query mixes virtual and real tables:
- Virtual tables: {', '.join(virtual_tables)}
- Real tables: {', '.join(real_tables)}

Phase 1 does not support JOINs between virtual and real tables.

Try:
1. Query virtual and real tables separately
2. Manually combine results
3. Wait for Phase 4 implementation (multi-table support)
"""

    # Expose SQLTools methods for compatibility
    def __getattr__(self, name):
        """
        Delegate unknown methods to real SQLTools.

        This ensures compatibility with any SQLTools methods the agent might call.
        """
        return getattr(self.real_db, name)


# Convenience function for testing
def create_virtual_sql_tools(
    db_url: str,
    compose_toolkit: Optional[ComposeIOToolkit] = None,
    access_token: Optional[str] = None  # Phase 1.5
) -> VirtualSQLTools:
    """
    Factory function to create VirtualSQLTools instance.

    Args:
        db_url: PostgreSQL database URL
        compose_toolkit: Optional ComposeIO toolkit
        access_token: Optional OpenAnalyst access token (Phase 1.5)

    Returns:
        Configured VirtualSQLTools instance
    """
    return VirtualSQLTools(db_url, compose_toolkit, access_token)
