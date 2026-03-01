# AgentOS Text-to-SQL Platform
## Comprehensive Technical Documentation

**Version:** 1.0  
**Last Updated:** December 2024  
**Purpose:** Complete handover documentation for development team

---

# Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [System Architecture](#2-system-architecture)
3. [Original System](#3-original-system)
4. [Enhancements Made](#4-enhancements-made)
5. [Core Modules Deep Dive](#5-core-modules-deep-dive)
6. [Agent Configuration](#6-agent-configuration)
7. [Dataset Management](#7-dataset-management)
8. [Pipeline Automation](#8-pipeline-automation)
9. [System Prompts](#9-system-prompts)
10. [Tools Reference](#10-tools-reference)
11. [Configuration & Environment](#11-configuration--environment)
12. [How to Run](#12-how-to-run)
13. [Troubleshooting](#13-troubleshooting)
14. [File Reference](#14-file-reference)

---

# 1. Executive Summary

## What is AgentOS?

AgentOS is an **AI-powered Text-to-SQL analytics platform** that allows users to query databases using natural language. The system converts user questions into SQL queries, executes them, and presents results - all while continuously learning from validated queries.

## Key Capabilities

| Capability | Description |
|------------|-------------|
| **Natural Language Queries** | Ask questions like "What's our average order value?" |
| **Multi-Dataset Support** | Switch between different databases (Olist, Northwind) |
| **Automatic Learning** | Saves validated queries to knowledge base for future use |
| **Report Validation** | Automatically verifies business insights from reports |
| **Angle Discovery** | AI discovers business analysis perspectives from data |
| **Schema Introspection** | Auto-generates semantic models from database |

## Tech Stack

| Component | Technology |
|-----------|------------|
| **Backend Framework** | Agno (AI Agent Framework) |
| **LLM** | DeepSeek V3.2 via OpenRouter |
| **Database** | PostgreSQL 15 |
| **Vector Database** | PgVector (hybrid search) |
| **Embeddings** | OpenAI text-embedding-3-small |
| **Container** | Docker / Docker Compose |
| **Deployment** | Railway |

---

# 2. System Architecture

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                           USER LAYER                            │
│  • Natural Language Questions                                   │
│  • Dataset Selection                                            │
│  • Query Saving Consent                                         │
└───────────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                          AGENT LAYER                            │
│  ┌─────────────────────┐    ┌────────────────────────────────┐  │
│  │  Multi-Dataset      │    │  SQL Agent                     │  │
│  │  Agent              │    │  (Schema-specific)             │  │
│  │  - Dataset switching│    │  - Schema-bound KB             │  │
│  │  - Dynamic KB       │    │  - Pipeline automation         │  │
│  └─────────────────────┘    └────────────────────────────────┘  │
└───────────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                       AUTOMATION LAYER                          │
│  ┌────────────────┐  ┌────────────────┐  ┌──────────────────┐  │
│  │ Auto-Knowledge │  │ Report Engine  │  │ Angle Discovery  │  │
│  │ • Schema read  │  │ • YAML parsing │  │ • LLM analysis   │  │
│  │ • LLM enrich   │  │ • Validation   │  │ • Question gen   │  │
│  │ • KB populate  │  │ • KB saving    │  │ • YAML output    │  │
│  └────────────────┘  └────────────────┘  └──────────────────┘  │
└───────────────────────────────┬─────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                         DATA LAYER                              │
│  ┌────────────────┐  ┌────────────────┐  ┌──────────────────┐  │
│  │ PostgreSQL     │  │ PgVector       │  │ Semantic Model   │  │
│  │ • Olist schema │  │ • Embeddings   │  │ • Table metadata │  │
│  │ • NW schema    │  │ • Hybrid search│  │ • Relationships  │  │
│  └────────────────┘  └────────────────┘  └──────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

## Data Flow

1. **User Query** → Multi-Dataset Agent
2. Agent **searches Knowledge Base** for similar queries
3. If found → Uses existing query; If not → **Generates new SQL**
4. **Executes SQL** against PostgreSQL
5. **Validates result** (if automated pipeline)
6. If valid → **Saves to KB** for future use
7. Returns formatted response to user

---

# 3. Original System

## What Existed Before Enhancements

The original system was a **single-dataset SQL Agent** with:

### Original File: `agents/sql/sql_agent.py`

**Structure:**
```python
# 1. Knowledge Base - Static, single KB
sql_agent_knowledge = Knowledge(
    name="SQL Agent Knowledge",
    vector_db=PgVector(
        table_name="sql_agent_knowledge",  # Fixed table
        search_type=SearchType.hybrid,
        embedder=OpenAIEmbedder(id="text-embedding-3-small"),
    ),
    max_results=5,
)

# 2. Semantic Model - Imported from fixed module
from ecommerce.semantic_model import semantic_model, semantic_model_str

# 3. System Message - Hardcoded for Olist
system_message = f"""
You are a self-learning Text-to-SQL Agent with access to a PostgreSQL 
database containing Olist Brazilian E-Commerce data from 2016-2018...
"""

# 4. Agent Creation - Single instance
sql_agent = Agent(
    name="SQL Agent",
    model=OpenRouter(id="deepseek/deepseek-v3.2"),
    knowledge=sql_agent_knowledge,  # Fixed KB
    system_message=system_message,   # Fixed prompt
    tools=[SQLTools, ReasoningTools, save_validated_query],
)
```

### Limitations of Original System

| Limitation | Impact |
|------------|--------|
| Single dataset only | Could only query Olist data |
| Static KB | Same KB for all queries |
| Manual KB population | Had to manually add schema info |
| No auto-discovery | Couldn't find new analysis angles |
| No report validation | No way to verify business claims |

---

# 4. Enhancements Made

## Enhancement Overview

| Enhancement | Purpose | Key Files |
|-------------|---------|-----------|
| **Multi-Dataset Agent** | Switch between datasets | `multi_dataset_agent.py` |
| **Auto-Knowledge** | Auto-generate KB from schema | `core/auto_knowledge/` |
| **Report Engine** | Validate business insights | `core/report_engine/` |
| **Angle Discovery** | Find analysis perspectives | `core/angle_discovery/` |
| **Dataset Registry** | Centralized config | `datasets/registry.py` |
| **Pipeline Automation** | End-to-end processing | `scripts/run_*_pipeline.py` |

---

## 4.1 Multi-Dataset Agent

### File: `agents/sql/multi_dataset_agent.py`

**Purpose:** Enable the same agent to work with multiple datasets dynamically.

### Key Components

#### 1. Active Dataset State (Lines 34-53)

```python
# Module-level state
_active_dataset: Optional[str] = None
_knowledge_cache: dict[str, Knowledge] = {}

def get_active_dataset() -> Optional[str]:
    """Get the currently active dataset name."""
    return _active_dataset

def set_active_dataset(name: str) -> bool:
    """Set the active dataset. Returns True if successful."""
    global _active_dataset
    if name in DATASETS:
        _active_dataset = name
        return True
    return False
```

**Why This Way:**
- Module-level variables persist across function calls within same process
- `_knowledge_cache` prevents recreating KB objects (expensive operation)
- Global state allows tools to know current context

**Limitation Fixed Later:**
- State didn't persist across Docker restarts
- Fixed by setting `DEFAULT_DATASET = "olist"` in registry.py

#### 2. Knowledge Base Factory (Lines 67-80)

```python
def create_knowledge_for_dataset(dataset: DatasetConfig) -> Knowledge:
    """Create a Knowledge object for a specific dataset."""
    return Knowledge(
        name=f"{dataset.display_name} Knowledge",
        vector_db=PgVector(
            db_url=get_db_url(),
            table_name=dataset.kb_table,    # Dataset-specific!
            schema=dataset.schema,           # Schema-qualified!
            search_type=SearchType.hybrid,
            embedder=OpenAIEmbedder(id="text-embedding-3-small"),
        ),
        max_results=5,
        contents_db=demo_db,
    )
```

**Why This Way:**
- Each dataset has its own KB table in its own schema
- `schema=dataset.schema` ensures isolation
- Factory pattern allows lazy creation

#### 3. Custom KB Search Tool (Lines 293-320)

```python
def search_dataset_knowledge(query: str) -> str:
    """Search the knowledge base of the currently active dataset."""
    try:
        current = get_active_dataset()
        if not current:
            return "No dataset selected."
        
        dataset = DATASETS[current]
        knowledge = get_knowledge_for_dataset(current)
        results = knowledge.search(query=query)
        
        if not results:
            return f"No relevant information found..."
        
        formatted_results = []
        for i, result in enumerate(results, 1):
            formatted_results.append(f"**Result {i}:**\n{result.content}\n")
        
        return "\n".join(formatted_results)
    except Exception as e:
        return f"Error searching knowledge base: {str(e)}"
```

**Why Created:**
- Agno's built-in KB search was static (set at agent creation)
- This tool respects the current active dataset
- Explicit error handling with user-friendly messages

#### 4. Dataset Switching Tools (Lines 241-272)

```python
def switch_dataset(dataset_name: str) -> str:
    """Switch to a different dataset."""
    dataset_name = dataset_name.lower().strip()
    
    if dataset_name not in DATASETS:
        available = ", ".join(get_dataset_names())
        return f"❌ Dataset '{dataset_name}' not found. Available: {available}"
    
    if set_active_dataset(dataset_name):
        dataset = DATASETS[dataset_name]
        return f"""✅ Switched to **{dataset.display_name}**
        
**Schema:** {dataset.schema}
**Description:** {dataset.description}
**Tables:** {', '.join(dataset.tables[:5])}...
"""
```

**Why Created:**
- Users need to explicitly switch contexts
- Provides feedback about what dataset is now active
- Lists available tables for context

---

## 4.2 Auto-Knowledge System

### Location: `core/auto_knowledge/`

**Purpose:** Automatically generate knowledge base content from database schema.

### Files Overview

| File | Purpose |
|------|---------|
| `config.py` | Configuration dataclass |
| `schema_introspector.py` | Read DB schema |
| `generators.py` | Generate JSON/Python files |
| `llm_enricher.py` | AI-generated descriptions |
| `knowledge_loader.py` | Populate KB tables |
| `query_generator.py` | Generate sample queries |

### File: `config.py`

```python
@dataclass
class AutoKnowledgeConfig:
    """Configuration for automatic knowledge generation."""
    
    # Database connection
    db_url: str = ""
    
    # Schema settings
    schema: str = "ai"
    knowledge_table_name: str = ""  # Auto-generated if empty
    
    # LLM settings
    llm_model: str = "deepseek/deepseek-chat"
    llm_base_url: str = "https://openrouter.ai/api/v1"
    
    # Introspection settings
    max_sample_rows: int = 5
    include_system_tables: bool = False
    
    # Tables to exclude
    exclude_tables: list[str] = field(default_factory=lambda: [
        "agno_sessions", "agno_memories", ...
    ])
```

**Key Design Decisions:**
- Configurable per-schema
- Excludes Agno framework tables
- LLM model configurable (we use DeepSeek)

### File: `schema_introspector.py`

```python
class SchemaIntrospector:
    """Introspects database schema to extract table and column information."""
    
    def __init__(self, config: AutoKnowledgeConfig):
        self.config = config
        self.engine = create_engine(config.db_url)
        self.inspector = inspect(self.engine)
    
    def get_all_tables(self) -> list[str]:
        """Get list of all table names in the target schema."""
        all_tables = self.inspector.get_table_names(schema=self.config.schema)
        tables = [t for t in all_tables if t not in self.config.exclude_tables]
        return tables
    
    def get_columns(self, table_name: str) -> list[ColumnInfo]:
        """Get column information including types, PKs, FKs."""
        # Gets: name, type, nullable, is_primary_key, is_foreign_key
        # Also extracts FK references
    
    def get_sample_data(self, table_name: str, limit: int = 5) -> list[dict]:
        """Get sample rows for context."""
        # LLM uses this to understand data format
    
    def introspect_all(self) -> list[TableSchema]:
        """Introspect all tables in the database."""
```

**Thought Process:**
- SQLAlchemy's `inspect()` gives us schema metadata
- Sample data helps LLM understand actual values
- Foreign keys reveal relationships

### File: `generators.py`

**Three generators for different output formats:**

#### 1. JSONSchemaGenerator
```python
def generate_table_json(self, table: EnrichedTable) -> dict:
    """Generate JSON schema matching existing format."""
    return {
        "table_name": table.name,
        "table_description": table.description,  # From LLM
        "table_columns": [
            {"name": col.name, "type": col.type, "description": col.description}
            for col in table.columns
        ]
    }
```

#### 2. SemanticModelGenerator
```python
def generate_python_file(self, tables, relationships, database_name) -> str:
    """Generate Python file content for semantic model."""
    # Creates importable module with:
    # - semantic_model dict
    # - semantic_model_str for embedding in prompts
```

#### 3. QueryFileGenerator
```python
def save_queries(self, queries: list[GeneratedQuery], filename: str) -> Path:
    """Save queries as SQL file in knowledge base format."""
    # Outputs validated queries in KB-compatible format
```

---

## 4.3 Report Engine

### Location: `core/report_engine/`

**Purpose:** Validate business insights from reports by generating SQL and comparing results.

### Files Overview

| File | Purpose |
|------|---------|
| `parser.py` | Parse YAML report files |
| `models.py` | Data models (Insight, Report, etc.) |
| `validator.py` | Compare expected vs actual values |
| `orchestrator.py` | Main processing loop |

### File: `orchestrator.py`

```python
class ReportOrchestrator:
    """
    Orchestrates the processing of a business report.
    For each insight, it:
    1. Takes the business statement (natural language)
    2. SQL Agent generates query to verify/reproduce that insight
    3. Executes the SQL query
    4. Validates result against expected value
    5. Saves successful queries to knowledge base
    """
    
    def __init__(
        self,
        sql_agent: Agent,
        log_dir: Optional[Path] = None,
        max_retries: int = 2,
        save_handler: Optional[callable] = None,  # Custom save function
    ):
        self.sql_agent = sql_agent
        self.max_retries = max_retries
        self.save_handler = save_handler
```

### Processing Flow

```python
def _process_insight(self, insight: Insight) -> InsightResult:
    """Process a single insight and return the result."""
    
    while attempt <= self.max_retries:
        # Step 1: Generate SQL using the agent
        prompt = self._build_agent_prompt(insight)
        response = self.sql_agent.run(prompt)
        
        # Step 2: Extract SQL from response
        sql_query = self._extract_sql(response.content)
        
        # Step 3: Execute the SQL
        actual_result = self._execute_sql(sql_query)
        
        # Step 4: Validate the result
        validation = validate_result(actual_result, insight)
        
        if validation.is_valid:
            # Step 5: Save to knowledge base
            self._save_to_knowledge_base(insight, sql_query, actual_result)
            return successful_result
```

### Validation Logic (`validator.py`)

```python
def validate_result(actual_result, insight: Insight) -> ValidationResult:
    """Compare actual query result with expected value."""
    
    if insight.value_type == "numeric":
        # Numeric comparison with tolerance
        tolerance = 0.02  # 2% tolerance
        if abs(actual - expected) / expected <= tolerance:
            return ValidationResult(is_valid=True)
    
    elif insight.value_type == "text":
        # String matching (case-insensitive)
        if actual.lower() == expected.lower():
            return ValidationResult(is_valid=True)
```

---

## 4.4 Angle Discovery

### Location: `core/angle_discovery/`

**Purpose:** Automatically discover business analysis perspectives from database schema.

### Concept: What is an "Angle"?

An **angle** is a business perspective for analyzing data:
- **Sales Analysis** - Revenue, orders, pricing
- **Customer Analysis** - Segments, behavior, retention
- **Operations Analysis** - Shipping, inventory, logistics

### File: `discoverer.py`

```python
# Predefined angle categories
STANDARD_ANGLES = [
    ("sales", "Sales Analysis", "Revenue, orders, products, pricing"),
    ("customers", "Customer Analysis", "Segments, behavior, retention"),
    ("operations", "Operations Analysis", "Shipping, inventory, fulfillment"),
    # ...
]

class AngleDiscoverer:
    """Discovers applicable business angles from database schema."""
    
    def discover_angles(self, max_angles: int = 6) -> List[BusinessAngle]:
        """Discover applicable business angles for the schema."""
        
        # 1. Get schema summary
        schema_summary = self.get_schema_summary()
        
        # 2. Build prompt with tables and available angles
        prompt = f"""Analyze this database schema and identify which 
        business angles are applicable...
        
        DATABASE TABLES:
        {tables_str}
        
        AVAILABLE ANGLES:
        {angles_str}
        
        Return ONLY angles where the required data exists."""
        
        # 3. LLM selects applicable angles
        response = self._call_llm(prompt)
        angles = json.loads(response)
        
        return [BusinessAngle(**a) for a in angles]
```

### File: `question_generator.py`

```python
class QuestionGenerator:
    """Generates questions for each angle and gets actual answers."""
    
    def generate_questions_for_angle(
        self,
        angle: BusinessAngle,
        num_questions: int = 10
    ) -> List[AngleQuestion]:
        """Generate questions with actual database answers."""
        
        prompt = f"""Generate {num_questions} business questions for 
        {angle.name}.
        
        For EACH question, also provide SQL to get the answer.
        Use schema prefix: {schema}.table_name
        
        Return as JSON:
        [
          {{"question": "How many orders?", "sql": "SELECT COUNT(*) FROM..."}}
        ]
        """
        
        questions_data = self._call_llm(prompt)
        
        # Execute each SQL to get actual values
        questions = []
        for data in questions_data:
            result = self._execute_sql(data["sql"])
            questions.append(AngleQuestion(
                question=data["question"],
                sql=data["sql"],
                expected_value=result,  # Actual value from DB!
            ))
        
        return questions
```

**Key Insight:**
- Questions are generated with **actual values** from the database
- These become the "expected values" for future validation
- Creates a self-validating system

---

# 5. Core Modules Deep Dive

## Module: `db/`

### `db/url.py`
```python
def get_db_url() -> str:
    """Get database URL from environment."""
    return os.getenv("DATABASE_URL", "postgresql+psycopg://ai:ai@pgvector:5432/ai")
```

### `db/demo_db.py`
```python
# SQLAlchemy database object for Agno
demo_db = Db(
    engine=create_engine(get_db_url()),
    dialect="postgresql",
)
```

---

## Module: `app/`

### `app/main.py`
FastAPI application that serves the agent:

```python
app = FastAPI()

# Import the multi-dataset agent
from agents.sql.multi_dataset_agent import multi_dataset_sql_agent

# Register with Agno
agent_app = AgentApp(agents=[multi_dataset_sql_agent])

# Mount under /agent path
app.mount("/agent", agent_app)
```

---

# 6. Agent Configuration

## Multi-Dataset Agent Configuration

### File: `agents/sql/multi_dataset_agent.py` (Lines 409-432)

```python
return Agent(
    name="SQL Agent",
    model=OpenRouter(
        id="deepseek/deepseek-v3.2",
        base_url="https://openrouter.ai/api/v1"
    ),
    db=demo_db,
    knowledge=None,  # Disabled! Using custom search tool
    system_message=system_message,
    tools=[
        SQLTools(db_url=get_db_url()),
        ReasoningTools(add_instructions=True),  # CRITICAL for DeepSeek
        search_dataset_knowledge,  # Custom KB search
        list_available_datasets,
        switch_dataset,
        get_current_dataset,
        save_validated_query,
    ],
    add_datetime_to_context=True,
    enable_agentic_memory=False,
    search_knowledge=False,  # Using custom tool instead
    add_history_to_context=True,
    num_history_runs=5,
    read_chat_history=True,
    read_tool_call_history=True,
    markdown=True,
)
```

### Critical Configuration Notes

| Setting | Value | Why |
|---------|-------|-----|
| `knowledge=None` | Disabled | We use custom `search_dataset_knowledge` |
| `search_knowledge=False` | Disabled | Same reason |
| `ReasoningTools` | REQUIRED | DeepSeek V3.2 needs this for proper tool calling |
| `enable_agentic_memory=False` | Disabled | Fresh context each session |

### DeepSeek V3.2 Compatibility Issue

**Problem Found:**
- Without `ReasoningTools`, DeepSeek outputs raw XML like:
  ```xml
  <function_calls>
    <invoke name="save_validated_query">
      <parameter name="query">...</parameter>
    </invoke>
  </function_calls>
  ```

**Solution:**
- Include `ReasoningTools(add_instructions=True)` in tools list
- This enables proper tool calling format

---

# 7. Dataset Management

## Dataset Registry

### File: `datasets/registry.py`

```python
@dataclass
class DatasetConfig:
    """Configuration for a single dataset."""
    
    name: str                    # "northwind"
    display_name: str            # "Northwind Trading"
    description: str             # Brief description
    schema: str                  # PostgreSQL schema name
    kb_table: str                # Knowledge base table name
    semantic_model_module: str   # Python import path
    tables: list[str]            # List of table names
    domain_keywords: list[str]   # Context keywords

# Dataset Definitions
NORTHWIND = DatasetConfig(
    name="northwind",
    display_name="Northwind Trading",
    schema="northwind",
    kb_table="northwind_knowledge",
    semantic_model_module="datasets.northwind.semantic_model",
    tables=["customers", "orders", "order_details", ...],
)

OLIST = DatasetConfig(
    name="olist",
    display_name="Olist Brazilian E-Commerce",
    schema="olist_ecommerce",
    kb_table="olist_ecommerce_knowledge",
    semantic_model_module="datasets.olist_ecommerce.semantic_model",
    tables=["orders", "order_items", "customers", ...],
)

DATASETS = {"northwind": NORTHWIND, "olist": OLIST}
DEFAULT_DATASET = "olist"
```

## Dataset Folder Structure

```
datasets/
├── registry.py                    # Central configuration
├── northwind/
│   ├── __init__.py
│   ├── download.py               # Download from GitHub
│   ├── loader.py                 # Load to PostgreSQL
│   ├── semantic_model.py         # Auto-generated
│   ├── data/                     # CSV files
│   └── reports/                  # Business reports
└── olist_ecommerce/
    ├── __init__.py
    ├── download_data.py          # Download from Kaggle
    ├── load_ecommerce_data.py    # Load to PostgreSQL
    ├── semantic_model.py         # Auto-generated
    ├── data/                     # CSV files
    ├── knowledge/                # KB JSON files
    ├── reports/                  # Business reports
    └── angle_reports/            # Auto-discovered angles
```

---

# 8. Pipeline Automation

## Pipeline Concept

A **pipeline** automates the entire process:
1. Download data
2. Load to database
3. Generate knowledge base
4. Validate report insights
5. Discover new angles
6. Save validated queries

## File: `scripts/run_olist_pipeline.py`

```python
def run_pipeline(
    reset: bool = False,
    skip_download: bool = False,
    skip_insights: bool = False
) -> dict:
    """
    Run the complete Olist E-Commerce pipeline.
    
    Steps:
    1. Download Olist data
    2. Load into olist_ecommerce schema
    3. Auto-generate knowledge base
    4. Run sample report insights
    5. Run angle discovery
    6. Log results
    """
```

### Step-by-Step Flow

#### Step 1: Download Data
```python
from datasets.olist_ecommerce.download_data import download_all_data
success, failed = download_all_data()
```

#### Step 2: Load to PostgreSQL
```python
conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))

# Load each CSV to table
for csv_file in DATA_DIR.glob("*.csv"):
    df = pd.read_csv(csv_file)
    df.to_sql(table_name, conn, schema=SCHEMA, if_exists="replace")
```

#### Step 3: Auto-Generate Knowledge Base
```python
from core.auto_knowledge.auto_generator import AutoKnowledgeGenerator

generator = AutoKnowledgeGenerator(config=config)
generator.run()  # Introspects schema, generates semantic model
```

#### Step 4: Run Report Insights
```python
from core.report_engine.orchestrator import ReportOrchestrator

orchestrator = ReportOrchestrator(
    sql_agent=sql_agent,
    save_handler=olist_save_handler  # Custom KB save function
)
report_result = orchestrator.process_report("datasets/olist_ecommerce/reports/sample_report.yaml")
```

#### Step 5: Angle Discovery
```python
from core.angle_discovery.orchestrator import AngleOrchestrator

angle_orchestrator = AngleOrchestrator(
    config=config,
    output_dir="datasets/olist_ecommerce/angle_reports",
    max_angles=4,
    questions_per_angle=10
)
discovery_result = angle_orchestrator.run_discovery()
```

---

# 9. System Prompts

## System Message Structure

The system message is divided into clear sections:

### Section 1: Identity
```
You are a self-learning Text-to-SQL Agent querying the **{dataset.display_name}** database.

📊 **Active Dataset:** {dataset.display_name}
📋 **Schema:** {dataset.schema}
📝 **Description:** {dataset.description}

IMPORTANT: ALL table references MUST use the schema prefix: {schema}.table_name
```

### Section 2: Core Responsibilities
```
––––––––––––––––––––
CORE RESPONSIBILITIES
––––––––––––––––––––

You have three responsibilities:
1. Answer user questions accurately and clearly.
2. Generate precise, efficient PostgreSQL queries when data access is required.
3. Improve future performance by saving validated queries to the knowledge base.
```

### Section 3: Decision Flow
```
––––––––––––––––––––
DECISION FLOW
––––––––––––––––––––

When a user asks a question, first determine one of the following:
1. The question can be answered directly without querying the database.
2. The question requires querying the database.
3. The question and resulting query should be added to the knowledge base.
```

### Section 4: Query Execution Workflow
```
––––––––––––––––––––
QUERY EXECUTION WORKFLOW
––––––––––––––––––––

If you need to query the database, you MUST follow these steps:

1. Identify the tables required using the semantic model.
2. ALWAYS call `search_dataset_knowledge` before writing any SQL.
   - This step is mandatory.
3. If table rules are provided, you MUST follow them exactly.
4. Think carefully about query construction.
5. Construct a single, syntactically correct PostgreSQL query.
...
13. Always show the SQL query you executed.
```

### Section 5: Follow-Up Interaction
```
––––––––––––––––––––
IMPORTANT: FOLLOW-UP INTERACTION
––––––––––––––––––––

After completing the task, ask relevant follow-up questions:

- "Does this answer look correct, or would you like to adjust?"
- "Would you like me to save this query to the knowledge base?"
  - NOTE: YOU MUST ALWAYS ASK THIS QUESTION AFTER A SUCCESSFUL QUERY.
```

### Section 6: Semantic Model
```
<semantic_model>
{semantic_model_str}
</semantic_model>
```

---

# 10. Tools Reference

## Built-in Tools (From Agno)

| Tool | Source | Purpose |
|------|--------|---------|
| `list_tables` | SQLTools | List all tables in DB |
| `describe_table` | SQLTools | Get table schema |
| `run_sql_query` | SQLTools | Execute SQL query |
| `think` | ReasoningTools | Structured reasoning |
| `analyze` | ReasoningTools | Analyze data |

## Custom Tools

### `search_dataset_knowledge(query: str) -> str`
**Purpose:** Search the KB of the currently active dataset.
```python
def search_dataset_knowledge(query: str) -> str:
    current = get_active_dataset()
    knowledge = get_knowledge_for_dataset(current)
    results = knowledge.search(query=query)
    return formatted_results
```

### `list_available_datasets() -> str`
**Purpose:** List all available datasets.
```python
def list_available_datasets() -> str:
    return format_dataset_list()  # From registry.py
```

### `switch_dataset(dataset_name: str) -> str`
**Purpose:** Switch to a different dataset.
```python
def switch_dataset(dataset_name: str) -> str:
    set_active_dataset(dataset_name)
    return f"✅ Switched to {display_name}"
```

### `get_current_dataset() -> str`
**Purpose:** Get info about current dataset.
```python
def get_current_dataset() -> str:
    current = get_active_dataset()
    return f"Current: {display_name}"
```

### `save_validated_query(name, question, query, summary, notes) -> str`
**Purpose:** Save a validated query to the KB.
```python
def save_validated_query(name, question, query, summary, notes) -> str:
    current = get_active_dataset()
    knowledge = get_knowledge_for_dataset(current)
    knowledge.add_content(name=name, text_content=json.dumps(payload))
    return f"✅ Saved query to {current} knowledge base"
```

---

# 11. Configuration & Environment

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection | `postgresql+psycopg://ai:ai@pgvector:5432/ai` |
| `OPENROUTER_API_KEY` | OpenRouter API key | Required |
| `OPENAI_API_KEY` | OpenAI API key (embeddings) | Required |

## `.env` File Example
```env
DATABASE_URL=postgresql+psycopg://ai:ai@pgvector:5432/ai
OPENROUTER_API_KEY=sk-or-v1-...
OPENAI_API_KEY=sk-...
```

## Docker Compose (`compose.yaml`)

```yaml
services:
  agent-os:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql+psycopg://ai:ai@pgvector:5432/ai
    depends_on:
      - pgvector

  pgvector:
    image: ankane/pgvector:latest
    environment:
      - POSTGRES_USER=ai
      - POSTGRES_PASSWORD=ai
      - POSTGRES_DB=ai
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

---

# 12. How to Run

## Local Development

### 1. Start Docker Compose
```bash
cd agentos-railway
docker compose up -d
```

### 2. Access Agent UI
Open: `http://localhost:8000/agent`

### 3. Run a Pipeline
```bash
docker exec -it agentos-railway-agent-os-1 python -m scripts.run_olist_pipeline
```

### 4. Query Examples
- "How many orders were placed?"
- "What is the average review rating?"
- "Switch to northwind"
- "How many products are there?"

## Pipeline Commands

```bash
# Olist Pipeline
python -m scripts.run_olist_pipeline
python -m scripts.run_olist_pipeline --skip-download
python -m scripts.run_olist_pipeline --reset

# Northwind Pipeline
python -m scripts.run_northwind_pipeline
python -m scripts.run_northwind_pipeline --skip-download
```

---

# 13. Troubleshooting

## Issue: Raw XML Output

**Symptom:**
```xml
<function_calls>
  <invoke name="save_validated_query">
</function_calls>
```

**Cause:** Missing `ReasoningTools`

**Solution:** Ensure `ReasoningTools(add_instructions=True)` is in tools list.

---

## Issue: Wrong KB Searched

**Symptom:** Agent returns Northwind results when on Olist

**Cause:** `_active_dataset` state reset

**Solution:** Set `DEFAULT_DATASET = "olist"` in registry.py

---

## Issue: Query Not Saved

**Symptom:** Agent says "saved" but nothing in KB

**Cause:** Tool call parsing error

**Solution:** Check logs for "Unable to decode function arguments"

---

# 14. File Reference

## Quick Reference Table

| File | Purpose |
|------|---------|
| `agents/sql/multi_dataset_agent.py` | Multi-dataset agent with dynamic KB |
| `agents/sql/sql_agent.py` | Base agent + `create_sql_agent_for_schema` |
| `datasets/registry.py` | Dataset configurations |
| `core/auto_knowledge/config.py` | Auto-knowledge configuration |
| `core/auto_knowledge/schema_introspector.py` | DB schema extraction |
| `core/auto_knowledge/generators.py` | Output file generators |
| `core/angle_discovery/discoverer.py` | Angle detection |
| `core/angle_discovery/question_generator.py` | Question generation |
| `core/report_engine/orchestrator.py` | Report validation |
| `scripts/run_olist_pipeline.py` | Olist end-to-end pipeline |
| `scripts/run_northwind_pipeline.py` | Northwind end-to-end pipeline |
| `app/main.py` | FastAPI application |
| `compose.yaml` | Docker Compose configuration |

---

# End of Documentation

**Author:** AgentOS Development Team  
**Last Updated:** December 2024
