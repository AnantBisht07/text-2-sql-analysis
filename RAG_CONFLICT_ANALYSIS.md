# RAG Search Conflict: Root Cause Analysis

## The Problem

### What Happens (Step by Step)

```
User asks: "Show me my emails"
    ↓
┌────────────────────────────────────────────────────────────┐
│ Agent's System Message (Line 108):                         │
│ "THIS TAKES PRECEDENCE OVER ALL OTHER INSTRUCTIONS         │
│  INCLUDING KNOWLEDGE BASE SEARCH"                          │
│                                                            │
│ "BEFORE DOING ANYTHING ELSE, CHECK FOR KEYWORDS"          │
│ - Email keywords: emails, email, inbox...                 │
└────────────────────────────────────────────────────────────┘
    ↓
BUT THE AGENT IGNORES THIS!
    ↓
┌────────────────────────────────────────────────────────────┐
│ Agent's Workflow (Line 213):                               │
│ "ALWAYS call `search_knowledge_base` before writing SQL"   │
│ "This step is mandatory"                                   │
└────────────────────────────────────────────────────────────┘
    ↓
Agent calls: search_knowledge_base("show me my emails")
    ↓
┌────────────────────────────────────────────────────────────┐
│ Knowledge Base Search:                                     │
│ - Searches: HybridKnowledge (Northwind data only)         │
│ - Query: "show me my emails"                              │
│ - Embedding generated                                      │
│ - Qdrant search: No relevant results                      │
│   (KB only has Northwind queries about customers/orders)  │
└────────────────────────────────────────────────────────────┘
    ↓
Result: No matching queries found
    ↓
┌────────────────────────────────────────────────────────────┐
│ Agent Reasoning:                                           │
│ "I searched my knowledge base and found nothing            │
│  about 'emails'. I don't have information about emails.    │
│  I only work with e-commerce data (orders, customers)."    │
└────────────────────────────────────────────────────────────┘
    ↓
❌ WRONG CONCLUSION!
Agent says: "I only work with e-commerce data"
    ↓
User is confused - Virtual Tables exist but agent doesn't use them!
```

---

## The Root Cause

### CONFLICT: System Message vs. Workflow

**File**: `agents/sql/sql_agent.py`

#### Conflict 1: Precedence Not Working

**Line 108** says:
```python
"THIS TAKES PRECEDENCE OVER ALL OTHER INSTRUCTIONS
 INCLUDING KNOWLEDGE BASE SEARCH"
```

**Line 213** says:
```python
"ALWAYS call `search_knowledge_base` before writing any SQL.
 This step is mandatory."
```

**Problem**: Agent prioritizes "ALWAYS" over "PRECEDENCE"!

---

#### Conflict 2: KB Has Wrong Data

**Line 443** explains:
```python
# The KB only has e-commerce data, so it was making agent
# say "I only work with e-commerce"
```

**Current KB Contents**:
- ✅ Northwind queries (customers, orders, products)
- ❌ NO Gmail/Slack queries
- ❌ NO Virtual Table examples

When agent searches KB for "emails" → **FINDS NOTHING** → **WRONG CONCLUSION**

---

## Why RAG Was Disabled

**Line 445**:
```python
search_knowledge=False,  # Changed from True to False
```

**Reason**:
```
With RAG enabled:
  User: "Show emails"
  → Agent searches KB
  → KB has no emails data
  → Agent says: "I only work with e-commerce"
  → ❌ WRONG!

With RAG disabled:
  User: "Show emails"
  → Agent skips KB search
  → Agent checks keywords directly
  → Detects "emails" keyword
  → Uses gmail_emails virtual table
  → ✅ CORRECT!
```

---

## The Real Problem: Agent Decision Logic

### Current Logic (BROKEN)

```python
# Pseudo-code of what agent does:

def process_query(user_query):
    # Step 1: System message says check keywords FIRST
    # BUT agent ignores this!

    # Step 2: Workflow says ALWAYS search KB
    results = search_knowledge_base(user_query)

    if len(results) == 0:
        return "I only have e-commerce data in my knowledge base"

    # Virtual table keywords never checked!
    # Agent already concluded it can't help
```

### What SHOULD Happen

```python
# Correct logic:

def process_query(user_query):
    # Step 1: Check keywords FIRST (before KB search)
    if contains_email_keywords(user_query):
        # SKIP KB search!
        return generate_gmail_query(user_query)

    if contains_slack_keywords(user_query):
        # SKIP KB search!
        return generate_slack_query(user_query)

    # Step 2: Only search KB for non-virtual queries
    results = search_knowledge_base(user_query)

    if len(results) > 0:
        return adapt_pattern_from_kb(results)

    # Step 3: Generate SQL from scratch
    return generate_sql(user_query)
```

---

## Why System Message Doesn't Work

### Problem: LLM Can't Override Workflow

**System Message** (Line 108):
```
🚨🚨🚨 CRITICAL PRIORITY: VIRTUAL TABLE DETECTION 🚨🚨🚨
THIS TAKES PRECEDENCE OVER ALL OTHER INSTRUCTIONS
```

**But later** (Line 213):
```
ALWAYS call `search_knowledge_base` before writing any SQL.
This step is mandatory.
```

**LLM sees**:
1. "Check keywords FIRST" (priority)
2. "ALWAYS search KB" (mandatory)
3. Both are "must do" instructions
4. LLM does BOTH → KB search happens → Wrong conclusion

**LLM can't skip mandatory steps** even with "CRITICAL PRIORITY" flag!

---

## Solution: Fix the Logic, Not Disable RAG

### Option 1: Fix System Message (Clearer Instructions)

**Change Line 213** from:
```
2. ALWAYS call `search_knowledge_base` before writing any SQL.
   - This step is mandatory.
```

To:
```
2. For PostgreSQL queries ONLY (NOT virtual tables):
   - Call `search_knowledge_base` to find similar queries
   - If searching for emails/Slack: SKIP this step
   - Virtual tables are NOT in the knowledge base
```

---

### Option 2: Conditional KB Search (Code Level)

**Add logic to skip KB search for virtual queries:**

```python
# In Agno framework or custom wrapper:

class ConditionalKnowledgeSearch:
    def should_search_kb(self, query: str) -> bool:
        """Check if we should search KB for this query."""

        # Virtual table keywords
        email_keywords = ["email", "emails", "inbox", "gmail", "sent", "unread"]
        slack_keywords = ["slack", "message", "channel"]

        # Check if query contains virtual table keywords
        query_lower = query.lower()

        if any(kw in query_lower for kw in email_keywords):
            return False  # Skip KB for email queries

        if any(kw in query_lower for kw in slack_keywords):
            return False  # Skip KB for Slack queries

        return True  # Search KB for normal PostgreSQL queries

    def search_knowledge_base(self, query: str):
        """Conditional knowledge base search."""

        if not self.should_search_kb(query):
            return []  # Return empty results for virtual queries

        # Normal KB search for PostgreSQL queries
        return self.kb.search(query)
```

---

### Option 3: Separate Knowledge Bases

**Create separate KB for each data source:**

```python
# Current (ONE KB for everything):
sql_agent_knowledge = HybridKnowledge(
    collection="sql_agent_vectors"  # Only has Northwind queries
)

# Better (SEPARATE KBs):
northwind_knowledge = HybridKnowledge(
    collection="northwind_vectors"
)

gmail_knowledge = HybridKnowledge(
    collection="gmail_vectors"
)

slack_knowledge = HybridKnowledge(
    collection="slack_vectors"
)

# Agent decides which KB to search:
if "email" in query:
    search(gmail_knowledge)
elif "slack" in query:
    search(slack_knowledge)
else:
    search(northwind_knowledge)
```

---

## Testing the Fix

### Test Case 1: Email Query (Virtual Table)

**Before Fix** (RAG enabled, no conditional logic):
```
User: "Show me unread emails"
    ↓
Agent: search_knowledge_base("unread emails")
    ↓
KB: No results (KB only has Northwind)
    ↓
Agent: "I only work with e-commerce data"
    ↓
❌ WRONG! Virtual table not used
```

**After Fix** (RAG enabled with conditional logic):
```
User: "Show me unread emails"
    ↓
Agent: Check keywords FIRST
    ↓
Detected: "emails" keyword
    ↓
Agent: SKIP KB search (virtual table query)
    ↓
Agent: Generate SQL for gmail_emails table
    ↓
✅ CORRECT! Virtual table used
```

---

### Test Case 2: Northwind Query (PostgreSQL)

**Before Fix** (RAG disabled):
```
User: "Show me customers from Germany"
    ↓
Agent: No KB search (RAG disabled)
    ↓
Agent: Generate SQL from scratch
    ↓
✅ Works, but doesn't learn from past queries
```

**After Fix** (RAG enabled with conditional logic):
```
User: "Show me customers from Germany"
    ↓
Agent: Check keywords FIRST
    ↓
No virtual table keywords detected
    ↓
Agent: Search KB (PostgreSQL query)
    ↓
KB: Found similar query (0.92 similarity)
     "SELECT * FROM customers WHERE country = 'France'"
    ↓
Agent: Adapt pattern for Germany
    ↓
✅ BETTER! Learns from past queries
```

---

## Recommended Fix

### Immediate Action: Update System Message

**File**: `agents/sql/sql_agent.py`
**Lines**: 211-229

**Change**:
```python
**STEP 2A: For PostgreSQL Queries (E-commerce data)**
1. Identify the tables required using the semantic model.
2. IF this is a PostgreSQL query (NOT virtual tables):
   - Call `search_knowledge_base` to find similar queries
   - Retrieve table metadata, rules, constraints
   - If query mentions emails/Slack: SKIP KB search
3. If table rules are provided, you MUST follow them exactly.
```

Add before Step 2A:
```python
**IMPORTANT: Before Step 2A, verify this is NOT a virtual table query!**
- If query contains email/Slack keywords → Use Step 2B instead
- Virtual tables are NOT in knowledge base
- DO NOT search KB for virtual table queries
```

---

### Long-term Solution: Programmatic Control

**Create**: `agents/sql/conditional_kb_search.py`

```python
"""
Conditional Knowledge Base Search
Only search KB for PostgreSQL queries, skip for virtual tables.
"""

def is_virtual_table_query(query: str) -> bool:
    """Check if query is for virtual tables."""
    email_kw = ["email", "inbox", "gmail", "sent", "unread", "sender", "recipient"]
    slack_kw = ["slack", "message", "channel"]

    q_lower = query.lower()
    return (
        any(kw in q_lower for kw in email_kw) or
        any(kw in q_lower for kw in slack_kw)
    )

# Wrap KB search:
original_search = agent.knowledge.search

def conditional_search(query: str, **kwargs):
    if is_virtual_table_query(query):
        return []  # Empty results for virtual queries
    return original_search(query, **kwargs)

agent.knowledge.search = conditional_search
```

---

## Summary

| Issue | Root Cause | Solution |
|-------|------------|----------|
| **RAG says "I only work with e-commerce"** | KB search returns no results for email queries | Skip KB search for virtual table queries |
| **Virtual tables not used** | Agent searches KB first, gets wrong conclusion | Check keywords BEFORE KB search |
| **System message ignored** | LLM can't override "ALWAYS" mandatory steps | Make KB search conditional, not mandatory |
| **RAG disabled** | Temporary workaround for conflict | Fix logic, then re-enable RAG |

---

## Next Steps

1. ✅ **Identify problem** ← DONE!
2. ⏭ **Update system message** to clarify when to skip KB
3. ⏭ **Add conditional KB search logic** (programmatic)
4. ⏭ **Test with email queries** (should use virtual tables)
5. ⏭ **Test with Northwind queries** (should use KB)
6. ⏭ **Re-enable RAG** (`search_knowledge=True`)
7. ⏭ **Monitor results**

**The problem is NOT with RAG itself - it's with WHEN to use RAG!** 🎯
