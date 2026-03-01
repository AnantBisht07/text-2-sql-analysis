#!/usr/bin/env python3
"""
Phase 2 Test Script - Project Management & Isolation
Purpose: Test project service, RLS, and project management APIs
"""

import os
import sys
import json
import requests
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


def test_project_service():
    """Test 1: Project Service Functions"""
    print("=" * 80)
    print("TEST 1: Project Service Functions")
    print("=" * 80)

    try:
        from services.project_service import get_project_service
        import uuid

        service = get_project_service()
        log_test("Initialize Service", "PASS", "Project service created")

        # Test get_or_create_project
        test_project_id = f"test_proj_{uuid.uuid4().hex[:8]}"
        test_user_id = f"test_user_{uuid.uuid4().hex[:8]}"
        test_email = f"{test_user_id}@test.com"

        project = service.get_or_create_project(test_project_id, test_user_id, test_email)

        if project and project["project_id"] == test_project_id and project["is_new"]:
            log_test("Create Project", "PASS", f"Created project: {test_project_id}")
        else:
            log_test("Create Project", "FAIL", f"Unexpected result: {project}")
            return False

        # Test get_or_create again (should not create new)
        project2 = service.get_or_create_project(test_project_id, test_user_id, test_email)

        if not project2["is_new"]:
            log_test("Get Existing Project", "PASS", "Found existing project")
        else:
            log_test("Get Existing Project", "FAIL", "Created new project instead of finding existing")
            return False

        # Test verify_project_access
        has_access = service.verify_project_access(test_project_id, test_user_id)

        if has_access:
            log_test("Verify Owner Access", "PASS", "Owner has access")
        else:
            log_test("Verify Owner Access", "FAIL", "Owner denied access")
            return False

        # Test access denial for non-owner
        other_user = f"other_user_{uuid.uuid4().hex[:8]}"
        has_access = service.verify_project_access(test_project_id, other_user)

        if not has_access:
            log_test("Deny Non-Owner Access", "PASS", "Non-owner correctly denied")
        else:
            log_test("Deny Non-Owner Access", "FAIL", "Non-owner has access")
            return False

        # Test list_user_projects
        projects = service.list_user_projects(test_user_id)

        if len(projects) >= 1 and any(p["project_id"] == test_project_id for p in projects):
            log_test("List Projects", "PASS", f"Found {len(projects)} projects")
        else:
            log_test("List Projects", "FAIL", f"Project not in list: {projects}")
            return False

        # Test get_project_details
        details = service.get_project_details(test_project_id)

        if details and details["project_id"] == test_project_id:
            log_test("Get Project Details", "PASS", "Retrieved project details")
        else:
            log_test("Get Project Details", "FAIL", f"Details not found: {details}")
            return False

        # Test update_project_metadata
        updated = service.update_project_metadata(
            test_project_id,
            test_user_id,
            {"test_key": "test_value"}
        )

        if updated:
            log_test("Update Metadata", "PASS", "Metadata updated")
        else:
            log_test("Update Metadata", "FAIL", "Failed to update metadata")
            return False

        # Test delete_project
        deleted = service.delete_project(test_project_id, test_user_id)

        if deleted:
            log_test("Delete Project", "PASS", "Project deleted")
        else:
            log_test("Delete Project", "FAIL", "Failed to delete project")
            return False

        return True

    except Exception as e:
        log_test("Project Service", "FAIL", str(e))
        return False


def test_project_apis():
    """Test 2: Project Management APIs"""
    print("=" * 80)
    print("TEST 2: Project Management APIs")
    print("=" * 80)

    # Check if TEST_TOKEN is set
    test_token = os.getenv("TEST_TOKEN")
    if not test_token:
        log_test("Project APIs", "SKIP", "TEST_TOKEN not set - skipping API tests")
        return True

    base_url = os.getenv("API_URL", "http://localhost:8000")

    try:
        headers = {
            "Authorization": f"Bearer {test_token}",
            "Content-Type": "application/json"
        }

        # Test list projects
        response = requests.get(f"{base_url}/api/v1/projects", headers=headers, timeout=5)

        if response.status_code == 200:
            data = response.json()
            log_test("List Projects API", "PASS", f"Found {data.get('total', 0)} projects")
        else:
            log_test("List Projects API", "FAIL", f"Status: {response.status_code}")
            return False

        # Test get project stats
        response = requests.get(f"{base_url}/api/v1/projects/stats/summary", headers=headers, timeout=5)

        if response.status_code == 200:
            stats = response.json()
            log_test("Project Stats API", "PASS", details=stats)
        else:
            log_test("Project Stats API", "FAIL", f"Status: {response.status_code}")
            return False

        return True

    except requests.exceptions.ConnectionError:
        log_test("Project APIs", "SKIP", "API server not running")
        return True

    except Exception as e:
        log_test("Project APIs", "FAIL", str(e))
        return False


def test_tenant_context():
    """Test 3: Tenant Context Management"""
    print("=" * 80)
    print("TEST 3: Tenant Context Management")
    print("=" * 80)

    try:
        from services.project_service import get_project_service
        import uuid

        service = get_project_service()

        test_project = f"test_proj_{uuid.uuid4().hex[:8]}"
        test_user = f"test_user_{uuid.uuid4().hex[:8]}"

        # Create project
        service.get_or_create_project(test_project, test_user, f"{test_user}@test.com")
        log_test("Create Test Project", "PASS", f"Created {test_project}")

        # Set tenant context
        service.set_tenant_context(test_project, test_user)
        log_test("Set Context", "PASS", "Context set")

        # Get current context
        context = service.get_current_context()

        if context["project_id"] == test_project and context["user_id"] == test_user:
            log_test("Verify Context", "PASS", f"Context: {context}")
        else:
            log_test("Verify Context", "FAIL", f"Expected {test_project}, got {context}")
            return False

        # Cleanup
        service.delete_project(test_project, test_user)

        return True

    except Exception as e:
        log_test("Tenant Context", "FAIL", str(e))
        return False


def test_integration_flow():
    """Test 4: Integration Flow (End-to-End)"""
    print("=" * 80)
    print("TEST 4: Integration Flow")
    print("=" * 80)

    try:
        from services.project_service import get_project_service
        import uuid

        service = get_project_service()

        # Simulate user flow
        user_id = f"user_{uuid.uuid4().hex[:8]}"
        project_id = f"proj_{uuid.uuid4().hex[:8]}"
        email = f"{user_id}@example.com"

        # Step 1: User makes first request (project created)
        project = service.get_or_create_project(project_id, user_id, email)
        log_test("Step 1: First Request", "PASS", "Project auto-created")

        # Step 2: Set tenant context
        service.set_tenant_context(project_id, user_id)
        log_test("Step 2: Set Context", "PASS", "Context set for RLS")

        # Step 3: Verify context
        context = service.get_current_context()
        if context["project_id"] == project_id:
            log_test("Step 3: Context Active", "PASS", "RLS context active")
        else:
            log_test("Step 3: Context Active", "FAIL", "Context not active")
            return False

        # Step 4: List user's projects
        projects = service.list_user_projects(user_id)
        if any(p["project_id"] == project_id for p in projects):
            log_test("Step 4: List Projects", "PASS", f"Found project in list ({len(projects)} total)")
        else:
            log_test("Step 4: List Projects", "FAIL", "Project not in list")
            return False

        # Step 5: Update metadata
        updated = service.update_project_metadata(project_id, user_id, {"env": "test"})
        log_test("Step 5: Update Metadata", "PASS" if updated else "FAIL", "Metadata updated")

        # Step 6: Clean up
        deleted = service.delete_project(project_id, user_id)
        log_test("Step 6: Cleanup", "PASS" if deleted else "FAIL", "Project deleted")

        return True

    except Exception as e:
        log_test("Integration Flow", "FAIL", str(e))
        return False


def print_summary():
    """Print test summary"""
    print("\n" + "=" * 80)
    print("TEST SUMMARY - PHASE 2")
    print("=" * 80)

    passed = sum(1 for r in test_results if r["status"] == "PASS")
    failed = sum(1 for r in test_results if r["status"] == "FAIL")
    skipped = sum(1 for r in test_results if r["status"] == "SKIP")
    total = len(test_results)

    print(f"Total Tests: {total}")
    print(f"Passed: {passed} ✅")
    print(f"Failed: {failed} ❌")
    print(f"Skipped: {skipped} ⏭️")
    if total > 0:
        print(f"Success Rate: {(passed/total*100):.1f}%")

    if failed > 0:
        print("\nFailed Tests:")
        for r in test_results:
            if r["status"] == "FAIL":
                print(f"  ❌ {r['test']}: {r['message']}")

    print("=" * 80)

    # Save results
    results_file = project_root / "test_results_phase2.json"
    with open(results_file, 'w') as f:
        json.dump(test_results, f, indent=2)
    print(f"\n📄 Detailed results saved to: {results_file}")


def main():
    """Main test runner"""
    print("=" * 80)
    print("🚀 PHASE 2 TEST SUITE - Project Management & Isolation")
    print("=" * 80)
    print(f"Started at: {datetime.now().isoformat()}")
    print()

    # Load environment
    from dotenv import load_dotenv
    load_dotenv()

    # Run tests
    tests = [
        ("Project Service Functions", test_project_service),
        ("Project Management APIs", test_project_apis),
        ("Tenant Context Management", test_tenant_context),
        ("Integration Flow", test_integration_flow),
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

    print("\n📋 Next Steps:")
    print("   1. Run RLS tests: python tests/test_rls.py")
    print("   2. Test project APIs with real token")
    print("   3. Move to Phase 3: Production Ready")

    # Return exit code
    failed = sum(1 for r in test_results if r["status"] == "FAIL")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
