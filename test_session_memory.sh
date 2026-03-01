#!/bin/bash

TOKEN="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc2OTUxNjA4MSwiZXhwIjoxNzY5NjAyNDgxLCJqdGkiOiI4MTcyMDJhYi01NWQ0LTQ4MmQtOGE5Ny0zZjBmZTQ2YmUzZDEifQ.y7MsSSs1hY6f_WjrRHNXX0sc-B__XLyVwHW5vW2FPzQ"

echo "=================================="
echo "Testing Session Memory"
echo "=================================="

# First message
echo ""
echo "1. First message: 'fetch my latest 2 emails'"
RESPONSE1=$(curl -s -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-Project-ID: anant-test-110" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "fetch my latest 2 emails"
  }')

echo "Response 1:"
echo "$RESPONSE1" | python -m json.tool | head -20

# Extract session_id
SESSION_ID=$(echo "$RESPONSE1" | python -c "import sys, json; data=json.load(sys.stdin); print(data.get('session_id', 'null'))")
echo ""
echo "[INFO] Session ID from first response: $SESSION_ID"

# Second message WITHOUT session_id
echo ""
echo "2. Second message WITHOUT session_id: 'sure, fetch it then.'"
RESPONSE2=$(curl -s -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-Project-ID: anant-test-110" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "sure, fetch it then."
  }')

echo "Response 2 (without session_id):"
echo "$RESPONSE2" | python -m json.tool | grep -A 5 "response"

# Third message WITH session_id
if [ "$SESSION_ID" != "null" ]; then
    echo ""
    echo "3. Third message WITH session_id: 'sure, fetch it then.'"
    RESPONSE3=$(curl -s -X POST http://localhost:8001/api/v1/chat \
      -H "Authorization: Bearer $TOKEN" \
      -H "X-Project-ID: anant-test-110" \
      -H "Content-Type: application/json" \
      -d "{
        \"message\": \"sure, fetch it then.\",
        \"session_id\": \"$SESSION_ID\"
      }")

    echo "Response 3 (with session_id):"
    echo "$RESPONSE3" | python -m json.tool | grep -A 5 "response"
else
    echo ""
    echo "[ERROR] No session_id returned, cannot test with session_id"
fi

echo ""
echo "=================================="
echo "Test Complete"
echo "=================================="
