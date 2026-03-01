"""
Unit Tests for Virtual Database Layer

Tests for all components of the virtual DB implementation:
- WhereClauseParser
- ResultFormatter
- VirtualQueryExecutor
- VirtualSQLTools
"""

import json
import pytest
from unittest.mock import Mock, MagicMock, patch

from core.virtual_db.parser import WhereClauseParser, parse_where
from core.virtual_db.formatter import ResultFormatter, format_as_sql_result
from core.virtual_db.executor import VirtualQueryExecutor, UnsupportedQueryError
from core.virtual_db.virtual_sql_tools import VirtualSQLTools
from core.virtual_db.schema import GMAIL_EMAILS, SLACK_MESSAGES, Column


class TestWhereClauseParser:
    """Test suite for WHERE clause parsing."""

    def setup_method(self):
        """Setup for each test."""
        self.parser = WhereClauseParser()

    def test_parse_simple_equality(self):
        """Test parsing simple equality condition."""
        query = "SELECT * FROM gmail_emails WHERE sender = 'bob@example.com'"
        conditions = self.parser.parse_where(query)
        assert conditions == {'sender': 'bob@example.com'}

    def test_parse_quoted_values(self):
        """Test parsing values with different quote styles."""
        # Single quotes
        query1 = "SELECT * FROM table WHERE col = 'value'"
        assert self.parser.parse_where(query1) == {'col': 'value'}

        # Double quotes
        query2 = 'SELECT * FROM table WHERE col = "value"'
        assert self.parser.parse_where(query2) == {'col': 'value'}

    def test_parse_unquoted_value(self):
        """Test parsing unquoted numeric values."""
        query = "SELECT * FROM table WHERE id = 123"
        conditions = self.parser.parse_where(query)
        assert conditions == {'id': 123}

    def test_parse_boolean_true(self):
        """Test parsing IS TRUE condition."""
        query = "SELECT * FROM gmail_emails WHERE is_unread IS TRUE"
        conditions = self.parser.parse_where(query)
        assert conditions == {'is_unread': True}

    def test_parse_boolean_false(self):
        """Test parsing IS FALSE condition."""
        query = "SELECT * FROM table WHERE active IS FALSE"
        conditions = self.parser.parse_where(query)
        assert conditions == {'active': False}

    def test_parse_null_condition(self):
        """Test parsing IS NULL condition."""
        query = "SELECT * FROM table WHERE value IS NULL"
        conditions = self.parser.parse_where(query)
        assert conditions == {'value': None}

    def test_parse_multiple_conditions_and(self):
        """Test parsing multiple conditions with AND."""
        query = "SELECT * FROM gmail_emails WHERE sender = 'bob@example.com' AND is_unread IS TRUE"
        conditions = self.parser.parse_where(query)
        assert conditions == {'sender': 'bob@example.com', 'is_unread': True}

    def test_parse_three_conditions(self):
        """Test parsing three conditions."""
        query = "SELECT * FROM table WHERE a = 1 AND b = 'test' AND c IS TRUE"
        conditions = self.parser.parse_where(query)
        assert conditions == {'a': 1, 'b': 'test', 'c': True}

    def test_parse_no_where_clause(self):
        """Test query without WHERE clause."""
        query = "SELECT * FROM table"
        conditions = self.parser.parse_where(query)
        assert conditions == {}

    def test_parse_where_with_limit(self):
        """Test WHERE parsing when LIMIT is present."""
        query = "SELECT * FROM table WHERE id = 5 LIMIT 10"
        conditions = self.parser.parse_where(query)
        assert conditions == {'id': 5}

    def test_extract_limit(self):
        """Test LIMIT extraction."""
        query = "SELECT * FROM table WHERE id = 1 LIMIT 5"
        limit = self.parser.extract_limit(query)
        assert limit == 5

    def test_extract_limit_no_limit(self):
        """Test LIMIT extraction when no LIMIT present."""
        query = "SELECT * FROM table WHERE id = 1"
        limit = self.parser.extract_limit(query)
        assert limit is None

    def test_extract_table_name(self):
        """Test table name extraction."""
        query = "SELECT * FROM gmail_emails WHERE id = 1"
        table = self.parser.extract_table_name(query)
        assert table == 'gmail_emails'

    def test_extract_tables_single(self):
        """Test extracting single table from FROM clause."""
        query = "SELECT * FROM gmail_emails WHERE id = 1"
        tables = self.parser.extract_tables(query)
        assert tables == ['gmail_emails']

    def test_extract_tables_with_join(self):
        """Test extracting multiple tables from JOIN."""
        query = "SELECT * FROM table1 JOIN table2 ON table1.id = table2.id"
        tables = self.parser.extract_tables(query)
        assert tables == ['table1', 'table2']

    def test_type_inference_integer(self):
        """Test type inference for integers."""
        assert self.parser._infer_type('123') == 123
        assert isinstance(self.parser._infer_type('123'), int)

    def test_type_inference_float(self):
        """Test type inference for floats."""
        assert self.parser._infer_type('123.45') == 123.45
        assert isinstance(self.parser._infer_type('123.45'), float)

    def test_type_inference_boolean(self):
        """Test type inference for booleans."""
        assert self.parser._infer_type('true') is True
        assert self.parser._infer_type('false') is False
        assert self.parser._infer_type('TRUE') is True
        assert self.parser._infer_type('FALSE') is False

    def test_type_inference_null(self):
        """Test type inference for null."""
        assert self.parser._infer_type('null') is None
        assert self.parser._infer_type('NULL') is None

    def test_type_inference_string(self):
        """Test type inference for strings."""
        assert self.parser._infer_type('hello') == 'hello'
        assert isinstance(self.parser._infer_type('hello'), str)

    def test_convenience_function(self):
        """Test parse_where convenience function."""
        query = "SELECT * FROM table WHERE id = 1"
        conditions = parse_where(query)
        assert conditions == {'id': 1}


class TestResultFormatter:
    """Test suite for result formatting."""

    def setup_method(self):
        """Setup for each test."""
        self.formatter = ResultFormatter()

    def test_format_simple_result(self):
        """Test formatting simple MCP result."""
        mcp_result = json.dumps({
            "messages": [
                {"id": "1", "sender": "bob@example.com", "snippet": "Hello"}
            ]
        })
        result = self.formatter.format_as_sql_result(mcp_result, GMAIL_EMAILS.columns)

        assert "| id" in result
        assert "| sender" in result
        assert "| snippet" in result
        assert "bob@example.com" in result
        assert "Hello" in result
        assert "(1 row returned)" in result

    def test_format_multiple_rows(self):
        """Test formatting multiple rows."""
        mcp_result = json.dumps({
            "messages": [
                {"id": "1", "sender": "bob@example.com"},
                {"id": "2", "sender": "alice@example.com"}
            ]
        })
        result = self.formatter.format_as_sql_result(mcp_result, GMAIL_EMAILS.columns)

        assert "bob@example.com" in result
        assert "alice@example.com" in result
        assert "(2 rows returned)" in result

    def test_format_empty_result(self):
        """Test formatting empty result."""
        mcp_result = json.dumps({"messages": []})
        result = self.formatter.format_as_sql_result(mcp_result, GMAIL_EMAILS.columns)
        assert "No results found" in result

    def test_format_list_response(self):
        """Test formatting direct list response."""
        mcp_result = json.dumps([
            {"id": "1", "text": "Hello"},
            {"id": "2", "text": "World"}
        ])
        columns = [Column("id", "TEXT", "ID"), Column("text", "TEXT", "Text")]
        result = self.formatter.format_as_sql_result(mcp_result, columns)

        assert "Hello" in result
        assert "World" in result

    def test_format_items_wrapper(self):
        """Test formatting with 'items' wrapper."""
        mcp_result = json.dumps({
            "items": [{"id": "1", "text": "Test"}]
        })
        columns = [Column("id", "TEXT", "ID"), Column("text", "TEXT", "Text")]
        result = self.formatter.format_as_sql_result(mcp_result, columns)

        assert "Test" in result

    def test_format_invalid_json(self):
        """Test formatting invalid JSON."""
        mcp_result = "This is not JSON"
        result = self.formatter.format_as_sql_result(mcp_result, GMAIL_EMAILS.columns)
        assert "Raw MCP Response" in result

    def test_extract_nested_value(self):
        """Test extracting nested values."""
        item = {
            "payload": {
                "headers": {
                    "from": "bob@example.com"
                }
            }
        }
        value = self.formatter._extract_nested_value(item, "payload.headers.from")
        assert value == "bob@example.com"

    def test_extract_direct_value(self):
        """Test extracting direct key value."""
        item = {"id": "123", "name": "Test"}
        assert self.formatter._extract_nested_value(item, "id") == "123"
        assert self.formatter._extract_nested_value(item, "name") == "Test"

    def test_extract_missing_value(self):
        """Test extracting non-existent value."""
        item = {"id": "123"}
        value = self.formatter._extract_nested_value(item, "nonexistent")
        assert value is None

    def test_convenience_function(self):
        """Test format_as_sql_result convenience function."""
        mcp_result = json.dumps({"messages": [{"id": "1"}]})
        result = format_as_sql_result(mcp_result, GMAIL_EMAILS.columns)
        assert "| id" in result


class TestVirtualQueryExecutor:
    """Test suite for virtual query executor."""

    def setup_method(self):
        """Setup for each test."""
        self.mock_toolkit = Mock()
        self.executor = VirtualQueryExecutor(self.mock_toolkit)

    def test_map_simple_condition_to_params(self):
        """Test mapping simple WHERE condition to MCP params."""
        conditions = {'sender': 'bob@example.com'}
        params = self.executor._map_to_mcp_params(
            conditions,
            GMAIL_EMAILS.arg_mapping,
            limit=None
        )
        assert params == {'from': 'bob@example.com'}

    def test_map_boolean_filter(self):
        """Test mapping boolean condition to Gmail filter."""
        conditions = {'is_unread': True}
        params = self.executor._map_to_mcp_params(
            conditions,
            GMAIL_EMAILS.arg_mapping,
            limit=None
        )
        assert params == {'q': 'is:unread'}

    def test_map_multiple_conditions(self):
        """Test mapping multiple conditions."""
        conditions = {'sender': 'bob@example.com', 'is_unread': True}
        params = self.executor._map_to_mcp_params(
            conditions,
            GMAIL_EMAILS.arg_mapping,
            limit=5
        )
        assert params['from'] == 'bob@example.com'
        assert 'is:unread' in params['q']
        assert params['max_results'] == 5

    def test_map_with_limit(self):
        """Test mapping with LIMIT clause."""
        conditions = {}
        params = self.executor._map_to_mcp_params(
            conditions,
            GMAIL_EMAILS.arg_mapping,
            limit=10
        )
        assert params == {'max_results': 10}

    def test_build_gmail_filter_boolean_true(self):
        """Test building Gmail filter for boolean TRUE."""
        filter_str = self.executor._build_gmail_filter('is:unread', True)
        assert filter_str == 'is:unread'

    def test_build_gmail_filter_boolean_false(self):
        """Test building Gmail filter for boolean FALSE."""
        filter_str = self.executor._build_gmail_filter('is:unread', False)
        assert filter_str is None

    def test_build_gmail_filter_with_value(self):
        """Test building Gmail filter with value."""
        filter_str = self.executor._build_gmail_filter('from:', 'bob@example.com')
        assert filter_str == 'from:bob@example.com'

    def test_is_gmail_query_filter(self):
        """Test detecting Gmail query filters."""
        assert self.executor._is_gmail_query_filter('is:unread') is True
        assert self.executor._is_gmail_query_filter('from:') is True
        assert self.executor._is_gmail_query_filter('subject:') is True
        assert self.executor._is_gmail_query_filter('regular_param') is False

    def test_execute_virtual_query_success(self):
        """Test successful virtual query execution."""
        # Mock MCP response
        self.mock_toolkit.execute_action.return_value = json.dumps({
            "messages": [{"id": "1", "sender": "bob@example.com", "snippet": "Test"}]
        })

        query = "SELECT * FROM gmail_emails WHERE sender = 'bob@example.com' LIMIT 5"
        result = self.executor.execute(query)

        # Verify MCP was called correctly
        self.mock_toolkit.execute_action.assert_called_once()
        call_args = self.mock_toolkit.execute_action.call_args
        assert call_args[0][0] == 'GMAIL_FETCH_EMAILS'

        # Verify result format
        assert "bob@example.com" in result
        assert "| id" in result

    def test_execute_unknown_table(self):
        """Test execution with unknown virtual table."""
        query = "SELECT * FROM unknown_table WHERE id = 1"
        result = self.executor.execute(query)
        assert "not found in registry" in result

    def test_execute_no_table(self):
        """Test execution with no table in query."""
        query = "SELECT 1"
        result = self.executor.execute(query)
        assert "Error" in result or "not supported" in result.lower()


class TestVirtualSQLTools:
    """Test suite for VirtualSQLTools query router."""

    def setup_method(self):
        """Setup for each test."""
        self.mock_compose_toolkit = Mock()
        self.virtual_tools = VirtualSQLTools(
            db_url="postgresql://test",
            compose_toolkit=self.mock_compose_toolkit
        )

    def test_detect_virtual_query(self):
        """Test detection of virtual table query."""
        tables = ['gmail_emails']
        assert self.virtual_tools._is_virtual_query(tables) is True

    def test_detect_real_query(self):
        """Test detection of real table query."""
        tables = ['customers', 'orders']
        assert self.virtual_tools._is_real_query(tables) is True

    def test_detect_hybrid_query(self):
        """Test detection of hybrid query."""
        tables = ['gmail_emails', 'customers']
        is_virtual = self.virtual_tools._is_virtual_query(tables)
        is_real = self.virtual_tools._is_real_query(tables)
        assert is_virtual is False  # Not all virtual
        assert is_real is True  # Contains real table

    def test_route_virtual_query(self):
        """Test routing of virtual query."""
        # Mock the virtual executor
        self.mock_compose_toolkit.execute_action.return_value = json.dumps({
            "messages": [{"id": "1"}]
        })

        query = "SELECT * FROM gmail_emails WHERE id = 1"
        result = self.virtual_tools.run_sql_query(query)

        # Should call MCP toolkit
        self.mock_compose_toolkit.execute_action.assert_called_once()

    @patch('core.virtual_db.virtual_sql_tools.SQLTools')
    def test_route_real_query(self, mock_sql_tools_class):
        """Test routing of real database query."""
        # Mock SQLTools instance
        mock_sql_tools_instance = Mock()
        mock_sql_tools_instance.run_sql_query.return_value = "Real DB result"
        mock_sql_tools_class.return_value = mock_sql_tools_instance

        # Create tools with mocked SQLTools
        tools = VirtualSQLTools(
            db_url="postgresql://test",
            compose_toolkit=self.mock_compose_toolkit
        )
        tools.real_db = mock_sql_tools_instance

        query = "SELECT * FROM customers LIMIT 10"
        result = tools.run_sql_query(query)

        # Should call real DB
        mock_sql_tools_instance.run_sql_query.assert_called_once_with(query)
        assert result == "Real DB result"

    def test_hybrid_query_error(self):
        """Test error message for hybrid queries."""
        tables = ['gmail_emails', 'customers']
        error = self.virtual_tools._format_hybrid_error(tables)

        assert "Hybrid queries not supported" in error
        assert "gmail_emails" in error
        assert "customers" in error


class TestIntegration:
    """Integration tests for full query execution flow."""

    def test_end_to_end_virtual_query(self):
        """Test complete flow from SQL to MCP to formatted result."""
        # Mock ComposeIO toolkit
        mock_toolkit = Mock()
        mock_toolkit.execute_action.return_value = json.dumps({
            "messages": [
                {"id": "1", "sender": "bob@example.com", "snippet": "Test email"},
                {"id": "2", "sender": "alice@example.com", "snippet": "Another email"}
            ]
        })

        # Create virtual tools
        tools = VirtualSQLTools(
            db_url="postgresql://test",
            compose_toolkit=mock_toolkit
        )

        # Execute query
        query = "SELECT * FROM gmail_emails WHERE sender = 'bob@example.com' AND is_unread IS TRUE LIMIT 5"
        result = tools.run_sql_query(query)

        # Verify MCP call
        mock_toolkit.execute_action.assert_called_once()
        call_args = mock_toolkit.execute_action.call_args
        assert call_args[0][0] == 'GMAIL_FETCH_EMAILS'

        # Verify params
        params = json.loads(call_args[0][1])
        assert params['from'] == 'bob@example.com'
        assert 'is:unread' in params['q']
        assert params['max_results'] == 5

        # Verify result format
        assert "| id" in result
        assert "bob@example.com" in result or "alice@example.com" in result


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])
