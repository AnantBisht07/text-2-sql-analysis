"""
Virtual Query Executor

This module translates SQL queries on virtual tables into MCP tool executions.
It parses SQL, maps conditions to MCP parameters, executes via ComposeIO,
and formats results back to SQL format.

Phase 3 Enhancements:
- Knowledge base integration for learning query patterns
- Result caching to reduce API calls
- Performance tracking
"""

import json
import logging
import re
import time
from typing import Dict, Any, Optional, List

from core.virtual_db.parser import WhereClauseParser
from core.virtual_db.formatter import ResultFormatter
from core.virtual_db.schema import VIRTUAL_REGISTRY, VirtualTable
from core.virtual_db.cache import VirtualQueryCache, get_global_cache
from core.virtual_db.query_engine import VirtualQueryEngine
from tools.compose_io_toolkit import ComposeIOToolkit

logger = logging.getLogger(__name__)


class UnsupportedQueryError(Exception):
    """Raised when a virtual query uses unsupported SQL features."""
    pass


class VirtualQueryExecutor:
    """
    Execute SQL queries on virtual tables via MCP tools.

    This class:
    1. Parses SQL queries to extract conditions and limits
    2. Maps SQL column names to MCP parameters using arg_mapping
    3. Executes MCP tools via ComposeIOToolkit
    4. Formats results to look like SQL query results

    Phase 3 Enhancements:
    5. Searches KB for similar queries before execution
    6. Caches results to reduce API calls
    7. Saves successful queries to KB for learning
    """

    def __init__(
        self,
        compose_toolkit: ComposeIOToolkit,
        enable_cache: bool = True,
        enable_kb: bool = False,
        kb_manager=None,
        llm_generate_fn: Optional[callable] = None  # Phase 2.0: LLM for content summarization
    ):
        """
        Initialize virtual query executor.

        Args:
            compose_toolkit: ComposeIO toolkit for MCP execution
            enable_cache: Enable result caching (default: True)
            enable_kb: Enable knowledge base integration (default: False)
            kb_manager: Optional IntegrationKBManager instance
            llm_generate_fn: Optional function to call LLM for content summarization (Phase 2.0)
        """
        self.toolkit = compose_toolkit
        self.parser = WhereClauseParser()
        self.formatter = ResultFormatter()

        # Industry-standard query engine (DuckDB-based) with hierarchical summarization
        # Phase 2.0: Pass LLM function for content summarization
        self.query_engine = VirtualQueryEngine(
            compose_toolkit,
            llm_generate_fn=llm_generate_fn,
            enable_hierarchical_summary=True
        )

        # Phase 3: Caching
        self.enable_cache = enable_cache
        self.cache = get_global_cache() if enable_cache else None

        # Phase 3: KB Integration
        self.enable_kb = enable_kb
        self.kb_manager = kb_manager

    def execute(self, query: str, use_case: Optional[str] = None) -> str:
        """
        Execute a virtual SQL query via MCP.

        Phase 3 enhancements:
        - Check cache first
        - Search KB for similar queries
        - Save successful execution to KB
        - Cache results

        Args:
            query: SQL query string targeting a virtual table
            use_case: Optional natural language description of what user wants

        Returns:
            Formatted SQL-like result string

        Raises:
            UnsupportedQueryError: If query uses unsupported features
            ValueError: If virtual table not found
        """
        start_time = time.time()

        try:
            # Phase 3 Step 1: Check cache first
            if self.enable_cache and self.cache:
                cached_result = self.cache.get(query)
                if cached_result:
                    logger.info(f"Returning cached result for query")
                    return cached_result

            # Step 1: Use industry-standard query engine (DuckDB-based)
            # This handles ALL SQL features: aggregations, GROUP BY, HAVING, DISTINCT,
            # window functions, joins, etc.
            logger.info("Executing query via DuckDB-based query engine")
            sql_result = self.query_engine.execute(query)

            # Calculate execution time
            execution_time_ms = int((time.time() - start_time) * 1000)
            logger.info(f"Query executed in {execution_time_ms}ms")

            # Phase 3 Step 3: Cache the result
            if self.enable_cache and self.cache:
                # Extract table name for cache metadata
                table_name = self.parser.extract_table_name(query)
                vtable = VIRTUAL_REGISTRY.get(table_name) if table_name else None

                if vtable:
                    self.cache.put(
                        query=query,
                        result=sql_result,
                        mcp_action=vtable.mcp_tool_name,
                        mcp_params={}  # Query engine handles params internally
                    )

            # Phase 3 Step 4: Save to KB (optional)
            if self.enable_kb and self.kb_manager and use_case:
                table_name = self.parser.extract_table_name(query)
                vtable = VIRTUAL_REGISTRY.get(table_name) if table_name else None

                if vtable:
                    self._save_to_kb(
                        action=vtable.mcp_tool_name,
                        use_case=use_case,
                        params={},  # Query engine handles params internally
                        result_summary=f"Successfully executed query on {table_name}",
                        response_time_ms=execution_time_ms
                    )

            return sql_result

        except UnsupportedQueryError as e:
            error_msg = self._format_unsupported_error(str(e))
            logger.warning(f"Unsupported query: {e}")
            return error_msg

        except ValueError as e:
            error_msg = f"""Error: {str(e)}

Available virtual tables: {', '.join(VIRTUAL_REGISTRY.keys())}

Please check your query and try again.
"""
            logger.error(f"Virtual query error: {e}")
            return error_msg

        except Exception as e:
            error_msg = self._format_execution_error(str(e))
            logger.error(f"Virtual query execution failed: {e}", exc_info=True)
            return error_msg

    def _map_to_mcp_params(
        self,
        conditions: Dict[str, Any],
        arg_mapping: Dict[str, str],
        limit: Optional[int]
    ) -> Dict[str, Any]:
        """
        Map SQL WHERE conditions to MCP parameters.

        Uses the arg_mapping from VirtualTable schema to translate
        SQL column names to MCP parameter names.

        Phase 2 Enhancement: Supports operators (LIKE, IN, >, <, >=, <=, !=) and OR conditions.

        Args:
            conditions: Dictionary of column-value pairs from WHERE clause
            arg_mapping: Mapping from SQL columns to MCP parameters
            limit: LIMIT value from SQL query

        Returns:
            Dictionary of MCP parameters ready for tool execution

        Example:
            conditions = {'sender': 'bob', 'is_unread': True}
            arg_mapping = {'sender': 'from', 'is_unread': 'is:unread', 'limit': 'max_results'}
            limit = 5

            Returns: {'from': 'bob', 'q': 'is:unread', 'max_results': 5}
        """
        # Handle OR conditions (Phase 2)
        if '_or' in conditions:
            return self._map_or_conditions(conditions['_or'], arg_mapping, limit)

        params = {}
        gmail_filters = []  # Special handling for Gmail 'q' parameter

        # Map WHERE conditions
        for col, value in conditions.items():
            if col not in arg_mapping:
                logger.warning(f"Column '{col}' not in arg_mapping, skipping")
                continue

            mcp_param = arg_mapping[col]

            # Phase 2: Handle operator-based conditions
            if isinstance(value, dict) and 'operator' in value:
                filter_str = self._build_operator_filter(mcp_param, value, col)
                if filter_str:
                    # Check if this should go to Gmail query 'q' parameter
                    # Most Gmail search parameters go into 'q'
                    if mcp_param in ('subject', 'from', 'to', 'after', 'before') or self._is_gmail_query_filter(mcp_param):
                        gmail_filters.append(filter_str)
                    else:
                        # For non-Gmail APIs, this might need custom handling
                        params[mcp_param] = filter_str
            # Special handling for Gmail search operators (is:, in:, from:, to:, subject:, etc.)
            elif self._is_gmail_query_filter(mcp_param):
                filter_str = self._build_gmail_filter(mcp_param, value)
                if filter_str:
                    gmail_filters.append(filter_str)
            else:
                # Direct parameter mapping
                params[mcp_param] = value

        # Combine Gmail filters into 'q' parameter
        if gmail_filters:
            params['q'] = ' '.join(gmail_filters)

        # Add LIMIT as max_results
        if 'limit' in arg_mapping:
            if limit is not None:
                params[arg_mapping['limit']] = limit
            else:
                # Default to 5 results if no LIMIT specified (prevents huge responses)
                params[arg_mapping['limit']] = 5
                logger.info(f"No LIMIT specified, defaulting to max_results=5")

        return params

    def _map_or_conditions(
        self,
        or_conditions: list,
        arg_mapping: Dict[str, str],
        limit: Optional[int]
    ) -> Dict[str, Any]:
        """
        Map OR conditions to MCP parameters (Phase 2).

        For Gmail, this creates a query with OR operators.
        For other APIs, this may need custom handling.

        Args:
            or_conditions: List of condition dictionaries
            arg_mapping: Mapping from SQL columns to MCP parameters
            limit: LIMIT value

        Returns:
            MCP parameters with OR logic

        Example:
            or_conditions = [{'sender': 'bob'}, {'sender': 'alice'}]
            Returns: {'q': 'from:bob OR from:alice', 'max_results': limit}
        """
        gmail_filter_groups = []

        for cond_dict in or_conditions:
            filters = []
            for col, value in cond_dict.items():
                if col not in arg_mapping:
                    continue

                mcp_param = arg_mapping[col]

                if isinstance(value, dict) and 'operator' in value:
                    filter_str = self._build_operator_filter(mcp_param, value, col)
                    if filter_str:
                        filters.append(filter_str)
                elif self._is_gmail_query_filter(mcp_param):
                    filter_str = self._build_gmail_filter(mcp_param, value)
                    if filter_str:
                        filters.append(filter_str)
                else:
                    # For non-Gmail filters, may need custom logic
                    filters.append(f"{mcp_param}:{value}")

            if filters:
                # Group AND conditions with parentheses
                if len(filters) > 1:
                    gmail_filter_groups.append(f"({' '.join(filters)})")
                else:
                    gmail_filter_groups.append(filters[0])

        params = {}
        if gmail_filter_groups:
            params['q'] = ' OR '.join(gmail_filter_groups)

        # Add LIMIT
        if 'limit' in arg_mapping:
            if limit is not None:
                params[arg_mapping['limit']] = limit
            else:
                # Default to 5 results if no LIMIT specified (prevents huge responses)
                params[arg_mapping['limit']] = 5
                logger.info(f"No LIMIT specified in OR query, defaulting to max_results=5")

        return params

    def _build_operator_filter(
        self,
        mcp_param: str,
        condition: Dict[str, Any],
        col: str
    ) -> Optional[str]:
        """
        Build filter string for operator-based conditions (Phase 2).

        Args:
            mcp_param: MCP parameter name
            condition: Dictionary with 'operator' and 'value' or 'values' keys
            col: Original SQL column name

        Returns:
            Filter string or None

        Examples:
            LIKE: {'operator': 'LIKE', 'value': '%invoice%'} -> 'subject:invoice'
            IN: {'operator': 'IN', 'values': ['a', 'b']} -> 'from:(a OR b)'
            >: {'operator': '>', 'value': '2024-01-01'} -> 'after:2024-01-01'
        """
        operator = condition['operator']
        is_gmail_filter = self._is_gmail_query_filter(mcp_param)

        # For Gmail params that don't have ':' yet (subject, from, to, etc.)
        # we need to add the ':' for query construction
        if mcp_param in ('subject', 'from', 'to', 'after', 'before'):
            is_gmail_filter = True
            # Add ':' if not present
            if ':' not in mcp_param:
                mcp_param = f"{mcp_param}:"

        # LIKE pattern
        if operator == 'LIKE':
            pattern = condition['value']
            # Remove SQL wildcards for text search
            search_term = pattern.replace('%', '').replace('_', '')
            if is_gmail_filter:
                # For subject:, from:, etc.
                return f"{mcp_param}{search_term}"
            else:
                return search_term

        # IN clause
        elif operator == 'IN':
            values = condition['values']
            if is_gmail_filter:
                # Create OR conditions for Gmail
                filters = [f"{mcp_param}{v}" for v in values]
                return f"({' OR '.join(filters)})"
            else:
                # For non-Gmail, may need different handling
                return f"{mcp_param}({' OR '.join(map(str, values))})"

        # Comparison operators (>, <, >=, <=, !=)
        elif operator in ('>', '<', '>=', '<=', '!='):
            value = condition['value']

            # Date comparisons for Gmail (after:, before:)
            if operator in ('>', '>='):
                if 'date' in col.lower() or mcp_param in ('after', 'after:'):
                    return f"after:{value}"
                else:
                    return f"{mcp_param}>{value}"
            elif operator in ('<', '<='):
                if 'date' in col.lower() or mcp_param in ('after', 'after:', 'before', 'before:'):
                    return f"before:{value}"
                else:
                    return f"{mcp_param}<{value}"
            elif operator == '!=':
                # Negation in Gmail uses -
                if is_gmail_filter:
                    return f"-{mcp_param}{value}"
                else:
                    return f"{mcp_param}!={value}"

        return None

    def _is_gmail_query_filter(self, param: str) -> bool:
        """
        Check if parameter is a Gmail query filter (is:, in:, from:, etc.).

        Args:
            param: MCP parameter name

        Returns:
            True if it's a Gmail query filter
        """
        gmail_operators = ['is:', 'in:', 'from:', 'to:', 'subject:', 'has:', 'label:', 'after:', 'before:']
        return any(param.startswith(op) for op in gmail_operators)

    def _build_gmail_filter(self, mcp_param: str, value: Any) -> Optional[str]:
        """
        Build Gmail query filter string from parameter and value.

        Args:
            mcp_param: MCP parameter (e.g., 'is:unread', 'from:', 'subject:')
            value: Value from SQL condition

        Returns:
            Gmail filter string or None

        Examples:
            ('is:unread', True) -> 'is:unread'
            ('is:unread', False) -> None (skip)
            ('from:', 'bob@example.com') -> 'from:bob@example.com'
            ('subject:', 'invoice') -> 'subject:invoice'
        """
        # Boolean filters (is:, has:)
        if mcp_param.startswith('is:') or mcp_param.startswith('has:'):
            # If value is True, include the filter; if False, skip it
            return mcp_param if value else None

        # Value-based filters (from:, to:, subject:, etc.)
        if ':' in mcp_param:
            # mcp_param already has the operator, just append value
            return f"{mcp_param}{value}"

        return None

    def _search_kb_for_similar(
        self,
        use_case: str,
        action: str,
        params: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Search knowledge base for similar queries (Phase 3).

        Args:
            use_case: Natural language description of query intent
            action: MCP action name
            params: MCP parameters

        Returns:
            List of similar KB entries
        """
        if not self.kb_manager:
            return []

        try:
            # Search KB with action filter
            results = self.kb_manager.search(
                query=use_case,
                limit=3,
                action_filter=action
            )

            if results:
                logger.info(f"KB search found {len(results)} similar queries")
                for i, result in enumerate(results, 1):
                    logger.debug(f"  {i}. {result['use_case']} (score: {result.get('similarity_score', 0):.2f})")

            return results

        except Exception as e:
            logger.error(f"KB search failed: {e}")
            return []

    def _save_to_kb(
        self,
        action: str,
        use_case: str,
        params: Dict[str, Any],
        result_summary: str,
        response_time_ms: int,
        categories: Optional[List[str]] = None
    ) -> bool:
        """
        Save successful query to knowledge base (Phase 3).

        Args:
            action: MCP action name
            use_case: Natural language description
            params: MCP parameters that worked
            result_summary: Brief description of results
            response_time_ms: Execution time in milliseconds
            categories: Optional categorization tags

        Returns:
            True if saved successfully
        """
        if not self.kb_manager:
            return False

        try:
            # Auto-detect categories based on params
            if categories is None:
                categories = self._infer_categories(params)

            success = self.kb_manager.save_action(
                action=action,
                use_case=use_case,
                params=params,
                result_summary=result_summary,
                response_time_ms=response_time_ms,
                categories=categories,
                notes=f"Virtual SQL query executed successfully"
            )

            if success:
                logger.info(f"Saved query to KB: {use_case[:50]}...")

            return success

        except Exception as e:
            logger.error(f"Failed to save to KB: {e}")
            return False

    def _infer_categories(self, params: Dict[str, Any]) -> List[str]:
        """
        Infer categories from MCP parameters.

        Args:
            params: MCP parameters

        Returns:
            List of category tags
        """
        categories = []

        # Check for read/search operations
        if 'q' in params or 'query' in params:
            categories.append('search')

        if 'max_results' in params or 'limit' in params:
            categories.append('read')

        # Check for filters
        if any(k in params for k in ['from', 'to', 'subject']):
            categories.append('filtered')

        # Gmail-specific
        if 'q' in params:
            q = params['q']
            if 'is:unread' in q:
                categories.append('unread')
            if 'in:sent' in q:
                categories.append('sent')
            if 'is:starred' in q:
                categories.append('starred')

        return categories if categories else ['general']

    def get_cache_stats(self) -> Optional[Dict[str, Any]]:
        """
        Get cache statistics (Phase 3).

        Returns:
            Cache stats dictionary or None if caching disabled
        """
        if self.cache:
            return self.cache.get_stats()
        return None

    def invalidate_cache(self, query: Optional[str] = None):
        """
        Invalidate cache entries (Phase 3).

        Args:
            query: Specific query to invalidate, or None to clear all
        """
        if self.cache:
            self.cache.invalidate(query)

    def _format_unsupported_error(self, message: str) -> str:
        """Format error message for unsupported query patterns."""
        return f"""Error: This virtual query is not supported yet.

Reason: {message}

Supported patterns (Phase 2):
- Simple WHERE clauses with = and AND
- Boolean conditions with IS TRUE/FALSE
- LIKE pattern matching (column LIKE '%value%')
- OR conditions (column = 'a' OR column = 'b')
- IN clauses (column IN ('a', 'b', 'c'))
- Comparison operators (>, <, >=, <=, !=)
- LIMIT clause
- Single virtual table queries

Not supported:
- JOINs between virtual and real tables
- UNION across different tables
- Subqueries
- Complex nested conditions with parentheses
- BETWEEN operator

Try simplifying your query or use direct MCP tools.
"""

    def _format_execution_error(self, error: str) -> str:
        """Format error message for MCP execution failures."""
        return f"""Virtual query execution failed.

MCP Error: {error}

Possible causes:
- The integration is not connected (use MCP Data Agent to connect)
- Invalid parameters for the MCP tool
- API rate limit exceeded
- Network timeout

Try:
1. Check integration status with the MCP Data Agent
2. Simplify your query
3. Reduce the LIMIT value
4. Try again in a few moments
"""


# Convenience function for direct use
def execute_virtual_query(query: str, compose_toolkit: ComposeIOToolkit) -> str:
    """
    Convenience function to execute virtual query without instantiating executor.

    Args:
        query: SQL query string targeting a virtual table
        compose_toolkit: ComposeIO toolkit for MCP execution

    Returns:
        Formatted SQL-like result string
    """
    executor = VirtualQueryExecutor(compose_toolkit)
    return executor.execute(query)
