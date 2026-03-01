# Virtual DB - Deep Technical Dive (Under the Hood)

**For:** Technical understanding of how everything works internally

---

## 🎯 **Your Questions Answered**

You asked:
1. What does SQL Agent actually do when it "thinks"?
2. What is Virtual DB Layer and why do we need it?
3. How does "interception" work under the hood?
4. Why did we implement it this way?
5. What are Router and Translator doing exactly?

Let me answer with **concrete code examples and step-by-step execution.**

---

## 📖 **Part 1: How SQL Agent "Thinks" and Generates SQL**

### **The SQL Agent is an LLM with a System Prompt**

The SQL Agent is NOT a traditional program. It's a **Large Language Model (LLM)** that has been given instructions via a **system prompt**.

**Think of it like this:**
- You give instructions to a smart intern
- The intern reads the instructions carefully
- When you ask a question, the intern follows those instructions to answer

### **Step-by-Step: What Happens When User Says "fetch my latest 5 emails"**

#### **Step 1: User Query Arrives**

```python
# This is what the user types in the UI
user_query = "fetch my latest 5 emails"
```

#### **Step 2: System Prompt is Loaded**

The SQL Agent has a **system prompt** (instructions) that looks like this:

```python
# File: agents/sql/multi_dataset_agent.py - Lines 86-145
system_prompt = """
🚨🚨🚨 CRITICAL PRIORITY: VIRTUAL TABLE DETECTION 🚨🚨🚨

BEFORE doing ANYTHING else, check if the user query contains these keywords:
- Email keywords: emails, email, inbox, sent, unread, Gmail, gmail, sender, recipient, subject, fetch, latest
- Slack keywords: Slack, slack, messages, message, channel, channels

IF YOU DETECT ANY EMAIL KEYWORDS:
→ This is a VIRTUAL TABLE query for `gmail_emails`
→ DO NOT call get_current_dataset
→ DO NOT call search_dataset_knowledge
→ IMMEDIATELY generate: SELECT * FROM gmail_emails ...
→ IMMEDIATELY call: run_sql_query

EXAMPLES:
User: "fetch my latest 2 emails" → SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 2
User: "show unread emails" → SELECT * FROM gmail_emails WHERE is_unread IS TRUE LIMIT 10

You are a DUAL-PURPOSE Text-to-SQL Agent with access to BOTH:
1. PostgreSQL datasets (orders, customers, products)
2. Virtual tables (gmail_emails, slack_messages) via MCP integrations

VIRTUAL TABLES AVAILABLE:

### gmail_emails
Columns: id, sender, recipient, subject, date, is_unread, is_sent, snippet
Description: Virtual table representing Gmail inbox and sent folders
Example: SELECT * FROM gmail_emails WHERE sender = 'bob@example.com' LIMIT 5
"""
```

#### **Step 3: LLM "Thinks" (Reasoning Process)**

The LLM (DeepSeek v3.2) reads:
1. System prompt (instructions above)
2. User query: "fetch my latest 5 emails"

**LLM's internal reasoning** (this happens inside the model):

```
LLM Thinking:
1. User said "fetch" and "emails" → These are email keywords!
2. System prompt says: If email keywords → Use gmail_emails table
3. System prompt says: Generate SELECT * FROM gmail_emails ...
4. User wants "latest 5" → That means ORDER BY date DESC LIMIT 5
5. Final SQL: SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 5
6. System prompt says: IMMEDIATELY call run_sql_query
7. I will call the run_sql_query function with this SQL
```

#### **Step 4: LLM Generates Response**

The LLM outputs a **function call** (not text):

```json
{
  "tool_name": "run_sql_query",
  "arguments": {
    "query": "SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 5"
  }
}
```

**This is the KEY:** The LLM doesn't execute anything itself. It just says "call this function with this SQL."

### **Where Does the "Thinking" Happen?**

**The thinking happens in the LLM's neural network:**

```
User Query → Tokenized → Neural Network Processing → Output Decision

Neural Network considers:
- System prompt (instructions)
- User query (intent)
- Training data (how to write SQL)
- Example patterns (from system prompt)
- Past context (conversation history)

Output: Function call to run_sql_query with generated SQL
```

**It's NOT rule-based. It's pattern recognition trained on billions of text examples.**

---

## 🛠️ **Part 2: What is Virtual DB Layer and WHY Do We Need It?**

### **The Problem: SQL Agent Only Knows PostgreSQL**

The SQL Agent has a tool called `SQLTools` that looks like this:

```python
# Original SQLTools (built into agno framework)
class SQLTools:
    def run_sql_query(self, query: str) -> str:
        # This ONLY works with PostgreSQL
        conn = psycopg2.connect(db_url)
        cursor = conn.execute(query)
        results = cursor.fetchall()
        return format_as_table(results)
```

**What SQLTools does:**
1. Takes SQL query as input
2. Connects to PostgreSQL database
3. Executes the SQL
4. Returns results

**The Problem:**
- Gmail API doesn't understand SQL!
- When agent generates `SELECT * FROM gmail_emails`, SQLTools tries to execute it on PostgreSQL
- PostgreSQL says: "Error: Table 'gmail_emails' does not exist"
- Query fails ❌

### **Why Can't We Just Add gmail_emails Table to PostgreSQL?**

**We COULD do this, but it's a BAD idea:**

```python
# BAD APPROACH (Not scalable)

# 1. Fetch all emails from Gmail API
gmail_emails = gmail_api.fetch_all_emails()

# 2. Store in PostgreSQL
for email in gmail_emails:
    db.execute("INSERT INTO gmail_emails VALUES (...)")

# 3. Now can query with SQL
db.execute("SELECT * FROM gmail_emails WHERE sender = 'bob'")
```

**Why this is bad:**
- ❌ Have to sync data constantly (what if new email arrives?)
- ❌ Storing duplicate data (Gmail already has it)
- ❌ Privacy concerns (storing all emails locally)
- ❌ Storage costs (millions of emails = huge database)
- ❌ Stale data (email you just received won't show up until next sync)

**Better approach:** Query Gmail API in real-time when needed!

### **The Solution: Virtual DB Layer**

**Virtual DB Layer** is a **wrapper around SQLTools** that:
1. Intercepts the SQL query BEFORE it reaches PostgreSQL
2. Checks: "Is this query for a virtual table (gmail_emails) or real table (orders)?"
3. If virtual → Translates SQL to API call
4. If real → Passes through to PostgreSQL

**It's called "Virtual" because:**
- The table doesn't physically exist in PostgreSQL
- It "appears" to exist from the agent's perspective
- Data is fetched on-demand from external API

---

## 🔍 **Part 3: How Interception Works (Under the Hood)**

### **The Flow: Where Virtual DB Layer Sits**

```
┌─────────────────────────────────────────────────────┐
│              SQL Agent (LLM)                        │
│  Generates: SELECT * FROM gmail_emails LIMIT 5      │
└─────────────────────────────────────────────────────┘
                       ↓
                 Calls function
                       ↓
┌─────────────────────────────────────────────────────┐
│          VirtualSQLTools.run_sql_query()            │ ← INTERCEPTION HAPPENS HERE
│  (Our code - wraps SQLTools)                        │
└─────────────────────────────────────────────────────┘
                       ↓
              Decision point:
         Is this virtual or real table?
                       ↓
        ┌──────────────┴──────────────┐
        ↓                              ↓
┌──────────────────┐         ┌──────────────────┐
│ Virtual Table    │         │  Real Table      │
│ (gmail_emails)   │         │  (orders)        │
└──────────────────┘         └──────────────────┘
        ↓                              ↓
┌──────────────────┐         ┌──────────────────┐
│ VirtualQuery     │         │  SQLTools        │
│ Executor         │         │  (PostgreSQL)    │
│ (Translate to    │         │                  │
│  Gmail API)      │         │                  │
└──────────────────┘         └──────────────────┘
```

### **The Code: How VirtualSQLTools Intercepts**

Let me show you the ACTUAL code:

```python
# File: core/virtual_db/virtual_sql_tools.py - Lines 70-122

class VirtualSQLTools(Toolkit):
    """Drop-in replacement for SQLTools"""

    def __init__(self, db_url: str, compose_toolkit):
        super().__init__(name="virtual_sql_tools")

        # We wrap the REAL SQLTools
        self.real_db = SQLTools(db_url=db_url)

        # We have our own virtual query executor
        self.virtual_exec = VirtualQueryExecutor(compose_toolkit)

        # We have a parser to extract table names
        self.parser = WhereClauseParser()

        # Registry of which tables are virtual
        self.virtual_registry = VIRTUAL_REGISTRY  # {'gmail_emails': ..., 'slack_messages': ...}

    def run_sql_query(self, query: str, **kwargs) -> str:
        """
        THIS IS THE INTERCEPTION POINT!

        When SQL Agent calls run_sql_query(), THIS method is called instead of SQLTools.
        """

        # STEP 1: Parse the SQL to extract table names
        tables = self.parser.extract_tables(query)
        # Example: "SELECT * FROM gmail_emails LIMIT 5"
        # Returns: ['gmail_emails']

        if not tables:
            # No tables found, pass to real DB
            return self.real_db.run_sql_query(query, **kwargs)

        # STEP 2: Check if table is virtual or real
        is_virtual = self._is_virtual_query(tables)
        is_real = self._is_real_query(tables)

        # STEP 3: Route based on table type
        if is_virtual:
            # TABLE IS VIRTUAL! Route to virtual executor
            logger.info(f"Routing to virtual executor for tables: {tables}")
            return self.virtual_exec.execute(query)  # ← Goes to Gmail API

        # TABLE IS REAL! Pass through to SQLTools
        logger.info(f"Routing to real database for tables: {tables}")
        return self.real_db.run_sql_query(query, **kwargs)  # ← Goes to PostgreSQL

    def _is_virtual_query(self, tables: list[str]) -> bool:
        """Check if ALL tables are in virtual registry"""
        return all(table in self.virtual_registry for table in tables)

    def _is_real_query(self, tables: list[str]) -> bool:
        """Check if ANY table is NOT in virtual registry"""
        return any(table not in self.virtual_registry for table in tables)
```

### **Concrete Example: Step-by-Step Execution**

Let's trace EXACTLY what happens:

```python
# USER QUERY: "fetch my latest 5 emails"

# 1. SQL Agent generates:
sql = "SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 5"

# 2. Agent calls:
result = virtual_sql_tools.run_sql_query(sql)

# 3. Inside run_sql_query():

# 3a. Extract table names
tables = self.parser.extract_tables(sql)
# Result: ['gmail_emails']

# 3b. Check virtual registry
self.virtual_registry = {
    'gmail_emails': VirtualTable(...),
    'slack_messages': VirtualTable(...)
}

is_virtual = 'gmail_emails' in self.virtual_registry
# Result: True

# 3c. Route decision
if is_virtual:
    return self.virtual_exec.execute(sql)  # ← Takes this path
else:
    return self.real_db.run_sql_query(sql)

# 4. Control goes to VirtualQueryExecutor.execute(sql)
```

**Key Point:** The agent THINKS it's calling SQLTools, but we swapped it with VirtualSQLTools!

### **How We "Swapped" the Tool**

```python
# File: agents/sql/multi_dataset_agent.py - Lines 495-510

# BEFORE (Old code):
sql_agent = Agent(
    tools=[
        SQLTools(db_url=get_db_url()),  # ← Only knows PostgreSQL
        # ... other tools
    ]
)

# AFTER (Our fix):
sql_agent = Agent(
    tools=[
        VirtualSQLTools(db_url=get_db_url(), compose_toolkit=compose_toolkit),  # ← Our wrapper!
        # ... other tools
    ]
)
```

**The agent doesn't know we swapped it!** It still calls `run_sql_query()`, but now it goes to OUR code first.

---

## 🧩 **Part 4: The Router - What It Does**

### **Router = The Decision Maker**

The Router is the `_is_virtual_query()` and `_is_real_query()` methods in VirtualSQLTools.

**What it does:**

```python
def _is_virtual_query(self, tables: list[str]) -> bool:
    """
    Router logic: Is this query for virtual tables?

    Input: List of table names from SQL query
    Output: True if ALL tables are virtual, False otherwise
    """

    # Check each table against the registry
    for table in tables:
        if table not in self.virtual_registry:
            return False  # Found a non-virtual table
    return True  # All tables are virtual

# Virtual registry is a dictionary:
self.virtual_registry = {
    'gmail_emails': VirtualTable(name='gmail_emails', ...),
    'slack_messages': VirtualTable(name='slack_messages', ...)
}
```

**Concrete Examples:**

```python
# Example 1: Virtual query
tables = ['gmail_emails']
is_virtual = all(t in {'gmail_emails', 'slack_messages'} for t in tables)
# Result: True → Route to virtual executor

# Example 2: Real query
tables = ['orders']
is_virtual = all(t in {'gmail_emails', 'slack_messages'} for t in tables)
# Result: False → Route to PostgreSQL

# Example 3: Mixed query (not supported yet)
tables = ['gmail_emails', 'orders']
is_virtual = all(t in {'gmail_emails', 'slack_messages'} for t in tables)
# Result: False (because 'orders' is not virtual)
# But also not purely real (because 'gmail_emails' is virtual)
# → Returns error: "Hybrid queries not supported"
```

**Why we need the Router:**
- Without it, all queries would go to PostgreSQL (which doesn't have gmail_emails)
- Or all queries would go to Gmail API (which doesn't have orders table)
- Router ensures each query goes to the RIGHT place

---

## 🔄 **Part 5: The Translator - What It Does**

### **Translator = VirtualQueryExecutor**

The Translator's job is to convert SQL into API parameters.

**File:** `core/virtual_db/executor.py`

### **Step-by-Step Translation Process**

```python
# SQL Query comes in:
sql = "SELECT * FROM gmail_emails WHERE sender = 'bob@example.com' AND is_unread = TRUE LIMIT 5"

# Step 1: Parse the SQL
def execute(self, query: str) -> str:
    # 1a. Extract table name
    tables = self.parser.extract_tables(query)
    # Result: ['gmail_emails']

    table_name = tables[0]
    # Result: 'gmail_emails'

    # 1b. Extract WHERE conditions
    conditions = self.parser.parse_where_clause(query)
    # Result: {
    #     'sender': 'bob@example.com',
    #     'is_unread': True
    # }

    # 1c. Extract LIMIT
    limit = self.parser.extract_limit(query)
    # Result: 5
```

### **How WHERE Clause Parser Works**

```python
# File: core/virtual_db/parser.py

def parse_where_clause(self, query: str) -> dict:
    """
    Extract conditions from WHERE clause using regex.

    Example:
        WHERE sender = 'bob@example.com' AND is_unread = TRUE

    Returns:
        {'sender': 'bob@example.com', 'is_unread': True}
    """

    conditions = {}

    # Regex pattern for: column = 'value'
    pattern = r"(\w+)\s*=\s*'([^']+)'"
    matches = re.findall(pattern, query)
    # Finds: [('sender', 'bob@example.com')]

    for column, value in matches:
        conditions[column] = value

    # Regex pattern for: column IS TRUE/FALSE
    bool_pattern = r"(\w+)\s+IS\s+(TRUE|FALSE)"
    bool_matches = re.findall(bool_pattern, query, re.IGNORECASE)
    # Finds: [('is_unread', 'TRUE')]

    for column, value in bool_matches:
        conditions[column] = (value.upper() == 'TRUE')

    return conditions
```

### **Mapping SQL to API Parameters**

```python
# Step 2: Look up the virtual table schema
virtual_table = VIRTUAL_REGISTRY['gmail_emails']

# Virtual table has arg_mapping:
arg_mapping = {
    'sender': 'from',        # SQL column → Gmail API param
    'is_unread': 'q',        # SQL column → Gmail search query
    'LIMIT': 'max_results'   # SQL keyword → Gmail API param
}

# Step 3: Apply mapping
api_params = {}

for sql_column, sql_value in conditions.items():
    # Get the API parameter name from mapping
    api_param = arg_mapping.get(sql_column, sql_column)

    # Special handling for Gmail search query
    if api_param == 'q':
        # is_unread=True → q='is:unread'
        if sql_column == 'is_unread' and sql_value == True:
            api_params['q'] = 'is:unread'
    else:
        # sender='bob@example.com' → from='bob@example.com'
        api_params[api_param] = sql_value

# Apply LIMIT
if limit:
    api_params['max_results'] = limit

# Step 4: Add default parameters
api_params['format'] = 'metadata'  # Don't fetch full email bodies

# Final API parameters:
api_params = {
    'from': 'bob@example.com',
    'q': 'is:unread',
    'max_results': 5,
    'format': 'metadata'
}
```

### **Calling the MCP API**

```python
# Step 5: Execute the API call
def execute(self, query: str) -> str:
    # ... parsing steps above ...

    # Determine which action to call
    action = virtual_table.actions[0]  # e.g., 'GMAIL_FETCH_EMAILS'

    # Call MCP API via ComposeIOToolkit
    response_json = self.compose_toolkit.execute_action(
        action=action,
        params=json.dumps(api_params)
    )

    # Step 6: Format response as SQL result
    return self.formatter.format_as_table(response_json, virtual_table.columns)
```

### **Complete Translation Example**

```
┌─────────────────────────────────────────────────────────────────┐
│ INPUT: SQL Query                                                │
│ SELECT * FROM gmail_emails                                      │
│ WHERE sender = 'bob@example.com' AND is_unread = TRUE          │
│ ORDER BY date DESC LIMIT 5                                     │
└─────────────────────────────────────────────────────────────────┘
                           ↓
         ┌─────────────────────────────────┐
         │   PARSER (Extract components)   │
         └─────────────────────────────────┘
                           ↓
         ┌─────────────────────────────────┐
         │ Parsed components:              │
         │ • table: gmail_emails           │
         │ • conditions: {                 │
         │     sender: 'bob@example.com',  │
         │     is_unread: True             │
         │   }                             │
         │ • order_by: date DESC           │
         │ • limit: 5                      │
         └─────────────────────────────────┘
                           ↓
         ┌─────────────────────────────────┐
         │  MAPPER (Apply arg_mapping)     │
         └─────────────────────────────────┘
                           ↓
         ┌─────────────────────────────────┐
         │ Mapped parameters:              │
         │ {                               │
         │   "from": "bob@example.com",    │ ← sender → from
         │   "q": "is:unread",             │ ← is_unread → q='is:unread'
         │   "max_results": 5,             │ ← LIMIT → max_results
         │   "format": "metadata"          │ ← default
         │ }                               │
         └─────────────────────────────────┘
                           ↓
         ┌─────────────────────────────────┐
         │  EXECUTOR (Call Gmail API)      │
         └─────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────────┐
│ OUTPUT: Gmail API Response (JSON)                              │
│ {                                                               │
│   "messages": [                                                 │
│     {                                                           │
│       "id": "18f2a...",                                         │
│       "from": "bob@example.com",                                │
│       "subject": "Meeting tomorrow",                            │
│       "date": "2026-01-22T10:30:00",                            │
│       "snippet": "Hi, let's meet at..."                         │
│     },                                                          │
│     ... 4 more emails ...                                      │
│   ]                                                             │
│ }                                                               │
└─────────────────────────────────────────────────────────────────┘
                           ↓
         ┌─────────────────────────────────┐
         │  FORMATTER (Convert to table)   │
         └─────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────────┐
│ FINAL OUTPUT: SQL-style Table                                  │
│                                                                 │
│ | id      | sender          | subject          | date       | │
│ |---------|-----------------|------------------|------------| │
│ | 18f2a.. | bob@example.com | Meeting tomorrow | 2026-01-22 | │
│ | 19c3b.. | bob@example.com | Quick question   | 2026-01-22 | │
│ | ...     | ...             | ...              | ...        | │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🤔 **Part 6: WHY Did We Implement It This Way?**

### **Design Decision #1: Why Intercept at Tool Level?**

**Alternative approaches we DIDN'T use:**

#### **❌ Option A: Modify the LLM's Training**
```
Retrain LLM to understand Gmail API directly
❌ Impossible - we don't have access to model weights
❌ Would lose SQL generation capability
❌ Would need to retrain for every new API
```

#### **❌ Option B: Add Rules to System Prompt Only**
```
Just tell agent: "If user asks about emails, call Gmail API directly"
❌ Agent would need to learn API parameters from scratch
❌ No SQL generation (loses semantic understanding)
❌ Can't leverage existing SQL query logic
```

#### **✅ Option C: Intercept at Tool Level (What we did)**
```
Keep SQL generation, intercept execution, translate to API
✅ Agent keeps using SQL (what it's good at)
✅ We control the translation logic
✅ Easy to add new APIs (just add new virtual tables)
✅ Leverages agent's existing intelligence
```

### **Design Decision #2: Why Use SQL as Intermediate Language?**

**SQL is a great intermediate representation because:**

1. **LLM already knows SQL well**
   - Trained on millions of SQL examples
   - Can generate complex queries reliably

2. **SQL has expressive power**
   - WHERE (filtering)
   - ORDER BY (sorting)
   - LIMIT (pagination)
   - JOIN (combining sources)

3. **SQL is declarative**
   - Describes WHAT you want, not HOW to get it
   - Easy to parse and translate

4. **Consistent structure**
   - Always has: SELECT, FROM, WHERE, etc.
   - Regex parsing is reliable

**Alternative: Make agent call APIs directly**
```python
# This would be harder for the LLM:
gmail_api.fetch_emails(
    from_address="bob@example.com",
    query="is:unread",
    max_results=5,
    format="metadata"
)

# LLM would need to:
# 1. Know exact parameter names
# 2. Know parameter types
# 3. Know which parameters are required
# 4. Generate valid JSON
# → Higher chance of errors!
```

### **Design Decision #3: Why Virtual Tables Registry?**

```python
# core/virtual_db/schema.py

VIRTUAL_REGISTRY = {
    'gmail_emails': VirtualTable(
        name='gmail_emails',
        columns=['id', 'sender', 'subject', ...],
        arg_mapping={'sender': 'from', 'is_unread': 'q', ...},
        actions=['GMAIL_FETCH_EMAILS']
    ),
    'slack_messages': VirtualTable(...)
}
```

**Why use a registry?**

1. **Single Source of Truth**
   - All virtual table definitions in one place
   - Easy to see what's available

2. **Easy to Add New Integrations**
   - Add new entry to registry
   - No code changes elsewhere

3. **Schema Documentation**
   - Defines available columns
   - Defines SQL→API mappings
   - Self-documenting

4. **Type Safety**
   - VirtualTable dataclass ensures consistency
   - Can't forget required fields

### **Design Decision #4: Why Knowledge Base?**

**Problem:** Same query might have multiple valid translations

```sql
-- Both of these could work:
SELECT * FROM gmail_emails WHERE is_unread = TRUE

-- Translation Option 1:
{"q": "is:unread"}

-- Translation Option 2:
{"label_ids": ["UNREAD"]}

-- Which one is better? We don't know initially!
```

**Solution:** Let agent try different approaches, remember what works

```python
# First time user asks:
# Agent tries: {"q": "is:unread"}
# Success! Save to KB:
kb.save_action(
    action="GMAIL_FETCH_EMAILS",
    use_case="get unread emails",
    params={"q": "is:unread"},
    success_count=1
)

# Next time user asks similar question:
# KB search finds: "get unread emails" (similarity: 0.92)
# Agent uses proven params: {"q": "is:unread"}
# Success rate increases over time!
```

---

## 📊 **Part 7: Complete End-to-End Example with Real Code**

Let's trace EXACTLY what happens with actual code execution:

### **User Query: "show me my 3 latest unread emails"**

#### **1. SQL Agent Receives Query**

```python
# File: app/main.py (FastAPI endpoint)

@app.post("/agents/sql/run")
async def run_sql_agent(request: AgentRequest):
    user_message = request.message  # "show me my 3 latest unread emails"

    # Call agent
    response = multi_dataset_sql_agent.run(user_message)
    return response
```

#### **2. Agent Reads System Prompt + Searches KB**

```python
# Internal agent execution

# 2a. LLM receives:
context = {
    "system_prompt": """
    🚨🚨🚨 CRITICAL PRIORITY: VIRTUAL TABLE DETECTION 🚨🚨🚨
    IF YOU DETECT EMAIL KEYWORDS → Use gmail_emails table
    ...
    """,
    "user_query": "show me my 3 latest unread emails",
    "available_tools": [
        "run_sql_query",
        "search_knowledge_base",
        "list_tables",
        ...
    ]
}

# 2b. LLM reasoning (internal):
# "User said 'emails' → email keyword detected"
# "System says: use gmail_emails table"
# "User wants: 3 latest unread"
# "SQL: SELECT * FROM gmail_emails WHERE is_unread = TRUE ORDER BY date DESC LIMIT 3"
```

#### **3. Agent Generates Tool Call**

```python
# LLM outputs:
{
    "tool_calls": [
        {
            "name": "run_sql_query",
            "arguments": {
                "query": "SELECT * FROM gmail_emails WHERE is_unread = TRUE ORDER BY date DESC LIMIT 3"
            }
        }
    ]
}
```

#### **4. VirtualSQLTools.run_sql_query() is Called**

```python
# File: core/virtual_db/virtual_sql_tools.py

def run_sql_query(self, query: str, **kwargs) -> str:
    print(f"🔍 Received query: {query}")

    # Step 4a: Extract tables
    tables = self.parser.extract_tables(query)
    print(f"📋 Tables found: {tables}")
    # Output: ['gmail_emails']

    # Step 4b: Check if virtual
    is_virtual = self._is_virtual_query(tables)
    print(f"🌐 Is virtual? {is_virtual}")
    # Output: True

    # Step 4c: Route to virtual executor
    if is_virtual:
        print(f"🚀 Routing to virtual executor")
        return self.virtual_exec.execute(query)
```

#### **5. VirtualQueryExecutor Translates SQL**

```python
# File: core/virtual_db/executor.py

def execute(self, query: str) -> str:
    print(f"🔄 Translating SQL to API call")

    # Step 5a: Parse WHERE clause
    conditions = self.parser.parse_where_clause(query)
    print(f"   Conditions: {conditions}")
    # Output: {'is_unread': True}

    # Step 5b: Extract LIMIT
    limit = self.parser.extract_limit(query)
    print(f"   Limit: {limit}")
    # Output: 3

    # Step 5c: Get virtual table config
    virtual_table = VIRTUAL_REGISTRY['gmail_emails']

    # Step 5d: Apply arg_mapping
    api_params = {}

    # Map is_unread → q='is:unread'
    if conditions.get('is_unread') == True:
        api_params['q'] = 'is:unread'

    # Map LIMIT → max_results
    api_params['max_results'] = limit

    # Add defaults
    api_params['format'] = 'metadata'

    print(f"   API params: {api_params}")
    # Output: {'q': 'is:unread', 'max_results': 3, 'format': 'metadata'}
```

#### **6. ComposeIOToolkit Calls MCP Server**

```python
# File: tools/compose_io_toolkit.py

def execute_action(self, action: str, params: str) -> str:
    print(f"📡 Calling MCP API")
    print(f"   Action: {action}")
    print(f"   Params: {params}")

    # Build request
    url = f"{MCP_SERVER_URL}/execute"
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json"
    }
    body = {
        "action": "GMAIL_FETCH_EMAILS",
        "parameters": json.loads(params)
    }

    # Make HTTP request
    response = requests.post(url, headers=headers, json=body)

    print(f"   Response status: {response.status_code}")

    return response.text
```

#### **7. Gmail API Returns Data**

```json
// Gmail API Response
{
  "messages": [
    {
      "id": "18f2a1b2c3d4e5f6",
      "from": "team@datacamp.com",
      "subject": "Your Weekly Report",
      "date": "2026-01-22T10:00:00Z",
      "snippet": "Here's your weekly learning summary...",
      "is_unread": true
    },
    {
      "id": "19g3h4i5j6k7l8m9",
      "from": "noreply@slack.com",
      "subject": "Slack Digest",
      "date": "2026-01-22T09:30:00Z",
      "snippet": "You have 5 new mentions...",
      "is_unread": true
    },
    {
      "id": "20n4o5p6q7r8s9t0",
      "from": "support@github.com",
      "subject": "PR Review Request",
      "date": "2026-01-22T08:45:00Z",
      "snippet": "John requested your review...",
      "is_unread": true
    }
  ]
}
```

#### **8. ResultFormatter Converts to Table**

```python
# File: core/virtual_db/formatter.py

def format_as_table(self, json_response: str, columns: list) -> str:
    print(f"📊 Formatting as SQL result table")

    # Parse JSON
    data = json.loads(json_response)
    messages = data['messages']

    # Build markdown table
    table = "| id | from | subject | date | is_unread |\n"
    table += "|---|---|---|---|---|\n"

    for msg in messages:
        table += f"| {msg['id'][:8]}... | {msg['from']} | {msg['subject']} | {msg['date'][:10]} | {msg['is_unread']} |\n"

    return table
```

#### **9. Result Returns to Agent**

```python
# Agent receives formatted result:
result = """
| id | from | subject | date | is_unread |
|---|---|---|---|---|
| 18f2a1b2... | team@datacamp.com | Your Weekly Report | 2026-01-22 | true |
| 19g3h4i5... | noreply@slack.com | Slack Digest | 2026-01-22 | true |
| 20n4o5p6... | support@github.com | PR Review Request | 2026-01-22 | true |
"""

# Agent processes this and generates response for user
agent_response = f"""
Here are your 3 latest unread emails:

{result}

Would you like me to show more details for any of these emails?
"""
```

#### **10. User Sees Final Result**

```
User Interface Display:

┌────────────────────────────────────────────────────────────────┐
│ SQL Agent                                                      │
├────────────────────────────────────────────────────────────────┤
│                                                                │
│ Here are your 3 latest unread emails:                         │
│                                                                │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ ID       │ From             │ Subject            │ Date  │ │
│ │──────────│──────────────────│────────────────────│───────│ │
│ │ 18f2a... │ team@datacamp    │ Weekly Report      │ 01-22 │ │
│ │ 19g3h... │ noreply@slack    │ Slack Digest       │ 01-22 │ │
│ │ 20n4o... │ support@github   │ PR Review Request  │ 01-22 │ │
│ └──────────────────────────────────────────────────────────┘ │
│                                                                │
│ Would you like me to show more details for any of these?      │
│                                                                │
└────────────────────────────────────────────────────────────────┘
```

---

## 🎯 **Summary: The Complete Picture**

### **What Each Component Does:**

| Component | Role | Input | Output |
|-----------|------|-------|--------|
| **SQL Agent (LLM)** | Understands user intent, generates SQL | User query | SQL query |
| **VirtualSQLTools (Router)** | Decides: virtual or real table? | SQL query | Route decision |
| **VirtualQueryExecutor (Translator)** | Converts SQL to API params | SQL query | API parameters |
| **ComposeIOToolkit** | Calls MCP server with params | API params | JSON response |
| **ResultFormatter** | Converts JSON to table | JSON | SQL-style table |
| **Knowledge Base** | Remembers successful patterns | Query patterns | Similar examples |

### **Why This Architecture Works:**

1. ✅ **Separation of Concerns:** Each component has ONE job
2. ✅ **Extensible:** Add new virtual table = update registry only
3. ✅ **Testable:** Each component can be tested independently
4. ✅ **Maintainable:** Clear code flow, easy to debug
5. ✅ **Scalable:** Can handle multiple APIs with same architecture

### **The Key Innovation:**

**We made external APIs look like database tables to the AI agent**, allowing it to use its existing SQL intelligence for external data sources. The agent never knows the difference!

---

**Does this explain everything clearly? Any specific part you want me to dive deeper into?**
