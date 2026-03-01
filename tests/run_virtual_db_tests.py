"""
Simple test runner for Virtual DB components (no pytest required)
"""

import sys
import json
from unittest.mock import Mock

# Add parent directory to path
sys.path.insert(0, 'c:\\Users\\p\\Downloads\\text-2-sql_openanalyst-main\\text-2-sql_openanalyst-main')

from core.virtual_db.parser import WhereClauseParser, parse_where
from core.virtual_db.formatter import ResultFormatter, format_as_sql_result
from core.virtual_db.executor import VirtualQueryExecutor
from core.virtual_db.schema import GMAIL_EMAILS, Column


def run_tests():
    """Run all tests and report results."""
    passed = 0
    failed = 0

    print("=" * 70)
    print("VIRTUAL DB UNIT TESTS")
    print("=" * 70)

    # Test 1: WHERE Parser - Simple Equality
    print("\n[TEST 1] WHERE Parser - Simple Equality")
    try:
        parser = WhereClauseParser()
        query = "SELECT * FROM gmail_emails WHERE sender = 'bob@example.com'"
        conditions = parser.parse_where(query)
        assert conditions == {'sender': 'bob@example.com'}, f"Expected {{'sender': 'bob@example.com'}}, got {conditions}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 2: WHERE Parser - Boolean
    print("\n[TEST 2] WHERE Parser - Boolean IS TRUE")
    try:
        parser = WhereClauseParser()
        query = "SELECT * FROM gmail_emails WHERE is_unread IS TRUE"
        conditions = parser.parse_where(query)
        assert conditions == {'is_unread': True}, f"Expected {{'is_unread': True}}, got {conditions}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 3: WHERE Parser - Multiple Conditions
    print("\n[TEST 3] WHERE Parser - Multiple Conditions with AND")
    try:
        parser = WhereClauseParser()
        query = "SELECT * FROM gmail_emails WHERE sender = 'bob@example.com' AND is_unread IS TRUE"
        conditions = parser.parse_where(query)
        expected = {'sender': 'bob@example.com', 'is_unread': True}
        assert conditions == expected, f"Expected {expected}, got {conditions}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 4: LIMIT Extraction
    print("\n[TEST 4] LIMIT Extraction")
    try:
        parser = WhereClauseParser()
        query = "SELECT * FROM table WHERE id = 1 LIMIT 5"
        limit = parser.extract_limit(query)
        assert limit == 5, f"Expected 5, got {limit}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 5: Table Name Extraction
    print("\n[TEST 5] Table Name Extraction")
    try:
        parser = WhereClauseParser()
        query = "SELECT * FROM gmail_emails WHERE id = 1"
        table = parser.extract_table_name(query)
        assert table == 'gmail_emails', f"Expected 'gmail_emails', got {table}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 6: Result Formatter - Simple Result
    print("\n[TEST 6] Result Formatter - Simple Result")
    try:
        formatter = ResultFormatter()
        mcp_result = json.dumps({
            "messages": [
                {"id": "1", "sender": "bob@example.com", "snippet": "Hello"}
            ]
        })
        result = formatter.format_as_sql_result(mcp_result, GMAIL_EMAILS.columns)
        assert "| id" in result, "Expected '| id' in result"
        assert "bob@example.com" in result, "Expected 'bob@example.com' in result"
        assert "(1 row returned)" in result, "Expected '(1 row returned)' in result"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 7: Result Formatter - Empty Result
    print("\n[TEST 7] Result Formatter - Empty Result")
    try:
        formatter = ResultFormatter()
        mcp_result = json.dumps({"messages": []})
        result = formatter.format_as_sql_result(mcp_result, GMAIL_EMAILS.columns)
        assert "No results found" in result, "Expected 'No results found' in result"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 8: Virtual Query Executor - Parameter Mapping
    print("\n[TEST 8] Virtual Query Executor - Parameter Mapping")
    try:
        mock_toolkit = Mock()
        executor = VirtualQueryExecutor(mock_toolkit)
        conditions = {'sender': 'bob@example.com', 'is_unread': True}
        params = executor._map_to_mcp_params(
            conditions,
            GMAIL_EMAILS.arg_mapping,
            limit=5
        )
        assert params['from'] == 'bob@example.com', f"Expected from='bob@example.com', got {params.get('from')}"
        assert 'is:unread' in params['q'], f"Expected 'is:unread' in q, got {params.get('q')}"
        assert params['max_results'] == 5, f"Expected max_results=5, got {params.get('max_results')}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 9: Gmail Filter Building - Boolean True
    print("\n[TEST 9] Gmail Filter Building - Boolean True")
    try:
        mock_toolkit = Mock()
        executor = VirtualQueryExecutor(mock_toolkit)
        filter_str = executor._build_gmail_filter('is:unread', True)
        assert filter_str == 'is:unread', f"Expected 'is:unread', got {filter_str}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 10: Gmail Filter Building - Boolean False
    print("\n[TEST 10] Gmail Filter Building - Boolean False")
    try:
        mock_toolkit = Mock()
        executor = VirtualQueryExecutor(mock_toolkit)
        filter_str = executor._build_gmail_filter('is:unread', False)
        assert filter_str is None, f"Expected None, got {filter_str}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Summary
    print("\n" + "=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    print(f"Total Tests: {passed + failed}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    if failed == 0:
        print("\n[SUCCESS] ALL TESTS PASSED!")
        return 0
    else:
        print(f"\n[WARNING] {failed} TEST(S) FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(run_tests())
