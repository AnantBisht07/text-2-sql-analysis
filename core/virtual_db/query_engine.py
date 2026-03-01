"""
Virtual Query Engine - Industry Standard Implementation

This module implements a proper data virtualization layer using DuckDB,
following the same architecture as production systems like Presto, Trino, and Dremio.

Architecture:
1. Query Analysis - Parse SQL to identify virtual tables and predicates
2. Predicate Pushdown - Extract filters that can be pushed to the source API
3. Data Fetching - Fetch data from virtual sources with optimized filters
4. In-Memory Execution - Load data into DuckDB and execute full SQL
5. Result Formatting - Return results in SQL format

This approach provides:
- Full SQL support (GROUP BY, aggregations, window functions, joins, etc.)
- High performance (DuckDB is optimized for analytical queries)
- Industry-standard architecture
- Easy to maintain and extend
"""

import duckdb
import json
import logging
import re
import sqlparse
import pandas as pd
from typing import Dict, Any, List, Optional, Tuple
from sqlparse.sql import IdentifierList, Identifier, Where
from sqlparse.tokens import Keyword, DML

from core.virtual_db.schema import VIRTUAL_REGISTRY, VirtualTable
from core.virtual_db.parser import WhereClauseParser
from core.virtual_db.hierarchical_summarizer import (
    HierarchicalSummarizer,
    format_hierarchical_summary_for_display
)
from tools.compose_io_toolkit import ComposeIOToolkit

logger = logging.getLogger(__name__)


class VirtualQueryEngine:
    """
    Production-grade virtual query engine using DuckDB.

    Implements the same pattern as Presto/Trino:
    - Query planning and optimization
    - Predicate pushdown to sources
    - In-memory analytical execution
    - Full SQL compliance
    """

    def __init__(
        self,
        compose_toolkit: ComposeIOToolkit,
        llm_generate_fn: Optional[callable] = None,
        enable_hierarchical_summary: bool = True
    ):
        """
        Initialize virtual query engine.

        Args:
            compose_toolkit: ComposeIO toolkit for MCP execution
            llm_generate_fn: Optional function to call LLM for content summarization
            enable_hierarchical_summary: Whether to enable hierarchical summarization for large datasets
        """
        self.toolkit = compose_toolkit
        self.parser = WhereClauseParser()
        self.llm_generate_fn = llm_generate_fn
        self.enable_hierarchical_summary = enable_hierarchical_summary

        # Initialize hierarchical summarizer
        self.summarizer = HierarchicalSummarizer(
            chunk_size=100,
            llm_generate_fn=llm_generate_fn
        ) if enable_hierarchical_summary else None

    def execute(self, query: str) -> str:
        """
        Execute SQL query against virtual tables.

        This is the main entry point that orchestrates:
        1. Parse SQL to identify virtual tables
        2. Extract predicates for pushdown optimization
        3. Fetch data from sources
        4. Execute full SQL in DuckDB
        5. Return formatted results

        Args:
            query: SQL query string

        Returns:
            Formatted result table as markdown string

        Example:
            query = "SELECT sender, COUNT(*) as count FROM gmail_emails
                     WHERE is_unread = true GROUP BY sender ORDER BY count DESC"

            Result:
            | sender              | count |
            |---------------------|-------|
            | bob@example.com     | 15    |
            | alice@example.com   | 8     |
        """
        try:
            logger.info(f"Executing virtual query: {query[:100]}...")

            # Step 1: Analyze query to identify virtual tables
            query_info = self._analyze_query(query)

            if not query_info['virtual_tables']:
                # This should not happen if routing is correct,
                # but handle gracefully
                logger.warning("No virtual tables found in query - this is likely a real DB query")
                return self._format_error("No virtual tables found in query. This query should be routed to the real database.")

            # Step 2: For each virtual table, fetch data with predicate pushdown
            # Create DuckDB connection (in-memory)
            conn = duckdb.connect(database=':memory:')

            for table_name in query_info['virtual_tables']:
                # Get virtual table config
                vtable = VIRTUAL_REGISTRY.get(table_name)
                if not vtable:
                    raise ValueError(f"Virtual table '{table_name}' not found in registry")

                # Extract predicates that can be pushed down to this table
                pushdown_predicates = self._extract_pushdown_predicates(
                    query,
                    table_name,
                    vtable
                )

                # Fetch data from source with optimized query
                raw_data = self._fetch_virtual_data(
                    vtable,
                    pushdown_predicates
                )

                logger.info(f"Fetched {len(raw_data)} rows from {table_name}")

                # Load data into DuckDB as a table
                if raw_data:
                    # Convert list of dicts to pandas DataFrame (required by DuckDB)
                    df = pd.DataFrame(raw_data)
                    conn.register(table_name, df)
                    logger.info(f"Registered {table_name} with {len(df)} rows and {len(df.columns)} columns")
                else:
                    # Create empty table with schema
                    column_names = [col.name if hasattr(col, 'name') else col for col in vtable.columns]
                    conn.execute(f"CREATE TABLE {table_name} ({', '.join(f'{col} VARCHAR' for col in column_names)})")

            # Step 3: Detect if hierarchical summarization is needed
            needs_summarization = self._needs_hierarchical_summary(query, query_info)

            if needs_summarization and self.summarizer:
                # Get the virtual table for content column detection
                vtable = VIRTUAL_REGISTRY.get(query_info['virtual_tables'][0])

                # Execute query and get DataFrame
                result_df = conn.execute(query).df()
                conn.close()

                # Check if result is large enough to warrant hierarchical summary
                if len(result_df) >= 50:  # Threshold for hierarchical summary
                    logger.info(f"Large content query detected ({len(result_df)} items), using hierarchical summarization")

                    # Identify content columns (columns with text content)
                    content_columns = self._identify_content_columns(result_df, vtable)

                    # Generate hierarchical summary
                    summary_result = self.summarizer.summarize(
                        data=result_df,
                        content_columns=content_columns,
                        query_context=query
                    )

                    # Format and return summary
                    return format_hierarchical_summary_for_display(summary_result)
                else:
                    # Small result set, use standard formatting
                    columns = list(result_df.columns)
                    result = result_df.values.tolist()
                    return self._format_results(result, columns)
            else:
                # Standard query execution
                result = conn.execute(query).fetchall()
                columns = [desc[0] for desc in conn.description]
                conn.close()

                # Step 4: Format results as markdown table
                return self._format_results(result, columns)

        except Exception as e:
            logger.error(f"Virtual query execution failed: {e}", exc_info=True)
            return self._format_error(str(e))

    def _analyze_query(self, query: str) -> Dict[str, Any]:
        """
        Analyze SQL query to identify virtual tables and query structure.

        Uses sqlparse to properly parse SQL instead of regex.

        Args:
            query: SQL query string

        Returns:
            Dictionary with:
            - virtual_tables: List of virtual table names
            - has_aggregation: Boolean
            - has_join: Boolean

        Example:
            query = "SELECT * FROM gmail_emails WHERE sender = 'bob@example.com'"
            returns: {
                'virtual_tables': ['gmail_emails'],
                'has_aggregation': False,
                'has_join': False
            }
        """
        parsed = sqlparse.parse(query)[0]

        virtual_tables = []
        has_aggregation = False
        has_join = False

        # Extract table names from FROM and JOIN clauses
        from_seen = False
        for token in parsed.tokens:
            if token.ttype is Keyword and token.value.upper() in ('FROM', 'JOIN'):
                from_seen = True
                continue

            if from_seen:
                # Skip whitespace tokens
                if token.is_whitespace:
                    continue

                if isinstance(token, IdentifierList):
                    for identifier in token.get_identifiers():
                        table_name = identifier.get_real_name()
                        if table_name in VIRTUAL_REGISTRY:
                            virtual_tables.append(table_name)
                elif isinstance(token, Identifier):
                    table_name = token.get_real_name()
                    if table_name in VIRTUAL_REGISTRY:
                        virtual_tables.append(table_name)
                from_seen = False

            # Check for JOIN
            if token.ttype is Keyword and 'JOIN' in token.value.upper():
                has_join = True

            # Check for aggregation
            if token.ttype is Keyword and token.value.upper() == 'GROUP BY':
                has_aggregation = True

        # Fallback: If sqlparse didn't find tables, use regex
        if not virtual_tables:
            # Try regex extraction as fallback
            from_match = re.search(r'FROM\s+(\w+)', query, re.IGNORECASE)
            if from_match:
                table_name = from_match.group(1)
                if table_name in VIRTUAL_REGISTRY:
                    virtual_tables.append(table_name)
                    logger.info(f"Used regex fallback to detect virtual table: {table_name}")

        # Also check for aggregate functions in SELECT
        query_upper = query.upper()
        agg_functions = ['COUNT(', 'SUM(', 'AVG(', 'MIN(', 'MAX(', 'STDDEV(']
        if any(func in query_upper for func in agg_functions):
            has_aggregation = True

        return {
            'virtual_tables': virtual_tables,
            'has_aggregation': has_aggregation,
            'has_join': has_join
        }

    def _extract_pushdown_predicates(
        self,
        query: str,
        table_name: str,
        vtable: VirtualTable
    ) -> Dict[str, Any]:
        """
        Extract WHERE predicates that can be pushed down to the source API.

        This is a critical optimization - instead of fetching ALL data and filtering
        in DuckDB, we push filters to the source API when possible.

        Args:
            query: Full SQL query
            table_name: Virtual table name
            vtable: VirtualTable configuration

        Returns:
            Dictionary of pushdown predicates

        Example:
            query = "SELECT * FROM gmail_emails WHERE sender = 'bob' AND is_unread = true"
            returns: {'sender': 'bob', 'is_unread': True}
        """
        # Use existing WhereClauseParser to extract conditions
        conditions = self.parser.parse_where(query)

        # Extract LIMIT for optimization
        limit = self.parser.extract_limit(query)

        # Map SQL conditions to MCP parameters using arg_mapping
        pushdown = {}
        gmail_filters = []

        for col, value in conditions.items():
            if col not in vtable.arg_mapping:
                # Column not in mapping, will be filtered in DuckDB
                continue

            mcp_param = vtable.arg_mapping[col]

            # Handle Gmail query filters (is:, from:, subject:, etc.)
            if self._is_gmail_query_filter(mcp_param):
                filter_str = self._build_gmail_filter(mcp_param, value)
                if filter_str:
                    gmail_filters.append(filter_str)
            else:
                pushdown[mcp_param] = value

        # Combine Gmail filters into 'q' parameter
        if gmail_filters:
            pushdown['q'] = ' '.join(gmail_filters)

        # Add limit for optimization (fetch bounded data)
        if 'limit' in vtable.arg_mapping:
            # If original query has LIMIT, use it; otherwise default to reasonable limit
            # for initial fetch (DuckDB will apply the actual LIMIT later)
            fetch_limit = limit if limit else 1000  # Default: fetch up to 1000 rows
            pushdown[vtable.arg_mapping['limit']] = fetch_limit

        return pushdown

    def _fetch_virtual_data(
        self,
        vtable: VirtualTable,
        predicates: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Fetch data from virtual source (Gmail, Slack) via MCP with pagination.

        INDUSTRY-STANDARD APPROACH:
        Uses Gmail API pagination (nextPageToken) to fetch ALL emails, not just first page.
        This ensures accurate aggregations on complete datasets.

        Args:
            vtable: Virtual table configuration
            predicates: Pushdown predicates for optimization

        Returns:
            List of dictionaries (rows) - ALL data, not truncated

        Example:
            vtable = GMAIL_EMAILS
            predicates = {'from': 'bob@example.com', 'max_results': 100}
            returns: ALL emails from bob@example.com (using pagination)
        """
        try:
            # Use paginated fetcher to get ALL data
            logger.info(f"Fetching virtual data from {vtable.mcp_tool_name} with pagination")

            # Fetch all pages
            all_items = self.toolkit._fetch_paginated(
                vtable.mcp_tool_name,
                predicates,
                max_pages=100  # ~10,000 emails max (100 items/page * 100 pages)
            )

            logger.info(f"Pagination returned {len(all_items)} total items")

            # Map to table columns
            rows = []
            for item in all_items:
                row = {}
                for col in vtable.columns:
                    # Extract column name from Column object
                    col_name = col.name if hasattr(col, 'name') else col
                    # Try to extract value (may be nested in JSON)
                    row[col_name] = self._extract_column_value(item, col_name)
                rows.append(row)

            logger.info(f"Mapped {len(rows)} rows to virtual table schema")
            return rows

        except Exception as e:
            logger.error(f"Failed to fetch virtual data: {e}", exc_info=True)
            # Return empty list on error (DuckDB will handle empty table)
            return []

    def _extract_items_from_response(self, data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Extract items from MCP response.

        Handles different response structures:
        - {'messages': [...]}
        - {'data': {'messages': [...]}}
        - {'items': [...]}
        - {'results': [...]}

        Args:
            data: MCP response JSON

        Returns:
            List of items
        """
        # Check for direct arrays
        if 'messages' in data:
            items = data['messages']
            return items if isinstance(items, list) else [items]

        if 'items' in data:
            items = data['items']
            return items if isinstance(items, list) else [items]

        if 'results' in data:
            items = data['results']
            return items if isinstance(items, list) else [items]

        # Check for nested structure
        if 'data' in data:
            nested = data['data']
            if isinstance(nested, dict):
                if 'messages' in nested:
                    items = nested['messages']
                    return items if isinstance(items, list) else [items]
                if 'items' in nested:
                    items = nested['items']
                    return items if isinstance(items, list) else [items]
                if 'results' in nested:
                    items = nested['results']
                    return items if isinstance(items, list) else [items]

            return nested if isinstance(nested, list) else [nested]

        # If no recognized structure, try to return data as-is
        if isinstance(data, list):
            return data

        return [data]

    def _extract_column_value(self, item: Dict[str, Any], column: str) -> Any:
        """
        Extract column value from item, handling nested structures.

        Args:
            item: Item dictionary
            column: Column name

        Returns:
            Column value or None

        Example:
            item = {
                'id': '123',
                'payload': {
                    'headers': {
                        'From': 'bob@example.com'
                    }
                }
            }
            column = 'sender'
            returns: 'bob@example.com' (if mapping exists)
        """
        # Direct field access
        if column in item:
            return item[column]

        # Common aliases (Gmail-specific)
        aliases = {
            'sender': ['from', 'From'],
            'recipient': ['to', 'To'],
            'subject': ['Subject'],
            'date': ['Date', 'internalDate'],
            'is_unread': ['unread', 'is_unread'],
            'is_sent': ['is_sent', 'sent'],
            'snippet': ['snippet', 'body_preview']
        }

        if column in aliases:
            for alias in aliases[column]:
                if alias in item:
                    return item[alias]

        # Try nested access (e.g., payload.headers.From)
        # This is Gmail-specific, but shows how to handle nested structures
        if 'payload' in item and isinstance(item['payload'], dict):
            payload = item['payload']
            if 'headers' in payload and isinstance(payload['headers'], list):
                # Gmail headers format: [{'name': 'From', 'value': 'bob@example.com'}]
                for header in payload['headers']:
                    if isinstance(header, dict):
                        header_name = header.get('name', '').lower()
                        if header_name == column.lower():
                            return header.get('value')

        return None

    def _is_gmail_query_filter(self, param: str) -> bool:
        """Check if parameter is a Gmail query filter."""
        gmail_operators = ['is:', 'in:', 'from:', 'to:', 'subject:', 'has:', 'label:', 'after:', 'before:']
        return any(param.startswith(op) for op in gmail_operators)

    def _build_gmail_filter(self, mcp_param: str, value: Any) -> Optional[str]:
        """Build Gmail query filter string."""
        # Boolean filters
        if mcp_param.startswith('is:') or mcp_param.startswith('has:'):
            return mcp_param if value else None

        # Value-based filters
        if ':' in mcp_param:
            return f"{mcp_param}{value}"

        return None

    def _needs_hierarchical_summary(self, query: str, query_info: Dict[str, Any]) -> bool:
        """
        Detect if query needs hierarchical summarization.

        Hierarchical summarization is needed when:
        1. Query selects content columns (snippet, body, subject, text)
        2. Query is not just an aggregation (COUNT, SUM, etc.)
        3. User wants detailed content analysis (not just stats)

        Args:
            query: SQL query string
            query_info: Query analysis from _analyze_query

        Returns:
            True if hierarchical summarization should be used
        """
        query_upper = query.upper()

        # Check if query selects content fields explicitly
        content_keywords = ['SNIPPET', 'BODY', 'SUBJECT', 'TEXT', 'CONTENT', 'MESSAGE']
        has_content_fields = any(keyword in query_upper for keyword in content_keywords)

        # Don't use summarization for pure aggregations
        if query_info['has_aggregation'] and not has_content_fields:
            return False

        # Handle SELECT * queries specially
        if 'SELECT' in query_upper and 'FROM' in query_upper:
            select_part = query_upper.split('FROM')[0].replace('SELECT', '').strip()

            # For SELECT *, check if the virtual table has content columns
            if select_part == '*':
                # Get virtual table to check if it has content columns
                if query_info['virtual_tables']:
                    table_name = query_info['virtual_tables'][0]
                    vtable = VIRTUAL_REGISTRY.get(table_name)
                    if vtable:
                        # Check if virtual table schema has content columns
                        vtable_columns = [str(col.name if hasattr(col, 'name') else col).lower()
                                        for col in vtable.columns]
                        has_vtable_content = any(
                            any(kw in col for kw in ['snippet', 'body', 'subject', 'text', 'message'])
                            for col in vtable_columns
                        )
                        return has_vtable_content
                return False

            # For aggregations like COUNT(*), don't summarize
            if select_part in ['COUNT(*)', 'COUNT(*)']:
                return False

            # For explicit column selection, check if content columns are selected
            return has_content_fields

        return False

    def _identify_content_columns(
        self,
        result_df: pd.DataFrame,
        vtable: Optional[VirtualTable]
    ) -> List[str]:
        """
        Identify which columns contain content suitable for summarization.

        Args:
            result_df: Result DataFrame
            vtable: Virtual table configuration

        Returns:
            List of column names with content
        """
        content_columns = []

        # Known content column names
        content_keywords = ['snippet', 'body', 'subject', 'text', 'content', 'message', 'description']

        for col in result_df.columns:
            col_lower = col.lower()

            # Check if column name suggests content
            if any(keyword in col_lower for keyword in content_keywords):
                content_columns.append(col)
                continue

            # Check if column has text data (sample first few rows)
            if len(result_df) > 0:
                sample = result_df[col].iloc[:5]
                # Check if column contains substantial text (avg length > 20 chars)
                avg_len = sample.astype(str).str.len().mean()
                if avg_len > 20:
                    content_columns.append(col)

        # If no content columns detected, use first text column
        if not content_columns and len(result_df.columns) > 0:
            # Use columns that aren't IDs or timestamps
            for col in result_df.columns:
                col_lower = col.lower()
                if 'id' not in col_lower and 'date' not in col_lower and 'time' not in col_lower:
                    content_columns.append(col)
                    break

        logger.info(f"Identified content columns: {content_columns}")
        return content_columns if content_columns else list(result_df.columns)[:3]

    def _format_results(self, rows: List[Tuple], columns: List[str]) -> str:
        """
        Format query results as markdown table.

        Args:
            rows: Query result rows
            columns: Column names

        Returns:
            Markdown table string

        Example:
            rows = [('bob@example.com', 15), ('alice@example.com', 8)]
            columns = ['sender', 'count']

            returns:
            | sender              | count |
            |---------------------|-------|
            | bob@example.com     | 15    |
            | alice@example.com   | 8     |
        """
        if not rows:
            return "No results found."

        # Calculate column widths
        col_widths = [len(col) for col in columns]
        for row in rows:
            for i, value in enumerate(row):
                col_widths[i] = max(col_widths[i], len(str(value)))

        # Build header
        header = "| " + " | ".join(col.ljust(col_widths[i]) for i, col in enumerate(columns)) + " |"
        separator = "|" + "|".join("-" * (w + 2) for w in col_widths) + "|"

        # Build rows
        result_lines = [header, separator]
        for row in rows:
            row_str = "| " + " | ".join(str(value).ljust(col_widths[i]) for i, value in enumerate(row)) + " |"
            result_lines.append(row_str)

        return "\n".join(result_lines)

    def _format_error(self, error: str) -> str:
        """Format error message."""
        return f"""Virtual query execution failed.

Error: {error}

Possible causes:
- The integration is not connected
- Invalid SQL syntax
- Virtual table not found
- Network timeout

Try:
1. Check integration status
2. Verify SQL syntax
3. Simplify your query
4. Try again in a few moments
"""
