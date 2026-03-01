#!/usr/bin/env python3
"""
Test GA integration via orchestrator with natural language query
"""
import sys
import asyncio
from dotenv import load_dotenv

sys.path.insert(0, '.')
load_dotenv('.env')

TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc3MDc5NzM1NCwiZXhwIjoxNzcwODgzNzU0LCJqdGkiOiJkNDY3Njc2YS0wMTllLTQzN2MtYTAyYi1lYWUzOWJlZDQ3MGMifQ.Cg_hPdhPOS_z68oeGVA1VjvjVGDhVpSvk2thQh7Wigg"
SESSION_ID = "test_ga_session_123"

async def main():
    print("=" * 80)
    print("TESTING GA INTEGRATION VIA ORCHESTRATOR")
    print("=" * 80)
    print()

    from agents.new_sql.orchestrator import new_sql_orchestrator

    # Test query: Load GA data
    query = "Load GA data for last 7 days"

    print(f"Query: {query}")
    print()
    print("Processing...")
    print()

    result = await new_sql_orchestrator(
        message=query,
        access_token=TOKEN,
        session_id=SESSION_ID
    )

    print("=" * 80)
    print("ORCHESTRATOR RESPONSE:")
    print("=" * 80)
    print()
    print(result)
    print()

    print("=" * 80)
    print("TEST COMPLETE")
    print("=" * 80)
    print()

    if "SUCCESS" in result or "successfully loaded" in result.lower():
        print("[OK] GA data loaded successfully!")
        print()
        print("Now you can query the data with:")
        print('  "Show me sessions by device category"')
        print('  "What is total active users?"')
        print('  "Compare mobile vs desktop traffic"')
    else:
        print("[ERROR] Something went wrong - check the response above")

if __name__ == "__main__":
    asyncio.run(main())
