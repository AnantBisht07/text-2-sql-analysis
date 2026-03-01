#!/bin/bash

TOKEN="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc2OTUxNjA4MSwiZXhwIjoxNzY5NjAyNDgxLCJqdGkiOiI4MTcyMDJhYi01NWQ0LTQ4MmQtOGE5Ny0zZjBmZTQ2YmUzZDEifQ.y7MsSSs1hY6f_WjrRHNXX0sc-B__XLyVwHW5vW2FPzQ"

echo "=========================================="
echo "Testing Session Memory (After Fix)"
echo "=========================================="

# First message - no session_id provided
echo ""
echo "1. First message: 'fetch my latest 2 emails'"
echo ""
RESPONSE1=$(curl -s -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-Project-ID: anant-test-110" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "fetch my latest 2 emails"
  }')

# Extract session_id from response
SESSION_ID=$(echo "$RESPONSE1" | python -c "import sys, json; data=json.load(sys.stdin); print(data.get('session_id', ''))" 2>/dev/null)

echo "[Response 1]"
echo "Session ID: $SESSION_ID"
echo "Response preview:"
echo "$RESPONSE1" | python -m json.tool 2>/dev/null | head -20

# Second message WITH session_id
if [ -n "$SESSION_ID" ] && [ "$SESSION_ID" != "null" ]; then
    echo ""
    echo "=========================================="
    echo "2. Second message WITH session_id: 'sure, fetch it then.'"
    echo "   Using session_id: $SESSION_ID"
    echo ""
    
    RESPONSE2=$(curl -s -X POST http://localhost:8001/api/v1/chat \
      -H "Authorization: Bearer $TOKEN" \
      -H "X-Project-ID: anant-test-110" \
      -H "Content-Type: application/json" \
      -d "{
        \"message\": \"sure, fetch it then.\",
        \"session_id\": \"$SESSION_ID\"
      }")
    
    echo "[Response 2]"
    echo "Response:"
    echo "$RESPONSE2" | python -m json.tool 2>/dev/null | grep -A 3 '"response"'
    
    # Check if context was remembered
    if echo "$RESPONSE2" | grep -q "clarification\|what you'd like"; then
        echo ""
        echo "[FAIL] Agent still has no context/memory"
    else
        echo ""
        echo "[SUCCESS] Agent remembered context!"
    fi
else
    echo ""
    echo "[ERROR] No session_id returned in first response"
fi

echo ""
echo "=========================================="
echo "Test Complete"
echo "=========================================="
