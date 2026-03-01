# Google Analytics Integration with Multi-Agent Architecture

**Date**: 2026-02-11
**Property ID**: 21729668 (10x.in)

---

## 🎯 **Integration Strategy**

### Use Google Analytics Data API + ComposeIO Auth + Existing Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│              ComposeIO Authentication (OAuth)                    │
│          Connected: deepak.c@openanalyst.com                     │
│          Provider: google_analytics                              │
└─────────────────────────────────────────────────────────────────┘
                              ↓
                    Get OAuth Token or Proxy
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│         Google Analytics Data API v1beta (Direct HTTP)          │
│   POST https://analyticsdata.googleapis.com/v1beta/             │
│        properties/{property_id}:runReport                       │
└─────────────────────────────────────────────────────────────────┘
                              ↓
         Data flows into Multi-Agent Architecture
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                 INJECTION Query Flow                             │
│  (NEW_SQL_AGENT_ARCHITECTURE.md - Example 4)                   │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│ User: "Load GA data for last 30 days"                          │
│   ↓                                                             │
│ Intent Agent → query_type = "INJECTION"                        │
│   ↓                                                             │
│ Schema Agent:                                                   │
│   1. Fetch GA data via Data API                                │
│   2. Infer schema (date, sessions, users, etc.)                │
│   3. Create table: ga_analytics_{session_id}                   │
│   4. Load data into Doltgres                                   │
│   5. Create indexes                                            │
│   ↓                                                             │
│ RAG Mapping: Register schema in KB                             │
│   ↓                                                             │
│ Judge Agent: Evaluate data quality                             │
│   ↓                                                             │
│ Output: "Loaded 30 days of GA data, ready for queries"        │
│                                                                  │
│ THEN User can query: "Show traffic by country"                │
│   ↓                                                             │
│ Intent Agent → query_type = "OUTPUT"                           │
│   ↓                                                             │
│ SQL Agent generates: SELECT country, SUM(sessions) ...         │
│   ↓                                                             │
│ Judge Agent evaluates → Returns results                        │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🔑 **Authentication Approach**

### Option 1: Get OAuth Token from ComposeIO (Preferred)

```python
# tools/ga_composeio_data_api.py

class GADataAPIWithComposeIO:
    """
    Google Analytics Data API integration using ComposeIO OAuth.

    Uses ComposeIO's google_analytics connection (deepak.c@openanalyst.com)
    to get OAuth token, then makes direct HTTP calls to GA Data API.
    """

    def __init__(self, access_token: str, property_id: str = "21729668"):
        self.access_token = access_token  # ComposeIO access token
        self.property_id = property_id
        self.mcp_url = "https://api.openanalyst.com/integrations"
        self._google_oauth_token = None

    def _get_google_oauth_token(self) -> str:
        """
        Get Google OAuth token from ComposeIO's google_analytics connection.

        Two approaches:
        1. If ComposeIO has /token endpoint: Get raw OAuth token
        2. If not: Use ComposeIO proxy to make API calls
        """

        # Approach 1: Try to get raw OAuth token
        try:
            response = requests.get(
                f"{self.mcp_url}/google_analytics/oauth_token",
                headers={"Authorization": f"Bearer {self.access_token}"}
            )
            if response.status_code == 200:
                data = response.json()
                return data.get("access_token")
        except:
            pass

        # Approach 2: Use ComposeIO proxy (fallback)
        return None  # Will use proxy approach

    def run_report(
        self,
        metrics: List[str],
        dimensions: List[str],
        start_date: str = "7daysAgo",
        end_date: str = "today"
    ) -> Dict[str, Any]:
        """
        Fetch GA4 report using Data API.

        Based on ga4.md documentation:
        POST https://analyticsdata.googleapis.com/v1beta/properties/{property_id}:runReport
        """

        # Build Data API payload (from ga4.md)
        payload = {
            "dateRanges": [{"startDate": start_date, "endDate": end_date}],
            "dimensions": [{"name": dim} for dim in dimensions],
            "metrics": [{"name": metric} for metric in metrics],
            "limit": 10000
        }

        # Get OAuth token
        google_token = self._get_google_oauth_token()

        if google_token:
            # Make direct HTTP call to GA Data API
            return self._call_ga_data_api_directly(payload, google_token)
        else:
            # Use ComposeIO proxy
            return self._call_via_composeio_proxy(payload)

    def _call_ga_data_api_directly(self, payload: Dict, google_token: str) -> Dict:
        """
        Make direct HTTP call to GA Data API using OAuth token.
        """
        url = f"https://analyticsdata.googleapis.com/v1beta/properties/{self.property_id}:runReport"

        headers = {
            "Authorization": f"Bearer {google_token}",
            "Content-Type": "application/json"
        }

        response = requests.post(url, json=payload, headers=headers, timeout=30)

        if response.status_code == 200:
            return self._parse_ga_response(response.json())
        else:
            raise Exception(f"GA Data API error: {response.text}")

    def _call_via_composeio_proxy(self, payload: Dict) -> Dict:
        """
        Ask ComposeIO to proxy the GA Data API call.

        ComposeIO uses user's google_analytics OAuth connection
        to make the API call on our behalf.
        """

        # Create a custom action request for ComposeIO
        composeio_request = {
            "provider": "google_analytics",
            "action": "CUSTOM_HTTP_REQUEST",
            "params": {
                "url": f"https://analyticsdata.googleapis.com/v1beta/properties/{self.property_id}:runReport",
                "method": "POST",
                "body": payload
            }
        }

        response = requests.post(
            f"{self.mcp_url}/api/tools/execute",
            headers={"Authorization": f"Bearer {self.access_token}"},
            json=composeio_request,
            timeout=30
        )

        if response.status_code == 200:
            result = response.json()
            return self._parse_ga_response(result)
        else:
            raise Exception(f"ComposeIO proxy error: {response.text}")

    def _parse_ga_response(self, response: Dict) -> Dict:
        """
        Parse GA Data API response into flat format.

        GA Response:
        {
          "dimensionHeaders": [{"name": "date"}],
          "metricHeaders": [{"name": "sessions"}],
          "rows": [
            {
              "dimensionValues": [{"value": "20240204"}],
              "metricValues": [{"value": "1234"}]
            }
          ]
        }

        Converts to:
        [
          {"date": "20240204", "sessions": 1234}
        ]
        """

        dimension_headers = [h["name"] for h in response.get("dimensionHeaders", [])]
        metric_headers = [h["name"] for h in response.get("metricHeaders", [])]

        rows = []
        for row in response.get("rows", []):
            flat_row = {}

            # Dimensions
            for i, dim_value in enumerate(row.get("dimensionValues", [])):
                if i < len(dimension_headers):
                    flat_row[dimension_headers[i]] = dim_value.get("value", "")

            # Metrics
            for i, metric_value in enumerate(row.get("metricValues", [])):
                if i < len(metric_headers):
                    value = metric_value.get("value", "0")
                    try:
                        flat_row[metric_headers[i]] = float(value) if "." in value else int(value)
                    except:
                        flat_row[metric_headers[i]] = value

            rows.append(flat_row)

        return {
            "status": "success",
            "property_id": self.property_id,
            "data": rows,
            "row_count": len(rows)
        }
```

---

## 📊 **Schema Agent Integration (INJECTION Query)**

### How GA Data Flows into Doltgres

```python
# agents/new_sql/ga_schema_agent.py

class GASchemaAgent:
    """
    Schema Agent specialized for Google Analytics data injection.

    Follows NEW_SQL_AGENT_ARCHITECTURE.md Example 4: INJECTION Query Flow
    """

    def __init__(self, access_token: str):
        self.ga_api = GADataAPIWithComposeIO(access_token)
        self.db_engine = create_engine(settings.DB_URL)

    async def handle_injection(self, intent_output: Dict) -> Dict:
        """
        Handle INJECTION query for GA data.

        Steps (from NEW_SQL_AGENT_ARCHITECTURE.md):
        1. File Analysis (GA Data API)
        2. Schema Inference
        3. Schema Generation
        4. Schema Creation
        5. Data Loading
        6. Post-Load Validation
        7. Dolt Commit
        8. Update Semantic Model
        """

        # Extract parameters from intent
        start_date = intent_output["entities"].get("start_date", "30daysAgo")
        end_date = intent_output["entities"].get("end_date", "today")

        logger.info(f"[GA Schema Agent] Fetching GA data: {start_date} to {end_date}")

        # STEP 1: Fetch GA data via Data API
        ga_data = self.ga_api.run_report(
            metrics=["sessions", "activeUsers", "screenPageViews"],
            dimensions=["date", "sessionSource", "sessionMedium", "deviceCategory", "country"],
            start_date=start_date,
            end_date=end_date
        )

        if ga_data["status"] != "success":
            raise Exception(f"Failed to fetch GA data: {ga_data}")

        logger.info(f"[GA Schema Agent] Fetched {ga_data['row_count']} rows")

        # STEP 2: Schema Inference
        schema_name = f"ga_analytics_{intent_output['session_id']}"
        table_name = "traffic_data"

        # Infer schema from GA data
        columns = self._infer_schema(ga_data["data"])

        # STEP 3: Generate DDL
        ddl = self._generate_ddl(schema_name, table_name, columns)

        # STEP 4: Create schema and table
        with self.db_engine.begin() as conn:
            conn.execute(f"CREATE SCHEMA IF NOT EXISTS {schema_name};")
            conn.execute(ddl)

        logger.info(f"[GA Schema Agent] Created schema: {schema_name}.{table_name}")

        # STEP 5: Load data
        df = pd.DataFrame(ga_data["data"])
        df.to_sql(
            table_name,
            self.db_engine,
            schema=schema_name,
            if_exists="append",
            index=False
        )

        # STEP 6: Create indexes
        self._create_indexes(schema_name, table_name, columns)

        # STEP 7: Dolt commit
        with self.db_engine.begin() as conn:
            conn.execute(f"""
                CALL dolt_commit('-am', 'Loaded GA data: {ga_data['row_count']} rows from {start_date} to {end_date}');
            """)

        # STEP 8: Return result
        return {
            "status": "success",
            "schema_name": schema_name,
            "table_name": table_name,
            "rows_loaded": ga_data["row_count"],
            "columns": columns,
            "ddl": ddl,
            "date_range": f"{start_date} to {end_date}"
        }

    def _infer_schema(self, data: List[Dict]) -> List[Dict]:
        """
        Infer PostgreSQL schema from GA data.

        GA Data Types:
        - date: DATE or VARCHAR (format: YYYYMMDD)
        - sessionSource: VARCHAR
        - sessionMedium: VARCHAR
        - deviceCategory: VARCHAR (mobile, desktop, tablet)
        - country: VARCHAR
        - sessions: INTEGER
        - activeUsers: INTEGER
        - screenPageViews: INTEGER
        """

        sample = data[0] if data else {}

        columns = []
        for key, value in sample.items():
            if key == "date":
                col_type = "DATE"
            elif isinstance(value, int):
                col_type = "INTEGER"
            elif isinstance(value, float):
                col_type = "DECIMAL(10,2)"
            else:
                col_type = "VARCHAR(255)"

            columns.append({
                "name": key,
                "type": col_type,
                "nullable": False
            })

        return columns

    def _generate_ddl(self, schema: str, table: str, columns: List[Dict]) -> str:
        """Generate CREATE TABLE statement."""

        col_defs = []
        for col in columns:
            nullable = "NULL" if col["nullable"] else "NOT NULL"
            col_defs.append(f"  {col['name']} {col['type']} {nullable}")

        ddl = f"""
        CREATE TABLE IF NOT EXISTS {schema}.{table} (
          id SERIAL PRIMARY KEY,
          {',\n          '.join(col_defs)},
          loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """

        return ddl

    def _create_indexes(self, schema: str, table: str, columns: List[Dict]):
        """Create indexes for commonly queried columns."""

        indexed_cols = ["date", "sessionSource", "country", "deviceCategory"]

        with self.db_engine.begin() as conn:
            for col in columns:
                if col["name"] in indexed_cols:
                    idx_name = f"idx_{col['name']}"
                    conn.execute(f"""
                        CREATE INDEX IF NOT EXISTS {idx_name}
                        ON {schema}.{table}({col['name']});
                    """)
```

---

## 🔄 **Complete Flow Example**

### User Query: "Load GA data for last 30 days"

```
STEP 1: User Query
  Input: "Load GA data for last 30 days"

STEP 2: Intent Agent
  Analysis: "User wants to inject GA data"
  Query Type: INJECTION
  Output: {
    "intent": "ga_data_injection",
    "query_type": "INJECTION",
    "entities": {
      "data_source": "google_analytics",
      "start_date": "30daysAgo",
      "end_date": "today"
    },
    "confidence": 0.98
  }

STEP 3A: Route to Schema Agent

STEP 3B: GA Schema Agent Execution
  1. Fetch GA data via Data API (using ComposeIO OAuth)
     - Calls: https://analyticsdata.googleapis.com/.../properties/21729668:runReport
     - Metrics: sessions, activeUsers, screenPageViews
     - Dimensions: date, sessionSource, sessionMedium, deviceCategory, country
     - Result: 900 rows (30 days × 30 sources)

  2. Infer schema
     - date: DATE
     - sessionSource: VARCHAR(255)
     - sessionMedium: VARCHAR(255)
     - deviceCategory: VARCHAR(50)
     - country: VARCHAR(100)
     - sessions: INTEGER
     - activeUsers: INTEGER
     - screenPageViews: INTEGER

  3. Generate DDL
     - CREATE SCHEMA ga_analytics_session123
     - CREATE TABLE traffic_data (...)

  4. Load data into Doltgres
     - INSERT 900 rows

  5. Create indexes
     - idx_date, idx_sessionSource, idx_country

  6. Dolt commit
     - Commit: "Loaded GA data: 900 rows from 30daysAgo to today"

STEP 3C: RAG Mapping (AFTER Schema Agent)
  - Register ga_analytics_session123 schema
  - Add to available_schemas list
  - Save to RAG KB: "GA traffic data available"

STEP 4: Judge Agent
  Criteria:
    ✓ Data fetched successfully (900 rows)
    ✓ Schema created correctly
    ✓ Indexes created
    ✓ Dolt commit successful
  Confidence: 9.5/10

STEP 5: Output
  "✓ Successfully loaded 30 days of GA data!

  Summary:
  - Schema: ga_analytics_session123
  - Table: traffic_data
  - Rows: 900
  - Date range: 2026-01-12 to 2026-02-11

  You can now query this data:
  'Show me traffic by country'
  'What's the trend in sessions?'
  'Compare desktop vs mobile traffic'"
```

---

### Then User Queries: "Show traffic by country"

```
STEP 1: User Query
  Input: "Show traffic by country"

STEP 2: Intent Agent
  Analysis: "User wants to query GA data"
  Query Type: OUTPUT
  Output: {
    "intent": "aggregate_traffic_by_country",
    "query_type": "OUTPUT",
    "confidence": 0.95
  }

STEP 3: RAG Mapping
  - Search RAG: "traffic by country"
  - Find schema: ga_analytics_session123.traffic_data

STEP 4A: SQL Agent generates
  SELECT
    country,
    SUM(sessions) as total_sessions,
    SUM(activeUsers) as total_users,
    SUM(screenPageViews) as total_pageviews
  FROM ga_analytics_session123.traffic_data
  GROUP BY country
  ORDER BY total_sessions DESC;

STEP 4B: Judge Agent
  Confidence: 9.0/10

STEP 5: Return results
  | country | total_sessions | total_users | total_pageviews |
  |---------|---------------|-------------|-----------------|
  | India   | 12,450        | 8,230       | 45,678          |
  | US      | 8,900         | 5,123       | 32,456          |
  | UK      | 3,456         | 2,345       | 12,345          |
```

---

## ✅ **Benefits of This Approach**

1. ✅ **Uses ComposeIO auth** - Same email (deepak.c@openanalyst.com), no separate login
2. ✅ **Full Data API access** - All metrics and dimensions from ga4.md
3. ✅ **Follows architecture** - Intent Agent → Schema Agent → RAG → Judge Agent
4. ✅ **Time-series support** - Can fetch historical data, sync incrementally
5. ✅ **Doltgres integration** - Data versioned with Dolt commits
6. ✅ **RAG learning** - System learns from GA queries
7. ✅ **Schema Agent handles INJECTION** - Follows Example 4 from architecture doc

---

## 📋 **Implementation Tasks**

### 1. Create GA Data API Wrapper
```bash
# Create tools/ga_composeio_data_api.py
- Implement GADataAPIWithComposeIO class
- Try to get OAuth token from ComposeIO
- Fallback to proxy approach if needed
- Parse GA Data API responses
```

### 2. Create GA Schema Agent
```bash
# Create agents/new_sql/ga_schema_agent.py
- Implement GASchemaAgent class
- Handle INJECTION queries for GA data
- Integrate with existing Schema Agent pattern
- Follow 8-step injection flow from architecture
```

### 3. Update Intent Agent
```bash
# Update agents/sql/intent_agent.py
- Add GA-specific intent patterns
- Recognize "load GA data" as INJECTION
- Recognize "show GA data" as OUTPUT
```

### 4. Test Integration
```bash
# Test the complete flow
python test_ga_injection_flow.py
- Test INJECTION: "Load GA data for last 30 days"
- Test OUTPUT: "Show traffic by country"
- Verify Doltgres tables created
- Verify RAG registration
```

---

## 🎯 **Next Steps**

1. **Check ComposeIO OAuth token endpoint**
   - Try: `GET /integrations/google_analytics/oauth_token`
   - If exists: Use direct GA Data API calls
   - If not: Implement proxy approach

2. **Implement GA Data API wrapper** (1-2 hours)
   - Use ga4.md as reference for API calls
   - Test with property 21729668

3. **Create GA Schema Agent** (2-3 hours)
   - Follow INJECTION flow from architecture
   - Test with 30-day data fetch

4. **Integrate with orchestrator** (1 hour)
   - Route GA INJECTION queries to GA Schema Agent
   - Ensure RAG mapping works

**Timeline**: 4-6 hours for complete integration

**Result**: GA analytics data loaded into Doltgres, queryable with natural language, following the multi-agent architecture!