#!/usr/bin/env python3
"""
Test Google Analytics Property ID Extraction from User Queries
Verifies that the intent agent correctly extracts property IDs from various query patterns
"""
import sys
import asyncio
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

# Test queries with different property ID patterns
TEST_QUERIES = [
    ("Load GA data from property 521729668 for last 7 days", "521729668"),
    ("Show me sessions from property ID 123456789", "123456789"),
    ("Get analytics from GA property 987654321", "987654321"),
    ("Fetch GA4 property 456789123 traffic by source", "456789123"),
    ("Load Google Analytics property 111222333 for last month", "111222333"),
    ("Show me my GA data for last week", None),  # No property ID mentioned
    ("Get analytics property: 999888777 pageviews", "999888777"),
]

async def test_property_id_extraction():
    from agents.new_sql.intent_agent import classify_intent_async

    print("=" * 80)
    print("TESTING GA PROPERTY ID EXTRACTION")
    print("=" * 80)
    print()

    passed = 0
    failed = 0

    for query, expected_property_id in TEST_QUERIES:
        print(f"Query: {query}")
        print(f"Expected Property ID: {expected_property_id or 'None'}")

        try:
            result = await classify_intent_async(query)

            if result.get('type') == 'MCP_QUERY':
                entities = result.get('entities', {})
                provider = entities.get('provider')
                actual_property_id = entities.get('property_id')

                print(f"Detected Provider: {provider}")
                print(f"Extracted Property ID: {actual_property_id or 'None'}")

                if actual_property_id == expected_property_id:
                    print("[PASS] Property ID correctly extracted")
                    passed += 1
                else:
                    print(f"[FAIL] Expected '{expected_property_id}', got '{actual_property_id}'")
                    failed += 1
            else:
                print(f"[FAIL] Intent type: {result.get('type')} (expected MCP_QUERY)")
                failed += 1

        except Exception as e:
            print(f"[ERROR] {e}")
            failed += 1

        print()

    print("=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)
    print(f"Passed: {passed}/{len(TEST_QUERIES)}")
    print(f"Failed: {failed}/{len(TEST_QUERIES)}")
    print()

    if failed == 0:
        print("[SUCCESS] All property ID extraction tests passed!")
    else:
        print(f"[WARNING] {failed} tests failed - check intent agent configuration")

if __name__ == "__main__":
    asyncio.run(test_property_id_extraction())
