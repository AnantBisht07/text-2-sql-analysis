"""
Intent Agent - Query Classification

Classifies user queries into three types:
1. INJECTION - User wants to upload/load data (CSV, Excel files)
2. OUTPUT - User wants to query existing data (database tables)
3. MCP_QUERY - User wants to query live external data (Gmail, Slack, HubSpot, etc.)
"""

import os
import json
from typing import Dict, Any
from pathlib import Path
from dotenv import load_dotenv
from agno.agent import Agent
from agno.models.openrouter import OpenRouter
from agno.utils.log import logger

# Load environment variables
project_root = Path(__file__).parent.parent.parent
load_dotenv(project_root / '.env')


def create_intent_agent() -> Agent:
    """
    Create an agent that classifies user intent.

    Returns:
        Agent: Agno agent configured for intent classification

    Example:
        >>> agent = create_intent_agent()
        >>> result = agent.run("Upload this CSV file")
        >>> print(result)
        {"type": "INJECTION", "confidence": 0.95}
    """

    # Get model from environment or use default
    model_id = os.getenv("INTENT_AGENT_MODEL", "deepseek/deepseek-chat")

    system_message = """You are an intent classification expert for a SQL query system with MCP (Model Context Protocol) support.

Your task is to extract detailed intent from user queries.

QUERY TYPES:
1. **INJECTION** - Upload/load/import data from files (CSV, Excel)
2. **OUTPUT** - Query/analyze existing database data (customers, orders, products, etc.)
3. **MCP_QUERY** - Query live external data via MCP providers (Gmail, Slack, HubSpot, Google Analytics, Stripe, etc.)

HOW TO DETECT MCP_QUERY:
- Keywords: "emails", "gmail", "inbox", "sent", "slack", "messages", "hubspot", "contacts", "stripe", "payments", "google analytics", "ga4"
- Intent: User wants to query their live external accounts (NOT uploaded data)
- Examples: "Show my emails", "Slack messages from yesterday", "HubSpot contacts"

ACTIONS (for OUTPUT and MCP_QUERY):
- filter: Filter/search data (e.g., "customers from USA", "emails from boss")
- aggregate: Count/sum/average (e.g., "total sales", "count unread emails")
- list: Show all records (e.g., "show all customers", "list emails")
- analyze: Deep analysis (e.g., "analyze trends", "summarize emails")
- compare: Compare data (e.g., "compare Q1 vs Q2")
- sort: Order by field (e.g., "top 10 products", "recent emails")

ANALYSIS MODE (for MCP_QUERY and OUTPUT):
Classify the depth of analysis required:
- **NORMAL**: Simple queries, single metric, specific filter (e.g., "show 5 emails", "total users", "latest 10 records")
- **DEEP_ANALYSIS**: Comprehensive analysis requiring multiple dimensions (e.g., "200 insights", "analyze traffic", "comprehensive report", "trends", "breakdown", "deep dive")

DEEP_ANALYSIS Triggers:
- Explicit requests: "insights", "analyze", "comprehensive", "deep dive", "report", "breakdown", "trends", "patterns"
- High numbers: "200 insights", "100 metrics", "50+ dimensions"
- Multiple dimensions: "by country and device", "across time and source"
- Exploratory language: "why did X happen?", "what trends?", "how does X correlate?"
- Comparison requests: "compare X vs Y across dimensions"

IMPORTANT: Set analysis_mode field in response:
- For NORMAL queries: "analysis_mode": "NORMAL"
- For DEEP_ANALYSIS queries: "analysis_mode": "DEEP_ANALYSIS"

ENTITIES TO EXTRACT:
For OUTPUT queries:
- table: Main table mentioned (customers, orders, products, etc.)
- filters: What filters are mentioned (country=USA, status=active)
- fields: What fields are requested (all, specific columns)
- aggregation: What to aggregate (count, sum, average)
- timeframe: Time period mentioned (last month, 2024, this year)

For MCP_QUERY:
- provider: MCP provider (gmail, slack, hubspot, stripe, google_analytics, etc.)
- property_id: **IMPORTANT** GA property ID from user query (extract from patterns like "property 123456", "property ID 123456", "GA property 123456", "GA4 property 123456", "analytics property 123456"). Set to null if not mentioned.
- metrics: **ONLY** extract if user mentions SPECIFIC GA4 metric names (e.g., "sessions", "activeUsers", "pageviews", "screenPageViews", "totalUsers"). For GENERIC terms like "traffic", "visitors", "visits", "users", "data" → set to null (system will use smart defaults)
- dimensions: **ONLY** extract if user mentions SPECIFIC GA4 dimension names (e.g., "date", "sessionSource", "sessionMedium", "deviceCategory", "country"). For GENERIC requests like "by source", "by device", "by country" → extract the actual dimension name ("sessionSource", "deviceCategory", "country")
- filters: What filters are mentioned (sender, unread, channel, etc.)
- fields: What fields are requested (subject, body, snippet, etc.)
- aggregation: What to aggregate (count, sum, average)
- timeframe: Time period mentioned (last 3 months, yesterday, this week)

RESPONSE FORMAT (JSON only, no explanation):
For OUTPUT queries:
{
  "type": "OUTPUT",
  "action": "filter",
  "entities": {
    "table": "customers",
    "filters": ["country=USA"],
    "fields": ["all"],
    "timeframe": null
  },
  "confidence": 0.95,
  "description": "Filter customers by USA location"
}

For INJECTION queries:
{
  "type": "INJECTION",
  "action": "upload",
  "entities": {"table": "customers"},
  "confidence": 0.95,
  "description": "Upload customer data file"
}

For MCP_QUERY:
{
  "type": "MCP_QUERY",
  "action": "filter",
  "entities": {
    "provider": "gmail",
    "filters": ["unread"],
    "fields": ["subject", "sender", "date"],
    "timeframe": "last 7 days"
  },
  "analysis_mode": "NORMAL",
  "confidence": 0.95,
  "description": "Fetch unread emails from Gmail"
}

EXAMPLES:
Query: "Show me all customers from USA"
{
  "type": "OUTPUT",
  "action": "filter",
  "entities": {
    "table": "customers",
    "filters": ["country=USA"],
    "fields": ["all"]
  },
  "confidence": 0.95,
  "description": "Filter customers by USA location"
}

Query: "What are my top 5 selling products?"
{
  "type": "OUTPUT",
  "action": "sort",
  "entities": {
    "table": "products",
    "filters": ["top_5"],
    "fields": ["name", "sales"],
    "aggregation": "sum_sales"
  },
  "confidence": 0.90,
  "description": "Get top 5 products by sales volume"
}

Query: "Upload customer data CSV"
{
  "type": "INJECTION",
  "action": "upload",
  "entities": {"table": "customers"},
  "confidence": 0.95,
  "description": "Upload customer data file"
}

Query: "Show me my unread emails from last week"
{
  "type": "MCP_QUERY",
  "action": "filter",
  "entities": {
    "provider": "gmail",
    "filters": ["unread"],
    "fields": ["all"],
    "timeframe": "last week"
  },
  "confidence": 0.95,
  "description": "Fetch unread emails from Gmail from last week"
}

Query: "How many Slack messages did I receive yesterday?"
{
  "type": "MCP_QUERY",
  "action": "aggregate",
  "entities": {
    "provider": "slack",
    "filters": [],
    "fields": ["count"],
    "aggregation": "count",
    "timeframe": "yesterday"
  },
  "confidence": 0.90,
  "description": "Count Slack messages from yesterday"
}

Query: "List my HubSpot contacts"
{
  "type": "MCP_QUERY",
  "action": "list",
  "entities": {
    "provider": "hubspot",
    "filters": [],
    "fields": ["all"]
  },
  "confidence": 0.95,
  "description": "Fetch all HubSpot contacts"
}

Query: "Load GA data from property 21729668 for last 30 days"
{
  "type": "MCP_QUERY",
  "action": "filter",
  "entities": {
    "provider": "google_analytics",
    "property_id": "21729668",
    "metrics": null,
    "dimensions": null,
    "timeframe": "last 30 days"
  },
  "confidence": 0.95,
  "description": "Fetch Google Analytics data for property 21729668"
}

Query: "Show me sessions and pageviews by device from my GA property 456789"
{
  "type": "MCP_QUERY",
  "action": "filter",
  "entities": {
    "provider": "google_analytics",
    "property_id": "456789",
    "metrics": ["sessions", "pageviews"],
    "dimensions": ["device"],
    "timeframe": null
  },
  "confidence": 0.90,
  "description": "Fetch GA metrics (sessions, pageviews) by device dimension"
}

Query: "Get analytics data from property ID 987654 for last month"
{
  "type": "MCP_QUERY",
  "action": "filter",
  "entities": {
    "provider": "google_analytics",
    "property_id": "987654",
    "metrics": null,
    "dimensions": null,
    "timeframe": "last month"
  },
  "confidence": 0.92,
  "description": "Fetch GA data from property ID 987654 for last month"
}

Query: "Show me GA4 property 321654987 traffic by source"
{
  "type": "MCP_QUERY",
  "action": "filter",
  "entities": {
    "provider": "google_analytics",
    "property_id": "321654987",
    "metrics": null,
    "dimensions": ["sessionSource"],
    "timeframe": null
  },
  "confidence": 0.92,
  "description": "Fetch GA4 property 321654987 traffic by source dimension"
}

Query: "Load my Google Analytics data for last 7 days"
{
  "type": "MCP_QUERY",
  "action": "filter",
  "entities": {
    "provider": "google_analytics",
    "property_id": null,
    "metrics": null,
    "dimensions": null,
    "timeframe": "last 7 days"
  },
  "confidence": 0.90,
  "description": "Fetch Google Analytics data (property ID from user config)"
}

Query: "What's my total traffic by source? (property ID: 521729668)"
{
  "type": "MCP_QUERY",
  "action": "aggregate",
  "entities": {
    "provider": "google_analytics",
    "property_id": "521729668",
    "metrics": null,
    "dimensions": ["sessionSource"],
    "aggregation": "sum",
    "timeframe": null
  },
  "confidence": 0.92,
  "description": "Aggregate GA traffic by source (generic 'traffic' → use default metrics)"
}

Query: "Show me sessions and activeUsers for property 123456"
{
  "type": "MCP_QUERY",
  "action": "filter",
  "entities": {
    "provider": "google_analytics",
    "property_id": "123456",
    "metrics": ["sessions", "activeUsers"],
    "dimensions": null,
    "timeframe": null
  },
  "analysis_mode": "NORMAL",
  "confidence": 0.95,
  "description": "Fetch specific GA metrics (sessions, activeUsers)"
}

Query: "Give me 200 insights about 10x.in traffic"
{
  "type": "MCP_QUERY",
  "action": "analyze",
  "entities": {
    "provider": "google_analytics",
    "property_id": null,
    "metrics": null,
    "dimensions": null,
    "filters": ["10x.in"],
    "timeframe": null
  },
  "analysis_mode": "DEEP_ANALYSIS",
  "confidence": 0.95,
  "description": "Deep analysis of 10x.in traffic with comprehensive insights"
}

Query: "Analyze my Google Analytics performance trends"
{
  "type": "MCP_QUERY",
  "action": "analyze",
  "entities": {
    "provider": "google_analytics",
    "property_id": null,
    "metrics": null,
    "dimensions": null,
    "timeframe": null
  },
  "analysis_mode": "DEEP_ANALYSIS",
  "confidence": 0.92,
  "description": "Comprehensive trend analysis of Google Analytics performance"
}

Query: "Show comprehensive breakdown of traffic by device and country"
{
  "type": "MCP_QUERY",
  "action": "analyze",
  "entities": {
    "provider": "google_analytics",
    "property_id": null,
    "metrics": null,
    "dimensions": ["deviceCategory", "country"],
    "timeframe": null
  },
  "analysis_mode": "DEEP_ANALYSIS",
  "confidence": 0.90,
  "description": "Multi-dimensional analysis across device and country"
}

IMPORTANT: Generic terms vs Specific metrics
- Generic: "traffic", "visitors", "visits", "users", "data" → metrics: null
- Specific: "sessions", "activeUsers", "pageviews", "totalUsers" → extract into metrics array
- Generic dimension terms: "by source" → extract as "sessionSource", "by device" → "deviceCategory"

Now classify this query:"""

    agent = Agent(
        name="intent-classifier",
        model=OpenRouter(
            id=model_id,
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY")
        ),
        system_message=system_message,
        markdown=False  # Return plain text (JSON)
    )

    logger.info(f"Intent Agent created with model: {model_id}")
    return agent


def classify_intent(message: str) -> Dict[str, Any]:
    """
    Classify user intent synchronously.

    Args:
        message: User's natural language query

    Returns:
        Dict with keys: type (INJECTION|OUTPUT), confidence (0.0-1.0)

    Example:
        >>> result = classify_intent("Upload this CSV")
        >>> print(result['type'])
        'INJECTION'
    """
    agent = create_intent_agent()

    try:
        response = agent.run(message)

        # Extract JSON from response
        response_text = response.content if hasattr(response, 'content') else str(response)

        # Strip markdown code blocks if present
        if response_text.startswith('```'):
            # Remove ```json and ``` markers
            response_text = response_text.strip('`').replace('json\n', '').strip()

        # Parse JSON
        result = json.loads(response_text)

        # Validate response
        if 'type' not in result or result['type'] not in ['INJECTION', 'OUTPUT', 'MCP_QUERY']:
            logger.error(f"Invalid intent type: {result.get('type')}")
            # Default to OUTPUT if unclear
            return {"type": "OUTPUT", "confidence": 0.5}

        if 'confidence' not in result:
            result['confidence'] = 0.8  # Default confidence

        logger.info(f"Classified intent: {result['type']} (confidence: {result['confidence']})")
        return result

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse intent response as JSON: {e}")
        logger.error(f"Response was: {response_text}")
        # Default to OUTPUT on parse error
        return {"type": "OUTPUT", "confidence": 0.5}

    except Exception as e:
        logger.error(f"Intent classification error: {e}")
        # Default to OUTPUT on error
        return {"type": "OUTPUT", "confidence": 0.5}


async def classify_intent_async(message: str) -> Dict[str, Any]:
    """
    Classify user intent asynchronously.

    Args:
        message: User's natural language query

    Returns:
        Dict with keys: type (INJECTION|OUTPUT), confidence (0.0-1.0)

    Example:
        >>> result = await classify_intent_async("Show all customers")
        >>> print(result['type'])
        'OUTPUT'
    """
    agent = create_intent_agent()

    try:
        response = await agent.arun(message)

        # Extract JSON from response
        response_text = response.content if hasattr(response, 'content') else str(response)

        # Strip markdown code blocks if present
        if response_text.startswith('```'):
            # Remove ```json and ``` markers
            response_text = response_text.strip('`').replace('json\n', '').strip()

        # Parse JSON
        result = json.loads(response_text)

        # Validate response
        if 'type' not in result or result['type'] not in ['INJECTION', 'OUTPUT', 'MCP_QUERY']:
            logger.error(f"Invalid intent type: {result.get('type')}")
            return {"type": "OUTPUT", "confidence": 0.5}

        if 'confidence' not in result:
            result['confidence'] = 0.8

        logger.info(f"Classified intent: {result['type']} (confidence: {result['confidence']})")
        return result

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse intent response as JSON: {e}")
        return {"type": "OUTPUT", "confidence": 0.5}

    except Exception as e:
        logger.error(f"Intent classification error: {e}")
        return {"type": "OUTPUT", "confidence": 0.5}


# Quick test function
if __name__ == "__main__":
    """Test the intent agent"""
    print("\n" + "="*80)
    print("TESTING INTENT AGENT")
    print("="*80)

    test_cases = [
        # INJECTION tests
        ("Upload this CSV file", "INJECTION"),
        ("Load marketing data", "INJECTION"),
        ("Import customer records from Excel", "INJECTION"),
        ("I have a data file to add", "INJECTION"),

        # OUTPUT tests
        ("Show me all customers", "OUTPUT"),
        ("Get orders from last month", "OUTPUT"),
        ("How many users signed up?", "OUTPUT"),
        ("List products by category", "OUTPUT"),

        # MCP_QUERY tests (Gmail)
        ("Show me my emails", "MCP_QUERY"),
        ("What are my unread emails?", "MCP_QUERY"),
        ("Slack messages from yesterday", "MCP_QUERY"),
        ("List my HubSpot contacts", "MCP_QUERY"),
        ("How many emails did I get last week?", "MCP_QUERY"),
        ("Show Gmail inbox", "MCP_QUERY"),

        # MCP_QUERY tests (Google Analytics)
        ("Show my Google Analytics traffic", "MCP_QUERY"),
        ("How many users visited my site last month?", "MCP_QUERY"),
        ("GA4 sessions by device category", "MCP_QUERY"),
        ("What are my top traffic sources in Google Analytics?", "MCP_QUERY"),
        ("Show me analytics for 10x.in", "MCP_QUERY"),
    ]

    correct = 0
    total = len(test_cases)

    for message, expected_type in test_cases:
        result = classify_intent(message)
        actual_type = result['type']
        confidence = result['confidence']

        match = "[OK]" if actual_type == expected_type else "[FAIL]"
        if actual_type == expected_type:
            correct += 1

        print(f"\n{match} Query: {message}")
        print(f"  Expected: {expected_type}")
        print(f"  Got: {actual_type} (confidence: {confidence:.2f})")

    print("\n" + "="*80)
    print(f"ACCURACY: {correct}/{total} ({100*correct/total:.1f}%)")
    print("="*80 + "\n")
