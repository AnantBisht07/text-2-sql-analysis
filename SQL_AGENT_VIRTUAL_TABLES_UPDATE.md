# SQL Agent Virtual Tables Update

**Date:** January 22, 2026
**Purpose:** Enable SQL Agent to automatically recognize and query virtual tables from natural language

---

## Problem

The SQL Agent was not recognizing natural language queries about emails/Gmail as requests to query the `gmail_emails` virtual table.

**Example:**
- **User asks:** "Show me my latest 5 emails"
- **Expected:** Agent generates `SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 5`
- **Actual:** Agent said it only works with e-commerce data

---

## Solution

Updated [agents/sql/sql_agent.py](agents/sql/sql_agent.py) system message to:

1. **Explicitly state dual capability**: PostgreSQL database + Virtual tables
2. **Add keyword recognition**: Map "emails", "inbox", "sent" → `gmail_emails` table
3. **Provide natural language examples**: Show agent how to translate common queries
4. **Simplify workflow**: Skip `search_knowledge_base` for virtual tables (not in PostgreSQL)
5. **Make proactive**: Agent should automatically use virtual tables without asking user

---

## Changes Made

### 1. Updated Agent Description

**Before:**
```
You are a self-learning Text-to-SQL Agent with access to a PostgreSQL database
containing Olist Brazilian E-Commerce data from 2016-2018.
```

**After:**
```
You are a self-learning Text-to-SQL Agent with access to:
1. **PostgreSQL database** containing Olist Brazilian E-Commerce data from 2016-2018
2. **Virtual tables** representing external data sources (Gmail, Slack, etc.) via MCP integrations
```

---

### 2. Added Keyword Recognition

**New Section:**
```
**CRITICAL: Recognize Virtual Table Queries**
- If user asks about **emails, Gmail, inbox, sent, unread** → Use `gmail_emails` virtual table
- If user asks about **Slack messages, channels** → Use `slack_messages` virtual table
- If user asks about **orders, customers, products, payments** → Use PostgreSQL database
```

---

### 3. Split Query Execution Workflow

**New Structure:**
- **STEP 1**: Identify Data Source (PostgreSQL vs Virtual Table)
- **STEP 2A**: For PostgreSQL Queries (with knowledge base search)
- **STEP 2B**: For Virtual Table Queries (skip knowledge base, use provided schema)
- **STEP 3**: Execute Query (works for both)

This ensures the agent doesn't try to call `search_knowledge_base` for virtual tables (which would fail).

---

### 4. Added Natural Language Examples

**New Examples Section:**
```
**User asks:** "Show me my latest 5 emails"
**You generate:** SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 5

**User asks:** "Get my unread emails"
**You generate:** SELECT * FROM gmail_emails WHERE is_unread IS TRUE LIMIT 10

**User asks:** "Find emails from bob@example.com"
**You generate:** SELECT * FROM gmail_emails WHERE sender = 'bob@example.com' LIMIT 10

**User asks:** "Show sent emails from last week"
**You generate:** SELECT * FROM gmail_emails WHERE is_sent IS TRUE AND date >= '2024-01-15' LIMIT 20

**User asks:** "Find emails with invoice in subject"
**You generate:** SELECT * FROM gmail_emails WHERE subject LIKE '%invoice%' LIMIT 10

**User asks:** "Get emails from Alice or Bob"
**You generate:** SELECT * FROM gmail_emails WHERE sender = 'alice@example.com' OR sender = 'bob@example.com' LIMIT 10
```

---

### 5. Added Proactive Instruction

**New Instruction:**
```
**IMPORTANT: Proactively Use Virtual Tables**
- When user mentions "emails", "inbox", "sent", "unread" → Immediately think `gmail_emails` table
- When user mentions "messages", "Slack", "channel" → Immediately think `slack_messages` table
- DO NOT ask "which table?" - automatically map the query to the appropriate virtual table
- DO NOT call `search_knowledge_base` or `describe_table` for virtual tables (they're external, not in PostgreSQL)
```

---

## How to Test

### 1. Restart Docker Container
```bash
docker compose restart agent-os
```

### 2. Open UI and Select SQL Agent
- Navigate to [http://localhost:8000](http://localhost:8000)
- Select **"SQL Agent"** from dropdown

### 3. Try Natural Language Queries

**Basic Queries:**
```
Show me my latest 5 emails
Get my unread emails
Find emails from bob@example.com
Show me sent emails
```

**Advanced Queries (Phase 2):**
```
Find emails with invoice in subject
Show emails from Alice or Bob
Get emails from last week
Find unread emails with meeting in subject
```

---

## Expected Behavior

### Before Update:
- **User:** "Show me my latest 5 emails"
- **Agent:** "I'm a Text-to-SQL Agent for e-commerce data, I can't help with that"

### After Update:
- **User:** "Show me my latest 5 emails"
- **Agent:**
  1. Recognizes "emails" → uses `gmail_emails` virtual table
  2. Generates: `SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 5`
  3. Executes query via VirtualSQLTools → ComposeIOToolkit → MCP Server → Gmail API
  4. Returns formatted results
  5. Asks if user wants to save query to knowledge base

---

## Virtual Tables Currently Available

### gmail_emails
- `id` - Email ID
- `sender` - From address
- `recipient` - To address
- `subject` - Email subject
- `date` - Email date
- `is_unread` - Boolean (unread status)
- `is_sent` - Boolean (sent status)
- `snippet` - Email preview text

### slack_messages
- `channel_id` - Slack channel ID
- `user_id` - User who sent message
- `text` - Message content
- `ts` - Timestamp

---

## Supported Query Patterns

✅ **Supported on Virtual Tables:**
- Simple WHERE: `WHERE sender = 'bob@example.com'`
- Boolean: `WHERE is_unread IS TRUE`
- AND: `WHERE sender = 'bob' AND is_unread IS TRUE`
- LIKE: `WHERE subject LIKE '%invoice%'` (Phase 2)
- OR: `WHERE sender = 'alice' OR sender = 'bob'` (Phase 2)
- IN: `WHERE sender IN ('alice', 'bob', 'charlie')` (Phase 2)
- Comparison: `WHERE date > '2024-01-01'` (Phase 2)
- LIMIT: `LIMIT 10`
- ORDER BY: `ORDER BY date DESC`

❌ **NOT Supported:**
- JOINs (between virtual tables or with PostgreSQL tables)
- GROUP BY / HAVING / Aggregations
- Subqueries
- Window functions

---

## Files Modified

1. [agents/sql/sql_agent.py](agents/sql/sql_agent.py)
   - Updated system message (~150 lines modified)
   - Added keyword recognition
   - Added natural language examples
   - Split query workflow for PostgreSQL vs Virtual Tables

---

## Related Documentation

- [VIRTUAL_DB_IMPLEMENTATION_PLAN.md](VIRTUAL_DB_IMPLEMENTATION_PLAN.md) - Original implementation plan
- [PHASE1_IMPLEMENTATION_SUMMARY.md](PHASE1_IMPLEMENTATION_SUMMARY.md) - Phase 1 basic WHERE parsing
- [PHASE2_IMPLEMENTATION_SUMMARY.md](PHASE2_IMPLEMENTATION_SUMMARY.md) - Phase 2 advanced operators (LIKE, OR, IN, etc.)
- [PHASE3_IMPLEMENTATION_SUMMARY.md](PHASE3_IMPLEMENTATION_SUMMARY.md) - Phase 3 caching and KB integration

---

## Success Criteria

✅ User asks: "Show me my latest 5 emails"
✅ Agent generates: `SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 5`
✅ Query executes successfully
✅ Results returned as formatted table
✅ Agent offers to save query to knowledge base

---

**Status:** ✅ COMPLETE

The SQL Agent now automatically recognizes email-related queries and uses the `gmail_emails` virtual table without requiring the user to specify "gmail_emails" or use SQL syntax directly.
