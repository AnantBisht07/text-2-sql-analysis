"""
BIRD Evaluation Runner
======================
Main runner that orchestrates the evaluation process.
"""
import json
import re
import time
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from .loader import BIRDLoader, BIRDQuestion
from .metrics import EvaluationMetrics, EvaluationResult
from ..logging import EvaluationLogger


@dataclass
class EvaluationConfig:
    """Configuration for evaluation run."""
    dataset_name: str = "california_schools"
    dialect: str = "postgresql"
    timeout_seconds: float = 30.0
    use_evidence: bool = False  # Whether to include BIRD's evidence hints
    log_dir: Optional[Path] = None


class BIRDEvaluationRunner:
    """
    Runner for BIRD benchmark evaluation.
    
    Evaluates an AgentOS agent on BIRD questions and generates
    comprehensive logs and metrics.
    """

    def __init__(self, config: EvaluationConfig):
        """
        Initialize the runner.
        
        Args:
            config: Evaluation configuration
        """
        self.config = config
        self.loader = BIRDLoader()
        self.metrics = EvaluationMetrics()
        self.results: list[EvaluationResult] = []

    def run(self, agent_fn, execute_sql_fn) -> dict:
        """
        Run the evaluation.
        
        Args:
            agent_fn: Function that takes a question string and returns agent response
            execute_sql_fn: Function that executes SQL and returns (result, time_ms)
        
        Returns:
            Dictionary with evaluation results
        """
        # Load questions
        questions = self.loader.load_questions(self.config.dataset_name)
        print(f"Loaded {len(questions)} questions for {self.config.dataset_name}")
        
        # Initialize logger
        with EvaluationLogger(
            f"bird_{self.config.dataset_name}",
            self.config.log_dir
        ) as logger:
            
            # Evaluate each question
            for i, question in enumerate(questions):
                print(f"[{i+1}/{len(questions)}] Q{question.question_id}: {question.difficulty}")
                
                result = self._evaluate_single(
                    question, agent_fn, execute_sql_fn, logger
                )
                self.results.append(result)
            
            # Generate summary
            summary = self._generate_summary(logger)
            
            print(f"\n{'='*60}")
            print(f"Evaluation Complete!")
            print(f"{'='*60}")
            print(f"Logs saved to: {logger.log_dir}")
            
            return summary

    def _evaluate_single(
        self, 
        question: BIRDQuestion,
        agent_fn,
        execute_sql_fn,
        logger: EvaluationLogger
    ) -> EvaluationResult:
        """Evaluate a single question."""
        
        # Log question start
        logger.log_question_start(
            question.question_id, 
            question.question, 
            question.difficulty
        )
        
        # Prepare prompt
        prompt = self._prepare_prompt(question)
        
        try:
            # Call agent
            start_time = time.time()
            response = agent_fn(prompt)
            agent_time = (time.time() - start_time) * 1000
            
            # Log tool calls if available
            if hasattr(response, 'tool_calls') and response.tool_calls:
                for tc in response.tool_calls:
                    # Handle tool call object
                    tool_name = getattr(tc, 'tool_name', str(tc))
                    tool_args = getattr(tc, 'tool_args', {})
                    logger.log_tool_call(
                        question.question_id,
                        tool_name,
                        tool_args,
                        "See execution logs",
                        0
                    )

            # Extract SQL from response
            generated_sql = self._extract_sql(response)
            
            if not generated_sql:
                response_preview = str(response)
                # If it's an object, try to get helpful string representation
                if hasattr(response, 'content'):
                    response_preview = str(response.content)
                elif hasattr(response, 'messages') and response.messages:
                    response_preview = str(response.messages[-1])

                logger.log_sql_failure(
                    question.question_id,
                    question.question,
                    response_preview[:500],
                    "sql_extraction_failed",
                    "Could not extract SQL from agent response (checked tool calls and text)"
                )
                return self._error_result(question, "", "SQL extraction failed")
            
            # Log generated SQL
            logger.log_sql_generated(
                question.question_id,
                question.question,
                generated_sql,
                question.gold_sql
            )
            
            # Execute predicted SQL
            try:
                pred_result, pred_time = execute_sql_fn(generated_sql)
            except Exception as e:
                logger.log_sql_failure(
                    question.question_id,
                    question.question,
                    generated_sql,
                    type(e).__name__,
                    str(e)
                )
                return self._error_result(question, generated_sql, str(e))
            
            # Execute gold SQL
            try:
                gold_result, gold_time = execute_sql_fn(question.gold_sql)
            except Exception as e:
                # Gold SQL shouldn't fail
                logger.log_sql_failure(
                    question.question_id,
                    question.question,
                    question.gold_sql,
                    f"GOLD_SQL_ERROR: {type(e).__name__}",
                    str(e)
                )
                gold_result = None
                gold_time = 0
            
            # Calculate metrics
            result = self.metrics.evaluate(
                question_id=question.question_id,
                db_id=question.db_id,
                difficulty=question.difficulty,
                generated_sql=generated_sql,
                gold_sql=question.gold_sql,
                pred_result=pred_result,
                gold_result=gold_result,
                pred_time_ms=pred_time,
                gold_time_ms=gold_time
            )
            
            # Log execution result
            logger.log_execution_result(
                question.question_id,
                generated_sql,
                question.gold_sql,
                pred_result,
                gold_result,
                pred_time,
                gold_time,
                result.ex == 1
            )
            
            status = "✅" if result.ex == 1 else "❌"
            print(f"  {status} EX={result.ex} F1={result.soft_f1:.2f}")
            
            return result
            
        except Exception as e:
            logger.log_sql_failure(
                question.question_id,
                question.question,
                "",
                type(e).__name__,
                str(e)
            )
            return self._error_result(question, "", str(e))

    def _prepare_prompt(self, question: BIRDQuestion) -> str:
        """Prepare the question prompt for the agent."""
        prompt = question.question
        
        # Optionally include evidence
        if self.config.use_evidence and question.evidence:
            prompt = f"{question.question}\n\nHint: {question.evidence}"
        
        return prompt

    def _extract_sql(self, response: Any) -> Optional[str]:
        """Extract SQL from agent response."""
        if response is None:
            return None
            
        # 0. Check message history (The Truth™)
        if hasattr(response, 'messages') and response.messages:
            # Iterate backwards through messages to find the last SQL execution
            for msg in reversed(response.messages):
                if hasattr(msg, 'tool_calls') and msg.tool_calls:
                    for tc in reversed(msg.tool_calls):
                        # Handle different tool call structures (dict/obj)
                        if isinstance(tc, dict):
                            tool_name = tc.get('tool_name') or tc.get('name') or tc.get('function', {}).get('name')
                            # Arguments can be dict or string JSON
                            tool_args = tc.get('tool_args') or tc.get('args') or tc.get('arguments') or tc.get('function', {}).get('arguments') or {}
                        else:
                            tool_name = getattr(tc, 'tool_name', getattr(tc, 'name', ''))
                            tool_args = getattr(tc, 'tool_args', getattr(tc, 'args', {}))

                        if tool_name == 'run_sql_query':
                            # Parse arguments if string
                            if isinstance(tool_args, str):
                                try:
                                    import json
                                    tool_args = json.loads(tool_args)
                                except:
                                    pass
                            
                            # Check for query/sql argument
                            if isinstance(tool_args, dict):
                                if 'query' in tool_args:
                                    return tool_args['query']
                                if 'sql' in tool_args:
                                    return tool_args['sql']
                            elif hasattr(tool_args, 'query'):
                                return tool_args.query
                            elif hasattr(tool_args, 'sql'):
                                return tool_args.sql

        # 1. Check for tool calls in top-level response (Legacy/Direct)
        if hasattr(response, 'tool_calls') and response.tool_calls:
             # ... (Keep existing logic just in case)
             pass
        
        # 2. Check content string
        response_str = ""
        if hasattr(response, 'content'):
            response_str = str(response.content)
        else:
            response_str = str(response)
        
        # Try to find SQL in code blocks
        code_block_pattern = r"```(?:sql)?\s*([\s\S]*?)```"
        matches = re.findall(code_block_pattern, response_str, re.IGNORECASE)
        if matches:
            return matches[-1].strip()  # Return last SQL block
        
        # Try to find SELECT statement
        select_pattern = r"(SELECT[\s\S]*?(?:;|$))"
        matches = re.findall(select_pattern, response_str, re.IGNORECASE)
        if matches:
            return matches[-1].strip()
        
        # Return full response if it looks like SQL
        if response_str.strip().upper().startswith("SELECT"):
            return response_str.strip()
        
        return None

    def _error_result(self, question: BIRDQuestion, 
                      generated_sql: str, error: str) -> EvaluationResult:
        """Create an error result."""
        return EvaluationResult(
            question_id=question.question_id,
            db_id=question.db_id,
            difficulty=question.difficulty,
            generated_sql=generated_sql,
            gold_sql=question.gold_sql,
            pred_result=None,
            gold_result=None,
            ex=0,
            soft_f1=0.0,
            r_ves=0.0,
            pred_time_ms=0,
            gold_time_ms=0,
            is_error=True,
            error_message=error
        )

    def _generate_summary(self, logger: EvaluationLogger) -> dict:
        """Generate evaluation summary."""
        # Aggregate metrics
        aggregated = EvaluationMetrics.aggregate_results(self.results)
        
        # Create summary
        summary = {
            "evaluation": {
                "dataset": self.config.dataset_name,
                "dialect": self.config.dialect,
                "timestamp": datetime.now().isoformat(),
                "use_evidence": self.config.use_evidence,
                "log_directory": str(logger.log_dir)
            },
            "metrics": aggregated,
            "results": [
                {
                    "question_id": r.question_id,
                    "difficulty": r.difficulty,
                    "ex": r.ex,
                    "soft_f1": r.soft_f1,
                    "r_ves": r.r_ves,
                    "is_error": r.is_error
                }
                for r in self.results
            ]
        }
        
        # Save summary to log directory
        summary_path = logger.log_dir / "summary_report.json"
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        
        # Print summary
        self._print_summary(aggregated)
        
        return summary

    def _print_summary(self, aggregated: dict):
        """Print formatted summary."""
        print(f"\n{'='*60}")
        print("EVALUATION SUMMARY")
        print(f"{'='*60}")
        
        overall = aggregated.get("overall", {})
        print(f"\nOverall Results ({aggregated.get('total_questions', 0)} questions):")
        print(f"  Execution Accuracy (EX): {overall.get('ex_accuracy', 0):.1f}%")
        print(f"  Soft F1-Score:           {overall.get('soft_f1', 0):.1f}%")
        print(f"  R-VES (Efficiency):      {overall.get('r_ves', 0):.1f}%")
        print(f"  Correct:                 {overall.get('correct_count', 0)}/{aggregated.get('total_questions', 0)}")
        
        print(f"\nBy Difficulty:")
        for diff, stats in aggregated.get("by_difficulty", {}).items():
            print(f"  {diff.capitalize():12} EX: {stats.get('ex', 0):.1f}%  ({stats.get('count', 0)} questions)")
        
        errors = aggregated.get("errors", {})
        if errors.get("count", 0) > 0:
            print(f"\nErrors: {errors.get('count', 0)} ({errors.get('percentage', 0):.1f}%)")


if __name__ == "__main__":
    # Configuration test
    config = EvaluationConfig(
        dataset_name="california_schools",
        dialect="postgresql",
        use_evidence=False
    )
    
    runner = BIRDEvaluationRunner(config)
    print(f"Runner initialized for {config.dataset_name}")
