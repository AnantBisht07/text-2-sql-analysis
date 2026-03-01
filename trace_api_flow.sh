#!/bin/bash
# Comprehensive API Flow Tracer for Text2SQL Application
# Shows: Request → Routing → Agent → Data Fetch → Storage → Evaluation → Response

echo "========================================="
echo "🔍 TEXT2SQL API FLOW TRACER"
echo "========================================="
echo ""
echo "This will show you:"
echo "  1. ✅ API Request Received"
echo "  2. 🔀 Request Routing (new_sql vs old_sql)"
echo "  3. 🤖 Agent Execution (which agent, what tools)"
echo "  4. 📡 MCP Data Fetch (GA/Gmail data retrieval)"
echo "  5. 📊 Schema Inference (table structure)"
echo "  6. 💾 Data Storage (Doltgres inserts)"
echo "  7. 🔄 Sync Strategy (FULL_SYNC or INCREMENTAL_SYNC)"
echo "  8. ⚖️  Judge Evaluation (query quality score)"
echo "  9. 💡 RAG Pipeline (knowledge base save)"
echo "  10. 📤 Response Sent"
echo ""
echo "========================================="
echo "Starting live log monitoring..."
echo "Press Ctrl+C to stop"
echo "========================================="
echo ""

# Color codes for better readability
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
MAGENTA='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Follow logs with comprehensive filtering
docker-compose logs -f text2sql-app 2>&1 | grep --line-buffered -E \
    "POST /api/v1/query|"\
"Request received|"\
"new_sql agent|"\
"old_sql agent|"\
"route_type|"\
"Orchestrator|"\
"MCP_QUERY flow|"\
"fetch_ga_reports_via_mcp|"\
"Fetched.*rows|"\
"infer_schema_from_ga_data|"\
"Table.*columns|"\
"load_ga_data_to_doltgres|"\
"Sync strategy|"\
"FULL_SYNC|"\
"INCREMENTAL_SYNC|"\
"INSERT INTO|"\
"rows inserted|"\
"Evaluation Loop|"\
"Judge Agent|"\
"Score:|"\
"confidence_score|"\
"knowledge base|"\
"saved to KB|"\
"RAG enhancement|"\
"Response sent|"\
"ERROR|"\
"FAIL|"\
"SUCCESS|"\
"[OK]" \
| while IFS= read -r line; do
    # Color coding based on keywords
    if [[ "$line" =~ "POST /api/v1/query" ]]; then
        echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
        echo -e "${GREEN}📥 NEW API REQUEST${NC}"
        echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
        echo "$line"
    elif [[ "$line" =~ "route_type"|"new_sql agent"|"old_sql agent" ]]; then
        echo -e "${CYAN}🔀 ROUTING: $line${NC}"
    elif [[ "$line" =~ "Orchestrator"|"MCP_QUERY flow" ]]; then
        echo -e "${BLUE}🤖 AGENT: $line${NC}"
    elif [[ "$line" =~ "fetch_ga_reports_via_mcp"|"Fetched.*rows" ]]; then
        echo -e "${MAGENTA}📡 DATA FETCH: $line${NC}"
    elif [[ "$line" =~ "infer_schema_from_ga_data"|"Table.*columns" ]]; then
        echo -e "${YELLOW}📊 SCHEMA: $line${NC}"
    elif [[ "$line" =~ "load_ga_data_to_doltgres"|"INSERT INTO"|"rows inserted" ]]; then
        echo -e "${CYAN}💾 STORAGE: $line${NC}"
    elif [[ "$line" =~ "Sync strategy"|"FULL_SYNC"|"INCREMENTAL_SYNC" ]]; then
        echo -e "${YELLOW}🔄 SYNC: $line${NC}"
    elif [[ "$line" =~ "Evaluation Loop"|"Judge Agent"|"Score:"|"confidence_score" ]]; then
        echo -e "${MAGENTA}⚖️  EVALUATION: $line${NC}"
    elif [[ "$line" =~ "knowledge base"|"saved to KB"|"RAG enhancement" ]]; then
        echo -e "${GREEN}💡 RAG: $line${NC}"
    elif [[ "$line" =~ "ERROR"|"FAIL" ]]; then
        echo -e "${RED}❌ ERROR: $line${NC}"
    elif [[ "$line" =~ "SUCCESS"|"\[OK\]" ]]; then
        echo -e "${GREEN}✅ $line${NC}"
    else
        echo "$line"
    fi
done
