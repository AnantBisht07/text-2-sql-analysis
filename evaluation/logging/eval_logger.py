"""
Evaluation Logger
=================
Comprehensive logging system for BIRD evaluation.
Logs KB hits, tool calls, reasoning, SQL generation, and failures.
"""
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Optional


class EvaluationLogger:
    """
    Logger for BIRD evaluation that creates structured log files.
    
    Creates the following logs:
    - kb_hits.log: Knowledge base search results
    - tool_calls.log: All tool invocations
    - reasoning.log: ReasoningTools output
    - sql_generated.log: Generated SQL queries
    - sql_failures.log: Failed SQL executions
    - execution_details.log: Timing and results
    """

    def __init__(self, dataset_name: str, base_dir: Optional[Path] = None):
        """
        Initialize the logger.
        
        Args:
            dataset_name: Name of the dataset being evaluated
            base_dir: Base directory for logs. Defaults to evaluation_logs/
        """
        if base_dir is None:
            base_dir = Path(__file__).parent.parent.parent / "evaluation_logs"
        
        # Create timestamped directory
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_dir = base_dir / f"{dataset_name}_{timestamp}"
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        self.dataset_name = dataset_name
        self.timestamp = timestamp
        
        # Initialize log files
        self._init_log_files()
        
        # Track statistics
        self.stats = {
            "total_questions": 0,
            "kb_hits": 0,
            "tool_calls": 0,
            "sql_generated": 0,
            "sql_failures": 0,
            "correct": 0,
        }

    def _init_log_files(self):
        """Initialize the log file handles."""
        self.kb_hits_log = open(self.log_dir / "kb_hits.log", "w", encoding="utf-8")
        self.tool_calls_log = open(self.log_dir / "tool_calls.log", "w", encoding="utf-8")
        self.reasoning_log = open(self.log_dir / "reasoning.log", "w", encoding="utf-8")
        self.sql_generated_log = open(self.log_dir / "sql_generated.log", "w", encoding="utf-8")
        self.sql_failures_log = open(self.log_dir / "sql_failures.log", "w", encoding="utf-8")
        self.execution_log = open(self.log_dir / "execution_details.log", "w", encoding="utf-8")
        
        # Write headers
        self._write_header(self.kb_hits_log, "Knowledge Base Hits Log")
        self._write_header(self.tool_calls_log, "Tool Calls Log")
        self._write_header(self.reasoning_log, "Reasoning Log")
        self._write_header(self.sql_generated_log, "Generated SQL Log")
        self._write_header(self.sql_failures_log, "SQL Failures Log")
        self._write_header(self.execution_log, "Execution Details Log")

    def _write_header(self, file, title: str):
        """Write header to a log file."""
        file.write(f"{'='*60}\n")
        file.write(f"{title}\n")
        file.write(f"Dataset: {self.dataset_name}\n")
        file.write(f"Timestamp: {self.timestamp}\n")
        file.write(f"{'='*60}\n\n")
        file.flush()

    def _timestamp(self) -> str:
        """Get current timestamp string."""
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def log_question_start(self, question_id: int, question: str, difficulty: str):
        """Log the start of a question evaluation."""
        self.stats["total_questions"] += 1
        
        # Log in all relevant files
        separator = f"\n{'─'*60}\n"
        header = f"[Q{question_id:02d}] Difficulty: {difficulty}\nQuestion: {question}\n"
        
        self.kb_hits_log.write(separator + header)
        self.tool_calls_log.write(separator + header)
        self.reasoning_log.write(separator + header)
        self.sql_generated_log.write(separator + header)
        self.execution_log.write(separator + header)

    def log_kb_hit(self, question_id: int, query: str, results: list[Any], 
                   num_results: int = 0):
        """Log knowledge base search results."""
        self.stats["kb_hits"] += 1
        
        log_entry = f"[{self._timestamp()}] Q{question_id:02d}\n"
        log_entry += f"  Query: {query}\n"
        log_entry += f"  Results: {num_results} hits\n"
        
        for i, result in enumerate(results[:5]):  # Log top 5
            result_str = str(result)[:200]
            log_entry += f"  Hit {i+1}: {result_str}...\n"
        
        log_entry += "\n"
        self.kb_hits_log.write(log_entry)
        self.kb_hits_log.flush()

    def log_tool_call(self, question_id: int, tool_name: str, 
                      input_data: Any, output_data: Any = None,
                      duration_ms: float = 0):
        """Log a tool call."""
        self.stats["tool_calls"] += 1
        
        log_entry = f"[{self._timestamp()}] Q{question_id:02d}\n"
        log_entry += f"  Tool: {tool_name}\n"
        log_entry += f"  Duration: {duration_ms:.2f}ms\n"
        log_entry += f"  Input: {str(input_data)[:300]}\n"
        
        if output_data:
            output_str = str(output_data)[:500]
            log_entry += f"  Output: {output_str}\n"
        
        log_entry += "\n"
        self.tool_calls_log.write(log_entry)
        self.tool_calls_log.flush()

    def log_reasoning(self, question_id: int, reasoning_input: str, 
                      reasoning_output: str):
        """Log ReasoningTools output."""
        log_entry = f"[{self._timestamp()}] Q{question_id:02d}\n"
        log_entry += f"  Input:\n    {reasoning_input[:500]}\n"
        log_entry += f"  Output:\n    {reasoning_output[:1000]}\n"
        log_entry += "\n"
        
        self.reasoning_log.write(log_entry)
        self.reasoning_log.flush()

    def log_sql_generated(self, question_id: int, question: str, 
                          generated_sql: str, gold_sql: str):
        """Log generated SQL."""
        self.stats["sql_generated"] += 1
        
        log_entry = f"[Q{question_id:02d}]\n"
        log_entry += f"Question: {question}\n\n"
        log_entry += f"Generated SQL:\n{generated_sql}\n\n"
        log_entry += f"Gold SQL:\n{gold_sql}\n"
        log_entry += f"\n{'─'*40}\n"
        
        self.sql_generated_log.write(log_entry)
        self.sql_generated_log.flush()

    def log_sql_failure(self, question_id: int, question: str,
                        generated_sql: str, error_type: str, 
                        error_message: str, hint: str = ""):
        """Log SQL execution failure."""
        self.stats["sql_failures"] += 1
        
        log_entry = f"[Q{question_id:02d}]\n"
        log_entry += f"Question: {question}\n\n"
        log_entry += f"Generated SQL:\n{generated_sql}\n\n"
        log_entry += f"Error Type: {error_type}\n"
        log_entry += f"Error Message: {error_message}\n"
        
        if hint:
            log_entry += f"Hint: {hint}\n"
        
        log_entry += f"\n{'─'*40}\n"
        
        self.sql_failures_log.write(log_entry)
        self.sql_failures_log.flush()

    def log_execution_result(self, question_id: int, 
                             generated_sql: str, gold_sql: str,
                             pred_result: Any, gold_result: Any,
                             pred_time_ms: float, gold_time_ms: float,
                             is_correct: bool):
        """Log execution results."""
        if is_correct:
            self.stats["correct"] += 1
        
        status = "✅ CORRECT" if is_correct else "❌ INCORRECT"
        
        log_entry = f"[{self._timestamp()}] Q{question_id:02d} {status}\n"
        log_entry += f"  Predicted time: {pred_time_ms:.2f}ms\n"
        log_entry += f"  Gold time: {gold_time_ms:.2f}ms\n"
        log_entry += f"  Predicted result: {str(pred_result)[:200]}\n"
        log_entry += f"  Gold result: {str(gold_result)[:200]}\n"
        log_entry += "\n"
        
        self.execution_log.write(log_entry)
        self.execution_log.flush()

    def generate_summary(self) -> dict:
        """Generate summary statistics."""
        summary = {
            "dataset": self.dataset_name,
            "timestamp": self.timestamp,
            "log_directory": str(self.log_dir),
            "statistics": self.stats,
            "accuracy": self.stats["correct"] / max(self.stats["total_questions"], 1) * 100
        }
        
        # Write summary to JSON
        summary_path = self.log_dir / "summary.json"
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        
        return summary

    def close(self):
        """Close all log files."""
        self.kb_hits_log.close()
        self.tool_calls_log.close()
        self.reasoning_log.close()
        self.sql_generated_log.close()
        self.sql_failures_log.close()
        self.execution_log.close()
        
        # Generate final summary
        self.generate_summary()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


if __name__ == "__main__":
    # Test the logger
    with EvaluationLogger("test_dataset") as logger:
        logger.log_question_start(1, "What is the average SAT score?", "simple")
        logger.log_kb_hit(1, "SAT score average", ["result1", "result2"], 2)
        logger.log_tool_call(1, "search_dataset_knowledge", "SAT score", "2 results", 150.5)
        logger.log_sql_generated(1, "What is the average SAT score?",
                                  "SELECT AVG(score) FROM sat", 
                                  "SELECT AVG(score) FROM satscores")
        logger.log_execution_result(1, 
                                     "SELECT AVG(score) FROM sat",
                                     "SELECT AVG(score) FROM satscores",
                                     [1200.5], [1200.5],
                                     50.2, 45.1, True)
        
        summary = logger.generate_summary()
        print(f"Summary: {summary}")
        print(f"Logs saved to: {logger.log_dir}")
