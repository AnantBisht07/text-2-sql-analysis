#!/bin/bash
# End-to-end test for Gmail MVP via API

ACCESS_TOKEN="$1"

if [ -z "$ACCESS_TOKEN" ]; then
    echo "Usage: ./test_api_gmail.sh <access_token>"
    exit 1
fi

echo "================================================================================"
echo "GMAIL MVP - END-TO-END API TEST"
echo "================================================================================"
echo ""

echo "[Test] Sending Gmail query via API..."
echo ""

curl -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Show me my Gmail emails",
    "session_id": "test-gmail-mvp-final",
    "project_id": "anant-test-2011"
  }' 2>/dev/null | jq '.'

echo ""
echo "================================================================================"
echo "Check Docker logs for detailed execution flow:"
echo "  docker logs text2sql-app --tail 100 | grep -E '(Intent|Gmail|MCP|Schema)'"
echo "================================================================================"
