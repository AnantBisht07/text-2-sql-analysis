#!/bin/bash
# Test MCP Gateway with real user token

TOKEN="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc2OTUxNjA4MSwiZXhwIjoxNzY5NjAyNDgxLCJqdGkiOiI4MTcyMDJhYi01NWQ0LTQ4MmQtOGE5Ny0zZjBmZTQ2YmUzZDEifQ.y7MsSSs1hY6f_WjrRHNXX0sc-B__XLyVwHW5vW2FPzQ"

echo "=================================="
echo "Testing Chat API with Gmail Query"
echo "=================================="
echo ""
echo "User: deepak.c@openanalyst.com"
echo "Query: Show me my latest 5 emails"
echo ""

curl -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-Project-ID: test-deepak-project" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Show me my latest 5 emails"
  }' \
  | python -m json.tool

echo ""
echo "=================================="
echo "Test Complete"
echo "=================================="
