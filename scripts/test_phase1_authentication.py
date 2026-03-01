#!/usr/bin/env python3
"""
Phase 1 Test Script - Authentication & Project Isolation
Purpose: Test all Phase 1 components independently and end-to-end
"""

import os
import sys
import json
import time
from pathlib import Path
from datetime import datetime

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Test results tracking
test_results = []


def log_test(name: str, status: str, message: str = "", details: dict = None):
    """Log test result"""
    icon = "✅" if status == "PASS" else "❌"
    print(f"{icon} {name}: {status}")
    if message:
        print(f"   {message}")
    if details:
        for key, value in details.items():
            print(f"   - {key}: {value}")
    print()

    test_results.append({
        "test": name,
        "status": status,
        "message": message,
        "details": details,
        "timestamp": datetime.now().isoformat()
    })


def test_environment():
    """Test 1: Environment Variables"""
    print("=" * 80)
    print("TEST 1: Environment Variables")
    print("=" * 80)

    required_vars = [
        "DB_URL",
        "REDIS_URL",
        "OA_WEB_URL",
        "MCP_SERVER_URL"
    ]

    missing = []
    for var in required_vars:
        value = os.getenv(var)
        if not value:
            missing.append(var)
            log_test(f"Env var: {var}", "FAIL", "Not set")
        else:
            # Mask sensitive parts
            display_value = value if var not in ["DB_URL"] else f"{value[:20]}..."
            log_test(f"Env var: {var}", "PASS", display_value)

    if missing:
        return False

    return True


def test_redis_connection():
    """Test 2: Redis Connection"""
    print("=" * 80)
    print("TEST 2: Redis Connection")
    print("=" * 80)

    try:
        from middleware.auth import get_token_cache

        cache = get_token_cache()

        # Test ping
        if cache.redis_client:
            cache.redis_client.ping()
            log_test("Redis Connection", "PASS", "Connected successfully")

            # Get Redis info
            info = cache.redis_client.info("server")
            log_test("Redis Info", "PASS", details={
                "version": info.get("redis_version"),
                "mode": info.get("redis_mode", "standalone")
            })

            return True
        else:
            log_test("Redis Connection", "FAIL", "Redis client not initialized")
            return False

    except Exception as e:
        log_test("Redis Connection", "FAIL", str(e))
        return False


def test_database_connection():
    """Test 3: Database Connection"""
    print("=" * 80)
    print("TEST 3: Database Connection")
    print("=" * 80)

    try:
        from sqlalchemy import create_engine, text

        db_url = os.getenv("DB_URL")
        engine = create_engine(db_url)

        with engine.connect() as conn:
            result = conn.execute(text("SELECT version()"))
            version = result.fetchone()[0]
            log_test("Database Connection", "PASS", f"PostgreSQL {version[:50]}")

            # Check if migration was applied
            result = conn.execute(text("""
                SELECT EXISTS (
                    SELECT 1 FROM information_schema.tables
                    WHERE table_schema = 'ai' AND table_name = 'projects'
                )
            """))
            migration_applied = result.fetchone()[0]

            if migration_applied:
                log_test("Migration Applied", "PASS", "Projects table exists")
            else:
                log_test("Migration Applied", "FAIL", "Projects table not found - run migration first")
                return False

            return True

    except Exception as e:
        log_test("Database Connection", "FAIL", str(e))
        return False


def test_authentication_middleware():
    """Test 4: Authentication Middleware (Mock)"""
    print("=" * 80)
    print("TEST 4: Authentication Middleware")
    print("=" * 80)

    try:
        from middleware.auth import TokenCache, OpenAnalystAuthValidator

        # Test token cache
        cache = TokenCache()
        test_token = "test_token_12345"
        test_user_data = {"userId": "test_user", "email": "test@example.com"}

        # Test cache set
        cache.set(test_token, test_user_data)
        log_test("Cache Set", "PASS", "Token cached successfully")

        # Test cache get (should hit cache)
        cached_data = cache.get(test_token)
        if cached_data == test_user_data:
            log_test("Cache Get", "PASS", "Retrieved correct data from cache")
        else:
            log_test("Cache Get", "FAIL", f"Expected {test_user_data}, got {cached_data}")
            return False

        # Test cache delete
        cache.delete(test_token)
        deleted_data = cache.get(test_token)
        if deleted_data is None:
            log_test("Cache Delete", "PASS", "Token deleted successfully")
        else:
            log_test("Cache Delete", "FAIL", "Token still in cache after deletion")
            return False

        # Test cache stats
        stats = cache.get_stats()
        log_test("Cache Stats", "PASS", details=stats)

        return True

    except Exception as e:
        log_test("Authentication Middleware", "FAIL", str(e))
        return False


def test_project_context():
    """Test 5: Project Context Setup"""
    print("=" * 80)
    print("TEST 5: Project Context Setup")
    print("=" * 80)

    try:
        from sqlalchemy import create_engine, text
        from sqlalchemy.orm import sessionmaker

        db_url = os.getenv("DB_URL")
        engine = create_engine(db_url)
        SessionLocal = sessionmaker(bind=engine)
        session = SessionLocal()

        try:
            # Test get_or_create_project
            test_project_id = f"test_project_{int(time.time())}"
            test_user_id = "test_user_123"
            test_email = "test@example.com"

            result = session.execute(
                text("SELECT * FROM ai.get_or_create_project(:pid, :uid, :email)"),
                {"pid": test_project_id, "uid": test_user_id, "email": test_email}
            )
            project_data = result.fetchone()

            if project_data:
                log_test("Create Project", "PASS", f"Project ID: {project_data[0]}")
                is_new = project_data[5]
                log_test("Is New Project", "PASS", f"New: {is_new}")
            else:
                log_test("Create Project", "FAIL", "No project data returned")
                return False

            # Test set_tenant_context
            session.execute(
                text("SELECT ai.set_tenant_context(:pid, :uid)"),
                {"pid": test_project_id, "uid": test_user_id}
            )
            log_test("Set Tenant Context", "PASS", "Context set successfully")

            # Verify context is set
            result = session.execute(text("SELECT current_setting('app.current_project', true)"))
            current_project = result.fetchone()[0]

            if current_project == test_project_id:
                log_test("Verify Context", "PASS", f"Current project: {current_project}")
            else:
                log_test("Verify Context", "FAIL", f"Expected {test_project_id}, got {current_project}")
                return False

            # Test verify_project_access
            result = session.execute(
                text("SELECT ai.verify_project_access(:pid, :uid)"),
                {"pid": test_project_id, "uid": test_user_id}
            )
            has_access = result.fetchone()[0]

            if has_access:
                log_test("Project Access", "PASS", "User has access")
            else:
                log_test("Project Access", "FAIL", "User should have access")
                return False

            session.commit()
            return True

        finally:
            session.close()

    except Exception as e:
        log_test("Project Context Setup", "FAIL", str(e))
        return False


def test_compose_toolkit():
    """Test 6: ComposeIO Toolkit (Mock Mode)"""
    print("=" * 80)
    print("TEST 6: ComposeIO Toolkit")
    print("=" * 80)

    try:
        # Set mock mode
        os.environ["USE_MOCK_MCP"] = "true"

        from tools.compose_io_toolkit import ComposeIOToolkit

        # Test with access_token
        test_token = "test_access_token_123"
        toolkit = ComposeIOToolkit(access_token=test_token)

        log_test("ComposeIO Init", "PASS", f"Toolkit initialized with access_token")

        # Check if headers use access_token
        headers = toolkit._get_headers()
        if "Bearer test_access_token_123" in headers.get("Authorization", ""):
            log_test("Access Token in Headers", "PASS", "Token passed correctly")
        else:
            log_test("Access Token in Headers", "FAIL", f"Headers: {headers}")
            return False

        # Check x-auth-source header
        if headers.get("x-auth-source") == "desktop":
            log_test("Auth Source Header", "PASS", "x-auth-source header present")
        else:
            log_test("Auth Source Header", "FAIL", "Missing x-auth-source header")
            return False

        return True

    except Exception as e:
        log_test("ComposeIO Toolkit", "FAIL", str(e))
        return False


def test_virtual_sql_tools():
    """Test 7: Virtual SQL Tools with Access Token"""
    print("=" * 80)
    print("TEST 7: Virtual SQL Tools")
    print("=" * 80)

    try:
        # Set mock mode
        os.environ["USE_MOCK_MCP"] = "true"

        from core.virtual_db import VirtualSQLTools

        # Test with access_token
        test_token = "test_access_token_456"
        db_url = os.getenv("DB_URL")

        tools = VirtualSQLTools(db_url=db_url, access_token=test_token)
        log_test("VirtualSQLTools Init", "PASS", "Tools initialized with access_token")

        # Test query routing (should detect virtual table)
        test_query = "SELECT * FROM gmail_emails WHERE sender = 'test@example.com' LIMIT 5"

        # Check if toolkit has access_token
        if tools.virtual_exec.compose_toolkit.access_token == test_token:
            log_test("Access Token Passed", "PASS", "Token passed to ComposeIOToolkit")
        else:
            log_test("Access Token Passed", "FAIL", "Token not passed correctly")
            return False

        return True

    except Exception as e:
        log_test("Virtual SQL Tools", "FAIL", str(e))
        return False


def test_agent_creation():
    """Test 8: Agent Creation with Access Token"""
    print("=" * 80)
    print("TEST 8: Agent Creation")
    print("=" * 80)

    try:
        # Set mock mode
        os.environ["USE_MOCK_MCP"] = "true"

        from agents.sql.sql_agent import create_sql_agent_with_access_token
        # Note: dataset_manager was removed in Phase 2 refactoring
        # Using mock dataset for testing
        
        # Create a simple mock dataset object
        class MockDataset:
            name = "test_dataset"
            db_url = os.getenv("DB_URL")
        
        dataset = MockDataset()
        test_token = "test_access_token_789"

        agent = create_sql_agent_with_access_token(
            dataset=dataset,
            access_token=test_token
        )

        log_test("Agent Creation", "PASS", f"Agent created: {agent.name}")

        # Check if agent has VirtualSQLTools
        has_virtual_tools = any(
            hasattr(tool, '__class__') and 'VirtualSQLTools' in tool.__class__.__name__
            for tool in agent.tools
        )

        if has_virtual_tools:
            log_test("Agent Has Virtual Tools", "PASS", "VirtualSQLTools found in agent")
        else:
            log_test("Agent Has Virtual Tools", "FAIL", f"Tools: {[type(t).__name__ for t in agent.tools]}")
            return False

        return True

    except Exception as e:
        log_test("Agent Creation", "FAIL", str(e))
        return False


def print_summary():
    """Print test summary"""
    print("\n" + "=" * 80)
    print("TEST SUMMARY")
    print("=" * 80)

    passed = sum(1 for r in test_results if r["status"] == "PASS")
    failed = sum(1 for r in test_results if r["status"] == "FAIL")
    total = len(test_results)

    print(f"Total Tests: {total}")
    print(f"Passed: {passed} ✅")
    print(f"Failed: {failed} ❌")
    print(f"Success Rate: {(passed/total*100):.1f}%")

    if failed > 0:
        print("\nFailed Tests:")
        for r in test_results:
            if r["status"] == "FAIL":
                print(f"  ❌ {r['test']}: {r['message']}")

    print("=" * 80)

    # Save results to JSON
    results_file = project_root / "test_results_phase1.json"
    with open(results_file, 'w') as f:
        json.dump(test_results, f, indent=2)
    print(f"\n📄 Detailed results saved to: {results_file}")


def main():
    """Main test runner"""
    print("=" * 80)
    print("🚀 PHASE 1 TEST SUITE - Authentication & Project Isolation")
    print("=" * 80)
    print(f"Started at: {datetime.now().isoformat()}")
    print()

    # Load environment
    from dotenv import load_dotenv
    load_dotenv()

    # Run tests
    tests = [
        ("Environment Variables", test_environment),
        ("Redis Connection", test_redis_connection),
        ("Database Connection", test_database_connection),
        ("Authentication Middleware", test_authentication_middleware),
        ("Project Context Setup", test_project_context),
        ("ComposeIO Toolkit", test_compose_toolkit),
        ("Virtual SQL Tools", test_virtual_sql_tools),
        ("Agent Creation", test_agent_creation),
    ]

    for test_name, test_func in tests:
        try:
            success = test_func()
            if not success:
                print(f"⚠️  Test '{test_name}' failed, continuing with remaining tests...\n")
        except Exception as e:
            print(f"💥 Test '{test_name}' crashed: {e}\n")
            log_test(test_name, "FAIL", f"Test crashed: {str(e)}")

    # Print summary
    print_summary()

    # Return exit code
    failed = sum(1 for r in test_results if r["status"] == "FAIL")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
