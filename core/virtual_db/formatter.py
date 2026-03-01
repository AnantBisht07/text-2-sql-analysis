"""
Result Formatter for Virtual Database Queries

This module converts MCP JSON responses into SQL-like result formats
that match the output format expected by the SQL Agent from SQLTools.
"""

import json
import logging
from typing import Any, Dict, List
from core.virtual_db.schema import Column

logger = logging.getLogger(__name__)


class ResultFormatter:
    """
    Format MCP results to look like SQL query results.

    The SQL agent expects results in a format that looks like database rows.
    This formatter converts MCP JSON responses to match that format.
    """

    def format_as_sql_result(
        self,
        mcp_result: str,
        columns: List[Column]
    ) -> str:
        """
        Convert MCP JSON response to SQL-like tabular format.

        Args:
            mcp_result: JSON string response from MCP tool execution
            columns: List of Column objects defining the virtual table schema

        Returns:
            Formatted markdown table string matching SQLTools output

        Example:
            >>> formatter = ResultFormatter()
            >>> mcp_json = '{"messages": [{"id": "1", "from": "bob@example.com", "snippet": "Hello"}]}'
            >>> result = formatter.format_as_sql_result(mcp_json, GMAIL_EMAILS.columns)
            >>> print(result)
            | id | sender | snippet |
            |----|--------|---------|
            | 1  | bob@example.com | Hello |
        """
        try:
            data = json.loads(mcp_result)

            # Handle different response formats
            items = self._extract_items(data)

            if not items:
                return "No results found."

            # Convert to rows matching virtual table schema
            rows = []
            for item in items:
                row = self._map_item_to_row(item, columns)
                rows.append(row)

            # Format as markdown table
            return self._format_as_table(rows, columns)

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse MCP result as JSON: {e}")
            # Fall back to raw response
            return f"Raw MCP Response:\n{mcp_result}"
        except Exception as e:
            logger.error(f"Result formatting failed: {e}")
            # Fall back to raw response
            return f"Error formatting results: {e}\n\nRaw MCP Response:\n{mcp_result}"

    def _extract_items(self, data: Any) -> List[Dict]:
        """
        Extract list of items from various MCP response structures.

        Different MCP tools return data in different formats:
        - Gmail: {"messages": [...]}
        - Slack: {"messages": [...]} or {"items": [...]}
        - Direct list: [...]
        - Single object: {...}

        Args:
            data: Parsed JSON data from MCP

        Returns:
            List of item dictionaries
        """
        if isinstance(data, list):
            # Direct list of items
            return data

        if isinstance(data, dict):
            # Try common wrapper keys
            if 'messages' in data:
                return data['messages'] if isinstance(data['messages'], list) else [data['messages']]
            if 'items' in data:
                return data['items'] if isinstance(data['items'], list) else [data['items']]
            if 'data' in data:
                # CRITICAL FIX: data['data'] may contain nested wrappers like 'messages' or 'items'
                items = data['data']

                # If data is a dict, check for nested wrappers
                if isinstance(items, dict):
                    if 'messages' in items:
                        return items['messages'] if isinstance(items['messages'], list) else [items['messages']]
                    if 'items' in items:
                        return items['items'] if isinstance(items['items'], list) else [items['items']]
                    if 'results' in items:
                        return items['results'] if isinstance(items['results'], list) else [items['results']]
                    # Treat entire data dict as single item
                    return [items]

                # If data is a list, return directly
                return items if isinstance(items, list) else [items]
            if 'results' in data:
                return data['results'] if isinstance(data['results'], list) else [data['results']]

            # Single object response
            return [data]

        # Unknown format
        logger.warning(f"Unexpected MCP response format: {type(data)}")
        return []

    def _map_item_to_row(
        self,
        item: Dict,
        columns: List[Column]
    ) -> Dict[str, Any]:
        """
        Map MCP response item to virtual table row.

        Extracts values from the MCP item that match the virtual table columns.
        Handles nested paths like 'payload.headers.from'.

        Args:
            item: Single item from MCP response
            columns: Virtual table column definitions

        Returns:
            Dictionary mapping column names to values
        """
        row = {}
        for col in columns:
            # Try to extract value from item
            # Handle both direct keys and nested paths
            value = self._extract_nested_value(item, col.name)
            row[col.name] = value if value is not None else ''
        return row

    def _extract_nested_value(self, item: Dict, path: str) -> Any:
        """
        Extract nested value from dict using dot-notation path.

        Args:
            item: Dictionary to extract from
            path: Dot-separated path (e.g., 'payload.headers.from')

        Returns:
            Extracted value or None if not found

        Example:
            >>> item = {'payload': {'headers': {'from': 'bob@example.com'}}}
            >>> _extract_nested_value(item, 'payload.headers.from')
            'bob@example.com'
        """
        # First try direct key access (most common case)
        if path in item:
            return item[path]

        # Try dot-notation path
        parts = path.split('.')
        value = item
        for part in parts:
            if isinstance(value, dict) and part in value:
                value = value[part]
            else:
                # Path not found
                return None
        return value

    def _format_as_table(
        self,
        rows: List[Dict[str, Any]],
        columns: List[Column]
    ) -> str:
        """
        Format rows as markdown table.

        Creates a markdown table that matches the output format from SQLTools.

        Args:
            rows: List of row dictionaries
            columns: Virtual table column definitions

        Returns:
            Markdown table string
        """
        if not rows:
            return "No results found."

        # Extract column names
        col_names = [c.name for c in columns]

        # Calculate column widths for better formatting
        widths = {name: len(name) for name in col_names}
        for row in rows:
            for col_name in col_names:
                value_str = str(row.get(col_name, ''))
                widths[col_name] = max(widths[col_name], len(value_str))

        # Build header
        header_parts = [name.ljust(widths[name]) for name in col_names]
        table = "| " + " | ".join(header_parts) + " |\n"

        # Build separator
        sep_parts = ['-' * widths[name] for name in col_names]
        table += "| " + " | ".join(sep_parts) + " |\n"

        # Build data rows
        for row in rows:
            values = [str(row.get(col_name, '')).ljust(widths[col_name]) for col_name in col_names]
            table += "| " + " | ".join(values) + " |\n"

        # Add summary
        result_count = len(rows)
        table += f"\n({result_count} row{'s' if result_count != 1 else ''} returned)"

        return table


# Convenience function for direct use
def format_as_sql_result(mcp_result: str, columns: List[Column]) -> str:
    """
    Convenience function to format results without instantiating formatter.

    Args:
        mcp_result: JSON string response from MCP tool execution
        columns: List of Column objects defining the virtual table schema

    Returns:
        Formatted markdown table string
    """
    formatter = ResultFormatter()
    return formatter.format_as_sql_result(mcp_result, columns)
