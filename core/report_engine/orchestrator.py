"""
Report Engine - Orchestrator
Main processing loop for reverse engineering business reports

Updated for realistic business report format:
- Uses 'statement' from insights (natural business language)
- No SQL hints - agent must figure out the tables
"""

import json
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from agno.agent import Agent
from agno.utils.log import logger

from .models import (
    ComplexityLevel,
    ExecutionStatus,
    Insight,
    InsightResult,
    ProcessingReport,
    Report,
)
from .parser import parse_report
from .validator import ValidationResult, validate_result


class ReportOrchestrator:
    """
    Orchestrates the processing of a business report.
    For each insight, it:
    1. Takes the business statement (natural language)
    2. SQL Agent generates query to verify/reproduce that insight
    3. Executes the SQL query
    4. Validates result against expected value
    5. Saves successful queries to knowledge base
    6. Logs all attempts for review
    """
    
    def __init__(
        self,
        sql_agent: Agent,
        log_dir: Optional[Path] = None,
        max_retries: int = 2,
        save_handler: Optional[callable] = None,  # Custom save function for schema-specific KB
    ):
        """
        Initialize the orchestrator.
        
        Args:
            sql_agent: The SQL Agent to use for generating and executing queries
            log_dir: Directory to save execution logs
            max_retries: Maximum retry attempts per insight
            save_handler: Optional custom function to save queries to KB.
                          If None, uses default save_validated_query from sql_agent.
                          Signature: save_handler(name, question, query, summary, notes)
        """
        self.sql_agent = sql_agent
        self.log_dir = log_dir or Path("./logs")
        self.max_retries = max_retries
        self.save_handler = save_handler
        
        # Ensure log directory exists
        self.log_dir.mkdir(parents=True, exist_ok=True)
    
    def process_report(self, report_path: str) -> ProcessingReport:
        """
        Process a complete report file.
        
        Args:
            report_path: Path to the YAML report file
            
        Returns:
            ProcessingReport with results for all insights
        """
        # Parse the report
        report = parse_report(report_path)
        return self._process_report_internal(report)
    
    def process_report_object(self, report: Report) -> ProcessingReport:
        """
        Process a Report object directly (without parsing from file).
        
        Args:
            report: Report object with insights
            
        Returns:
            ProcessingReport with results for all insights
        """
        return self._process_report_internal(report)
    
    def _process_report_internal(self, report: Report) -> ProcessingReport:
        """
        Internal method to process a report.
        
        Args:
            report: Report object to process
            
        Returns:
            ProcessingReport with results
        """
        logger.info("=" * 60)
        logger.info(f"Processing Report: {report.title}")
        if report.subtitle:
            logger.info(f"  {report.subtitle}")
        logger.info(f"Total Insights: {len(report.insights)}")
        logger.info("=" * 60)
        
        # Group by complexity for logging
        simple = sum(1 for i in report.insights if i.complexity == ComplexityLevel.SIMPLE)
        medium = sum(1 for i in report.insights if i.complexity == ComplexityLevel.MEDIUM)
        complex_count = sum(1 for i in report.insights if i.complexity == ComplexityLevel.COMPLEX)
        logger.info(f"Complexity breakdown: {simple} simple, {medium} medium, {complex_count} complex")
        
        # Initialize processing report
        processing_report = ProcessingReport(
            report_name=report.title,
            started_at=datetime.now(),
            total_insights=len(report.insights),
        )
        
        # Process each insight
        for i, insight in enumerate(report.insights):
            logger.info(f"\n[{i+1}/{len(report.insights)}] Processing: {insight.id} ({insight.complexity.value})")
            logger.info(f"Statement: {insight.statement[:100]}...")
            
            result = self._process_insight(insight)
            processing_report.add_result(result)
            
            # Log progress
            self._log_insight_result(result)
        
        # Complete the processing report
        processing_report.completed_at = datetime.now()
        
        # Save final report
        self._save_processing_report(processing_report)
        
        # Print summary
        self._print_summary(processing_report)
        
        return processing_report
    
    def _process_insight(self, insight: Insight) -> InsightResult:
        """Process a single insight and return the result."""
        
        result = InsightResult(
            insight_id=insight.id,
            statement=insight.statement,
            status=ExecutionStatus.PROCESSING,
            started_at=datetime.now(),
            expected_value=insight.expected_value,
        )
        
        attempt = 0
        while attempt <= self.max_retries:
            try:
                attempt += 1
                result.retry_count = attempt - 1
                
                # Step 1: Generate SQL using the agent
                logger.info(f"  Attempt {attempt}: Generating SQL...")
                
                # Build prompt for the agent (business language, no hints)
                prompt = self._build_agent_prompt(insight)
                
                # Run the agent to get SQL
                response = self.sql_agent.run(prompt)
                
                # Extract SQL from response
                sql_query = self._extract_sql(response.content)
                
                if not sql_query:
                    logger.warning(f"  No SQL query extracted from response")
                    result.error_message = "Failed to extract SQL from agent response"
                    continue
                
                result.generated_sql = sql_query
                logger.info(f"  Generated SQL: {sql_query[:100]}...")
                
                # Step 2: Execute the SQL
                logger.info(f"  Executing SQL...")
                actual_result = self._execute_sql(sql_query)
                result.actual_result = actual_result
                
                # Step 3: Validate the result
                logger.info(f"  Validating result...")
                validation = validate_result(actual_result, insight)
                result.is_valid = validation.is_valid
                result.validation_message = validation.message
                
                if validation.is_valid:
                    # Success!
                    result.status = ExecutionStatus.SUCCESS
                    result.completed_at = datetime.now()
                    result.duration_seconds = (
                        result.completed_at - result.started_at
                    ).total_seconds()
                    
                    # Step 4: Save to knowledge base
                    logger.info(f"  ✓ Validation passed! Saving to KB...")
                    self._save_to_knowledge_base(insight, sql_query, actual_result)
                    result.saved_to_kb = True
                    
                    return result
                else:
                    logger.warning(f"  ✗ Validation failed: {validation.message}")
                    result.status = ExecutionStatus.VALIDATION_FAILED
                    
            except Exception as e:
                logger.error(f"  Error: {str(e)}")
                result.error_message = str(e)
                result.error_type = type(e).__name__
                result.status = ExecutionStatus.FAILED
                
                if attempt <= self.max_retries:
                    logger.info(f"  Retrying ({attempt}/{self.max_retries})...")
        
        # All attempts failed
        result.completed_at = datetime.now()
        result.duration_seconds = (
            result.completed_at - result.started_at
        ).total_seconds()
        
        return result
    
    def _build_agent_prompt(self, insight: Insight) -> str:
        """Build a prompt for the SQL agent from business statement."""
        
        # Convert business statement to a verification question
        prompt = f"""I need to verify the following business insight from a report:

"{insight.statement}"

Please write a SQL query that would produce the data to verify this statement.

Requirements:
- Generate ONLY the SQL query, no explanation needed
- The query should be executable PostgreSQL
- Do not include a trailing semicolon
- Return the specific value(s) mentioned in the statement
"""
        
        # Add context about expected result type
        if insight.value_type.value == "comparison":
            prompt += "\n- This requires comparing multiple values (e.g., on-time vs late)"
        elif insight.value_type.value in ("currency_brl", "decimal"):
            prompt += "\n- Return the numeric value (revenue/amount)"
        elif insight.value_type.value == "percentage":
            prompt += "\n- Return the percentage value"
        elif insight.value_type.value == "text":
            prompt += "\n- Return the name/text value mentioned"
        
        return prompt
    
    def _extract_sql(self, response_content: str) -> Optional[str]:
        """Extract SQL query from agent response."""
        
        if not response_content:
            return None
        
        content = response_content.strip()
        
        # Try to find SQL in code blocks
        if "```sql" in content.lower():
            start = content.lower().find("```sql") + 6
            end = content.find("```", start)
            if end > start:
                return content[start:end].strip()
        
        # Try generic code block
        if "```" in content:
            start = content.find("```") + 3
            # Skip language identifier if present
            newline = content.find("\n", start)
            if newline > start:
                start = newline + 1
            end = content.find("```", start)
            if end > start:
                return content[start:end].strip()
        
        # Check if the whole response looks like SQL
        if content.upper().startswith(("SELECT", "WITH")):
            # Remove trailing semicolon if present
            if content.endswith(";"):
                content = content[:-1]
            return content
        
        return None
    
    def _execute_sql(self, sql_query: str) -> Any:
        """Execute SQL query and return results."""
        
        # Import here to avoid circular imports
        from db.session import db_engine
        from sqlalchemy import text
        
        with db_engine.connect() as conn:
            result = conn.execute(text(sql_query))
            rows = result.fetchall()
            
            # Convert to list of dicts
            if rows:
                columns = result.keys()
                return [dict(zip(columns, row)) for row in rows]
            return []
    
    def _save_to_knowledge_base(
        self,
        insight: Insight,
        sql_query: str,
        result: Any,
    ):
        """Save validated query to knowledge base."""
        
        # Convert business statement to question format for KB
        question = f"Verify: {insight.statement}"
        
        name = f"report_insight_{insight.id}"
        summary = f"Auto-verified from business report. Section: {insight.section or 'General'}"
        notes = f"Complexity: {insight.complexity.value}. Original statement: {insight.statement}"
        
        # Use custom save_handler if provided, otherwise default
        if self.save_handler:
            self.save_handler(
                name=name,
                question=question,
                query=sql_query,
                summary=summary,
                notes=notes,
            )
        else:
            # Default: use save_validated_query from sql_agent
            from agents.sql.sql_agent import save_validated_query
            save_validated_query(
                name=name,
                question=question,
                query=sql_query,
                summary=summary,
                notes=notes,
            )
    
    def _log_insight_result(self, result: InsightResult):
        """Log individual insight result."""
        
        status_icon = {
            ExecutionStatus.SUCCESS: "✓",
            ExecutionStatus.FAILED: "✗",
            ExecutionStatus.VALIDATION_FAILED: "⚠",
            ExecutionStatus.SKIPPED: "○",
        }.get(result.status, "?")
        
        logger.info(f"  [{status_icon}] {result.insight_id}: {result.status.value}")
        
        if result.error_message:
            logger.info(f"      Error: {result.error_message}")
    
    def _save_processing_report(self, report: ProcessingReport):
        """Save the full processing report to a JSON file."""
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"processing_report_{timestamp}.json"
        filepath = self.log_dir / filename
        
        # Convert to dict for JSON serialization
        report_dict = {
            "report_name": report.report_name,
            "started_at": report.started_at.isoformat(),
            "completed_at": report.completed_at.isoformat() if report.completed_at else None,
            "total_insights": report.total_insights,
            "successful": report.successful,
            "failed": report.failed,
            "validation_failed": report.validation_failed,
            "skipped": report.skipped,
            "success_rate": f"{report.success_rate:.1f}%",
            "results": [
                {
                    "insight_id": r.insight_id,
                    "statement": r.statement,
                    "status": r.status.value,
                    "generated_sql": r.generated_sql,
                    "actual_result": str(r.actual_result)[:200] if r.actual_result else None,
                    "expected_value": str(r.expected_value),
                    "is_valid": r.is_valid,
                    "validation_message": r.validation_message,
                    "error_message": r.error_message,
                    "duration_seconds": r.duration_seconds,
                    "saved_to_kb": r.saved_to_kb,
                }
                for r in report.results
            ],
        }
        
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(report_dict, f, indent=2, ensure_ascii=False)
        
        logger.info(f"\nProcessing report saved to: {filepath}")
    
    def _print_summary(self, report: ProcessingReport):
        """Print a summary of the processing run."""
        
        duration = (report.completed_at - report.started_at).total_seconds()
        
        logger.info("\n" + "=" * 60)
        logger.info("PROCESSING SUMMARY")
        logger.info("=" * 60)
        logger.info(f"Report: {report.report_name}")
        logger.info(f"Duration: {duration:.1f} seconds")
        logger.info(f"Total Insights: {report.total_insights}")
        logger.info(f"  ✓ Successful: {report.successful}")
        logger.info(f"  ✗ Failed: {report.failed}")
        logger.info(f"  ⚠ Validation Failed: {report.validation_failed}")
        logger.info(f"  ○ Skipped: {report.skipped}")
        logger.info(f"Success Rate: {report.success_rate:.1f}%")
        logger.info("=" * 60)
        
        # List failures for review
        failures = [r for r in report.results if r.status != ExecutionStatus.SUCCESS]
        if failures:
            logger.info("\nFailed/Skipped Insights (need review):")
            for f in failures:
                logger.info(f"  - {f.insight_id}: {f.status.value}")
                logger.info(f"    Statement: {f.statement[:60]}...")
                if f.error_message:
                    logger.info(f"    Error: {f.error_message}")
                if f.validation_message:
                    logger.info(f"    Validation: {f.validation_message}")
