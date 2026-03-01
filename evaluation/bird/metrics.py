"""
BIRD Evaluation Metrics
=======================
Implementation of BIRD benchmark metrics:
- Execution Accuracy (EX)
- Soft F1-Score
- Reward-based Valid Efficiency Score (R-VES)
"""
from dataclasses import dataclass
from typing import Any, Optional
import time


@dataclass
class EvaluationResult:
    """Result of evaluating a single question."""
    question_id: int
    db_id: str
    difficulty: str
    
    # SQL
    generated_sql: str
    gold_sql: str
    
    # Results
    pred_result: Any
    gold_result: Any
    
    # Metrics
    ex: int  # 0 or 1
    soft_f1: float  # 0.0 to 1.0
    r_ves: float  # 0.0 to 1.0
    
    # Timing
    pred_time_ms: float
    gold_time_ms: float
    
    # Status
    is_error: bool = False
    error_message: str = ""


class ExecutionAccuracy:
    """
    Execution Accuracy (EX) metric.
    
    Returns 1 if the predicted result matches the gold result, 0 otherwise.
    Uses set comparison to handle row ordering differences.
    """

    @staticmethod
    def calculate(pred_result: Any, gold_result: Any) -> int:
        """
        Calculate Execution Accuracy.
        
        Args:
            pred_result: Result from predicted SQL
            gold_result: Result from gold SQL
            
        Returns:
            1 if results match, 0 otherwise
        """
        if pred_result is None or gold_result is None:
            return 0
        
        try:
            # Convert to comparable format
            pred_set = ExecutionAccuracy._normalize_result(pred_result)
            gold_set = ExecutionAccuracy._normalize_result(gold_result)
            
            return 1 if pred_set == gold_set else 0
            
        except Exception:
            return 0

    @staticmethod
    def _normalize_result(result: Any) -> set:
        """Normalize result to a set of tuples for comparison.
        
        Handles both tuple results (SQLite style) and dict results (psycopg dict_row).
        For dicts, extracts VALUES only to match BIRD's official evaluation.
        """
        if result is None:
            return set()
        
        # Handle list of rows (typical DB result)
        if isinstance(result, list):
            normalized = []
            for row in result:
                if isinstance(row, dict):
                    # Dict row (psycopg dict_row): extract values only, sorted for consistency
                    values = [ExecutionAccuracy._normalize_cell(v) for v in row.values()]
                    normalized_row = tuple(sorted(values, key=lambda x: (x is None, str(x))))
                    normalized.append(normalized_row)
                elif isinstance(row, (list, tuple)):
                    # Tuple/list row: normalize each cell
                    normalized_row = tuple(
                        ExecutionAccuracy._normalize_cell(cell) 
                        for cell in row
                    )
                    normalized.append(normalized_row)
                else:
                    # Single value
                    normalized.append((ExecutionAccuracy._normalize_cell(row),))
            return set(normalized)
        
        return {(ExecutionAccuracy._normalize_cell(result),)}

    @staticmethod
    def _normalize_cell(value: Any) -> Any:
        """Normalize a single cell value."""
        if value is None:
            return None
        if isinstance(value, float):
            # Round floats to handle precision differences
            return round(value, 6)
        if isinstance(value, str):
            return value.strip().lower()
        return value


class SoftF1Score:
    """
    Soft F1-Score metric.
    
    Provides partial credit for results that are close but not exact.
    Calculates cell-level precision, recall, and F1.
    """

    @staticmethod
    def calculate(pred_result: Any, gold_result: Any) -> float:
        """
        Calculate Soft F1-Score.
        
        Args:
            pred_result: Result from predicted SQL
            gold_result: Result from gold SQL
            
        Returns:
            F1 score between 0.0 and 1.0
        """
        if pred_result is None and gold_result is None:
            return 1.0
        if pred_result is None or gold_result is None:
            return 0.0
        
        try:
            # Flatten to cell sets
            pred_cells = SoftF1Score._flatten_to_cells(pred_result)
            gold_cells = SoftF1Score._flatten_to_cells(gold_result)
            
            if len(pred_cells) == 0 and len(gold_cells) == 0:
                return 1.0
            if len(pred_cells) == 0 or len(gold_cells) == 0:
                return 0.0
            
            # Calculate matches
            tp = len(pred_cells & gold_cells)  # True positives (matched)
            fp = len(pred_cells - gold_cells)  # False positives (extra in pred)
            fn = len(gold_cells - pred_cells)  # False negatives (missing from pred)
            
            precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            
            if precision + recall == 0:
                return 0.0
            
            f1 = 2 * (precision * recall) / (precision + recall)
            return f1
            
        except Exception:
            return 0.0

    @staticmethod
    def _flatten_to_cells(result: Any) -> set:
        """Flatten result to a set of normalized cell values.
        
        For dicts, extracts VALUES only (ignores column names) to match BIRD evaluation.
        """
        cells = set()
        
        if result is None:
            return cells
        
        if isinstance(result, list):
            for row_idx, row in enumerate(result):
                if isinstance(row, dict):
                    # Dict row: extract values only, use sorted order for consistent col_idx
                    for col_idx, cell in enumerate(sorted(row.values(), key=lambda x: (x is None, str(x)))):
                        normalized = SoftF1Score._normalize_cell(cell)
                        cells.add((row_idx, col_idx, normalized))
                elif isinstance(row, (list, tuple)):
                    for col_idx, cell in enumerate(row):
                        normalized = SoftF1Score._normalize_cell(cell)
                        cells.add((row_idx, col_idx, normalized))
                else:
                    normalized = SoftF1Score._normalize_cell(row)
                    cells.add((row_idx, 0, normalized))
        else:
            normalized = SoftF1Score._normalize_cell(result)
            cells.add((0, 0, normalized))
        
        return cells

    @staticmethod
    def _normalize_cell(value: Any) -> Any:
        """Normalize a cell value for comparison."""
        if value is None:
            return None
        if isinstance(value, float):
            return round(value, 4)
        if isinstance(value, str):
            return value.strip().lower()
        return value


class RVES:
    """
    Reward-based Valid Efficiency Score (R-VES).
    
    Measures query efficiency based on execution time comparison.
    Only counts if the result is correct.
    """

    # Time ratio thresholds and rewards (from BIRD specification)
    REWARD_TIERS = [
        (1.0, 1.0),    # ratio >= 1.0: full reward (pred as fast or faster)
        (0.5, 0.75),   # ratio >= 0.5: 75% reward
        (0.25, 0.5),   # ratio >= 0.25: 50% reward
        (0.0, 0.25),   # ratio < 0.25: 25% reward
    ]

    @staticmethod
    def calculate(pred_time_ms: float, gold_time_ms: float, 
                  is_correct: bool) -> float:
        """
        Calculate R-VES score.
        
        Args:
            pred_time_ms: Execution time of predicted SQL in milliseconds
            gold_time_ms: Execution time of gold SQL in milliseconds
            is_correct: Whether the result is correct (EX == 1)
            
        Returns:
            R-VES score between 0.0 and 1.0
        """
        # Only count if correct
        if not is_correct:
            return 0.0
        
        # Handle edge cases
        if pred_time_ms <= 0:
            return 0.0
        if gold_time_ms <= 0:
            gold_time_ms = 1.0  # Default to 1ms
        
        # Calculate time ratio (gold / pred)
        # Higher ratio = pred is faster
        time_ratio = gold_time_ms / pred_time_ms
        
        # Assign reward based on tier
        for threshold, reward in RVES.REWARD_TIERS:
            if time_ratio >= threshold:
                return reward
        
        return 0.25  # Minimum reward


class EvaluationMetrics:
    """
    Combined evaluation metrics calculator.
    """

    def __init__(self):
        self.ex = ExecutionAccuracy()
        self.soft_f1 = SoftF1Score()
        self.r_ves = RVES()

    def evaluate(self, question_id: int, db_id: str, difficulty: str,
                 generated_sql: str, gold_sql: str,
                 pred_result: Any, gold_result: Any,
                 pred_time_ms: float, gold_time_ms: float,
                 is_error: bool = False, error_message: str = "") -> EvaluationResult:
        """
        Evaluate a single question and return all metrics.
        """
        if is_error:
            return EvaluationResult(
                question_id=question_id,
                db_id=db_id,
                difficulty=difficulty,
                generated_sql=generated_sql,
                gold_sql=gold_sql,
                pred_result=pred_result,
                gold_result=gold_result,
                ex=0,
                soft_f1=0.0,
                r_ves=0.0,
                pred_time_ms=pred_time_ms,
                gold_time_ms=gold_time_ms,
                is_error=True,
                error_message=error_message
            )
        
        ex_score = self.ex.calculate(pred_result, gold_result)
        f1_score = self.soft_f1.calculate(pred_result, gold_result)
        ves_score = self.r_ves.calculate(pred_time_ms, gold_time_ms, ex_score == 1)
        
        return EvaluationResult(
            question_id=question_id,
            db_id=db_id,
            difficulty=difficulty,
            generated_sql=generated_sql,
            gold_sql=gold_sql,
            pred_result=pred_result,
            gold_result=gold_result,
            ex=ex_score,
            soft_f1=f1_score,
            r_ves=ves_score,
            pred_time_ms=pred_time_ms,
            gold_time_ms=gold_time_ms,
            is_error=False,
            error_message=""
        )

    @staticmethod
    def aggregate_results(results: list[EvaluationResult]) -> dict:
        """
        Aggregate results from multiple questions.
        
        Returns:
            Dictionary with overall metrics and breakdown by difficulty
        """
        if not results:
            return {}
        
        total = len(results)
        
        # Overall metrics
        overall_ex = sum(r.ex for r in results) / total
        overall_f1 = sum(r.soft_f1 for r in results) / total
        
        # R-VES only for correct results
        correct_results = [r for r in results if r.ex == 1]
        overall_ves = sum(r.r_ves for r in correct_results) / len(correct_results) if correct_results else 0.0
        
        # Breakdown by difficulty
        difficulties = ["simple", "moderate", "challenging"]
        by_difficulty = {}
        
        for diff in difficulties:
            diff_results = [r for r in results if r.difficulty == diff]
            if diff_results:
                by_difficulty[diff] = {
                    "count": len(diff_results),
                    "ex": sum(r.ex for r in diff_results) / len(diff_results) * 100,
                    "soft_f1": sum(r.soft_f1 for r in diff_results) / len(diff_results) * 100,
                }
        
        # Error analysis
        errors = [r for r in results if r.is_error]
        
        return {
            "total_questions": total,
            "overall": {
                "ex_accuracy": overall_ex * 100,
                "soft_f1": overall_f1 * 100,
                "r_ves": overall_ves * 100,
                "correct_count": sum(r.ex for r in results),
            },
            "by_difficulty": by_difficulty,
            "errors": {
                "count": len(errors),
                "percentage": len(errors) / total * 100
            }
        }


if __name__ == "__main__":
    # Test metrics
    metrics = EvaluationMetrics()
    
    # Test case 1: Exact match
    result1 = [(1, "John", 100), (2, "Jane", 200)]
    result2 = [(1, "John", 100), (2, "Jane", 200)]
    
    ex = ExecutionAccuracy.calculate(result1, result2)
    f1 = SoftF1Score.calculate(result1, result2)
    print(f"Exact match - EX: {ex}, F1: {f1}")
    
    # Test case 2: Partial match
    result3 = [(1, "John", 100), (2, "Jane", 300)]  # Different value
    ex = ExecutionAccuracy.calculate(result1, result3)
    f1 = SoftF1Score.calculate(result1, result3)
    print(f"Partial match - EX: {ex}, F1: {f1:.2f}")
    
    # Test case 3: R-VES
    ves = RVES.calculate(50.0, 100.0, True)  # Pred is faster
    print(f"R-VES (faster): {ves}")
    
    ves = RVES.calculate(200.0, 100.0, True)  # Pred is slower
    print(f"R-VES (slower): {ves}")
