# 📬 Postman Testing Guide - Google Analytics Integration

Complete guide for testing the GA integration with Doltgres in Postman.

---

## 🔧 **Setup**

### **Base URL**
```
http://localhost:8000
```

### **Required Headers**
```json
{
  "Content-Type": "application/json",
  "Authorization": "Bearer <YOUR_ACCESS_TOKEN>"
}
```

**Get your access token from OpenAnalyst:**
- Login to https://web.openanalyst.com
- Copy your JWT token from the browser (DevTools → Application → LocalStorage)

---

## 🧪 **Test Scenarios**

### **Scenario 1: New User - First Time Loading GA Data**

**Purpose:** Test FULL_SYNC with dynamic property ID extraction

#### **Request:**
```http
POST http://localhost:8000/chat
Content-Type: application/json
Authorization: Bearer <YOUR_TOKEN>

{
  "message": "Load GA data from property 521729668 for last 30 days",
  "session_id": "user_alice_123"
}
```

#### **What Happens:**
1. ✅ Intent agent extracts `property_id: "521729668"`
2. ✅ Creates new session for `user_alice_123`
3. ✅ Detects **FULL_SYNC** (no existing table)
4. ✅ Fetches 30 days of GA data from property 521729668
5. ✅ Creates table: `ga_report_user_alice_123` in Doltgres
6. ✅ Loads all rows with UPSERT
7. ✅ Saves property_id to session state

#### **Expected Response:**
```json
{
  "response": "[New SQL Agent - Google Analytics Data Loaded!]\n\n**Provider:** Google Analytics 4 (via MCP)\n**Connected via:** ComposeIO OAuth (per-user)\n**Rows Fetched:** 210\n**Rows Loaded:** 210\n**Sync Type:** [FULL] Initial 30-day sync\n\n**Table:** ga_report_user_alice_123\n**Database:** Doltgres (version controlled)\n**Property ID:** 521729668\n\n**Metrics:** activeUsers, sessions, totalUsers\n**Dimensions:** date, sessionSource, sessionMedium, deviceCategory\n**Primary Key:** date, sessionsource, sessionmedium, devicecategory\n\nYou can now query your analytics data with SQL..."
}
```

#### **Verify in Doltgres:**
```bash
# Connect to Doltgres
docker-compose exec doltgres psql -U postgres

# Check table exists
\dt public.ga_*

# View data
SELECT COUNT(*) FROM public.ga_report_user_alice_123;
SELECT * FROM public.ga_report_user_alice_123 LIMIT 5;
```

---

### **Scenario 2: Follow-up Query (Uses Session State)**

**Purpose:** Test that property ID persists in session

#### **Request:**
```http
POST http://localhost:8000/chat
Content-Type: application/json
Authorization: Bearer <YOUR_TOKEN>

{
  "message": "What's my total traffic by source?",
  "session_id": "user_alice_123"
}
```

#### **What Happens:**
1. ✅ No property ID in query
2. ✅ Loads property_id from session state: `"521729668"`
3. ✅ Detects **INCREMENTAL_SYNC** (table exists, has data)
4. ✅ Fetches only last 3 days (GA mutable data window)
5. ✅ UPSERTs into existing table
6. ✅ Generates and executes SQL query
7. ✅ Returns aggregated results

#### **Expected Response:**
```json
{
  "response": "Here's your total traffic by source:\n\n| Source      | Total Sessions |\n|-------------|----------------|\n| (direct)    | 8,500          |\n| google      | 6,200          |\n| facebook    | 2,100          |",
  "sql_query": "SELECT sessionsource, SUM(sessions) as total_sessions FROM public.ga_report_user_alice_123 GROUP BY sessionsource ORDER BY total_sessions DESC"
}
```

---

### **Scenario 3: Incremental Sync - Existing Session**

**Purpose:** Test incremental sync (re-sync last 3 days of mutable data)

#### **Request:**
```http
POST http://localhost:8000/chat
Content-Type: application/json
Authorization: Bearer <YOUR_TOKEN>

{
  "message": "Show me sessions by device category",
  "session_id": "user_alice_123"
}
```

#### **What Happens:**
1. ✅ Loads existing table metadata
2. ✅ Detects **INCREMENTAL_SYNC**
3. ✅ Fetches last 3 days (GA4 data is mutable for ~48 hours)
4. ✅ UPSERTs ~30-40 rows (updates existing + adds new)
5. ✅ Executes SQL query on refreshed data

#### **Expected Response:**
```json
{
  "response": "Here are your sessions by device category:\n\n| Device Category | Total Sessions |\n|----------------|----------------|\n| desktop        | 5,200          |\n| mobile         | 3,800          |\n| tablet         | 1,000          |",
  "sql_query": "SELECT devicecategory, SUM(sessions) as total_sessions FROM public.ga_report_user_alice_123 GROUP BY devicecategory ORDER BY total_sessions DESC"
}
```

---

### **Scenario 4: Different Property ID (Multi-Property)**

**Purpose:** Test handling multiple GA properties in same session

#### **Request:**
```http
POST http://localhost:8000/chat
Content-Type: application/json
Authorization: Bearer <YOUR_TOKEN>

{
  "message": "Load data from GA property 999888777 for last week",
  "session_id": "user_alice_123"
}
```

#### **What Happens:**
1. ✅ Intent extracts NEW property_id: `"999888777"`
2. ✅ Updates session state with new property_id
3. ✅ Creates NEW table: `ga_report_user_alice_123_999888777`
4. ✅ User can now query both properties in same session

---

### **Scenario 5: Error Handling - Missing Property ID**

**Purpose:** Test error message when property ID not specified

#### **Request:**
```http
POST http://localhost:8000/chat
Content-Type: application/json
Authorization: Bearer <YOUR_TOKEN>

{
  "message": "Show me my Google Analytics data",
  "session_id": "brand_new_user_789"
}
```

#### **Expected Response:**
```json
{
  "response": "[New SQL Agent - GA Error]\n\n**Google Analytics Property ID Required**\n\nYou need to specify your GA4 property ID in the query.\n\n**How to find your Property ID:**\n1. Go to Google Analytics 4: https://analytics.google.com\n2. Click Admin (gear icon) → Property Settings\n3. Copy the Property ID (e.g., \"123456789\")\n\n**Example queries:**\n- \"Load GA data from property 123456789 for last 30 days\"\n- \"Show me traffic from GA property 123456789 last week\"\n- \"Get analytics data from property 123456789\"\n\nAfter you specify the property ID once, you can ask follow-up questions without repeating it:\n- \"Show me sessions by device\"\n- \"What's my bounce rate?\""
}
```

---

### **Scenario 6: Different User Session**

**Purpose:** Test data isolation between users

#### **Request:**
```http
POST http://localhost:8000/chat
Content-Type: application/json
Authorization: Bearer <YOUR_TOKEN>

{
  "message": "Load GA data from property 111222333 for last 7 days",
  "session_id": "user_bob_456"
}
```

#### **What Happens:**
1. ✅ Creates separate table: `ga_report_user_bob_456`
2. ✅ Data isolated from user_alice_123
3. ✅ Each user has their own tables in Doltgres

---

## 🔍 **Verification Commands**

### **Check Doltgres Tables**
```bash
# Connect to Doltgres
docker-compose exec doltgres psql -U postgres

# List all GA tables
\dt public.ga_*

# View table schema
\d public.ga_report_user_alice_123

# Check data
SELECT
  date,
  sessionsource,
  devicecategory,
  SUM(sessions) as total_sessions
FROM public.ga_report_user_alice_123
GROUP BY date, sessionsource, devicecategory
ORDER BY date DESC
LIMIT 10;
```

### **Check Doltgres Version Control**
```bash
# Connect to Doltgres
docker-compose exec doltgres dolt status

# View commit history (Doltgres feature!)
docker-compose exec doltgres dolt log

# Create a branch (version control!)
docker-compose exec doltgres dolt branch experiment

# Switch to branch
docker-compose exec doltgres dolt checkout experiment
```

### **Check Logs**
```bash
# Application logs
docker-compose logs -f agent-os-1

# Doltgres logs
docker-compose logs -f doltgres

# All logs
docker-compose logs -f
```

---

## 📊 **Understanding the Response**

### **FULL_SYNC Response Fields:**
```json
{
  "Rows Fetched": 210,          // Total rows from GA API
  "Rows Loaded": 210,            // Rows inserted into Doltgres
  "Sync Type": "[FULL]",         // Initial sync type
  "Table": "ga_report_xxx",      // Doltgres table name
  "Property ID": "521729668"     // GA property ID used
}
```

### **INCREMENTAL_SYNC Response Fields:**
```json
{
  "Rows Fetched": 39,                   // Only last 3 days
  "Rows Loaded": 39,                     // UPSERTed rows
  "Sync Type": "[INCREMENTAL]",          // Incremental sync
  "Resync Window": "3-day resync"        // Mutable data window
}
```

---

## ⚠️ **Common Issues & Fixes**

### **Issue 1: "Property ID Required" Error**
**Cause:** Property ID not extracted from query
**Fix:** Include property ID in query:
```
"Load GA data from property 521729668 for last 30 days"
```

### **Issue 2: Connection Refused**
**Cause:** Doltgres not running
**Fix:**
```bash
docker-compose up -d doltgres
docker-compose ps
```

### **Issue 3: No Data Returned**
**Cause:** Table empty or sync failed
**Fix:** Check Doltgres:
```bash
docker-compose exec doltgres psql -U postgres -c "SELECT COUNT(*) FROM public.ga_report_xxx;"
```

### **Issue 4: Old Data Showing**
**Cause:** Incremental sync not triggered
**Fix:** Incremental sync runs automatically every query. Check logs:
```bash
docker-compose logs -f agent-os-1 | grep "INCREMENTAL_SYNC"
```

---

## 🎯 **Testing Checklist**

- [ ] Test FULL_SYNC with new session
- [ ] Test property ID extraction from different query patterns
- [ ] Test follow-up queries using session state
- [ ] Test INCREMENTAL_SYNC (3-day resync window)
- [ ] Test error handling for missing property ID
- [ ] Test data isolation between different sessions
- [ ] Verify data in Doltgres
- [ ] Test Doltgres version control features
- [ ] Check that .env property ID shows warning (not used in production)

---

## 🚀 **Advanced: Using Doltgres Version Control**

### **Commit Database Changes**
```bash
docker-compose exec doltgres dolt add .
docker-compose exec doltgres dolt commit -m "Added GA data for user_alice_123"
```

### **Create Branches**
```bash
# Create experiment branch
docker-compose exec doltgres dolt branch experiment

# Switch to branch
docker-compose exec doltgres dolt checkout experiment

# Make changes, then merge back
docker-compose exec doltgres dolt checkout main
docker-compose exec doltgres dolt merge experiment
```

### **Time Travel**
```bash
# View data as of specific commit
docker-compose exec doltgres dolt sql -q "SELECT * FROM ga_report_xxx AS OF 'HEAD~1'"
```

---

**Ready to test!** 🎉

Start with Scenario 1, then work through the rest. Each scenario builds on the previous one.
