# 🔍 How to Trace API Flow

## ✅ Step 1: GA Data Already Deleted
All Google Analytics tables have been deleted. Fresh start ready!

## 🚀 Step 2: Run the Trace Script

**Option A: PowerShell (Recommended for Windows)**
```powershell
cd C:\Users\p\Downloads\text-2-sql_openanalyst-main\text-2-sql_openanalyst-main
.\trace_api_flow.ps1
```

**Option B: Using Docker Compose Directly**
```powershell
docker-compose logs -f text2sql-app
```

---

## 📬 Step 3: Send Request from Postman

**Endpoint:**
```
POST http://localhost:8001/api/v1/query
```

**Headers:**
```
Content-Type: application/json
```

**Body:**
```json
{
  "project_id": "new-anant-test-5173056",
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VyX2lkIjoiMDUwNzgyYmEtOGQ0ZS00ZmZmLTkzNGEtOGM3YjExNmZjMWM4IiwidXNlcl9lbWFpbCI6InZpc2hhbGt1bWFyLmRldkBvcGVuYW5hbHlzdC5jb20iLCJleHAiOjE3NzA5ODk4MTh9.Cq1VlCB12paCMBtO53Zf9hNr_TUyoPM_eWGAXnxQwdw",
  "query": "Show me website traffic for the last 7 days",
  "route_type": "new_sql"
}
```

---

## 📊 What You'll See:

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📥 NEW API REQUEST
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🔀 ROUTING: route_type=new_sql
🤖 AGENT: Orchestrator starting MCP_QUERY flow
📡 DATA FETCH: Fetched 153 rows from GA
📊 SCHEMA: Table ga_report_xxx has 12 columns
💾 STORAGE: INSERT INTO ga_report_xxx
💾 STORAGE: 153 rows inserted
🔄 SYNC: Sync strategy: FULL_SYNC
⚖️  EVALUATION: Judge Agent evaluating query
⚖️  EVALUATION: Score: 8/10
💡 RAG: Query saved to KB (auto-save, score >= 7)
📤 RESPONSE: Response sent
```

---

## 🎯 Key Metrics to Watch:

1. **Sync Strategy** → Should be **FULL_SYNC** (first time)
2. **Judge Score** → Watch for **score ≥ 7** (triggers auto-save)
3. **RAG Auto-Save** → Should say "**saved to KB**" without asking user
4. **Response Time** → Should be **~30-40 seconds** (optimized with 1 retry)

---

## 🐛 Troubleshooting:

**If PowerShell script doesn't work:**
```powershell
# Simple version - just show all logs
docker-compose logs -f text2sql-app
```

**If you see "execution policy" error:**
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\trace_api_flow.ps1
```

---

**Ready!** Run the PowerShell script and send your Postman request! 🚀
