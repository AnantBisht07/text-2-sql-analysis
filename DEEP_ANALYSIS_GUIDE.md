# Deep Analysis Agent - Implementation Guide

## 🎯 What We Built

A **hybrid intelligent system** that automatically detects when users need comprehensive analysis and switches between:
- **Normal Mode**: Single-query execution (fast, efficient)
- **Deep Analysis Mode**: Multi-dimensional insights generation (comprehensive, 200+ insights)

---

## 📋 Architecture

### Files Created/Modified

1. **NEW: `agents/new_sql/deep_analysis_agent.py`**
   - Mode detection logic (hybrid approach)
   - Multi-dimensional query generator
   - LLM-based insights synthesis
   - Parallel query execution

2. **MODIFIED: `agents/new_sql/orchestrator.py`**
   - Integrated mode detection (line ~754)
   - Added routing logic for deep vs normal mode
   - Fallback handling if deep analysis fails

---

## 🔍 Mode Detection Rules

### Deep Analysis Triggers:

**Priority 1: User Override**
```json
{
  "message": "Analyze my data",
  "mode": "deep_analysis"  // Explicit override
}
```

**Priority 2: Prefix Detection**
```
User: "deep: Give me insights about 10x.in"
       ↑
      Triggers deep mode
```

**Priority 3: Keyword Detection** (Fast Path)
- Keywords: `insights`, `analyze`, `comprehensive`, `deep dive`, `report`, `200`, `100`
- Example: "Give me **200 insights** about 10x.in" → Deep mode ✅

**Priority 4: Heuristics**
- Numbers ≥ 50: "Show me 100 trends" → Deep mode ✅
- Multiple dimensions: "Compare by date and country" → Deep mode ✅
- Exploratory language: "Why did traffic drop?" → Deep mode ✅
- Long complex queries: >100 chars with multiple parts → Deep mode ✅

**Default: Normal Mode**
- Simple queries: "Show 5 emails" → Normal mode ⚡
- Single metric: "Total sessions?" → Normal mode ⚡

---

## 🚀 How It Works

### Deep Analysis Flow:

```
User Query: "Give me 200 insights about 10x.in"
    ↓
[Step 1] Mode Detection
    → Keywords matched: "200", "insights"
    → Mode: DEEP_ANALYSIS ✅
    ↓
[Step 2] Extract Dimensions from Schema
    → Found: date, country, city, device, browser, source, medium
    ↓
[Step 3] Generate 10-20 Dimensional Queries
    → Query 1: GROUP BY date
    → Query 2: GROUP BY country
    → Query 3: GROUP BY device
    → Query 4: GROUP BY source
    → Query 5: Time-series analysis
    → ...
    ↓
[Step 4] Execute Queries in Parallel
    → All queries run simultaneously (fast!)
    ↓
[Step 5] LLM Synthesis
    → DeepSeek analyzes all results
    → Generates 200+ numbered insights
    → Organized by dimension
    → Includes trends, patterns, recommendations
    ↓
[Step 6] Return Comprehensive Report
```

### Normal Query Flow:

```
User Query: "Show my last 5 emails"
    ↓
[Step 1] Mode Detection
    → No keywords matched
    → Mode: NORMAL ⚡
    ↓
[Step 2] Single Evaluation Loop
    → SQL Agent generates ONE query
    → Judge evaluates (score ≥ 7 = pass)
    ↓
[Step 3] Return Results
```

---

## 📊 Example Queries

### Deep Analysis Mode (Comprehensive):

| Query | Mode | Why? |
|-------|------|------|
| "Give me 200 insights about 10x.in" | DEEP | Keywords: "200", "insights" |
| "Analyze my Google Analytics traffic" | DEEP | Keyword: "analyze" |
| "deep: Show me performance breakdown" | DEEP | Prefix: "deep:" |
| "Why did engagement drop last month?" | DEEP | Exploratory: "why" |
| "Compare desktop vs mobile performance" | DEEP | Multi-dimensional: "compare" |
| "Show me comprehensive report" | DEEP | Keyword: "comprehensive" |

### Normal Mode (Fast):

| Query | Mode | Why? |
|-------|------|------|
| "Show my last 5 emails" | NORMAL | Simple, specific |
| "Total sessions this month" | NORMAL | Single metric |
| "Users from India" | NORMAL | Single filter |
| "Latest 10 Gmail messages" | NORMAL | No analysis needed |

---

## 🔧 Testing

### Test 1: Deep Analysis (Should trigger)
```bash
curl -X POST http://localhost:8001/v1/chat \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Give me 200 insights about 10x.in",
    "session_id": "test-deep-1",
    "project_id": "test-project"
  }'
```

**Expected:**
- Log: `[GA Step 3A] Analysis mode determined: DEEP_ANALYSIS`
- Log: `[GA Step 3B] 🔬 Deep Analysis Mode Activated`
- Response: Comprehensive report with 200+ insights

### Test 2: Normal Mode (Should NOT trigger)
```bash
curl -X POST http://localhost:8001/v1/chat \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Show me total sessions",
    "session_id": "test-normal-1",
    "project_id": "test-project"
  }'
```

**Expected:**
- Log: `[GA Step 3A] Analysis mode determined: NORMAL`
- Log: `[GA Step 3B] ⚡ Normal Query Mode`
- Response: Quick single-query result

### Test 3: Explicit Override
```bash
curl -X POST http://localhost:8001/v1/chat \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Show me data",
    "mode": "deep_analysis",
    "session_id": "test-override",
    "project_id": "test-project"
  }'
```

**Expected:**
- Log: `[Deep Analysis] Mode override by user: DEEP_ANALYSIS`
- Response: Deep analysis even for simple query

---

## 📈 Performance

### Normal Mode:
- Time: ~10-30 seconds
- Queries: 1
- LLM Calls: 2-3 (SQL Agent + Judge)

### Deep Analysis Mode:
- Time: ~2-5 minutes
- Queries: 10-20 (parallel execution)
- LLM Calls: 11-21 (query generation) + 1 (synthesis)
- Output: 200+ insights

---

## 🎛️ Configuration

### Environment Variables

Add to `.env`:

```bash
# Deep Analysis Configuration
DEEP_ANALYSIS_MAX_QUERIES=20  # Max dimensional queries to run
DEEP_ANALYSIS_TIMEOUT=300      # Timeout in seconds (5 minutes)
DEEP_ANALYSIS_MODEL=deepseek/deepseek-chat  # LLM model for synthesis
```

### Runtime Override

```python
# In orchestrator.py, you can pass explicit mode from request:
explicit_mode = request.get('mode')  # "deep_analysis" or "normal"

analysis_mode = determine_analysis_mode(
    query=message,
    explicit_mode=explicit_mode
)
```

---

## 🐛 Debugging

### Check Logs:

```bash
docker logs text2sql-app -f | grep "Deep Analysis"
```

**Key Log Lines:**
- `[Deep Analysis] Mode triggered by keywords: ['insights', '200']`
- `[Deep Analysis] Heuristic match: Number ≥50 found (200)`
- `[GA Step 3A] Analysis mode determined: DEEP_ANALYSIS`
- `[GA Step 3B] 🔬 Deep Analysis Mode Activated`
- `[Deep Analysis] Generated 12 dimensional queries`
- `[Deep Analysis] 12/12 queries successful`
- `[Deep Analysis] LLM generated 15000 chars of insights`

---

## 🔄 Future Enhancements

1. **Caching**: Cache dimensional query results for faster subsequent analysis
2. **Progressive Streaming**: Stream insights as they're generated (don't wait for all queries)
3. **Custom Dimensions**: Allow users to specify which dimensions to analyze
4. **Comparison Mode**: "Compare this month vs last month" → automatic time-period comparison
5. **AI-Suggested Queries**: LLM suggests follow-up questions based on initial findings

---

## ✅ Checklist - What You Get

- ✅ **Automatic Detection**: No need to specify mode manually
- ✅ **Smart Triggers**: Keywords + heuristics + user override
- ✅ **Multi-Dimensional**: Analyzes data across all dimensions
- ✅ **Parallel Execution**: Fast query execution
- ✅ **LLM Synthesis**: Intelligent narrative generation
- ✅ **200+ Insights**: Comprehensive numbered insights
- ✅ **Organized Report**: Structured by dimension
- ✅ **Fallback Safe**: Falls back to normal mode if deep analysis fails
- ✅ **Production Ready**: Error handling, logging, timeouts

---

## 📞 Support

If deep analysis fails, check:
1. Database connection (psycopg async)
2. OpenRouter API key
3. Container logs for specific errors
4. Schema metadata has columns defined

For questions: Check logs with `docker logs text2sql-app -f`
