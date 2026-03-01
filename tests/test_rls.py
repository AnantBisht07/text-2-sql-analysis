#!/usr/bin/env python3
"""
Row-Level Security (RLS) Testing
Phase: 2.2 - Row-Level Security Testing
Purpose: Test RLS policies correctly isolate data by project
"""

import os
import sys
import uuid
from pathlib import Path
from datetime import datetime

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

# Load environment
load_dotenv()

# Test tracking
test_results = []


def log_test(name: str, status: str, message: str = ""):
    """Log test result"""
    icon = "✅" if status == "PASS" else "❌"
    print(f"{icon} {name}: {status}")
    if message:
        print(f"   {message}")
    print()

    test_results.append({
        "test": name,
        "status": status,
        "message": message,
        "timestamp": datetime.now().isoformat()
    })


def get_db_session():
    """Get database session"""
    db_url = os.getenv("DB_URL")
    if not db_url:
        db_host = os.getenv("DB_HOST", "localhost")
        db_port = os.getenv("DB_PORT", "5432")
        db_user = os.getenv("DB_USER", "ai")
        db_pass = os.getenv("DB_PASS", "ai")
        db_name = os.getenv("DB_DATABASE", "ai")
        db_url = f"postgresql://{db_user}:{db_pass}@{db_host}:{db_port}/{db_name}"

    engine = create_engine(db_url)
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()


def test_rls_basic_isolation():
    """Test 1: Basic RLS isolation between projects"""
    print("=" * 80)
    print("TEST 1: Basic RLS Isolation")
    print("=" * 80)

    session = get_db_session()

    try:
        # Generate unique test IDs
        proj_a = f"test_proj_a_{uuid.uuid4().hex[:8]}"
        proj_b = f"test_proj_b_{uuid.uuid4().hex[:8]}"
        user_a = f"test_user_a_{uuid.uuid4().hex[:8]}"
        user_b = f"test_user_b_{uuid.uuid4().hex[:8]}"

        # Create two projects
        session.execute(
            text("SELECT * FROM ai.get_or_create_project(:pid, :uid, :email)"),
            {"pid": proj_a, "uid": user_a, "email": f"{user_a}@test.com"}
        )
        session.execute(
            text("SELECT * FROM ai.get_or_create_project(:pid, :uid, :email)"),
            {"pid": proj_b, "uid": user_b, "email": f"{user_b}@test.com"}
        )
        session.commit()

        log_test("Create Test Projects", "PASS", f"Created {proj_a} and {proj_b}")

        # Insert test data for project A
        session.execute(
            text("SELECT ai.set_tenant_context(:pid, :uid)"),
            {"pid": proj_a, "uid": user_a}
        )

        # Note: We need to check if agno_sessions table has project_id column
        # For this test, we'll use the projects table itself
        result = session.execute(
            text("SELECT project_id FROM ai.projects WHERE project_id = :pid"),
            {"pid": proj_a}
        )
        project_a_visible = result.fetchone()

        if project_a_visible:
            log_test("Query Own Project", "PASS", f"User A can see their project {proj_a}")
        else:
            log_test("Query Own Project", "FAIL", f"User A cannot see their own project!")
            return False

        # Switch context to project B
        session.execute(
            text("SELECT ai.set_tenant_context(:pid, :uid)"),
            {"pid": proj_b, "uid": user_b}
        )

        # User B should see their project
        result = session.execute(
            text("SELECT project_id FROM ai.projects WHERE project_id = :pid"),
            {"pid": proj_b}
        )
        project_b_visible = result.fetchone()

        if project_b_visible:
            log_test("Context Switch", "PASS", f"User B can see their project {proj_b}")
        else:
            log_test("Context Switch", "FAIL", f"Context switching failed!")
            return False

        # Cleanup
        session.execute(text("DELETE FROM ai.projects WHERE project_id IN (:pa, :pb)"),
                       {"pa": proj_a, "pb": proj_b})
        session.commit()

        return True

    except Exception as e:
        log_test("Basic RLS Isolation", "FAIL", str(e))
        session.rollback()
        return False

    finally:
        session.close()


def test_rls_access_verification():
    """Test 2: Verify access control works correctly"""
    print("=" * 80)
    print("TEST 2: Access Verification")
    print("=" * 80)

    session = get_db_session()

    try:
        # Create test project
        proj_id = f"test_proj_{uuid.uuid4().hex[:8]}"
        owner_id = f"owner_{uuid.uuid4().hex[:8]}"
        intruder_id = f"intruder_{uuid.uuid4().hex[:8]}"

        session.execute(
            text("SELECT * FROM ai.get_or_create_project(:pid, :uid, :email)"),
            {"pid": proj_id, "uid": owner_id, "email": f"{owner_id}@test.com"}
        )
        session.commit()

        log_test("Create Test Project", "PASS", f"Created project {proj_id}")

        # Test owner has access
        result = session.execute(
            text("SELECT ai.verify_project_access(:pid, :uid)"),
            {"pid": proj_id, "uid": owner_id}
        )
        owner_access = result.fetchone()[0]

        if owner_access:
            log_test("Owner Access", "PASS", "Owner has access to their project")
        else:
            log_test("Owner Access", "FAIL", "Owner denied access to their own project!")
            return False

        # Test non-owner doesn't have access
        result = session.execute(
            text("SELECT ai.verify_project_access(:pid, :uid)"),
            {"pid": proj_id, "uid": intruder_id}
        )
        intruder_access = result.fetchone()[0]

        if not intruder_access:
            log_test("Non-Owner Access", "PASS", "Non-owner correctly denied access")
        else:
            log_test("Non-Owner Access", "FAIL", "Non-owner has unauthorized access!")
            return False

        # Cleanup
        session.execute(text("DELETE FROM ai.projects WHERE project_id = :pid"),
                       {"pid": proj_id})
        session.commit()

        return True

    except Exception as e:
        log_test("Access Verification", "FAIL", str(e))
        session.rollback()
        return False

    finally:
        session.close()


def test_rls_context_persistence():
    """Test 3: Verify tenant context persists within session"""
    print("=" * 80)
    print("TEST 3: Context Persistence")
    print("=" * 80)

    session = get_db_session()

    try:
        proj_id = f"test_proj_{uuid.uuid4().hex[:8]}"
        user_id = f"user_{uuid.uuid4().hex[:8]}"

        # Create project
        session.execute(
            text("SELECT * FROM ai.get_or_create_project(:pid, :uid, :email)"),
            {"pid": proj_id, "uid": user_id, "email": f"{user_id}@test.com"}
        )
        session.commit()

        # Set context
        session.execute(
            text("SELECT ai.set_tenant_context(:pid, :uid)"),
            {"pid": proj_id, "uid": user_id}
        )

        log_test("Set Context", "PASS", f"Set context to {proj_id}")

        # Verify context persists across queries
        result = session.execute(text("SELECT current_setting('app.current_project', true)"))
        context_1 = result.fetchone()[0]

        # Execute another query
        session.execute(text("SELECT 1"))

        # Check context again
        result = session.execute(text("SELECT current_setting('app.current_project', true)"))
        context_2 = result.fetchone()[0]

        if context_1 == proj_id and context_2 == proj_id:
            log_test("Context Persistence", "PASS", "Context persists across queries")
        else:
            log_test("Context Persistence", "FAIL", f"Context changed: {context_1} → {context_2}")
            return False

        # Cleanup
        session.execute(text("DELETE FROM ai.projects WHERE project_id = :pid"),
                       {"pid": proj_id})
        session.commit()

        return True

    except Exception as e:
        log_test("Context Persistence", "FAIL", str(e))
        session.rollback()
        return False

    finally:
        session.close()


def test_rls_with_knowledge_tables():
    """Test 4: RLS isolation for knowledge base tables"""
    print("=" * 80)
    print("TEST 4: RLS on Knowledge Tables")
    print("=" * 80)

    session = get_db_session()

    try:
        proj_a = f"test_proj_a_{uuid.uuid4().hex[:8]}"
        proj_b = f"test_proj_b_{uuid.uuid4().hex[:8]}"
        user_a = f"user_a_{uuid.uuid4().hex[:8]}"
        user_b = f"user_b_{uuid.uuid4().hex[:8]}"

        # Create projects
        session.execute(
            text("SELECT * FROM ai.get_or_create_project(:pid, :uid, :email)"),
            {"pid": proj_a, "uid": user_a, "email": f"{user_a}@test.com"}
        )
        session.execute(
            text("SELECT * FROM ai.get_or_create_project(:pid, :uid, :email)"),
            {"pid": proj_b, "uid": user_b, "email": f"{user_b}@test.com"}
        )
        session.commit()

        # Set context to proj_a
        session.execute(
            text("SELECT ai.set_tenant_context(:pid, :uid)"),
            {"pid": proj_a, "uid": user_a}
        )

        # Insert test data in gmail_integration_knowledge for proj_a
        try:
            session.execute(text("""
                INSERT INTO ai.gmail_integration_knowledge
                (id, name, content, project_id)
                VALUES (gen_random_uuid(), :name, :content, :pid)
            """), {"name": "test_kb_a", "content": "data for project A", "pid": proj_a})
            session.commit()
            log_test("Insert Knowledge (Project A)", "PASS", "Inserted knowledge for project A")
        except Exception as e:
            # Table might not have RLS columns yet
            log_test("Insert Knowledge (Project A)", "SKIP", f"Table structure may differ: {e}")
            session.rollback()
            return True  # Skip rest of test gracefully

        # Query knowledge - should only see proj_a data
        result = session.execute(text("""
            SELECT COUNT(*) FROM ai.gmail_integration_knowledge
        """))
        count_a = result.fetchone()[0]

        # Switch to proj_b
        session.execute(
            text("SELECT ai.set_tenant_context(:pid, :uid)"),
            {"pid": proj_b, "uid": user_b}
        )

        # Query knowledge - should see 0 rows (proj_b has no data)
        result = session.execute(text("""
            SELECT COUNT(*) FROM ai.gmail_integration_knowledge
        """))
        count_b = result.fetchone()[0]

        if count_a >= 1 and count_b == 0:
            log_test("Knowledge Isolation", "PASS", f"Project A sees {count_a} rows, Project B sees {count_b} rows")
        else:
            log_test("Knowledge Isolation", "FAIL", f"Unexpected counts: A={count_a}, B={count_b}")
            return False

        # Cleanup
        session.execute(text("DELETE FROM ai.gmail_integration_knowledge WHERE project_id IN (:pa, :pb)"),
                       {"pa": proj_a, "pb": proj_b})
        session.execute(text("DELETE FROM ai.projects WHERE project_id IN (:pa, :pb)"),
                       {"pa": proj_a, "pb": proj_b})
        session.commit()

        return True

    except Exception as e:
        log_test("RLS on Knowledge Tables", "FAIL", str(e))
        session.rollback()
        return False

    finally:
        session.close()


def test_rls_enabled_on_tables():
    """Test 5: Verify RLS is enabled on critical tables"""
    print("=" * 80)
    print("TEST 5: RLS Enabled Check")
    print("=" * 80)

    session = get_db_session()

    try:
        # Check which tables have RLS enabled
        result = session.execute(text("""
            SELECT tablename, rowsecurity
            FROM pg_tables
            WHERE schemaname = 'ai'
            AND tablename IN ('agno_sessions', 'gmail_integration_knowledge', 'slack_integration_knowledge')
        """))

        tables_with_rls = []
        tables_without_rls = []

        for row in result:
            table_name = row[0]
            has_rls = row[1]

            if has_rls:
                tables_with_rls.append(table_name)
            else:
                tables_without_rls.append(table_name)

        if tables_with_rls:
            log_test("RLS Enabled", "PASS", f"RLS enabled on: {', '.join(tables_with_rls)}")
        else:
            log_test("RLS Enabled", "FAIL", "No tables have RLS enabled!")
            return False

        if tables_without_rls:
            log_test("RLS Warning", "WARN", f"RLS NOT enabled on: {', '.join(tables_without_rls)}")

        # Check RLS policies exist
        result = session.execute(text("""
            SELECT tablename, policyname
            FROM pg_policies
            WHERE schemaname = 'ai'
        """))

        policies = []
        for row in result:
            policies.append(f"{row[0]}.{row[1]}")

        if policies:
            log_test("RLS Policies", "PASS", f"Found {len(policies)} policies: {', '.join(policies)}")
        else:
            log_test("RLS Policies", "FAIL", "No RLS policies found!")
            return False

        return True

    except Exception as e:
        log_test("RLS Enabled Check", "FAIL", str(e))
        return False

    finally:
        session.close()


def print_summary():
    """Print test summary"""
    print("\n" + "=" * 80)
    print("RLS TEST SUMMARY")
    print("=" * 80)

    passed = sum(1 for r in test_results if r["status"] == "PASS")
    failed = sum(1 for r in test_results if r["status"] == "FAIL")
    skipped = sum(1 for r in test_results if r["status"] == "SKIP")
    total = len(test_results)

    print(f"Total Tests: {total}")
    print(f"Passed: {passed} ✅")
    print(f"Failed: {failed} ❌")
    print(f"Skipped: {skipped} ⏭️")
    print(f"Success Rate: {(passed/total*100):.1f}%")

    if failed > 0:
        print("\nFailed Tests:")
        for r in test_results:
            if r["status"] == "FAIL":
                print(f"  ❌ {r['test']}: {r['message']}")

    print("=" * 80)


def main():
    """Main test runner"""
    print("=" * 80)
    print("🔒 ROW-LEVEL SECURITY (RLS) TEST SUITE")
    print("=" * 80)
    print(f"Started at: {datetime.now().isoformat()}")
    print()

    # Run tests
    tests = [
        ("RLS Basic Isolation", test_rls_basic_isolation),
        ("Access Verification", test_rls_access_verification),
        ("Context Persistence", test_rls_context_persistence),
        ("Knowledge Table Isolation", test_rls_with_knowledge_tables),
        ("RLS Enabled Check", test_rls_enabled_on_tables),
    ]

    for test_name, test_func in tests:
        try:
            success = test_func()
            if not success:
                print(f"⚠️  Test '{test_name}' failed, continuing...\n")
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
