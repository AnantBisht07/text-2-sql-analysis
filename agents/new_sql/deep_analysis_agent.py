"""
Deep Analysis Agent - Multi-dimensional Insights Generator (Hybrid Approach + Meta-Analysis)

Automatically generates comprehensive insights using THREE-PHASE approach:

PHASE 1: Template Queries (50+ queries)
- Programmatically generated using Python f-strings
- Systematic coverage of all dimension x metric combinations
- Single-dimension, cross-dimensional, time-series, distribution analysis
- Fast, guaranteed correct, no validation needed

PHASE 2: Creative Custom Queries (10 queries)
- LLM-generated based on Phase 1 results
- Identifies patterns, anomalies, correlations, trends
- Uses advanced SQL (window functions, subqueries, CASE statements)
- Validated by Judge Agent before execution

PHASE 3: Meta-Analysis + Insights Synthesis
- Strategic analysis of query patterns (what queries revealed)
- Data quality assessment (strengths, weaknesses, critical findings)
- Strategic insights (what's working, what needs attention)
- Action plan (immediate actions + strategic opportunities)
- 200+ detailed insights with exact numbers from data

Architecture:
1. Mode Detection: Keywords + Heuristics + User Override
2. Template Query Generation: Multi-dimensional SQL patterns
3. Custom Query Generation: LLM analyzes template results → creative queries
4. Query Validation: Judge Agent scores custom queries (threshold: 7/10)
5. Query Execution: Parallel execution of all validated queries (60+ total)
6. Meta-Analysis: Strategic assessment of data quality + patterns
7. Insights Synthesis: Data-driven LLM narrative generation with action plan
8. Dynamic Adaptation: Scales based on user request + data capacity

Output: Comprehensive report with meta-analysis → insights → recommendations

Integration: Called from orchestrator after data loading (GA, Gmail, etc.)
"""

import os
import re
import json
import asyncio
from typing import Dict, Any, List, Optional, Tuple
from agno.models.openrouter import OpenRouter
from agno.utils.log import logger
from db.url import get_db_url
import psycopg
from agents.new_sql.judge_agent import evaluate_query


# ============================================================================
# Mode Detection Configuration
# ============================================================================

DEEP_ANALYSIS_KEYWORDS = {
    # Explicit requests
    'insight', 'insights', 'analyze', 'analysis', 'deep dive',
    'comprehensive', 'detailed', 'breakdown', 'report', 'summary', 'overview',

    # Exploratory language
    'explore', 'investigate', 'understand', 'explain',
    'trends', 'pattern', 'patterns', 'what happened', 'why',

    # Comparison/multi-dimensional
    'compare', 'vs', 'versus', 'across', 'by dimension',
    'segment', 'cohort', 'distribution', 'performance'
}


# ============================================================================
# Mode Detection Functions
# ============================================================================

def extract_numbers_from_query(query: str) -> List[int]:
    """Extract all numbers from query."""
    return [int(n) for n in re.findall(r'\d+', query)]


def count_dimensions_requested(query: str) -> int:
    """Count how many dimensions are explicitly requested."""
    query_lower = query.lower()
    dimension_phrases = [
        'by date', 'by country', 'by device', 'by source',
        'by medium', 'by browser', 'by city', 'by campaign',
        'over time', 'per country', 'per device'
    ]
    return sum(1 for phrase in dimension_phrases if phrase in query_lower)


def has_exploratory_language(query: str) -> bool:
    """Check if query has exploratory question words."""
    query_lower = query.lower()
    exploratory_words = ['why', 'how', 'what happened', 'trends', 'explain', 'understand']
    return any(word in query_lower for word in exploratory_words)


def should_use_deep_analysis_heuristics(query: str) -> bool:
    """
    Heuristics-based detection for deep analysis need.

    Rules:
    1. High number requested (≥50)
    2. Multiple dimensions (≥2)
    3. Exploratory questions
    4. Long complex queries (>100 chars with multiple parts)
    """
    query_lower = query.lower()

    # Rule 1: Explicit number ≥ 50
    numbers = extract_numbers_from_query(query)
    if any(n >= 50 for n in numbers):
        logger.info(f"[Deep Analysis] Heuristic match: Number ≥50 found ({max(numbers)})")
        return True

    # Rule 2: Multiple dimensions requested
    dimension_count = count_dimensions_requested(query)
    if dimension_count >= 2:
        logger.info(f"[Deep Analysis] Heuristic match: Multiple dimensions ({dimension_count})")
        return True

    # Rule 3: Exploratory language
    if has_exploratory_language(query):
        logger.info("[Deep Analysis] Heuristic match: Exploratory language detected")
        return True

    # Rule 4: Long complex query
    if len(query) > 100 and any(word in query_lower for word in ['and', 'also', 'additionally']):
        logger.info("[Deep Analysis] Heuristic match: Long complex query")
        return True

    return False


def determine_analysis_mode(
    query: str,
    explicit_mode: Optional[str] = None
) -> str:
    """
    Determine whether to use NORMAL or DEEP_ANALYSIS mode.

    Hybrid Approach:
    Priority 1: User explicit override (mode parameter)
    Priority 2: Explicit prefix "deep:"
    Priority 3: Keyword detection (fast path)
    Priority 4: Heuristics (pattern matching)
    Priority 5: Default to NORMAL

    Args:
        query: User's natural language query
        explicit_mode: Optional mode override from request

    Returns:
        "DEEP_ANALYSIS" or "NORMAL"
    """

    # Priority 1: User override
    if explicit_mode:
        mode = explicit_mode.upper()
        logger.info(f"[Deep Analysis] Mode override by user: {mode}")
        return mode

    # Priority 2: Explicit prefix
    if query.lower().startswith('deep:'):
        logger.info("[Deep Analysis] Mode triggered by 'deep:' prefix")
        return "DEEP_ANALYSIS"

    # Priority 3: Keyword detection (fast path)
    query_lower = query.lower()
    matched_keywords = [kw for kw in DEEP_ANALYSIS_KEYWORDS if kw in query_lower]
    if matched_keywords:
        logger.info(f"[Deep Analysis] Mode triggered by keywords: {matched_keywords[:3]}")
        return "DEEP_ANALYSIS"

    # Priority 4: Heuristics
    if should_use_deep_analysis_heuristics(query):
        return "DEEP_ANALYSIS"

    # Priority 5: Default
    logger.info("[Deep Analysis] Using NORMAL mode (no triggers matched)")
    return "NORMAL"


# ============================================================================
# Dynamic Insights Target Calculation
# ============================================================================

def extract_insights_target_from_query(query: str) -> Optional[int]:
    """
    Extract explicit insights/trends/metrics count from user query.

    Examples:
    - "Give me 200 insights" → 200
    - "Show me 50 trends" → 50
    - "Analyze with 100 data points" → 100
    - "Quick analysis" → None (will use auto-calculation)
    """
    query_lower = query.lower()

    # Pattern: "{number} insights/trends/metrics/datapoints"
    patterns = [
        r'(\d+)\s+insights',
        r'(\d+)\s+trends',
        r'(\d+)\s+metrics',
        r'(\d+)\s+data\s*points',
        r'(\d+)\s+findings',
    ]

    for pattern in patterns:
        match = re.search(pattern, query_lower)
        if match:
            target = int(match.group(1))
            if target >= 10:  # Minimum threshold
                logger.info(f"[Deep Analysis] Extracted insights target from query: {target}")
                return target

    return None


def calculate_data_capacity(dimensional_results: List[Dict]) -> int:
    """
    Calculate how many insights can be generated from dimensional results.

    Formula:
    - Total data points = sum of all rows across all dimensions
    - Insights per data point = 2-3 (conservative)
    - Capacity = total_data_points * insights_per_point
    """
    total_data_points = sum(
        len(result.get('data', []))
        for result in dimensional_results
    )

    # Conservative: 2 insights per data point
    # (e.g., "Country X has Y sessions" + "Country X shows Z% engagement")
    insights_per_point = 2

    capacity = total_data_points * insights_per_point

    logger.info(f"[Deep Analysis] Data capacity: {total_data_points} points → {capacity} potential insights")
    return capacity


def determine_insights_target(
    user_query: str,
    dimensional_results: List[Dict]
) -> int:
    """
    Dynamically determine how many insights to generate.

    Priority:
    1. Explicit user request (extract number from query)
    2. Data-driven capacity (calculate from dimensional results)
    3. Default heuristic (based on query complexity)

    Returns:
        Target insights count (clamped to 30-500 range)
    """

    # Priority 1: Explicit user request
    explicit_target = extract_insights_target_from_query(user_query)
    if explicit_target:
        # Validate against data capacity
        capacity = calculate_data_capacity(dimensional_results)
        if explicit_target > capacity * 1.5:
            logger.warning(
                f"[Deep Analysis] User requested {explicit_target} insights "
                f"but data only supports ~{capacity}. Capping to {capacity}."
            )
            return min(explicit_target, capacity)
        return explicit_target

    # Priority 2: Data-driven capacity
    capacity = calculate_data_capacity(dimensional_results)

    # Priority 3: Query complexity heuristics
    query_lower = user_query.lower()

    if any(word in query_lower for word in ['comprehensive', 'detailed', 'thorough', 'complete']):
        # Use 80% of capacity for comprehensive analysis
        target = int(capacity * 0.8)
    elif any(word in query_lower for word in ['quick', 'brief', 'summary', 'overview']):
        # Use 25% of capacity for quick analysis
        target = int(capacity * 0.25)
    else:
        # Default: Use 50% of capacity
        target = int(capacity * 0.5)

    # Clamp to reasonable range: min 30, max 500
    target = max(30, min(500, target))

    logger.info(f"[Deep Analysis] Determined insights target: {target}")
    return target


def distribute_insights_across_dimensions(
    target: int,
    dimensions: List[str],
    dimensional_results: List[Dict]
) -> Dict[str, int]:
    """
    Intelligently distribute insights target across dimensions based on data density.

    Strategy:
    - Dimensions with more data get more insights
    - Ensure minimum per dimension (at least 5)
    - Proportional allocation based on row counts

    Returns:
        Dict mapping dimension name to insights count
    """

    # Calculate data points per dimension
    dimension_data_counts = {}
    for result in dimensional_results:
        dim = result['dimension']
        row_count = len(result.get('data', []))
        dimension_data_counts[dim] = row_count

    total_data_points = sum(dimension_data_counts.values())

    if total_data_points == 0:
        # Fallback: equal distribution
        per_dimension = target // len(dimensions)
        return {dim: per_dimension for dim in dimensions}

    # Proportional allocation
    allocation = {}
    remaining = target

    for dim, count in dimension_data_counts.items():
        proportion = count / total_data_points
        allocated = int(target * proportion)
        allocated = max(5, allocated)  # Minimum 5 per dimension
        allocation[dim] = allocated
        remaining -= allocated

    # Distribute remaining insights to top dimensions
    if remaining > 0:
        sorted_dims = sorted(
            dimension_data_counts.items(),
            key=lambda x: x[1],
            reverse=True
        )
        for dim, _ in sorted_dims[:remaining]:
            allocation[dim] = allocation.get(dim, 0) + 1

    return allocation


# ============================================================================
# Deep Analysis Agent Class
# ============================================================================

class DeepAnalysisAgent:
    """
    Agent that performs multi-dimensional analysis on data using Hybrid Approach + Meta-Analysis.

    Workflow:
    1. Detect dimensions from schema
    2. Generate template SQL queries (50+)
    3. Execute template queries in parallel
    4. PHASE 2: Generate custom creative queries based on template results
    5. Validate custom queries with Judge Agent (score >= 7)
    6. Execute validated custom queries
    7. Combine template + custom results (60+ total queries)
    8. DYNAMICALLY determine insights target (based on data capacity)
    9. PHASE 3: Meta-Analysis + Insights Synthesis:
       - Analyze query patterns and data quality
       - Identify strategic insights (what's working/needs attention)
       - Generate action plan (immediate + strategic)
       - Synthesize 200+ detailed insights with exact numbers
    10. Return comprehensive report with meta-analysis → insights → recommendations

    Creativity Score: 10/10 (Strategic advisor, not just data reporter)
    """

    def __init__(self):
        """Initialize Deep Analysis Agent with LLM model."""
        self.model = OpenRouter(
            id="deepseek/deepseek-chat",  # Fast and cost-effective
            base_url="https://openrouter.ai/api/v1"
        )
        logger.info("[Deep Analysis Agent] Initialized with deepseek/deepseek-chat")

    async def generate_comprehensive_insights(
        self,
        table_name: str,
        user_query: str,
        schema_metadata: Dict[str, Any],
        db_url: str,
        initial_results: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate comprehensive multi-dimensional insights.

        Args:
            table_name: Name of the table with loaded data
            user_query: Original user query
            schema_metadata: Schema information (columns, types, PKs)
            db_url: Database connection URL
            initial_results: Optional initial query results

        Returns:
            Dict with insights, queries_run, dimensions_analyzed
        """

        logger.info("[Deep Analysis] Starting comprehensive analysis...")
        logger.info(f"[Deep Analysis] Table: {table_name}")
        logger.info(f"[Deep Analysis] Query: {user_query[:100]}...")

        # Step 1: Extract dimensions from schema
        dimensions = self._extract_dimensions(schema_metadata)
        logger.info(f"[Deep Analysis] Identified {len(dimensions)} dimensions: {dimensions}")

        # Step 2: Extract filter from user query
        filter_clause, filter_description = self._extract_filter_from_query(user_query)
        logger.info(f"[Deep Analysis] Filter: {filter_description}")

        # Step 3: Generate dimension-specific queries
        queries = self._generate_dimension_queries(
            table_name=table_name,
            dimensions=dimensions,
            filter_clause=filter_clause,
            schema_metadata=schema_metadata
        )
        logger.info(f"[Deep Analysis] Generated {len(queries)} dimensional queries")

        # Step 4: Execute template queries in parallel
        template_results = await self._execute_queries_parallel(queries, db_url)
        logger.info(f"[Deep Analysis] Executed {len(template_results)} template queries successfully")

        # ====================================================================
        # Step 4.5: PHASE 2 - Generate and execute creative custom queries
        # ====================================================================
        logger.info("[Deep Analysis] PHASE 2: Generating creative custom queries...")

        # Generate 10 custom queries based on template results
        custom_queries = await self._generate_custom_queries(
            template_results=template_results,
            user_query=user_query,
            table_name=table_name,
            schema_metadata=schema_metadata,
            filter_clause=filter_clause,
            target_count=10
        )

        logger.info(f"[Deep Analysis] Generated {len(custom_queries)} custom queries")

        # Validate custom queries with Judge Agent
        validated_queries = []
        if custom_queries:
            logger.info("[Deep Analysis] Validating custom queries with Judge Agent...")

            validation_tasks = [
                self._validate_custom_query(q, user_query, table_name, schema_metadata)
                for q in custom_queries
            ]

            validation_results = await asyncio.gather(*validation_tasks)

            # Filter queries that passed validation (score >= 7)
            for validation in validation_results:
                if validation['passed'] and validation['score'] >= 7:
                    validated_queries.append(validation['query'])
                    logger.info(f"[Deep Analysis] [OK] {validation['query']['description'][:60]} (score: {validation['score']})")
                else:
                    logger.info(f"[Deep Analysis] [SKIP] {validation['query']['description'][:60]} (score: {validation['score']})")

            logger.info(f"[Deep Analysis] {len(validated_queries)}/{len(custom_queries)} custom queries passed validation")

        # Execute validated custom queries
        custom_results = []
        if validated_queries:
            logger.info(f"[Deep Analysis] Executing {len(validated_queries)} validated custom queries...")

            # Convert to format expected by _execute_queries_parallel
            custom_query_dicts = [
                {
                    'dimension': f"custom_{i+1}",
                    'description': q['description'],
                    'sql': q['sql']
                }
                for i, q in enumerate(validated_queries)
            ]

            custom_results = await self._execute_queries_parallel(custom_query_dicts, db_url)
            logger.info(f"[Deep Analysis] Executed {len(custom_results)} custom queries successfully")

        # Combine template + custom results
        all_results = template_results + custom_results
        logger.info(f"[Deep Analysis] Total results: {len(all_results)} (template: {len(template_results)}, custom: {len(custom_results)})")

        # Step 5: DYNAMICALLY determine insights target (using all results)
        insights_target = determine_insights_target(user_query, all_results)
        logger.info(f"[Deep Analysis] Target insights: {insights_target}")

        # Step 6: Distribute across dimensions (using all results)
        insights_distribution = distribute_insights_across_dimensions(
            insights_target, dimensions, all_results
        )
        logger.info(f"[Deep Analysis] Insights distribution: {insights_distribution}")

        # Step 7: Synthesize insights using LLM with dynamic prompt (using all results)
        insights_report = await self._synthesize_insights_with_llm(
            user_query=user_query,
            dimensional_results=all_results,
            filter_description=filter_description,
            schema_metadata=schema_metadata,
            insights_target=insights_target,
            insights_distribution=insights_distribution
        )

        logger.info("[Deep Analysis] Analysis complete!")
        logger.info(f"[Deep Analysis] Summary: {len(template_results)} template + {len(custom_results)} custom = {len(all_results)} total queries")

        return {
            "insights": insights_report,
            "queries_run": len(queries) + len(custom_results),
            "template_queries": len(queries),
            "custom_queries": len(custom_results),
            "dimensions_analyzed": dimensions,
            "insights_generated": insights_target,
            "deep_analysis_triggered": True,
            "filter_applied": filter_description
        }

    def _extract_dimensions(self, schema_metadata: Dict) -> List[str]:
        """
        Extract dimensional columns from schema.

        Looks for columns matching dimension patterns:
        - Temporal: date, time, timestamp, day, month, year
        - Geographic: country, city, region, location
        - Categorical: device, browser, source, medium, campaign, category, type
        """
        dimension_patterns = [
            'date', 'time', 'timestamp', 'day', 'month', 'year',
            'country', 'city', 'region', 'location',
            'device', 'browser', 'source', 'medium', 'campaign',
            'category', 'type', 'status', 'channel'
        ]

        columns = schema_metadata.get('columns', [])
        dimensions = []

        for col in columns:
            col_name_lower = col['name'].lower()
            # Check if column name contains any dimension pattern
            if any(pattern in col_name_lower for pattern in dimension_patterns):
                dimensions.append(col['name'])

        return dimensions

    def _extract_filter_from_query(self, user_query: str) -> Tuple[str, str]:
        """
        Extract filter condition from user query using simple pattern matching.

        Returns:
            (SQL WHERE clause, Human-readable description)
        """
        query_lower = user_query.lower()

        # Pattern 1: "about X" or "for X"
        about_match = re.search(r'(?:about|for|from)\s+([a-zA-Z0-9\.\-_]+)', query_lower)
        if about_match:
            keyword = about_match.group(1)
            # Check common variations
            if '10x' in keyword or '1to10x' in keyword:
                return (
                    "WHERE LOWER(sessionsource) LIKE '%10x%' OR LOWER(sessionsource) LIKE '%1to10x%'",
                    f"Filtered for '{keyword}' traffic sources"
                )

        # No specific filter found
        return ("", "No filter (analyzing all data)")

    def _generate_dimension_queries(
        self,
        table_name: str,
        dimensions: List[str],
        filter_clause: str,
        schema_metadata: Dict
    ) -> List[Dict[str, str]]:
        """
        Generate COMPREHENSIVE SQL queries for deep analysis.

        Query types (50+ queries total):
        1. Single-dimension breakdowns (GROUP BY each dimension)
        2. Cross-dimensional analysis (GROUP BY dim1, dim2)
        3. Time-series trends (daily, weekly, monthly)
        4. Top/Bottom performers comparison
        5. Distribution analysis (percentiles, ranges)
        6. Correlation analysis (how dimensions interact)
        """

        queries = []
        columns = schema_metadata.get('columns', [])

        # Identify metric columns (numeric types)
        metric_columns = [
            col['name'] for col in columns
            if col['type'].lower() in ['integer', 'bigint', 'numeric', 'double precision', 'real']
            and col['name'].lower() not in ['id', 'email_id']  # Exclude ID columns
        ]

        logger.info(f"[Deep Analysis] Identified {len(metric_columns)} metric columns")
        logger.info(f"[Deep Analysis] Identified {len(dimensions)} dimensions")

        # ================================================================
        # PHASE 1: Single-Dimension Analysis (10-15 queries)
        # ================================================================
        for dim in dimensions:
            # Skip if dimension is also a metric (edge case)
            if dim in metric_columns:
                continue

            # Build comprehensive aggregation clause
            agg_selects = []
            for metric in metric_columns[:8]:  # Top 8 metrics
                agg_selects.append(f"    SUM({metric}) as total_{metric}")
                agg_selects.append(f"    AVG({metric}) as avg_{metric}")
                agg_selects.append(f"    MAX({metric}) as max_{metric}")
                agg_selects.append(f"    MIN({metric}) as min_{metric}")

            agg_clause = ",\n".join(agg_selects) if agg_selects else "    COUNT(*) as record_count"

            queries.append({
                "dimension": dim,
                "description": f"Breakdown by {dim} (comprehensive metrics)",
                "sql": f"""
SELECT
    {dim},
    COUNT(*) as record_count,
{agg_clause}
FROM {table_name}
{filter_clause}
GROUP BY {dim}
ORDER BY record_count DESC
LIMIT 50
                """.strip()
            })

        # ================================================================
        # PHASE 2: Cross-Dimensional Analysis (20-30 queries)
        # ================================================================
        logger.info("[Deep Analysis] Generating cross-dimensional queries...")

        # Generate 2-dimension combinations (e.g., country x device)
        for i, dim1 in enumerate(dimensions[:5]):  # Limit to first 5 dimensions
            for dim2 in dimensions[i+1:6]:  # Combine with next dimensions
                if dim1 == dim2 or dim1 in metric_columns or dim2 in metric_columns:
                    continue

                # Build aggregation for cross-dimensional query
                agg_clause = ",\n".join([f"    SUM({m}) as total_{m}" for m in metric_columns[:4]])

                queries.append({
                    "dimension": f"{dim1}_x_{dim2}",
                    "description": f"Cross-analysis: {dim1} x {dim2}",
                    "sql": f"""
SELECT
    {dim1},
    {dim2},
    COUNT(*) as record_count,
{agg_clause}
FROM {table_name}
{filter_clause}
GROUP BY {dim1}, {dim2}
ORDER BY record_count DESC
LIMIT 30
                    """.strip()
                })

        # ================================================================
        # PHASE 3: Time-Series Analysis (5-10 queries)
        # ================================================================
        date_columns = [d for d in dimensions if 'date' in d.lower() or 'time' in d.lower()]
        if date_columns:
            date_col = date_columns[0]
            logger.info(f"[Deep Analysis] Generating time-series queries for {date_col}...")

            # Daily trend
            agg_clause = ",\n".join([f"    SUM({m}) as total_{m}" for m in metric_columns[:6]])
            queries.append({
                "dimension": "time_series_daily",
                "description": f"Daily trend analysis ({date_col})",
                "sql": f"""
SELECT
    {date_col},
    COUNT(*) as daily_records,
{agg_clause}
FROM {table_name}
{filter_clause}
GROUP BY {date_col}
ORDER BY {date_col} DESC
LIMIT 90
                """.strip()
            })

            # Weekly aggregation (if enough data)
            queries.append({
                "dimension": "time_series_weekly",
                "description": f"Weekly trend analysis ({date_col})",
                "sql": f"""
SELECT
    DATE_TRUNC('week', {date_col}::timestamp) as week_start,
    COUNT(*) as weekly_records,
{agg_clause}
FROM {table_name}
{filter_clause}
GROUP BY week_start
ORDER BY week_start DESC
LIMIT 12
                """.strip()
            })

            # Time-series by top dimension (e.g., date x country)
            if len(dimensions) > 1:
                top_dim = [d for d in dimensions if d != date_col][0]
                queries.append({
                    "dimension": f"time_series_x_{top_dim}",
                    "description": f"Time series breakdown by {top_dim}",
                    "sql": f"""
SELECT
    {date_col},
    {top_dim},
    COUNT(*) as record_count,
    SUM({metric_columns[0]}) as total_{metric_columns[0]}
FROM {table_name}
{filter_clause}
GROUP BY {date_col}, {top_dim}
ORDER BY {date_col} DESC, record_count DESC
LIMIT 100
                    """.strip()
                })

        # ================================================================
        # PHASE 4: Top vs Bottom Performers (5 queries)
        # ================================================================
        logger.info("[Deep Analysis] Generating top/bottom performer queries...")

        if metric_columns and dimensions:
            primary_metric = metric_columns[0]
            primary_dim = dimensions[0]

            # Top 10 performers
            queries.append({
                "dimension": f"top_performers_{primary_dim}",
                "description": f"Top 10 {primary_dim} by {primary_metric}",
                "sql": f"""
SELECT
    {primary_dim},
    COUNT(*) as record_count,
    SUM({primary_metric}) as total_{primary_metric},
    AVG({primary_metric}) as avg_{primary_metric}
FROM {table_name}
{filter_clause}
GROUP BY {primary_dim}
ORDER BY total_{primary_metric} DESC
LIMIT 10
                """.strip()
            })

            # Bottom 10 performers
            queries.append({
                "dimension": f"bottom_performers_{primary_dim}",
                "description": f"Bottom 10 {primary_dim} by {primary_metric}",
                "sql": f"""
SELECT
    {primary_dim},
    COUNT(*) as record_count,
    SUM({primary_metric}) as total_{primary_metric},
    AVG({primary_metric}) as avg_{primary_metric}
FROM {table_name}
{filter_clause}
GROUP BY {primary_dim}
HAVING COUNT(*) > 1
ORDER BY total_{primary_metric} ASC
LIMIT 10
                """.strip()
            })

        # ================================================================
        # PHASE 5: Distribution Analysis (3-5 queries)
        # ================================================================
        logger.info("[Deep Analysis] Generating distribution analysis queries...")

        if metric_columns:
            for metric in metric_columns[:2]:  # Analyze top 2 metrics
                queries.append({
                    "dimension": f"distribution_{metric}",
                    "description": f"Distribution analysis for {metric}",
                    "sql": f"""
SELECT
    COUNT(*) as total_records,
    SUM({metric}) as total_{metric},
    AVG({metric}) as avg_{metric},
    MIN({metric}) as min_{metric},
    MAX({metric}) as max_{metric}
FROM {table_name}
{filter_clause}
                    """.strip()
                })

        logger.info(f"[Deep Analysis] Generated {len(queries)} comprehensive queries")
        return queries

    async def _execute_queries_parallel(
        self,
        queries: List[Dict],
        db_url: str
    ) -> List[Dict[str, Any]]:
        """
        Execute all dimensional queries in parallel.

        IMPORTANT: Uses direct SQL execution, not evaluation loop.
        Queries are auto-generated and don't need judge evaluation
        (they're simple GROUP BY aggregations with known patterns).

        Returns:
            List of results with dimension, rows, and data
        """

        async def execute_single_query(query_dict: Dict) -> Dict[str, Any]:
            """Execute a single query and return results."""
            try:
                # Convert SQLAlchemy URL format to native PostgreSQL format
                # SQLAlchemy: postgresql+psycopg://...
                # Psycopg3: postgresql://...
                psycopg_url = db_url.replace('postgresql+psycopg://', 'postgresql://')

                # Use psycopg3 (async)
                async with await psycopg.AsyncConnection.connect(psycopg_url) as conn:
                    async with conn.cursor() as cursor:
                        await cursor.execute(query_dict['sql'])
                        rows = await cursor.fetchall()
                        columns = [desc[0] for desc in cursor.description]

                        # Convert to list of dicts
                        data = [dict(zip(columns, row)) for row in rows]

                        return {
                            "dimension": query_dict['dimension'],
                            "description": query_dict['description'],
                            "row_count": len(data),
                            "data": data,
                            "success": True
                        }
            except Exception as e:
                logger.error(f"[Deep Analysis] Query failed for {query_dict['dimension']}: {e}")
                return {
                    "dimension": query_dict['dimension'],
                    "description": query_dict['description'],
                    "success": False,
                    "error": str(e)
                }

        # Execute all queries in parallel
        logger.info(f"[Deep Analysis] Executing {len(queries)} queries in parallel...")
        results = await asyncio.gather(*[execute_single_query(q) for q in queries])

        # Filter successful results
        successful_results = [r for r in results if r.get('success')]
        failed_count = len(queries) - len(successful_results)

        logger.info(f"[Deep Analysis] Results: {len(successful_results)} successful, {failed_count} failed")

        return successful_results

    async def _synthesize_insights_with_llm(
        self,
        user_query: str,
        dimensional_results: List[Dict],
        filter_description: str,
        schema_metadata: Dict,
        insights_target: int,
        insights_distribution: Dict[str, int]
    ) -> str:
        """
        Use LLM to synthesize comprehensive insights from all query results.

        FULLY DYNAMIC - adapts to:
        - User's requested insights count
        - Available data richness
        - Dimension distribution

        Generates:
        - Executive summary
        - {insights_target} numbered insights organized by dimension
        - Key trends and patterns
        - Actionable recommendations
        """

        # Format results for LLM with MORE data
        formatted_results = self._format_results_for_llm(dimensional_results)

        # Build DYNAMIC synthesis prompt
        synthesis_prompt = f"""You are a Senior Data Analyst synthesizing insights from multi-dimensional query results.

**User Request:** "{user_query}"
**Data Scope:** {filter_description}
**Analysis Context:** {schema_metadata.get('table_name', 'Analytics data')}

**Query Results (Template + Custom Creative Queries):**
{formatted_results}

**Your Task:**
Generate EXACTLY {insights_target} data-driven insights from the query results above.

**CRITICAL INSTRUCTIONS:**

1. **NO PLACEHOLDERS ALLOWED:**
   - DO NOT write "..." or "(continue...)" or "(Insights #X-Y continue...)"
   - Every insight must be a complete, numbered statement
   - Write ALL {insights_target} insights explicitly
   - Example BAD: "(Insights #11-40 continue with traffic metrics...)" ← NEVER DO THIS
   - Example GOOD: "Insight #11: Traffic from United States...", "Insight #12: Desktop users..." ← DO THIS

2. **DATA-DRIVEN INSIGHTS:**
   - Every insight must cite EXACT numbers from the query results
   - Format: "Insight #X: [Dimension] shows [specific finding with numbers]"
   - Example: "Insight #42: United States accounts for 45% of total sessions (1,234 out of 2,740)"
   - Compare, contrast, identify trends using actual data points

3. **SYSTEMATIC ANALYSIS APPROACH:**
   - Analyze EACH data point in the query results
   - For each dimension, generate {insights_target // len(insights_distribution)} insights on average
   - Look for: totals, averages, maximums, minimums, trends, comparisons, anomalies
   - Derive insights from: distributions, correlations, time patterns, performance gaps

4. **INSIGHT QUALITY STANDARDS:**
   - Specific > Generic: "Desktop users average 403.75s session duration" > "Users spend time on site"
   - Numbers > Words: "Engagement rate of 62.5%" > "Good engagement"
   - Actionable > Observational: "Modesto shows 43.75% bounce rate - investigate causes" > "Modesto has bounce rate"
   - Context > Raw data: "Sessions increased 34% week-over-week" > "1000 sessions this week"

5. **OUTPUT FORMAT:**

# Comprehensive Analytics Insights Report

## Executive Summary
[3-5 key takeaways with specific numbers - write these WITHOUT placeholders]

## Detailed Insights (Total: {insights_target})

Generate insights organized by dimension, writing EVERY SINGLE ONE:

**Insight #1:** [First insight with exact numbers from data]
**Insight #2:** [Second insight with exact numbers from data]
**Insight #3:** [Third insight with exact numbers from data]
[Continue through ALL {insights_target} insights - DO NOT skip any]
**Insight #{insights_target}:** [Final insight with exact numbers from data]

## Key Patterns Identified
[3-5 major patterns discovered across dimensions, with supporting data]

## Actionable Recommendations
[3-5 specific actions based on the findings]

**REMEMBER:**
- Write EXACTLY {insights_target} numbered insights
- NO shortcuts, NO placeholders, NO "continue..." statements
- Every insight = 1 specific finding from the data
- Use EXACT numbers from the query results
- Be systematic: analyze every dimension thoroughly

Begin your analysis now:"""

        logger.info("[Deep Analysis] Calling LLM for insights synthesis...")
        logger.info(f"[Deep Analysis] Target: {insights_target} insights")

        try:
            # Use JSON structured output to FORCE exact insight count + META-ANALYSIS
            json_prompt = f"""You are a Senior Data Analyst. Generate EXACTLY {insights_target} insights from the data below AND provide strategic meta-analysis.

**User Request:** "{user_query}"
**Data Scope:** {filter_description}

**Query Results (Template + Custom Creative Queries):**
{formatted_results}

**CRITICAL: You MUST return a valid JSON object with this EXACT structure:**

{{
  "meta_analysis": {{
    "query_coverage": "Brief description of what queries covered (e.g., '50 template queries + 8 custom queries analyzed X dimensions, Y metrics')",
    "data_strengths": [
      "Strength 1 with specifics (e.g., 'Rich geographic data: 45 countries, 127 cities')",
      "Strength 2 with specifics",
      "Strength 3 with specifics"
    ],
    "data_weaknesses": [
      "Weakness 1 with specifics (e.g., 'Limited conversion data: only 23 events')",
      "Weakness 2 with specifics",
      "Weakness 3 with specifics"
    ],
    "critical_findings": [
      "Critical finding 1 (e.g., 'Traffic declining 18% week-over-week - URGENT')",
      "Critical finding 2",
      "Critical finding 3"
    ],
    "whats_working": [
      "What's working 1 with numbers (e.g., 'Desktop UX driving 72% engagement rate')",
      "What's working 2 with numbers",
      "What's working 3 with numbers"
    ],
    "needs_attention": [
      "Issue 1 with numbers (e.g., 'Mobile engagement 35% lower than desktop')",
      "Issue 2 with numbers",
      "Issue 3 with numbers"
    ],
    "immediate_actions": [
      "Action 1 (This Week): Specific action with reason",
      "Action 2 (This Week): Specific action with reason",
      "Action 3 (This Week): Specific action with reason"
    ],
    "strategic_opportunities": [
      "Opportunity 1 (Next Quarter): Strategic initiative",
      "Opportunity 2 (Next Quarter): Strategic initiative",
      "Opportunity 3 (Next Quarter): Strategic initiative"
    ]
  }},
  "insights": [
    {{"id": 1, "text": "First insight with exact numbers from data"}},
    {{"id": 2, "text": "Second insight with exact numbers from data"}},
    ...continue for ALL {insights_target} insights...
    {{"id": {insights_target}, "text": "Final insight with exact numbers from data"}}
  ],
  "summary": "3-5 sentence executive summary of key findings",
  "patterns": ["Pattern 1", "Pattern 2", "Pattern 3"],
  "recommendations": ["Recommendation 1", "Recommendation 2", "Recommendation 3"]
}}

**RULES FOR META-ANALYSIS:**
1. Be SPECIFIC with numbers - not generic
2. Identify what's WORKING (to double down on) and what NEEDS ATTENTION (to fix)
3. Critical findings should highlight URGENT issues
4. Immediate actions should be tactical (this week)
5. Strategic opportunities should be long-term (next quarter)

**RULES FOR INSIGHTS:**
1. The "insights" array MUST contain EXACTLY {insights_target} objects
2. Each insight MUST cite specific numbers from the query results
3. Format: "Dimension shows finding (number out of total)"
4. Example: "United States accounts for 45% of sessions (1,234 out of 2,740)"
5. NO placeholders, NO shortcuts, ALL {insights_target} insights must be complete

**Return ONLY valid JSON, no markdown formatting, no code blocks.**"""

            from agno.agent import Agent

            # Use Claude Sonnet for reliable JSON generation (instead of DeepSeek)
            # Claude is much better at following structured output instructions
            synthesis_agent = Agent(
                model=OpenRouter(
                    id="anthropic/claude-sonnet-4.5",
                    base_url="https://openrouter.ai/api/v1",
                    api_key=os.getenv("OPENROUTER_API_KEY"),
                    max_tokens=8000  # Large limit for 200+ insights + meta-analysis JSON
                ),
                markdown=False  # We want JSON, not markdown
            )

            logger.info("[Deep Analysis] Requesting structured JSON output...")
            response = synthesis_agent.run(json_prompt)
            response_text = response.content.strip()

            # Clean markdown code blocks if present
            if response_text.startswith("```"):
                response_text = response_text.split("```json")[1] if "```json" in response_text else response_text.split("```")[1]
                response_text = response_text.rsplit("```", 1)[0].strip()

            logger.info(f"[Deep Analysis] LLM generated {len(response_text)} chars of JSON")

            # Parse JSON (json already imported at module level line 21)
            insights_data = json.loads(response_text)

            actual_count = len(insights_data.get("insights", []))
            logger.info(f"[Deep Analysis] Parsed {actual_count}/{insights_target} insights from JSON")

            # Convert JSON to markdown report
            insights_text = self._format_json_to_markdown(
                insights_data,
                insights_target,
                user_query,
                filter_description
            )

            return insights_text

        except json.JSONDecodeError as e:
            logger.error(f"[Deep Analysis] JSON parsing failed: {e}")
            logger.error(f"[Deep Analysis] Raw response: {response_text[:500]}...")
            # Fallback to structured text output
            return self._generate_fallback_insights(dimensional_results, insights_target)
        except Exception as e:
            logger.error(f"[Deep Analysis] LLM synthesis failed: {e}")
            # Fallback to structured text output
            return self._generate_fallback_insights(dimensional_results, insights_target)

    def _format_json_to_markdown(
        self,
        insights_data: Dict,
        insights_target: int,
        user_query: str,
        filter_description: str
    ) -> str:
        """
        Convert structured JSON insights to markdown report with meta-analysis.

        Args:
            insights_data: JSON object with meta_analysis, insights, summary, patterns, recommendations
            insights_target: Expected number of insights
            user_query: Original user query
            filter_description: Data filter description

        Returns:
            Markdown formatted insights report with strategic meta-analysis
        """

        meta_analysis = insights_data.get("meta_analysis", {})
        insights_list = insights_data.get("insights", [])
        summary = insights_data.get("summary", "No summary provided")
        patterns = insights_data.get("patterns", [])
        recommendations = insights_data.get("recommendations", [])

        # Build markdown report
        report = []

        report.append("# Comprehensive Analytics Insights Report")
        report.append("")
        report.append(f"**Query:** {user_query}")
        report.append(f"**Scope:** {filter_description}")
        report.append(f"**Total Insights:** {len(insights_list)}")
        report.append("")

        # META-ANALYSIS SECTION (NEW!)
        if meta_analysis:
            report.append("---")
            report.append("")
            report.append("## Strategic Meta-Analysis")
            report.append("")

            # Query Coverage
            if meta_analysis.get("query_coverage"):
                report.append(f"**Analysis Coverage:** {meta_analysis['query_coverage']}")
                report.append("")

            # Data Quality Assessment
            report.append("### Data Quality Assessment")
            report.append("")

            if meta_analysis.get("data_strengths"):
                report.append("**Strengths:**")
                for strength in meta_analysis["data_strengths"]:
                    report.append(f"- [OK] {strength}")
                report.append("")

            if meta_analysis.get("data_weaknesses"):
                report.append("**Weaknesses:**")
                for weakness in meta_analysis["data_weaknesses"]:
                    report.append(f"- [WARNING] {weakness}")
                report.append("")

            # Critical Findings
            if meta_analysis.get("critical_findings"):
                report.append("### Critical Findings")
                report.append("")
                for i, finding in enumerate(meta_analysis["critical_findings"], 1):
                    report.append(f"{i}. [CRITICAL] {finding}")
                report.append("")

            # What's Working vs Needs Attention
            report.append("### Strategic Insights")
            report.append("")

            if meta_analysis.get("whats_working"):
                report.append("**What's Working Well:**")
                for item in meta_analysis["whats_working"]:
                    report.append(f"- [SUCCESS] {item}")
                report.append("")

            if meta_analysis.get("needs_attention"):
                report.append("**Needs Attention:**")
                for item in meta_analysis["needs_attention"]:
                    report.append(f"- [ALERT] {item}")
                report.append("")

            # Action Plan
            report.append("### Recommended Action Plan")
            report.append("")

            if meta_analysis.get("immediate_actions"):
                report.append("**Immediate Actions (This Week):**")
                for i, action in enumerate(meta_analysis["immediate_actions"], 1):
                    report.append(f"{i}. {action}")
                report.append("")

            if meta_analysis.get("strategic_opportunities"):
                report.append("**Strategic Opportunities (Next Quarter):**")
                for i, opp in enumerate(meta_analysis["strategic_opportunities"], 1):
                    report.append(f"{i}. {opp}")
                report.append("")

            report.append("---")
            report.append("")

        # Executive Summary
        report.append("## Executive Summary")
        report.append("")
        report.append(summary)
        report.append("")

        # Detailed Insights
        report.append(f"## Detailed Insights (Total: {len(insights_list)})")
        report.append("")

        for insight in insights_list:
            insight_id = insight.get("id", "?")
            insight_text = insight.get("text", "No text provided")
            report.append(f"**Insight #{insight_id}:** {insight_text}")
            report.append("")

        # Key Patterns
        if patterns:
            report.append("## Key Patterns Identified")
            report.append("")
            for i, pattern in enumerate(patterns, 1):
                report.append(f"{i}. {pattern}")
            report.append("")

        # Actionable Recommendations
        if recommendations:
            report.append("## Actionable Recommendations")
            report.append("")
            for i, rec in enumerate(recommendations, 1):
                report.append(f"{i}. {rec}")
            report.append("")

        # Validation warning if count mismatch
        if len(insights_list) != insights_target:
            logger.warning(
                f"[Deep Analysis] Insight count mismatch: "
                f"expected {insights_target}, got {len(insights_list)}"
            )
            report.append("---")
            report.append(f"*Note: Generated {len(insights_list)} insights (target was {insights_target})*")

        return "\n".join(report)

    def _format_results_for_llm(self, dimensional_results: List[Dict]) -> str:
        """
        Format query results into readable text for LLM.

        INCREASED DATA DENSITY:
        - Shows top 15 rows per dimension (was 5)
        - Provides more data points for insight generation
        - Enables richer analysis
        """

        formatted = []

        for result in dimensional_results:
            dim = result['dimension']
            desc = result['description']
            rows = result.get('data', [])[:20]  # Top 20 rows (increased from 10)

            formatted.append(f"### {desc} ({dim})")
            formatted.append(f"Total records: {result['row_count']}")

            if rows:
                # Show top 15 rows (increased from 5)
                formatted.append("\nData:")
                for i, row in enumerate(rows[:15], 1):
                    row_str = ", ".join([f"{k}={v}" for k, v in row.items()])
                    formatted.append(f"  {i}. {row_str}")

            formatted.append("")  # Blank line

        return "\n".join(formatted)

    def _generate_fallback_insights(
        self,
        dimensional_results: List[Dict],
        insights_target: int
    ) -> str:
        """Generate basic insights if LLM synthesis fails."""

        insights = ["# Analytics Insights Report\n"]
        insights.append(f"## Data Analysis Summary ({insights_target} insights requested)\n")

        for result in dimensional_results:
            insights.append(f"### {result['description']}")
            insights.append(f"- Total records: {result['row_count']}")

            # Show top 3 data points
            data = result.get('data', [])[:3]
            for i, row in enumerate(data, 1):
                row_str = ", ".join([f"{k}={v}" for k, v in row.items()])
                insights.append(f"- Data point {i}: {row_str}")

            insights.append("")

        return "\n".join(insights)

    # ============================================================================
    # PHASE 2: Creative Custom Query Generation (Hybrid Approach B)
    # ============================================================================

    async def _generate_custom_queries(
        self,
        template_results: List[Dict],
        user_query: str,
        table_name: str,
        schema_metadata: Dict,
        filter_clause: str,
        target_count: int = 10
    ) -> List[Dict[str, str]]:
        """
        Generate creative custom SQL queries based on template query results.

        This is Phase 2 of the Hybrid Approach:
        - Template queries (Phase 1) provide systematic coverage
        - Custom queries (Phase 2) provide creative deep-dive analysis

        Strategy:
        1. Analyze template query results for patterns, anomalies, outliers
        2. Use LLM to identify interesting dimensions/metrics combinations
        3. Generate custom queries for: correlations, trends, comparisons
        4. Return queries that complement (not duplicate) template queries

        Args:
            template_results: Results from template queries
            user_query: Original user question
            table_name: Database table name
            schema_metadata: Schema information
            filter_clause: SQL WHERE clause if any
            target_count: Number of custom queries to generate (default 10)

        Returns:
            List of query dicts with {sql, description, type}
        """

        logger.info(f"[Custom Queries] Generating {target_count} creative queries...")

        # Summarize template results for LLM
        results_summary = self._summarize_template_results(template_results)

        # Extract dimensions and metrics
        dimensions = self._extract_dimensions(schema_metadata)
        columns = schema_metadata.get('columns', [])
        metrics = [
            col['name'] for col in columns
            if col['type'].lower() in ['integer', 'bigint', 'numeric', 'double precision', 'real']
            and col['name'].lower() not in ['id', 'email_id']
        ]

        # Build LLM prompt for creative query generation
        creative_prompt = f"""You are a creative data analyst. Based on the template query results below, generate {target_count} CREATIVE and INSIGHTFUL SQL queries.

**User's Question:** "{user_query}"

**Table:** {table_name}
**Available Dimensions:** {', '.join(dimensions)}
**Available Metrics:** {', '.join(metrics)}
**Filter Applied:** {filter_clause if filter_clause else "None"}

**Template Query Results Summary:**
{results_summary}

**Your Task:**
Generate {target_count} creative SQL queries that go BEYOND the basic template queries. Focus on:

1. **Deep-Dive Analysis:** Drill into specific anomalies or patterns you see in the results
2. **Correlation Discovery:** Find relationships between dimensions/metrics
3. **Comparative Analysis:** Compare top vs bottom performers, periods, segments
4. **Trend Detection:** Identify growth, decline, seasonality patterns
5. **Outlier Investigation:** Investigate unusual values or distributions

**CRITICAL REQUIREMENTS:**

1. Each query MUST be a valid PostgreSQL query
2. Query MUST use the table name: {table_name}
3. Include {filter_clause} in WHERE clause if provided
4. DO NOT duplicate the template queries (they already covered basic GROUP BY)
5. Be CREATIVE - use CASE statements, subqueries, window functions, percentiles, etc.

**Output Format (JSON):**

Return a valid JSON array with EXACTLY {target_count} queries:

[
  {{
    "sql": "SELECT ... FROM {table_name} {filter_clause} ...",
    "description": "Brief description of what this query reveals",
    "type": "correlation" | "trend" | "comparison" | "outlier" | "deep_dive"
  }},
  ... repeat for all {target_count} queries ...
]

**Example Creative Query:**
{{
  "sql": "SELECT devicecategory, sessiondate, SUM(sessions) as total_sessions, LAG(SUM(sessions)) OVER (PARTITION BY devicecategory ORDER BY sessiondate) as prev_day_sessions FROM {table_name} {filter_clause} GROUP BY devicecategory, sessiondate ORDER BY devicecategory, sessiondate",
  "description": "Day-over-day session change by device to detect growth trends",
  "type": "trend"
}}

**Return ONLY the JSON array, no markdown formatting, no explanations.**"""

        try:
            from agno.agent import Agent

            # Use Claude Sonnet for creative query generation via OpenRouter
            creative_agent = Agent(
                model=OpenRouter(
                    id="anthropic/claude-sonnet-4.5",
                    base_url="https://openrouter.ai/api/v1",
                    api_key=os.getenv("OPENROUTER_API_KEY"),
                    max_tokens=4000  # Large limit for creative query JSON array
                ),
                markdown=False
            )

            logger.info("[Custom Queries] Calling LLM for creative query generation...")
            response = creative_agent.run(creative_prompt)
            response_text = response.content.strip()

            # Clean markdown code blocks if present
            if response_text.startswith("```"):
                response_text = response_text.split("```json")[1] if "```json" in response_text else response_text.split("```")[1]
                response_text = response_text.rsplit("```", 1)[0].strip()

            # Parse JSON
            custom_queries = json.loads(response_text)

            logger.info(f"[Custom Queries] Generated {len(custom_queries)} custom queries")

            return custom_queries

        except Exception as e:
            logger.error(f"[Custom Queries] Generation failed: {e}")
            logger.error(f"[Custom Queries] Response: {response_text[:300] if 'response_text' in locals() else 'N/A'}")
            return []

    def _summarize_template_results(self, template_results: List[Dict]) -> str:
        """
        Summarize template query results for LLM analysis.

        Extracts key patterns, top values, and anomalies to inform
        custom query generation.
        """

        summary_lines = []

        for result in template_results[:10]:  # Top 10 dimensions
            dim = result.get('dimension', 'unknown')
            row_count = result.get('row_count', 0)
            data = result.get('data', [])[:5]  # Top 5 rows

            summary_lines.append(f"- {dim}: {row_count} records")

            if data:
                # Show top value
                first_row = data[0]
                top_value = list(first_row.items())[0] if first_row else None
                if top_value:
                    summary_lines.append(f"  Top: {top_value[0]}={top_value[1]}")

        return "\n".join(summary_lines[:30])  # Limit to 30 lines

    async def _validate_custom_query(
        self,
        query_dict: Dict[str, str],
        user_query: str,
        table_name: str,
        schema_metadata: Dict
    ) -> Dict[str, Any]:
        """
        Validate a single custom query using Judge Agent.

        Args:
            query_dict: Dict with {sql, description, type}
            user_query: Original user question
            table_name: Database table name
            schema_metadata: Schema information

        Returns:
            Dict with {query, score, passed, feedback}
        """

        sql = query_dict.get('sql', '')
        description = query_dict.get('description', 'Custom query')

        logger.info(f"[Query Validation] Validating: {description[:60]}...")

        # Build schema context for judge
        columns = schema_metadata.get('columns', [])
        schema_context = f"Table: {table_name}\nColumns: " + ", ".join([c['name'] for c in columns])

        # Simulate query result (we haven't executed it yet)
        # Judge will evaluate the SQL syntax and logic
        simulated_result = f"Query will analyze: {description}"

        try:
            # Call judge agent
            evaluation = await evaluate_query(
                user_query=f"{user_query} - Custom analysis: {description}",
                generated_sql=sql,
                query_result=simulated_result,
                schema_context=schema_context
            )

            score = evaluation.get('score', 0)
            passed = evaluation.get('passed', False)
            feedback = evaluation.get('feedback', '')

            logger.info(f"[Query Validation] Score: {score}/10, Passed: {passed}")

            return {
                "query": query_dict,
                "score": score,
                "passed": passed,
                "feedback": feedback
            }

        except Exception as e:
            logger.error(f"[Query Validation] Failed: {e}")
            return {
                "query": query_dict,
                "score": 0,
                "passed": False,
                "feedback": f"Validation error: {str(e)}"
            }
