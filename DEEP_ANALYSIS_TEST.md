# Deep Analysis Testing Guide

## ✅ What's Ready

The deep analysis system is now fully integrated and ready for testing:

1. **Intent Agent** - Classifies queries as NORMAL or DEEP_ANALYSIS
2. **Orchestrator** - Routes to appropriate mode after data loading
3. **Deep Analysis Agent** - Generates 50+ queries across 5 phases
4. **Architecture Flow**: Intent → Data Load → Analysis Mode → 200+ Insights

## 🧪 Test Commands

### Test 1: Deep Analysis Mode (Should generate 200+ insights)

```bash
curl -X POST http://localhost:8001/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Give me 200 insights about 10x.in",
    "session_id": "test-deep-analysis-1",
    "project_id": "test-project-1"
  }'
```

**Expected Behavior:**
- Intent Agent classifies as: `"analysis_mode": "DEEP_ANALYSIS"`
- GA data loads into Doltgres first
- Deep Analysis Agent generates 50+ dimensional queries
- Parallel execution of all queries
- LLM synthesizes 200+ numbered insights
- Response time: 2-5 minutes

**Check Logs:**
```powershell
docker logs text2sql-app -f
```

**Look for:**
- `[GA Step 3A] Analysis mode from intent agent: DEEP_ANALYSIS`
- `[GA Step 3B] Deep Analysis Mode Activated`
- `[Deep Analysis] Generating dimensional queries`
- `[Deep Analysis] Generated X dimensional queries`
- `[Deep Analysis] Executing queries in parallel`
- `[Deep Analysis] X/X queries successful`
- `[Deep Analysis] Synthesizing insights with LLM`

---

### Test 2: Normal Mode (Should run single query)

```bash
curl -X POST http://localhost:8001/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Show me total sessions this month",
    "session_id": "test-normal-1",
    "project_id": "test-project-1"
  }'
```

**Expected Behavior:**
- Intent Agent classifies as: `"analysis_mode": "NORMAL"`
- GA data loads into Doltgres
- Normal evaluation loop runs (1 query)
- Quick response with single metric
- Response time: 10-30 seconds

**Check Logs:**
```powershell
docker logs text2sql-app -f
```

**Look for:**
- `[GA Step 3A] Analysis mode from intent agent: NORMAL`
- `[GA Step 3B] Normal Query Mode`

---

## 📊 Deep Analysis Triggers

The Intent Agent will classify as **DEEP_ANALYSIS** when:

### Explicit Keywords:
- "insights", "analyze", "comprehensive", "deep dive", "report"
- Example: "**Analyze** my Google Analytics traffic" ✅

### High Numbers:
- Numbers ≥ 50 in query
- Example: "Give me **200 insights** about 10x.in" ✅
- Example: "Show me **100 trends**" ✅

### Multiple Dimensions:
- "by country and device", "breakdown by source and medium"
- Example: "**Compare** desktop vs mobile performance" ✅

### Exploratory Language:
- "why", "what trends", "what patterns", "how is", "what happened"
- Example: "**Why** did engagement drop last month?" ✅

### Prefix Override:
- Start query with "deep:"
- Example: "**deep:** Show me performance breakdown" ✅

---

## 🔍 What Deep Analysis Provides

### 5-Phase Query Generation:

1. **Phase 1: Single-Dimension Analysis** (10-15 queries)
   - Each dimension: date, country, device, browser, source, medium, campaign
   - Aggregations: SUM, AVG, MAX, MIN for all metrics
   - Example: "Total sessions by country with engagement metrics"

2. **Phase 2: Cross-Dimensional Analysis** (20-30 queries)
   - All dimension combinations: country×device, source×medium, date×country
   - Example: "Sessions by source AND device with conversion rates"

3. **Phase 3: Time-Series Analysis** (5-10 queries)
   - Daily trends: "Daily sessions over time"
   - Weekly trends: "Weekly user growth"
   - Moving averages: "7-day moving average of engagement"

4. **Phase 4: Top/Bottom Performers** (5-10 queries)
   - Top 10 by metric: "Top 10 countries by sessions"
   - Bottom 10 by metric: "Bottom 10 sources by conversion"
   - Outliers: "Devices with abnormally high bounce rate"

5. **Phase 5: Distribution Analysis** (5-10 queries)
   - Engagement buckets: "Users by engagement level"
   - Session duration buckets: "Distribution of session lengths"
   - Value analysis: "High-value vs low-value segments"

### LLM Synthesis:
- DeepSeek analyzes all query results
- Generates 200+ numbered insights
- Organized by dimension
- Includes trends, patterns, anomalies, recommendations

---

## 🐛 Troubleshooting

### Deep Analysis Not Triggering:

**Check 1: Intent Agent Response**
```powershell
docker logs text2sql-app -f | Select-String "analysis_mode"
```
- Should see: `"analysis_mode": "DEEP_ANALYSIS"` in Intent Agent response

**Check 2: Mode Detection Log**
```powershell
docker logs text2sql-app -f | Select-String "Analysis mode from intent agent"
```
- Should see: `[GA Step 3A] Analysis mode from intent agent: DEEP_ANALYSIS`

**Check 3: Deep Analysis Activation**
```powershell
docker logs text2sql-app -f | Select-String "Deep Analysis Mode"
```
- Should see: `[GA Step 3B] Deep Analysis Mode Activated`

### Deep Analysis Errors:

**Check for:**
- Database connection issues: `psycopg` errors
- OpenRouter API failures: Check API key in .env
- Query generation failures: Check schema metadata
- LLM synthesis failures: Check DeepSeek model availability

---

## 📈 Performance Expectations

### Normal Mode:
- ⚡ Time: 10-30 seconds
- ⚡ Queries: 1
- ⚡ LLM Calls: 2-3 (Intent + SQL Agent + Judge)

### Deep Analysis Mode:
- 🔬 Time: 2-5 minutes
- 🔬 Queries: 50+ (parallel execution)
- 🔬 LLM Calls: 51+ (Intent + 50 query generations + Synthesis)
- 🔬 Output: 200+ numbered insights organized by dimension

---

## ✅ Success Criteria

After running Test 1 ("Give me 200 insights about 10x.in"), you should see:

1. ✅ Intent Agent returns `"analysis_mode": "DEEP_ANALYSIS"`
2. ✅ GA data loads into Doltgres (table created)
3. ✅ Deep Analysis Agent generates 50+ queries
4. ✅ All queries execute in parallel (fast!)
5. ✅ LLM synthesizes comprehensive report
6. ✅ Response contains 200+ numbered insights
7. ✅ Insights organized by dimension (country, device, time, etc.)
8. ✅ Includes trends, patterns, anomalies, recommendations

---

## 🎯 Next Steps After Testing

If Test 1 succeeds:
- ✅ Deep analysis is working end-to-end
- ✅ Intent Agent routing is correct
- ✅ Architecture preserves data loading flow
- ✅ Ready for production use

If Test 1 fails:
- Check logs for specific error messages
- Verify OpenRouter API key is working
- Confirm database connection is stable
- Test with simpler query first
