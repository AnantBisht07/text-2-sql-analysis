"""
Phase 2 Unit Tests for Virtual DB Components

Tests for enhanced WHERE clause parsing:
- LIKE pattern matching
- OR conditions
- IN clauses
- Comparison operators (>, <, >=, <=, !=)
- Date handling
"""

import sys
import json
from unittest.mock import Mock

# Add parent directory to path
sys.path.insert(0, 'c:\\Users\\p\\Downloads\\text-2-sql_openanalyst-main\\text-2-sql_openanalyst-main')

from core.virtual_db.parser import WhereClauseParser
from core.virtual_db.executor import VirtualQueryExecutor
from core.virtual_db.schema import GMAIL_EMAILS


def run_phase2_tests():
    """Run all Phase 2 tests and report results."""
    passed = 0
    failed = 0

    print("=" * 70)
    print("VIRTUAL DB PHASE 2 UNIT TESTS")
    print("=" * 70)

    # Test 1: LIKE Pattern - Basic
    print("\n[TEST 1] LIKE Pattern - Basic")
    try:
        parser = WhereClauseParser()
        query = "SELECT * FROM gmail_emails WHERE subject LIKE '%invoice%'"
        conditions = parser.parse_where(query)
        assert 'subject' in conditions, f"Expected 'subject' in conditions, got {conditions}"
        assert conditions['subject']['operator'] == 'LIKE', f"Expected LIKE operator, got {conditions['subject']}"
        assert conditions['subject']['value'] == '%invoice%', f"Expected '%invoice%', got {conditions['subject']['value']}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 2: LIKE Pattern - With AND
    print("\n[TEST 2] LIKE Pattern - With AND")
    try:
        parser = WhereClauseParser()
        query = "SELECT * FROM gmail_emails WHERE subject LIKE '%meeting%' AND is_unread IS TRUE"
        conditions = parser.parse_where(query)
        assert 'subject' in conditions, "Expected 'subject' in conditions"
        assert conditions['subject']['operator'] == 'LIKE', "Expected LIKE operator"
        assert conditions['is_unread'] == True, f"Expected is_unread=True, got {conditions.get('is_unread')}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 3: IN Clause - String Values
    print("\n[TEST 3] IN Clause - String Values")
    try:
        parser = WhereClauseParser()
        query = "SELECT * FROM gmail_emails WHERE sender IN ('alice@example.com', 'bob@example.com')"
        conditions = parser.parse_where(query)
        assert 'sender' in conditions, "Expected 'sender' in conditions"
        assert conditions['sender']['operator'] == 'IN', "Expected IN operator"
        assert 'alice@example.com' in conditions['sender']['values'], "Expected alice@example.com in values"
        assert 'bob@example.com' in conditions['sender']['values'], "Expected bob@example.com in values"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 4: IN Clause - Numeric Values
    print("\n[TEST 4] IN Clause - Numeric Values")
    try:
        parser = WhereClauseParser()
        query = "SELECT * FROM table WHERE id IN (1, 2, 3)"
        conditions = parser.parse_where(query)
        assert 'id' in conditions, "Expected 'id' in conditions"
        assert conditions['id']['operator'] == 'IN', "Expected IN operator"
        assert 1 in conditions['id']['values'], "Expected 1 in values"
        assert 3 in conditions['id']['values'], "Expected 3 in values"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 5: Comparison Operator - Greater Than
    print("\n[TEST 5] Comparison Operator - Greater Than")
    try:
        parser = WhereClauseParser()
        query = "SELECT * FROM gmail_emails WHERE date > '2024-01-01'"
        conditions = parser.parse_where(query)
        assert 'date' in conditions, "Expected 'date' in conditions"
        assert conditions['date']['operator'] == '>', "Expected > operator"
        assert conditions['date']['value'] == '2024-01-01', f"Expected '2024-01-01', got {conditions['date']['value']}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 6: Comparison Operator - Less Than or Equal
    print("\n[TEST 6] Comparison Operator - Less Than or Equal")
    try:
        parser = WhereClauseParser()
        query = "SELECT * FROM table WHERE count <= 10"
        conditions = parser.parse_where(query)
        assert 'count' in conditions, "Expected 'count' in conditions"
        assert conditions['count']['operator'] == '<=', "Expected <= operator"
        assert conditions['count']['value'] == 10, f"Expected 10, got {conditions['count']['value']}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 7: Comparison Operator - Not Equal
    print("\n[TEST 7] Comparison Operator - Not Equal")
    try:
        parser = WhereClauseParser()
        query = "SELECT * FROM table WHERE status != 'deleted'"
        conditions = parser.parse_where(query)
        assert 'status' in conditions, "Expected 'status' in conditions"
        assert conditions['status']['operator'] == '!=', "Expected != operator"
        assert conditions['status']['value'] == 'deleted', f"Expected 'deleted', got {conditions['status']['value']}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 8: OR Condition - Simple
    print("\n[TEST 8] OR Condition - Simple")
    try:
        parser = WhereClauseParser()
        query = "SELECT * FROM gmail_emails WHERE sender = 'alice@example.com' OR sender = 'bob@example.com'"
        conditions = parser.parse_where(query)
        assert '_or' in conditions, "Expected '_or' key in conditions"
        assert len(conditions['_or']) == 2, f"Expected 2 OR conditions, got {len(conditions['_or'])}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 9: OR Condition - With AND
    print("\n[TEST 9] OR Condition - With AND")
    try:
        parser = WhereClauseParser()
        query = "SELECT * FROM gmail_emails WHERE sender = 'alice' AND is_unread IS TRUE OR sender = 'bob'"
        conditions = parser.parse_where(query)
        assert '_or' in conditions, "Expected '_or' key in conditions"
        # First OR group should have both sender and is_unread
        first_group = conditions['_or'][0]
        assert 'sender' in first_group, "Expected 'sender' in first OR group"
        assert 'is_unread' in first_group, "Expected 'is_unread' in first OR group"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 10: MCP Param Mapping - LIKE to Gmail Query
    print("\n[TEST 10] MCP Param Mapping - LIKE to Gmail Query")
    try:
        mock_toolkit = Mock()
        executor = VirtualQueryExecutor(mock_toolkit)
        conditions = {'subject': {'operator': 'LIKE', 'value': '%invoice%'}}
        params = executor._map_to_mcp_params(
            conditions,
            GMAIL_EMAILS.arg_mapping,
            limit=5
        )
        assert 'q' in params, f"Expected 'q' in params, got {params}"
        assert 'invoice' in params['q'], f"Expected 'invoice' in q, got {params['q']}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 11: MCP Param Mapping - IN to Gmail OR Query
    print("\n[TEST 11] MCP Param Mapping - IN to Gmail OR Query")
    try:
        mock_toolkit = Mock()
        executor = VirtualQueryExecutor(mock_toolkit)
        conditions = {'sender': {'operator': 'IN', 'values': ['alice@example.com', 'bob@example.com']}}
        params = executor._map_to_mcp_params(
            conditions,
            GMAIL_EMAILS.arg_mapping,
            limit=5
        )
        assert 'q' in params, f"Expected 'q' in params, got {params}"
        assert 'OR' in params['q'], f"Expected 'OR' in q, got {params['q']}"
        assert 'alice@example.com' in params['q'], f"Expected 'alice@example.com' in q, got {params['q']}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 12: MCP Param Mapping - Date Comparison (after:)
    print("\n[TEST 12] MCP Param Mapping - Date Comparison (after:)")
    try:
        mock_toolkit = Mock()
        executor = VirtualQueryExecutor(mock_toolkit)
        conditions = {'date': {'operator': '>', 'value': '2024-01-01'}}
        params = executor._map_to_mcp_params(
            conditions,
            GMAIL_EMAILS.arg_mapping,
            limit=5
        )
        assert 'q' in params, f"Expected 'q' in params, got {params}"
        assert 'after:2024-01-01' in params['q'], f"Expected 'after:2024-01-01' in q, got {params['q']}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 13: MCP Param Mapping - Date Comparison (before:)
    print("\n[TEST 13] MCP Param Mapping - Date Comparison (before:)")
    try:
        mock_toolkit = Mock()
        executor = VirtualQueryExecutor(mock_toolkit)
        conditions = {'date': {'operator': '<', 'value': '2024-12-31'}}
        params = executor._map_to_mcp_params(
            conditions,
            GMAIL_EMAILS.arg_mapping,
            limit=5
        )
        assert 'q' in params, f"Expected 'q' in params, got {params}"
        assert 'before:2024-12-31' in params['q'], f"Expected 'before:2024-12-31' in q, got {params['q']}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 14: MCP Param Mapping - OR Conditions
    print("\n[TEST 14] MCP Param Mapping - OR Conditions")
    try:
        mock_toolkit = Mock()
        executor = VirtualQueryExecutor(mock_toolkit)
        conditions = {'_or': [{'sender': 'alice'}, {'sender': 'bob'}]}
        params = executor._map_to_mcp_params(
            conditions,
            GMAIL_EMAILS.arg_mapping,
            limit=5
        )
        assert 'q' in params, f"Expected 'q' in params, got {params}"
        assert 'OR' in params['q'], f"Expected 'OR' in q, got {params['q']}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 15: Complex Query - Multiple Operators
    print("\n[TEST 15] Complex Query - Multiple Operators")
    try:
        parser = WhereClauseParser()
        query = "SELECT * FROM gmail_emails WHERE subject LIKE '%meeting%' AND date > '2024-01-01' AND is_unread IS TRUE LIMIT 10"
        conditions = parser.parse_where(query)
        limit = parser.extract_limit(query)
        assert 'subject' in conditions, "Expected 'subject' in conditions"
        assert 'date' in conditions, "Expected 'date' in conditions"
        assert 'is_unread' in conditions, "Expected 'is_unread' in conditions"
        assert limit == 10, f"Expected LIMIT 10, got {limit}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Summary
    print("\n" + "=" * 70)
    print("PHASE 2 TEST SUMMARY")
    print("=" * 70)
    print(f"Total Tests: {passed + failed}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    if failed == 0:
        print("\n[SUCCESS] ALL PHASE 2 TESTS PASSED!")
        return 0
    else:
        print(f"\n[WARNING] {failed} TEST(S) FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(run_phase2_tests())
