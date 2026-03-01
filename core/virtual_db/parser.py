"""
SQL WHERE Clause Parser for Virtual Database Queries

This module provides regex-based parsing of SQL WHERE clauses to extract
conditions that can be mapped to MCP tool parameters.

Phase 1 Implementation:
- Supports simple equality conditions (column = 'value')
- Supports boolean conditions (column IS TRUE/FALSE)
- Supports AND separation
- Supports LIMIT clause extraction

Phase 2 Implementation:
- LIKE pattern matching (column LIKE '%value%')
- OR conditions (column = 'a' OR column = 'b')
- IN clauses (column IN ('a', 'b', 'c'))
- Comparison operators (>, <, >=, <=, !=)
- Date handling improvements
"""

import re
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class WhereClauseParser:
    """
    Regex-based WHERE clause parser for Phase 1 and Phase 2.

    Phase 1 Supported patterns:
    - column = 'value' or column = "value"
    - column = value (with type inference)
    - column IS TRUE/FALSE/NULL
    - Multiple conditions with AND

    Phase 2 Supported patterns:
    - column LIKE '%value%' (pattern matching)
    - column IN ('a', 'b', 'c') (multiple values)
    - column > value, column < value, column >= value, column <= value, column != value
    - OR conditions (column = 'a' OR column = 'b')

    NOT supported yet:
    - Complex nested conditions with parentheses
    - BETWEEN operator
    - Subqueries
    """

    def parse_where(self, query: str) -> Dict[str, Any]:
        """
        Parse WHERE clause into column-value pairs with operator support.

        Args:
            query: Full SQL query string

        Returns:
            Dictionary mapping column names to their conditions.
            For simple equality: {column: value}
            For operators: {column: {'operator': 'LIKE', 'value': '%text%'}}
            For OR conditions: {'_or': [{column: value}, {column: value}]}

        Example:
            >>> parser = WhereClauseParser()
            >>> parser.parse_where("SELECT * FROM table WHERE sender = 'bob' AND is_unread IS TRUE")
            {'sender': 'bob', 'is_unread': True}
            >>> parser.parse_where("WHERE subject LIKE '%invoice%'")
            {'subject': {'operator': 'LIKE', 'value': '%invoice%'}}
        """
        conditions = {}

        # Extract WHERE clause
        where_match = re.search(
            r'\bWHERE\s+(.+?)(?:\s+LIMIT|\s+ORDER\s+BY|\s*$)',
            query,
            re.IGNORECASE | re.DOTALL
        )

        if not where_match:
            logger.debug("No WHERE clause found in query")
            return conditions

        where_clause = where_match.group(1).strip()
        logger.debug(f"Extracted WHERE clause: {where_clause}")

        # Check for OR conditions (Phase 2)
        if re.search(r'\s+OR\s+', where_clause, re.IGNORECASE):
            return self._parse_or_conditions(where_clause)

        # Split by AND
        parts = re.split(r'\s+AND\s+', where_clause, flags=re.IGNORECASE)

        for part in parts:
            part = part.strip()
            parsed = self._parse_single_condition(part)
            if parsed:
                col, val = parsed
                conditions[col] = val

        return conditions

    def _parse_single_condition(self, condition: str):
        """
        Parse a single WHERE condition.

        Returns:
            Tuple of (column_name, value) or None if parsing failed
        """
        # Pattern 1: LIKE operator (Phase 2)
        match = re.match(
            r"(\w+)\s+LIKE\s+['\"](.+?)['\"]",
            condition,
            re.IGNORECASE
        )
        if match:
            col = match.group(1)
            pattern = match.group(2)
            logger.debug(f"Parsed LIKE: {col} LIKE '{pattern}'")
            return (col, {'operator': 'LIKE', 'value': pattern})

        # Pattern 2: IN clause (Phase 2)
        match = re.match(
            r"(\w+)\s+IN\s+\((.+?)\)",
            condition,
            re.IGNORECASE
        )
        if match:
            col = match.group(1)
            values_str = match.group(2)
            # Extract quoted values
            values = re.findall(r"['\"]([^'\"]+)['\"]", values_str)
            # Also try unquoted values if no quoted ones found
            if not values:
                values = [v.strip() for v in values_str.split(',')]
            values = [self._infer_type(v) for v in values]
            logger.debug(f"Parsed IN: {col} IN {values}")
            return (col, {'operator': 'IN', 'values': values})

        # Pattern 3: Comparison operators (Phase 2) - >=, <=, !=, >, <
        match = re.match(
            r"(\w+)\s*(>=|<=|!=|<>|>|<)\s*(?:['\"](.*?)['\"]|(\S+))",
            condition,
            re.IGNORECASE
        )
        if match:
            col = match.group(1)
            op = match.group(2)
            # Normalize != and <>
            if op in ('!=', '<>'):
                op = '!='
            val = match.group(3) if match.group(3) is not None else match.group(4)
            val = self._infer_type(val)
            logger.debug(f"Parsed comparison: {col} {op} {val}")
            return (col, {'operator': op, 'value': val})

        # Pattern 4: Simple equality - column = 'value'
        match = re.match(
            r"(\w+)\s*=\s*(?:['\"](.*?)['\"]|(\S+))",
            condition,
            re.IGNORECASE
        )
        if match:
            col = match.group(1)
            val = match.group(2) if match.group(2) is not None else match.group(3)
            val = self._infer_type(val)
            logger.debug(f"Parsed equality: {col} = {val}")
            return (col, val)

        # Pattern 5: IS TRUE/FALSE/NULL
        match = re.match(
            r"(\w+)\s+IS\s+(TRUE|FALSE|NULL)",
            condition,
            re.IGNORECASE
        )
        if match:
            col = match.group(1)
            val = match.group(2).upper()
            if val == 'TRUE':
                result = True
            elif val == 'FALSE':
                result = False
            else:  # NULL
                result = None
            logger.debug(f"Parsed boolean/null: {col} IS {val}")
            return (col, result)

        # If no pattern matched, log warning
        logger.warning(f"Could not parse WHERE condition: {condition}")
        return None

    def _parse_or_conditions(self, where_clause: str) -> Dict[str, Any]:
        """
        Parse WHERE clause with OR conditions (Phase 2).

        Args:
            where_clause: WHERE clause string with OR operators

        Returns:
            Dictionary with '_or' key containing list of condition dictionaries
        """
        # Split by OR
        or_parts = re.split(r'\s+OR\s+', where_clause, flags=re.IGNORECASE)

        or_conditions = []
        for part in or_parts:
            part = part.strip()

            # Check if this OR part has AND conditions
            if re.search(r'\s+AND\s+', part, re.IGNORECASE):
                and_parts = re.split(r'\s+AND\s+', part, flags=re.IGNORECASE)
                and_dict = {}
                for and_part in and_parts:
                    parsed = self._parse_single_condition(and_part.strip())
                    if parsed:
                        col, val = parsed
                        and_dict[col] = val
                or_conditions.append(and_dict)
            else:
                # Single condition
                parsed = self._parse_single_condition(part)
                if parsed:
                    col, val = parsed
                    or_conditions.append({col: val})

        logger.debug(f"Parsed OR conditions: {or_conditions}")
        return {'_or': or_conditions}

    def extract_limit(self, query: str) -> Optional[int]:
        """
        Extract LIMIT value from SQL query.

        Args:
            query: Full SQL query string

        Returns:
            Limit value as integer, or None if not found

        Example:
            >>> parser = WhereClauseParser()
            >>> parser.extract_limit("SELECT * FROM table LIMIT 5")
            5
        """
        match = re.search(r'\bLIMIT\s+(\d+)', query, re.IGNORECASE)
        if match:
            limit = int(match.group(1))
            logger.debug(f"Extracted LIMIT: {limit}")
            return limit
        return None

    def extract_table_name(self, query: str) -> Optional[str]:
        """
        Extract primary table name from FROM clause.

        Args:
            query: Full SQL query string

        Returns:
            Table name, or None if not found

        Example:
            >>> parser = WhereClauseParser()
            >>> parser.extract_table_name("SELECT * FROM gmail_emails WHERE id = 1")
            'gmail_emails'
        """
        match = re.search(r'\bFROM\s+(\w+)', query, re.IGNORECASE)
        if match:
            table = match.group(1)
            logger.debug(f"Extracted table name: {table}")
            return table
        return None

    def extract_tables(self, query: str) -> list[str]:
        """
        Extract all table names from FROM and JOIN clauses.

        Args:
            query: Full SQL query string

        Returns:
            List of table names

        Example:
            >>> parser = WhereClauseParser()
            >>> parser.extract_tables("SELECT * FROM table1 JOIN table2 ON ...")
            ['table1', 'table2']
        """
        tables = []

        # Find FROM table
        from_match = re.search(r'\bFROM\s+(\w+)', query, re.IGNORECASE)
        if from_match:
            tables.append(from_match.group(1))

        # Find JOIN tables
        join_matches = re.finditer(r'\bJOIN\s+(\w+)', query, re.IGNORECASE)
        for match in join_matches:
            tables.append(match.group(1))

        logger.debug(f"Extracted tables: {tables}")
        return tables

    def _infer_type(self, value: str) -> Any:
        """
        Infer Python type from string value.

        Args:
            value: String value to convert

        Returns:
            Converted value with appropriate type
        """
        if value is None:
            return None

        # Check for boolean strings
        if value.lower() == 'true':
            return True
        if value.lower() == 'false':
            return False

        # Check for null
        if value.lower() == 'null':
            return None

        # Try to parse as integer
        if value.isdigit():
            return int(value)

        # Try to parse as float
        try:
            if '.' in value:
                return float(value)
        except ValueError:
            pass

        # Default to string
        return value


# Convenience function for direct use
def parse_where(query: str) -> Dict[str, Any]:
    """
    Convenience function to parse WHERE clause without instantiating parser.

    Args:
        query: Full SQL query string

    Returns:
        Dictionary mapping column names to their values
    """
    parser = WhereClauseParser()
    return parser.parse_where(query)
