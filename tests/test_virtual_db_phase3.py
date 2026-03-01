"""
Phase 3 Unit Tests for Virtual DB Components

Tests for:
- Query result caching
- Cache TTL and eviction
- KB integration (mocked)
- Performance tracking
"""

import sys
import json
import time
from unittest.mock import Mock, patch

# Add parent directory to path
sys.path.insert(0, 'c:\\Users\\p\\Downloads\\text-2-sql_openanalyst-main\\text-2-sql_openanalyst-main')

from core.virtual_db.cache import VirtualQueryCache, get_global_cache, reset_global_cache
from core.virtual_db.executor import VirtualQueryExecutor
from core.virtual_db.schema import GMAIL_EMAILS


def run_phase3_tests():
    """Run all Phase 3 tests and report results."""
    passed = 0
    failed = 0

    print("=" * 70)
    print("VIRTUAL DB PHASE 3 UNIT TESTS")
    print("=" * 70)

    # Test 1: Cache Initialization
    print("\n[TEST 1] Cache Initialization")
    try:
        cache = VirtualQueryCache(max_size=10, default_ttl=60)
        assert cache.max_size == 10, f"Expected max_size=10, got {cache.max_size}"
        assert cache.default_ttl == 60, f"Expected ttl=60, got {cache.default_ttl}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 2: Cache Put and Get
    print("\n[TEST 2] Cache Put and Get")
    try:
        cache = VirtualQueryCache()
        query = "SELECT * FROM gmail_emails WHERE sender = 'test@example.com'"
        result = "| id | sender |\n|1|test@example.com|"

        cache.put(query, result, "GMAIL_FETCH_EMAILS", {"from": "test@example.com"})
        cached = cache.get(query)

        assert cached == result, f"Expected cached result, got {cached}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 3: Cache Miss
    print("\n[TEST 3] Cache Miss")
    try:
        cache = VirtualQueryCache()
        query = "SELECT * FROM gmail_emails WHERE id = 999"
        cached = cache.get(query)

        assert cached is None, f"Expected None for cache miss, got {cached}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 4: Cache Expiration
    print("\n[TEST 4] Cache Expiration")
    try:
        cache = VirtualQueryCache(default_ttl=1)  # 1 second TTL
        query = "SELECT * FROM gmail_emails WHERE id = 1"
        result = "test result"

        cache.put(query, result, "GMAIL_FETCH_EMAILS", {})
        time.sleep(1.5)  # Wait for expiration

        cached = cache.get(query)
        assert cached is None, f"Expected None after expiration, got {cached}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 5: Cache LRU Eviction
    print("\n[TEST 5] Cache LRU Eviction")
    try:
        cache = VirtualQueryCache(max_size=2)

        cache.put("query1", "result1", "ACTION1", {})
        time.sleep(0.1)
        cache.put("query2", "result2", "ACTION2", {})
        time.sleep(0.1)
        cache.put("query3", "result3", "ACTION3", {})  # Should evict query1

        assert cache.get("query1") is None, "query1 should have been evicted"
        assert cache.get("query2") is not None, "query2 should still be cached"
        assert cache.get("query3") is not None, "query3 should be cached"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 6: Cache Statistics
    print("\n[TEST 6] Cache Statistics")
    try:
        cache = VirtualQueryCache()

        cache.put("q1", "r1", "A1", {})
        cache.get("q1")  # Hit
        cache.get("q2")  # Miss

        stats = cache.get_stats()
        assert stats['hits'] == 1, f"Expected 1 hit, got {stats['hits']}"
        assert stats['misses'] == 1, f"Expected 1 miss, got {stats['misses']}"
        assert stats['size'] == 1, f"Expected size=1, got {stats['size']}"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 7: Cache Invalidation (All)
    print("\n[TEST 7] Cache Invalidation (All)")
    try:
        cache = VirtualQueryCache()
        cache.put("q1", "r1", "A1", {})
        cache.put("q2", "r2", "A2", {})

        cache.invalidate()  # Clear all

        assert cache.get("q1") is None, "q1 should be invalidated"
        assert cache.get("q2") is None, "q2 should be invalidated"
        assert len(cache.cache) == 0, "Cache should be empty"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 8: Cache Invalidation by Action
    print("\n[TEST 8] Cache Invalidation by Action")
    try:
        cache = VirtualQueryCache()
        cache.put("q1", "r1", "GMAIL_FETCH_EMAILS", {})
        cache.put("q2", "r2", "SLACK_LIST_MESSAGES", {})

        cache.invalidate_by_action("GMAIL_FETCH_EMAILS")

        assert cache.get("q1") is None, "Gmail query should be invalidated"
        assert cache.get("q2") is not None, "Slack query should remain"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 9: Executor with Cache Enabled
    print("\n[TEST 9] Executor with Cache Enabled")
    try:
        mock_toolkit = Mock()
        mock_toolkit.execute_action.return_value = json.dumps({
            "messages": [{"id": "1", "sender": "test@example.com", "snippet": "test"}]
        })

        executor = VirtualQueryExecutor(mock_toolkit, enable_cache=True, enable_kb=False)
        query = "SELECT * FROM gmail_emails WHERE sender = 'test@example.com' LIMIT 1"

        # First execution - should call MCP
        result1 = executor.execute(query)
        # Result should contain formatted data (at minimum a row count or data)
        assert len(result1) > 0, "Result should not be empty"
        assert mock_toolkit.execute_action.call_count == 1, "Should call MCP once"

        # Second execution - should use cache
        result2 = executor.execute(query)
        assert result2 == result1, "Cached result should match"
        assert mock_toolkit.execute_action.call_count == 1, "Should NOT call MCP again (cached)"

        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 10: Executor with Cache Disabled
    print("\n[TEST 10] Executor with Cache Disabled")
    try:
        mock_toolkit = Mock()
        mock_toolkit.execute_action.return_value = json.dumps({
            "messages": [{"id": "1", "from": "test@example.com"}]
        })

        executor = VirtualQueryExecutor(mock_toolkit, enable_cache=False)
        query = "SELECT * FROM gmail_emails WHERE sender = 'test@example.com'"

        # Both executions should call MCP
        result1 = executor.execute(query)
        result2 = executor.execute(query)

        assert mock_toolkit.execute_action.call_count == 2, "Should call MCP twice (no cache)"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 11: KB Integration - Search (Mocked)
    print("\n[TEST 11] KB Integration - Search (Mocked)")
    try:
        mock_kb = Mock()
        mock_kb.search.return_value = [
            {
                "action": "GMAIL_FETCH_EMAILS",
                "use_case": "Fetch unread emails",
                "params": {"q": "is:unread", "max_results": 10},
                "similarity_score": 0.95
            }
        ]

        mock_toolkit = Mock()
        mock_toolkit.execute_action.return_value = json.dumps({"messages": []})

        executor = VirtualQueryExecutor(
            mock_toolkit,
            enable_cache=False,
            enable_kb=True,
            kb_manager=mock_kb
        )

        # Execute with use_case
        executor.execute(
            "SELECT * FROM gmail_emails WHERE is_unread IS TRUE LIMIT 10",
            use_case="Get my unread emails"
        )

        # Verify KB search was called
        assert mock_kb.search.called, "KB search should be called"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 12: KB Integration - Save (Mocked)
    print("\n[TEST 12] KB Integration - Save (Mocked)")
    try:
        mock_kb = Mock()
        mock_kb.save_action.return_value = True

        mock_toolkit = Mock()
        mock_toolkit.execute_action.return_value = json.dumps({"messages": []})

        executor = VirtualQueryExecutor(
            mock_toolkit,
            enable_cache=False,
            enable_kb=True,
            kb_manager=mock_kb
        )

        # Execute with use_case
        executor.execute(
            "SELECT * FROM gmail_emails WHERE is_unread IS TRUE",
            use_case="Get unread emails"
        )

        # Verify KB save was called
        assert mock_kb.save_action.called, "KB save_action should be called"
        call_args = mock_kb.save_action.call_args[1]
        assert call_args['action'] == 'GMAIL_FETCH_EMAILS', "Should save correct action"
        assert 'unread' in call_args.get('categories', []), "Should infer 'unread' category"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 13: Category Inference
    print("\n[TEST 13] Category Inference")
    try:
        executor = VirtualQueryExecutor(Mock(), enable_cache=False)

        # Test search category
        categories = executor._infer_categories({"q": "test query", "max_results": 10})
        assert 'search' in categories, "Should infer 'search' category"
        assert 'read' in categories, "Should infer 'read' category"

        # Test unread category
        categories = executor._infer_categories({"q": "is:unread"})
        assert 'unread' in categories, "Should infer 'unread' category"

        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 14: Global Cache Instance
    print("\n[TEST 14] Global Cache Instance")
    try:
        reset_global_cache()

        cache1 = get_global_cache()
        cache2 = get_global_cache()

        assert cache1 is cache2, "Should return same global instance"

        reset_global_cache()
        cache3 = get_global_cache()
        assert cache3 is not cache1, "Should create new instance after reset"

        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Test 15: Cache Query Normalization
    print("\n[TEST 15] Cache Query Normalization")
    try:
        cache = VirtualQueryCache()

        # Different formatting, same query
        query1 = "SELECT  *  FROM   gmail_emails  WHERE   id =  1"
        query2 = "select * from gmail_emails where id = 1"

        cache.put(query1, "result", "ACTION", {})
        cached = cache.get(query2)  # Should hit despite different formatting

        assert cached == "result", "Should find cached result with different formatting"
        print("[PASSED]")
        passed += 1
    except Exception as e:
        print(f"[FAILED]: {e}")
        failed += 1

    # Summary
    print("\n" + "=" * 70)
    print("PHASE 3 TEST SUMMARY")
    print("=" * 70)
    print(f"Total Tests: {passed + failed}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    if failed == 0:
        print("\n[SUCCESS] ALL PHASE 3 TESTS PASSED!")
        return 0
    else:
        print(f"\n[WARNING] {failed} TEST(S) FAILED")
        return 1


if __name__ == "__main__":
    sys.exit(run_phase3_tests())
