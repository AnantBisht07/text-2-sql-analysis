"""
Claude Analyzer Agent - Learns from SQL failures and improves the knowledge base.

This agent analyzes failed SQL queries and suggests patterns/improvements
that can be added to the KB so the primary agent (DeepSeek) can learn.
"""

import json
import os
from typing import Optional
from dataclasses import dataclass
from agno.agent import Agent
from agno.models.openrouter import OpenRouter
from agno.utils.log import logger


# Claude model via OpenRouter
CLAUDE_MODEL = "anthropic/claude-3.5-sonnet"


@dataclass
class FailureAnalysis:
    """Result of analyzing a failed query."""
    question: str
    predicted_sql: str
    gold_sql: str
    root_cause: str
    pattern_name: str
    pattern_description: str
    generalized_rule: str
    kb_suggestion: dict


def create_analyzer_agent() -> Agent:
    """Create Claude analyzer agent."""
    return Agent(
        name="sql-analyzer",
        model=OpenRouter(id=CLAUDE_MODEL),
        instructions="""You are a SQL expert analyst. Your job is to:
1. Compare a predicted SQL query with the correct (gold) SQL query
2. Identify the ROOT CAUSE of why they differ
3. Create a GENERALIZED pattern/rule that can help future queries

Focus on PATTERNS, not specific fixes. The goal is to learn rules that apply to many queries.

Common patterns to identify:
- Column name mismatches (using wrong column from similar tables)
- Format differences (CONCAT vs separate columns)
- Missing filters or extra filters
- Wrong aggregation function (ROW_NUMBER vs RANK)
- Wrong table selection

Output your analysis as JSON.""",
        markdown=True,
    )


def analyze_failure(
    question: str,
    hint: str,
    predicted_sql: str,
    gold_sql: str,
    table_schemas: Optional[dict] = None
) -> Optional[FailureAnalysis]:
    """
    Analyze a failed SQL query and suggest KB improvements.
    
    Args:
        question: The natural language question
        hint: Any hints/evidence provided
        predicted_sql: What the agent generated
        gold_sql: The correct SQL
        table_schemas: Optional schema info for context
        
    Returns:
        FailureAnalysis with root cause and KB suggestions
    """
    analyzer = create_analyzer_agent()
    
    prompt = f"""Analyze this SQL failure and suggest a generalized pattern for the knowledge base.

## Question
{question}

## Hint
{hint if hint else "None provided"}

## Predicted SQL (Wrong)
```sql
{predicted_sql}
```

## Gold SQL (Correct)
```sql
{gold_sql}
```

## Your Task
1. Identify the ROOT CAUSE of the difference
2. Create a GENERALIZED PATTERN that would help avoid this mistake in the future
3. Suggest what to add to the knowledge base

Respond with a JSON object:
```json
{{
    "root_cause": "Brief explanation of why the predicted SQL differs from gold",
    "pattern_name": "short_snake_case_name",
    "pattern_description": "What this pattern teaches",
    "generalized_rule": "A rule the agent should follow (not specific to this query)",
    "kb_suggestion": {{
        "type": "pattern|column_mapping|gotcha",
        "content": "The actual content to add to KB"
    }}
}}
```
"""
    
    try:
        response = analyzer.run(prompt)
        
        # Extract JSON from response
        content = response.content if hasattr(response, 'content') else str(response)
        
        # Find JSON in response
        import re
        json_match = re.search(r'```json\s*(.*?)\s*```', content, re.DOTALL)
        if json_match:
            analysis = json.loads(json_match.group(1))
        else:
            # Try parsing the whole content as JSON
            analysis = json.loads(content)
        
        return FailureAnalysis(
            question=question,
            predicted_sql=predicted_sql,
            gold_sql=gold_sql,
            root_cause=analysis.get("root_cause", "Unknown"),
            pattern_name=analysis.get("pattern_name", "unknown_pattern"),
            pattern_description=analysis.get("pattern_description", ""),
            generalized_rule=analysis.get("generalized_rule", ""),
            kb_suggestion=analysis.get("kb_suggestion", {})
        )
        
    except Exception as e:
        logger.error(f"Failed to analyze: {e}")
        return None


def batch_analyze_failures(failures: list[dict]) -> list[FailureAnalysis]:
    """
    Analyze multiple failures and extract common patterns.
    
    Args:
        failures: List of dicts with question, predicted_sql, gold_sql
        
    Returns:
        List of FailureAnalysis objects
    """
    analyses = []
    
    for failure in failures:
        analysis = analyze_failure(
            question=failure.get("question", ""),
            hint=failure.get("hint", ""),
            predicted_sql=failure.get("predicted_sql", ""),
            gold_sql=failure.get("gold_sql", "")
        )
        if analysis:
            analyses.append(analysis)
            logger.info(f"✓ Analyzed: {analysis.pattern_name}")
    
    return analyses


def generate_kb_improvements(analyses: list[FailureAnalysis]) -> dict:
    """
    Generate KB improvement suggestions from multiple analyses.
    
    Returns a dict with patterns, column_mappings, and gotchas.
    """
    improvements = {
        "patterns": [],
        "column_mappings": [],
        "gotchas": [],
        "rules": []
    }
    
    for analysis in analyses:
        suggestion = analysis.kb_suggestion
        suggestion_type = suggestion.get("type", "pattern")
        
        entry = {
            "name": analysis.pattern_name,
            "description": analysis.pattern_description,
            "rule": analysis.generalized_rule,
            "content": suggestion.get("content", ""),
            "source_question": analysis.question[:50] + "..."
        }
        
        if suggestion_type == "pattern":
            improvements["patterns"].append(entry)
        elif suggestion_type == "column_mapping":
            improvements["column_mappings"].append(entry)
        elif suggestion_type == "gotcha":
            improvements["gotchas"].append(entry)
        else:
            improvements["rules"].append(entry)
    
    return improvements


def save_improvements_to_file(improvements: dict, output_path: str):
    """Save KB improvements to a JSON file."""
    with open(output_path, 'w') as f:
        json.dump(improvements, f, indent=2)
    logger.info(f"✓ Saved improvements to: {output_path}")


# Convenience function for pipeline integration
def learn_from_failure(
    question: str,
    hint: str,
    predicted_sql: str,
    gold_sql: str
) -> Optional[dict]:
    """
    Single-query learning function for pipeline integration.
    
    Returns the KB suggestion dict or None if analysis fails.
    """
    analysis = analyze_failure(question, hint, predicted_sql, gold_sql)
    if analysis:
        return {
            "pattern_name": analysis.pattern_name,
            "rule": analysis.generalized_rule,
            "suggestion": analysis.kb_suggestion
        }
    return None


def get_corrected_sql(
    question: str,
    hint: str,
    predicted_sql: str,
    gold_sql: str,
    failure_reason: str = "",
    schema_info: str = ""
) -> Optional[dict]:
    """
    Ask Claude to provide a corrected SQL query based on the gold standard.
    
    This is used during evaluation when the agent fails to produce correct SQL.
    Claude analyzes the difference and provides the corrected query with explanation.
    
    Args:
        question: The natural language question
        hint: Any hints/evidence provided
        predicted_sql: What the agent generated (or 'no_sql' / 'sql_error')
        gold_sql: The correct SQL from benchmark
        failure_reason: Why the predicted SQL failed
        schema_info: Schema context for Claude
        
    Returns:
        Dict with corrected_sql, explanation, and learning, or None if failed
    """
    import re
    
    analyzer = create_analyzer_agent()
    
    prompt = f"""You are helping fix a failed SQL query. Analyze the failure and provide the correct query.

## Question
{question}

## Hint
{hint if hint else "None provided"}

## Agent's SQL (Failed)
```sql
{predicted_sql if predicted_sql and predicted_sql != "no_sql" else "(Agent did not generate SQL)"}
```

## Failure Reason
{failure_reason if failure_reason else "Query produced wrong results or failed to execute"}

## Correct SQL (Gold Standard)
```sql
{gold_sql}
```

{f"## Schema Info" + chr(10) + schema_info if schema_info else ""}

## Your Task
1. Explain WHY the agent's SQL is wrong (or why it failed to generate)
2. Provide the CORRECTED SQL query (adapt gold SQL if needed for PostgreSQL)
3. Suggest a generalized learning for the agent

Respond with JSON:
```json
{{
    "corrected_sql": "SELECT ... (the correct fixed SQL)",
    "explanation": "Why the original failed and how this fixes it",
    "learning": "A generalized rule the agent should remember"
}}
```
"""
    
    try:
        response = analyzer.run(prompt)
        content = response.content if hasattr(response, 'content') else str(response)
        
        # Extract JSON from response
        json_match = re.search(r'```json\s*(.*?)\s*```', content, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group(1))
            return {
                "corrected_sql": result.get("corrected_sql", gold_sql),
                "explanation": result.get("explanation", "See gold SQL"),
                "learning": result.get("learning", "")
            }
        
        # Fallback: return gold SQL directly
        logger.warning("Could not parse Claude response, using gold SQL directly")
        return {
            "corrected_sql": gold_sql,
            "explanation": "Using gold SQL as fallback",
            "learning": ""
        }
        
    except Exception as e:
        logger.error(f"Error getting corrected SQL from Claude: {e}")
        return {
            "corrected_sql": gold_sql,
            "explanation": f"Error: {e}",
            "learning": ""
        }



if __name__ == "__main__":
    # Test with a sample failure
    test_analysis = analyze_failure(
        question="List the names of schools with more than 30 difference in enrollments. Give full street address.",
        hint="Difference = Enrollment (K-12) - Enrollment (Ages 5-17)",
        predicted_sql='SELECT f."School Name", CONCAT(s.street, s.city, s.state, s.zip) FROM frpm f JOIN schools s ON f.cdscode = s.cdscode WHERE ...',
        gold_sql='SELECT T1.School, T1.Street FROM schools AS T1 INNER JOIN frpm AS T2 ON T1.CDSCode = T2.CDSCode WHERE ...'
    )
    
    if test_analysis:
        print(f"\n=== Analysis ===")
        print(f"Root Cause: {test_analysis.root_cause}")
        print(f"Pattern: {test_analysis.pattern_name}")
        print(f"Rule: {test_analysis.generalized_rule}")
        print(f"KB Suggestion: {test_analysis.kb_suggestion}")
