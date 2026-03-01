# Comprehensive API Flow Tracer for Text2SQL Application (PowerShell)
# Shows: Request → Routing → Agent → Data Fetch → Storage → Evaluation → Response

Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "🔍 TEXT2SQL API FLOW TRACER" -ForegroundColor Cyan
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "This will show you:" -ForegroundColor Yellow
Write-Host "  1. ✅ API Request Received"
Write-Host "  2. 🔀 Request Routing (new_sql vs old_sql)"
Write-Host "  3. 🤖 Agent Execution (which agent, what tools)"
Write-Host "  4. 📡 MCP Data Fetch (GA/Gmail data retrieval)"
Write-Host "  5. 📊 Schema Inference (table structure)"
Write-Host "  6. 💾 Data Storage (Doltgres inserts)"
Write-Host "  7. 🔄 Sync Strategy (FULL_SYNC or INCREMENTAL_SYNC)"
Write-Host "  8. ⚖️  Judge Evaluation (query quality score)"
Write-Host "  9. 💡 RAG Pipeline (knowledge base save)"
Write-Host "  10. 📤 Response Sent"
Write-Host ""
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host "Starting live log monitoring..." -ForegroundColor Green
Write-Host "Press Ctrl+C to stop" -ForegroundColor Yellow
Write-Host "=========================================" -ForegroundColor Cyan
Write-Host ""

# Follow Docker logs and filter for relevant events
docker-compose logs -f text2sql-app 2>&1 | ForEach-Object {
    $line = $_

    # API Request
    if ($line -match "POST /api/v1/query") {
        Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Green
        Write-Host "📥 NEW API REQUEST" -ForegroundColor Green
        Write-Host "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━" -ForegroundColor Green
        Write-Host $line
    }
    # Routing
    elseif ($line -match "route_type|new_sql agent|old_sql agent") {
        Write-Host "🔀 ROUTING: $line" -ForegroundColor Cyan
    }
    # Agent Execution
    elseif ($line -match "Orchestrator|MCP_QUERY flow") {
        Write-Host "🤖 AGENT: $line" -ForegroundColor Blue
    }
    # Data Fetch
    elseif ($line -match "fetch_ga_reports_via_mcp|Fetched.*rows") {
        Write-Host "📡 DATA FETCH: $line" -ForegroundColor Magenta
    }
    # Schema Inference
    elseif ($line -match "infer_schema_from_ga_data|Table.*columns") {
        Write-Host "📊 SCHEMA: $line" -ForegroundColor Yellow
    }
    # Data Storage
    elseif ($line -match "load_ga_data_to_doltgres|INSERT INTO|rows inserted") {
        Write-Host "💾 STORAGE: $line" -ForegroundColor Cyan
    }
    # Sync Strategy
    elseif ($line -match "Sync strategy|FULL_SYNC|INCREMENTAL_SYNC") {
        Write-Host "🔄 SYNC: $line" -ForegroundColor Yellow
    }
    # Evaluation
    elseif ($line -match "Evaluation Loop|Judge Agent|Score:|confidence_score") {
        Write-Host "⚖️  EVALUATION: $line" -ForegroundColor Magenta
    }
    # RAG Pipeline
    elseif ($line -match "knowledge base|saved to KB|RAG enhancement") {
        Write-Host "💡 RAG: $line" -ForegroundColor Green
    }
    # Errors
    elseif ($line -match "ERROR|FAIL") {
        Write-Host "❌ ERROR: $line" -ForegroundColor Red
    }
    # Success
    elseif ($line -match "SUCCESS|\[OK\]") {
        Write-Host "✅ $line" -ForegroundColor Green
    }
    # Response sent
    elseif ($line -match "Response sent") {
        Write-Host "📤 RESPONSE: $line" -ForegroundColor Green
    }
    # Everything else
    else {
        # Only show lines with relevant keywords
        if ($line -match "Request received|route_type|status_code|duration") {
            Write-Host $line -ForegroundColor Gray
        }
    }
}
