"""
Test Circle LMS On-Demand Implementation

This script tests the CircleLMSToolkit and CircleLMSAgent to verify
they can fetch data from Circle.so API without any database sync.

Usage:
    python test_circle_ondemand.py
"""

import os
import json
from tools.circle_lms_toolkit import CircleLMSToolkit
from agents.circle_lms_agent import circle_lms_agent


def test_toolkit():
    """Test the CircleLMSToolkit directly."""
    print("\n" + "=" * 60)
    print("TEST 1: CircleLMSToolkit Direct Usage")
    print("=" * 60)

    try:
        toolkit = CircleLMSToolkit()
        print("✓ Toolkit initialized successfully")

        # Test 1: Count members
        print("\n[1] Counting members...")
        result = toolkit.count_members()
        data = json.loads(result)
        print(f"   Result: {data}")

        # Test 2: Get members list
        print("\n[2] Fetching 5 members...")
        result = toolkit.get_members_list(limit=5)
        data = json.loads(result)
        print(f"   Found {data.get('count', 0)} members")
        if data.get('members'):
            print(f"   First member: {data['members'][0].get('name', 'N/A')}")

        # Test 3: Get spaces
        print("\n[3] Fetching spaces...")
        result = toolkit.get_spaces_list(limit=5)
        data = json.loads(result)
        print(f"   Found {data.get('count', 0)} spaces")
        if data.get('spaces'):
            for space in data['spaces'][:3]:
                print(f"   - {space.get('name')} (type: {space.get('space_type')})")

        # Test 4: Get posts
        print("\n[4] Fetching latest posts...")
        result = toolkit.get_posts_list(limit=5)
        data = json.loads(result)
        print(f"   Found {data.get('count', 0)} posts")
        if data.get('posts'):
            print(f"   Latest: {data['posts'][0].get('title', 'N/A')}")

        # Test 5: Get events
        print("\n[5] Fetching events...")
        result = toolkit.get_events_list(limit=5)
        data = json.loads(result)
        print(f"   Found {data.get('count', 0)} events")

        print("\n✓ All toolkit tests passed!")
        return True

    except Exception as e:
        print(f"\n✗ Toolkit test failed: {e}")
        return False


def test_agent():
    """Test the Circle LMS Agent."""
    print("\n" + "=" * 60)
    print("TEST 2: Circle LMS Agent (Natural Language)")
    print("=" * 60)

    try:
        test_queries = [
            "How many members are in the community?",
            "Show me the latest 3 posts",
            "What spaces do we have?",
        ]

        for i, query in enumerate(test_queries, 1):
            print(f"\n[{i}] Query: {query}")
            print("-" * 60)
            response = circle_lms_agent.run(query)
            print(response)

        print("\n✓ All agent tests passed!")
        return True

    except Exception as e:
        print(f"\n✗ Agent test failed: {e}")
        return False


def check_environment():
    """Check if required environment variables are set."""
    print("\n" + "=" * 60)
    print("ENVIRONMENT CHECK")
    print("=" * 60)

    required_vars = {
        "CIRCLE_API_TOKEN": os.getenv("CIRCLE_API_TOKEN"),
        "CIRCLE_COMMUNITY_URL": os.getenv("CIRCLE_COMMUNITY_URL"),
    }

    all_set = True
    for var, value in required_vars.items():
        if value:
            print(f"✓ {var}: {value[:20]}..." if len(value) > 20 else f"✓ {var}: {value}")
        else:
            print(f"✗ {var}: NOT SET")
            all_set = False

    if not all_set:
        print("\n⚠ Missing environment variables!")
        print("\nPlease set:")
        print('  export CIRCLE_API_TOKEN="your_token"')
        print('  export CIRCLE_COMMUNITY_URL="https://your-community.circle.so"')
        return False

    return True


def compare_with_bulk_sync():
    """Show comparison with bulk sync approach."""
    print("\n" + "=" * 60)
    print("COMPARISON: On-Demand vs Bulk Sync")
    print("=" * 60)

    comparison = """
┌─────────────────────────┬────────────────────┬──────────────────┐
│ Feature                 │ On-Demand (NEW)    │ Bulk Sync (OLD)  │
├─────────────────────────┼────────────────────┼──────────────────┤
│ Setup Time              │ Instant            │ 5-15 minutes     │
│ Data Freshness          │ Real-time          │ Periodic sync    │
│ Storage Required        │ 0 MB               │ 50-500 MB        │
│ Query Response          │ 1-3 seconds        │ <100ms           │
│ Database Needed         │ No                 │ Yes (Postgres)   │
│ Rate Limit Concern      │ Yes                │ No (cached)      │
│ Complex Analytics       │ Limited            │ Full SQL support │
│ Best For                │ Chat agents        │ Dashboards/BI    │
└─────────────────────────┴────────────────────┴──────────────────┘

📊 **Key Insight**:
On-demand is perfect for conversational AI and targeted queries.
Use bulk sync when you need complex SQL analytics or high performance.
    """
    print(comparison)


def main():
    """Run all tests."""
    print("\n" + "=" * 70)
    print(" " * 15 + "CIRCLE LMS ON-DEMAND TESTING")
    print("=" * 70)

    # Check environment
    if not check_environment():
        return

    # Show comparison
    compare_with_bulk_sync()

    # Test toolkit
    toolkit_passed = test_toolkit()

    # Test agent
    agent_passed = test_agent()

    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    print(f"Toolkit: {'✓ PASSED' if toolkit_passed else '✗ FAILED'}")
    print(f"Agent:   {'✓ PASSED' if agent_passed else '✗ FAILED'}")

    if toolkit_passed and agent_passed:
        print("\n🎉 All tests passed! On-demand implementation is working.")
        print("\n📚 Next Steps:")
        print("   1. Use CircleLMSToolkit for direct API access")
        print("   2. Use circle_lms_agent for natural language queries")
        print("   3. Read ON_DEMAND_USAGE.md for more examples")
    else:
        print("\n⚠ Some tests failed. Check the errors above.")


if __name__ == "__main__":
    main()
