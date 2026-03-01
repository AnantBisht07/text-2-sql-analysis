#!/bin/bash

TOKEN="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VySWQiOiI2OTcwZDcxZGVkNmEyNTlhOWQyOGVjNTUiLCJvcmdJZCI6IjY5NzBkNzFkZWQ2YTI1OWE5ZDI4ZWM1NCIsImVtYWlsIjoiZGVlcGFrLmNAb3BlbmFuYWx5c3QuY29tIiwiZnVsbE5hbWUiOiJEZWVwYWsgQ2hhbmRlciIsImFjY291bnRUeXBlIjoiaW5kaXZpZHVhbCIsImlhdCI6MTc2OTUxNjA4MSwiZXhwIjoxNzY5NjAyNDgxLCJqdGkiOiI4MTcyMDJhYi01NWQ0LTQ4MmQtOGE5Ny0zZjBmZTQ2YmUzZDEifQ.y7MsSSs1hY6f_WjrRHNXX0sc-B__XLyVwHW5vW2FPzQ"

echo "================================================================"
echo "Postman Session Memory Guide"
echo "================================================================"
echo ""
echo "Step 1: First Request (fetch promotional emails)"
echo "----------------------------------------------------------------"

RESPONSE1=$(curl -s -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-Project-ID: anant-test-110" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "fetch my promotional emails and give me a summary"
  }')

SESSION_ID=$(echo "$RESPONSE1" | python -c "import sys, json; data=json.load(sys.stdin); print(data.get('session_id', ''))" 2>/dev/null)

echo "[Request 1]"
echo "Body:"
echo '{
    "message": "fetch my promotional emails and give me a summary"
}'
echo ""
echo "[Response 1]"
echo "Session ID: $SESSION_ID"
echo ""
echo "Response Preview:"
echo "$RESPONSE1" | python -m json.tool 2>/dev/null | grep -A 2 '"response"' | head -5

echo ""
echo "================================================================"
echo "Step 2: Second Request (CORRECT WAY - with session_id)"
echo "================================================================"
echo ""
echo "[Request 2 - WITH session_id]"
echo "Body:"
echo "{
    \"message\": \"okay, go for it.\",
    \"session_id\": \"$SESSION_ID\"    <-- MUST INCLUDE THIS!
}"

sleep 2

RESPONSE2=$(curl -s -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-Project-ID: anant-test-110" \
  -H "Content-Type: application/json" \
  -d "{
    \"message\": \"okay, go for it.\",
    \"session_id\": \"$SESSION_ID\"
  }")

echo ""
echo "[Response 2]"
echo "Response Preview:"
echo "$RESPONSE2" | python -m json.tool 2>/dev/null | grep -A 5 '"response"' | head -10

# Check if agent remembered context
if echo "$RESPONSE2" | grep -qi "clarification\|what you'd like\|what would you like"; then
    echo ""
    echo "[FAIL] Agent forgot context - session_id was not used properly"
else
    echo ""
    echo "[SUCCESS] Agent remembered the context!"
fi

echo ""
echo "================================================================"
echo "Step 3: Wrong Way (WITHOUT session_id) - For comparison"
echo "================================================================"
echo ""
echo "[Request 3 - WITHOUT session_id]"
echo "Body:"
echo '{
    "message": "okay, go for it."
    // NO session_id field - This is WRONG!
}'

sleep 2

RESPONSE3=$(curl -s -X POST http://localhost:8001/api/v1/chat \
  -H "Authorization: Bearer $TOKEN" \
  -H "X-Project-ID: anant-test-110" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "okay, go for it."
  }')

NEW_SESSION=$(echo "$RESPONSE3" | python -c "import sys, json; data=json.load(sys.stdin); print(data.get('session_id', ''))" 2>/dev/null)

echo ""
echo "[Response 3]"
echo "New Session ID: $NEW_SESSION (different from $SESSION_ID)"
echo "Response:"
echo "$RESPONSE3" | python -m json.tool 2>/dev/null | grep -A 3 '"response"' | head -8

echo ""
echo "================================================================"
echo "Summary for Postman Users"
echo "================================================================"
echo ""
echo "1. First request: Send your message WITHOUT session_id"
echo "   Response will include a NEW session_id"
echo ""
echo "2. Save the session_id from response"
echo ""
echo "3. All follow-up requests: Include that session_id in request body"
echo ""
echo "Example in Postman:"
echo "  Request 1 Body: { \"message\": \"fetch emails\" }"
echo "  Response 1:     { \"session_id\": \"abc-123\", ... }"
echo ""
echo "  Request 2 Body: { \"message\": \"show more\", \"session_id\": \"abc-123\" }"
echo "  Response 2:     Agent remembers \"fetch emails\" context!"
echo ""
echo "================================================================"
