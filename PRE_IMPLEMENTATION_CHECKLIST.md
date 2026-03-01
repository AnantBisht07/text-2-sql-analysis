# Pre-Implementation Checklist
## What Needs to be Fixed/Clarified Before Coding

**Status:** Architecture Complete ✅ | Ready for Implementation? ⏸️ **Pending Items Below**

---

## ✅ COMPLETE - Architecture Review

### What's Already Done:

1. **System Flow** - Clear 5-step pipeline with corrected INJECTION flow
2. **Agent Specifications** - Intent, Schema, Judge agents fully specified
3. **Evaluation Loop** - Mechanics defined with Agno integration
4. **Data Context** - Marketing dataset documented (17 columns, 45k+ rows)
5. **Research** - Industry best practices researched and cited
6. **Implementation Plan** - 8-week phased approach defined
7. **Success Metrics** - Measurable KPIs established

---

## 🔴 CRITICAL - Must Fix Before Coding

### 1. Load Marketing Data into Doltgres

**Current State:** CSV file exists but NOT loaded in database

**What's Needed:**
```bash
# Run this script to load data
python datasets/marketing/load_marketing_data.py
```

**Actions Required:**
- [ ] Create `datasets/marketing/` directory
- [ ] Create `load_marketing_data.py` script (manual loader)
- [ ] Load marketing-data.csv into `marketing` schema
- [ ] Verify: `SELECT COUNT(*) FROM marketing.customers;` returns ~45k rows
- [ ] Create Dolt commit: "Loaded marketing campaign data"

**Script to Create:**
```python
# datasets/marketing/load_marketing_data.py
import pandas as pd
from sqlalchemy import create_engine
from core.config import settings

def load_marketing_data():
    df = pd.read_csv('marketing-data.csv')

    # Convert yes/no to boolean
    bool_cols = ['default', 'housing', 'loan', 'is_success']
    for col in bool_cols:
        df[col] = df[col].map({'yes': True, 'no': False})

    engine = create_engine(settings.DB_URL)

    # Create schema
    with engine.begin() as conn:
        conn.execute("CREATE SCHEMA IF NOT EXISTS marketing;")

    # Load data
    df.to_sql('customers', engine, schema='marketing',
              if_exists='replace', index=False)

    # Create indexes
    with engine.begin() as conn:
        conn.execute("CREATE INDEX idx_age ON marketing.customers(age);")
        conn.execute("CREATE INDEX idx_job ON marketing.customers(job);")
        conn.execute("CREATE INDEX idx_is_success ON marketing.customers(is_success);")

    # Dolt commit
    with engine.begin() as conn:
        conn.execute(f"CALL dolt_commit('-am', 'Loaded marketing data - {len(df)} rows');")

    print(f"✓ Loaded {len(df)} rows into marketing.customers")
```

**Priority:** 🔴 **CRITICAL** - Can't test system without data!

---

### 2. Create Marketing Semantic Model

**Current State:** No semantic model exists for marketing schema

**What's Needed:**
```python
# datasets/marketing/semantic_model.py
from datasets.base import SemanticModel, Table, Column

MARKETING_SEMANTIC_MODEL = SemanticModel(
    name="marketing",
    display_name="Bank Marketing Campaign",
    description="Bank marketing campaign data with customer demographics",
    tables=[
        Table(
            name="customers",
            description="Customer data from marketing campaigns",
            columns=[
                Column("age", "INTEGER", "Customer age"),
                Column("job", "VARCHAR", "Job type (management, technician, etc.)"),
                Column("marital", "VARCHAR", "Marital status"),
                Column("education", "VARCHAR", "Education level"),
                Column("balance", "INTEGER", "Account balance"),
                Column("housing", "BOOLEAN", "Has housing loan?"),
                Column("loan", "BOOLEAN", "Has personal loan?"),
                Column("campaign", "INTEGER", "Number of contacts in campaign"),
                Column("is_success", "BOOLEAN", "Campaign success (target variable)")
            ],
            sample_queries=[
                "Show me customers over 50 years old",
                "What's the success rate by job type?",
                "List customers with housing loans"
            ]
        )
    ]
)
```

**Actions Required:**
- [ ] Create `datasets/marketing/semantic_model.py`
- [ ] Register in `datasets/registry.py`
- [ ] Add to `AVAILABLE_DATASETS` list

**Priority:** 🔴 **CRITICAL** - Agent needs semantic understanding of schema

---

### 3. Schema Registry System

**Current State:** No mechanism to track available schemas dynamically

**What's Needed:**
```python
# core/schema_registry.py
class SchemaRegistry:
    """
    Tracks all available schemas in the system.
    Updated when Schema Agent loads new data.
    """

    def __init__(self):
        self.schemas = {}  # schema_name -> SchemaInfo
        self._load_existing_schemas()

    def register_schema(self, schema_info: dict):
        """Register new schema after INJECTION."""
        self.schemas[schema_info['name']] = schema_info

    def get_available_schemas(self) -> list:
        """Get list of all queryable schemas."""
        return list(self.schemas.keys())

    def get_schema_info(self, schema_name: str) -> dict:
        """Get detailed info about a schema."""
        return self.schemas.get(schema_name)

# Global instance
schema_registry = SchemaRegistry()
```

**Actions Required:**
- [ ] Create `core/schema_registry.py`
- [ ] Implement `register_schema()` method
- [ ] Integrate with Schema Agent (Step 3C)
- [ ] Add to orchestrator

**Priority:** 🟠 **HIGH** - Needed for INJECTION flow Step 3C

---

## 🟠 HIGH PRIORITY - Important for Phase 1

### 4. Existing SQL Agent Integration Points

**Current State:** New system needs to integrate with existing SQL Agent

**Questions to Answer:**
- [ ] Where is existing SQL Agent created? (`agents/sql/sql_agent.py`?)
- [ ] How is it called from API endpoint? (`api/v1/chat.py`?)
- [ ] What parameters does it accept?
- [ ] What does it return?
- [ ] How to replace with Orchestrator without breaking existing functionality?

**Integration Strategy:**

**Option A: Wrapper Approach (Recommended)**
```python
# api/v1/chat.py

# Before (existing):
result = sql_agent.run(user_message)

# After (with orchestrator):
orchestrator = DxQLOrchestrator(sql_agent)  # Wraps existing agent
result = await orchestrator.process_query(user_message, session_id)
```

**Option B: Complete Replacement**
```python
# Replace SQL Agent entirely with Orchestrator
# Risk: May break existing functionality
```

**Recommendation:** Use **Option A** (Wrapper) for Phase 1

**Actions Required:**
- [ ] Review `api/v1/chat.py` to understand current SQL Agent usage
- [ ] Design wrapper interface
- [ ] Ensure backward compatibility
- [ ] Test with existing queries

**Priority:** 🟠 **HIGH** - Core integration question

---

### 5. Agent Creation Functions

**Current State:** Architecture shows pseudo-code, need actual implementation

**What's Needed:**

```python
# agents/sql/intent_agent.py
from agno import Agent

def create_intent_agent() -> Agent:
    return Agent(
        name="Intent Clarification Agent",
        model="gpt-4",  # Or from config: settings.INTENT_AGENT_MODEL
        instructions=INTENT_AGENT_INSTRUCTIONS,
        tools=[ask_clarifying_question],
        response_model=IntentOutput
    )

# agents/sql/schema_agent.py
def create_schema_agent() -> Agent:
    return Agent(
        name="Schema Generation Agent",
        model="gpt-4",
        instructions=SCHEMA_AGENT_INSTRUCTIONS,
        tools=[analyze_csv, generate_ddl, create_tables, load_data]
    )

# agents/evaluation/judge_agent.py
def create_judge_agent() -> Agent:
    return Agent(
        name="SQL Quality Judge",
        model="gpt-4-turbo",  # More capable for evaluation
        instructions=JUDGE_AGENT_INSTRUCTIONS
    )
```

**Actions Required:**
- [ ] Create agent factory functions
- [ ] Define instruction prompts (from architecture spec)
- [ ] Define Pydantic models (`IntentOutput`, `SchemaOutput`, etc.)
- [ ] Configure model selection (from settings/env vars)

**Priority:** 🟠 **HIGH** - Core Phase 1 component

---

### 6. Configuration & Environment Variables

**Current State:** Need to define new config parameters

**What's Needed:**

Add to `.env`:
```bash
# Multi-Agent System Configuration
INTENT_AGENT_MODEL=gpt-4
SCHEMA_AGENT_MODEL=gpt-4
JUDGE_AGENT_MODEL=gpt-4-turbo

# Evaluation Thresholds
JUDGE_CONFIDENCE_THRESHOLD=7.0
MAX_EVALUATION_RETRIES=3

# Intent Classification
INTENT_CONFIDENCE_THRESHOLD=0.7

# Schema Agent
MAX_CSV_SAMPLE_ROWS=1000
SCHEMA_BATCH_SIZE=1000
```

Add to `core/config.py`:
```python
class Settings(BaseSettings):
    # ... existing settings ...

    # Multi-Agent Configuration
    INTENT_AGENT_MODEL: str = "gpt-4"
    SCHEMA_AGENT_MODEL: str = "gpt-4"
    JUDGE_AGENT_MODEL: str = "gpt-4-turbo"

    JUDGE_CONFIDENCE_THRESHOLD: float = 7.0
    MAX_EVALUATION_RETRIES: int = 3
    INTENT_CONFIDENCE_THRESHOLD: float = 0.7

    MAX_CSV_SAMPLE_ROWS: int = 1000
    SCHEMA_BATCH_SIZE: int = 1000
```

**Actions Required:**
- [ ] Add new env vars to `.env`
- [ ] Update `core/config.py` with new settings
- [ ] Document in README

**Priority:** 🟠 **HIGH** - Needed before agent creation

---

## 🟡 MEDIUM PRIORITY - Important but not blocking

### 7. Pydantic Models for Agent Outputs

**Current State:** Architecture references models but not defined

**What's Needed:**

```python
# agents/models.py
from pydantic import BaseModel, Field
from typing import Literal, Optional

class IntentOutput(BaseModel):
    """Output from Intent Agent."""
    intent: str = Field(description="Structured intent name")
    query_type: Literal["INJECTION", "OUTPUT", "UNCLEAR"]
    entities: dict = Field(default_factory=dict)
    confidence: float = Field(ge=0.0, le=1.0)
    clarifications: Optional[list[str]] = None

class SchemaOutput(BaseModel):
    """Output from Schema Agent."""
    schema_name: str
    table_name: str
    ddl: str
    rows_loaded: int
    columns: list[dict]
    indexes: list[str]
    dolt_commit_hash: Optional[str] = None

class EvaluationOutput(BaseModel):
    """Output from Judge Agent."""
    score: float = Field(ge=1.0, le=10.0)
    passed: bool
    reasoning: dict
    suggestions: list[str]
    confidence: float = Field(ge=0.0, le=1.0)
```

**Actions Required:**
- [ ] Create `agents/models.py`
- [ ] Define all response models
- [ ] Add validation rules
- [ ] Import in agent creation functions

**Priority:** 🟡 **MEDIUM** - Nice to have for Phase 1, critical for Phase 2

---

### 8. Tool Functions for Agents

**Current State:** Architecture references tools but not implemented

**What's Needed:**

```python
# agents/tools/intent_tools.py
def ask_clarifying_question(context: dict) -> dict:
    """
    Tool for Intent Agent to ask clarifying questions.
    Returns structured question for user.
    """
    pass

# agents/tools/schema_tools.py
def analyze_csv(file_path: str) -> dict:
    """Analyze CSV structure and data types."""
    pass

def generate_ddl(schema_info: dict) -> str:
    """Generate CREATE TABLE statement."""
    pass

def create_tables(ddl: str, schema: str) -> bool:
    """Execute DDL in Doltgres."""
    pass

def load_data(df: pd.DataFrame, schema: str, table: str) -> int:
    """Load data into Doltgres table."""
    pass
```

**Actions Required:**
- [ ] Create `agents/tools/` directory
- [ ] Implement intent tools
- [ ] Implement schema tools
- [ ] Add to agent definitions

**Priority:** 🟡 **MEDIUM** - Can stub for Phase 1, full implementation Phase 2

---

### 9. API Endpoint Modifications

**Current State:** Unknown if `/api/v1/chat` needs changes

**Questions:**
- [ ] Does endpoint need to accept new parameters?
- [ ] How to handle multi-turn clarification? (Intent Agent asks questions)
- [ ] How to handle file uploads? (INJECTION queries with CSV)
- [ ] Response format changes?

**Potential Changes:**

```python
# api/v1/chat.py

@router.post("/chat")
async def chat(request: ChatRequest):
    """
    Enhanced chat endpoint with multi-agent support.
    """

    # If clarification is needed, return questions
    if result["status"] == "needs_clarification":
        return {
            "message": None,
            "questions": result["questions"],
            "awaiting_user_input": True
        }

    # Normal response
    return {
        "message": result["response"],
        "confidence": result.get("confidence"),
        "sql_executed": result.get("sql"),
        "evaluation_score": result.get("score")
    }
```

**Actions Required:**
- [ ] Review current endpoint implementation
- [ ] Design clarification flow
- [ ] Add file upload support (for INJECTION)
- [ ] Update API docs

**Priority:** 🟡 **MEDIUM** - Can use existing endpoint for Phase 1, enhance later

---

### 10. Error Handling Strategy

**Current State:** Architecture doesn't detail error handling

**What's Needed:**

```python
# core/exceptions.py

class IntentClarificationNeeded(Exception):
    """Raised when Intent Agent needs clarification."""
    def __init__(self, questions: list[str]):
        self.questions = questions

class SchemaCreationFailed(Exception):
    """Raised when Schema Agent fails to create schema."""
    pass

class EvaluationLoopExhausted(Exception):
    """Raised when evaluation loop reaches max retries."""
    def __init__(self, best_attempt: dict):
        self.best_attempt = best_attempt

class AgentTimeoutError(Exception):
    """Raised when agent takes too long."""
    pass
```

**Actions Required:**
- [ ] Define exception classes
- [ ] Add try-catch blocks in orchestrator
- [ ] Define fallback behaviors
- [ ] Log errors appropriately

**Priority:** 🟡 **MEDIUM** - Important for robustness

---

## 🟢 LOW PRIORITY - Nice to Have

### 11. Logging & Monitoring

**What's Needed:**
```python
# core/orchestrator.py

import logging

logger = logging.getLogger("dxql.orchestrator")

async def process_query(self, user_query, session_id):
    logger.info(f"[{session_id}] Processing query: {user_query}")
    logger.debug(f"[{session_id}] Intent detection started")
    # ... log each step ...
    logger.info(f"[{session_id}] Query completed in {duration}ms")
```

**Actions Required:**
- [ ] Add structured logging throughout
- [ ] Log to file + console
- [ ] Add performance metrics
- [ ] Create dashboard (future)

**Priority:** 🟢 **LOW** - Can add incrementally

---

### 12. Unit Tests Structure

**What's Needed:**

```
tests/
├── test_intent_agent.py
├── test_schema_agent.py
├── test_judge_agent.py
├── test_orchestrator.py
├── test_evaluation_loop.py
└── test_schema_registry.py
```

**Actions Required:**
- [ ] Create test files
- [ ] Write tests per Phase 1 plan
- [ ] Mock external dependencies
- [ ] Achieve 90%+ coverage

**Priority:** 🟢 **LOW** for Phase 1, 🟠 **HIGH** for Phase 2

---

## 📋 IMPLEMENTATION READINESS CHECKLIST

### Before Starting Phase 1:

**MUST HAVE (🔴):**
- [ ] Marketing data loaded in Doltgres
- [ ] Marketing semantic model created
- [ ] Schema registry system designed

**SHOULD HAVE (🟠):**
- [ ] Integration strategy with existing SQL Agent decided
- [ ] Agent factory functions structure defined
- [ ] Configuration parameters added to `.env`

**NICE TO HAVE (🟡):**
- [ ] Pydantic models defined
- [ ] Tool functions stubbed
- [ ] Error handling strategy defined

---

## 🎯 RECOMMENDED NEXT STEPS

### Immediate Actions (This Week):

1. **Load Marketing Data** (30 min)
   ```bash
   # Create and run loader script
   python datasets/marketing/load_marketing_data.py
   # Verify: psql -c "SELECT COUNT(*) FROM marketing.customers;"
   ```

2. **Create Semantic Model** (1 hour)
   ```bash
   # Create datasets/marketing/semantic_model.py
   # Register in datasets/registry.py
   ```

3. **Review Existing SQL Agent** (1 hour)
   ```bash
   # Read agents/sql/sql_agent.py
   # Read api/v1/chat.py
   # Understand current flow
   ```

4. **Design Schema Registry** (2 hours)
   ```bash
   # Create core/schema_registry.py (stub)
   # Define interface
   ```

### After Immediate Actions Complete:

5. **Start Phase 1 Implementation** (Week 1-2)
   - Create orchestrator skeleton
   - Create intent agent (basic)
   - Wire up to API endpoint
   - Test with marketing data

---

## 🚦 GO / NO-GO Decision

### ✅ GO Criteria:
- [X] Architecture documented (DONE)
- [ ] Marketing data loaded (NOT DONE)
- [ ] Semantic model created (NOT DONE)
- [ ] Integration strategy decided (NOT DONE)

### Current Status: **🟡 NO-GO**

**Blockers:**
1. Marketing data not loaded
2. Semantic model missing
3. Integration approach unclear

**Estimated Time to GO:** 4-6 hours (1 day of work)

---

## 📞 Questions for User

Before implementation, please confirm:

1. **Data Loading:** Should I create the `load_marketing_data.py` script now?

2. **Integration:** Should new system **wrap** existing SQL Agent (Option A) or **replace** it (Option B)?

3. **API Changes:** Are you OK with `/api/v1/chat` returning clarification questions in a new format?

4. **File Upload:** For INJECTION queries, should user upload CSV via:
   - API multipart/form-data?
   - File path in request?
   - URL to file?

5. **Evaluation Loop UI:** When evaluation loop triggers, show intermediate attempts to user?

6. **Model Selection:** Stick with GPT-4 for all agents, or use Sonnet/Opus variants?

---

**Summary:** Architecture is **SOLID** ✅ but needs **4-6 hours of prep work** before coding can start. Main blockers are data loading and integration strategy decisions.

Ready to proceed with immediate actions when you are!
