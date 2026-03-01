# 🎉 Analytics Access Guide

Your analytics system is now accessible through **TWO interfaces**:

---

## 🌐 Option 1: Agno Cloud UI (os.agno.com)

**Status:** ✅ **NOW RUNNING**

### Access:
1. Go to: https://os.agno.com/
2. Connect to your local AgentOS (running on port 8000)
3. Select the **SQL Agent** (multi-dataset-sql-agent)
4. Ask your analytics questions!

### Example Questions:
- "Switch to analytics dataset"
- "Show me the last 7 days of daily usage"
- "Which API keys have the highest cost?"
- "Who are my top 5 power users?"
- "Compare test users vs genuine users"

### Note:
The SQL Agent has access to the **analytics** dataset along with other datasets (olist, northwind, etc.). Just tell it to switch to analytics first.

---

## 🖥️ Option 2: Local Swagger UI

**Status:** ✅ **ALREADY WORKING**

### Access:
Open in browser: http://localhost:8001/docs

### How to Use:
1. Find `POST /api/v1/chat` endpoint
2. Click "Try it out"
3. Enter your question:
   ```json
   {
     "message": "Show me the last 7 days of daily usage",
     "stream": false
   }
   ```
4. Click "Execute"
5. See results!

This interface is pre-configured with the **analytics dataset** as default.

---

## 📊 Available Analytics

Both interfaces can answer:

### Daily/Weekly Trends
- "Show me the last 30 days of usage"
- "What's the weekly usage trend?"
- "Calculate 7-day moving average"

### API Key Analysis
- "Which API keys have the highest cost?"
- "Are my API keys balanced?"
- "Show cost distribution across all keys"

### User Behavior
- "Who are my top 10 users?"
- "Compare test users vs genuine users"
- "What's the cost per request for each user segment?"

### Advanced Analytics
- "Find anomalies in daily usage"
- "What's my weekly growth rate?"
- "Show cost efficiency trend"

---

## 🔧 Technical Details

### AgentOS (Cloud UI Connection)
- **Container:** agent-os-1
- **Port:** 8000 (host) → 7777 (container)
- **Status:** Running
- **Agents Available:**
  - ✅ SQL Agent (with analytics dataset)
  - ✅ MCP Data Agent
  - ✅ YouTube Agent
  - ✅ Finance Agent
  - ✅ Memory Manager
  - ✅ Deep Knowledge Agent
  - ✅ Agno Knowledge Agent
  - ✅ Agno MCP Agent

### Text2SQL App (Local API)
- **Container:** text2sql-app
- **Port:** 8001
- **Status:** Running
- **Default Dataset:** analytics
- **Knowledge Base:** 13 example queries seeded

---

## ✅ What's Working

1. **Database Layer** ✅
   - PostgreSQL `analytics` schema
   - 5 tables populated with your data
   - 32 days of daily usage
   - 9 active API keys
   - 5 power users

2. **Knowledge Base** ✅
   - 13 example queries seeded
   - Agent knows which tables to use
   - Learning system enabled

3. **Both UIs** ✅
   - Agno Cloud UI connected
   - Local Swagger UI working
   - All test queries passing

---

## 🚀 Quick Start

### For Agno Cloud UI:
1. Go to https://os.agno.com/
2. Select "SQL Agent"
3. Say: "Switch to analytics dataset"
4. Ask: "Show me the last 5 days of daily usage"

### For Local Swagger UI:
1. Go to http://localhost:8001/docs
2. Try `POST /api/v1/chat`
3. Send: `{"message": "Show me the last 5 days of daily usage"}`

---

## 📝 Notes

- **Agno Cloud UI**: Connects to your local agent running on port 8000
- **Local Swagger UI**: Direct API access on port 8001
- **Analytics Dataset**: Available in both interfaces
- **Knowledge Base**: Shared across both interfaces
- **Learning**: Queries confirmed in either interface are saved for future use

---

**Both interfaces are now fully operational!** 🎉

Choose whichever you prefer - they both access the same analytics data and knowledge base.
