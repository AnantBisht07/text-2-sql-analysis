# New SQL Agent

Multi-agent SQL system with intent detection, orchestration, and evaluation.

## Architecture

```
User Query
    ↓
Intent Agent (classify: INJECTION | OUTPUT)
    ↓
Orchestrator
    ├─ INJECTION → Schema Agent → RAG Registration
    └─ OUTPUT → RAG Search → SQL Agent → Judge Agent
```

## Components

### Phase 1 (Current)
- **Intent Agent** (`intent_agent.py`) - Query classification
- **Orchestrator** (`orchestrator.py`) - Route to correct flow

### Phase 2 (Planned)
- **Schema Agent** - CSV upload, schema inference, data loading

### Phase 3 (Planned)
- **Judge Agent** - Response evaluation, retry loop

## Usage

### Enable New SQL Agent

Set in `.env`:
```bash
ENABLE_NEW_SQL_AGENT=true
```

### Test Intent Classification

```python
from agents.new_sql import create_intent_agent

agent = create_intent_agent()
result = agent.run("Upload this CSV file")
print(result)  # {"type": "INJECTION", "confidence": 0.95}
```

### Use Orchestrator

```python
from agents.new_sql import new_sql_orchestrator

response = await new_sql_orchestrator(
    message="Show me customers over 50",
    access_token="<token>",
    session_id="<session>",
    dataset={}
)
```

## Testing

```bash
# Run unit tests
pytest tests/test_new_sql/test_intent_agent.py

# Run integration tests
pytest tests/test_new_sql/test_orchestrator.py
```

## Configuration

Environment variables:
- `ENABLE_NEW_SQL_AGENT` - Enable/disable new agent (default: false)
- `INTENT_AGENT_MODEL` - Model for intent classification (default: deepseek/deepseek-chat)
- `JUDGE_CONFIDENCE_THRESHOLD` - Minimum confidence score (default: 7.0)
- `MAX_EVALUATION_RETRIES` - Max retry attempts (default: 3)

## Implementation Status

- [x] Phase 1: Intent Agent + Orchestrator
- [ ] Phase 2: Schema Agent
- [ ] Phase 3: Judge Agent + Evaluation Loop
- [ ] Phase 4: Production Deployment
