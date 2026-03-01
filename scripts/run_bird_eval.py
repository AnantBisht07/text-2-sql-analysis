"""
BIRD Benchmark Evaluation Script for AgentOS
=============================================

This script runs the BIRD benchmark evaluation on the AgentOS SQL agent.
It tests the agent on California Schools database (30 questions) and
generates comprehensive logs and metrics.

Usage:
    python -m scripts.run_bird_eval --dataset california_schools
"""
import argparse
import os
import sys
from pathlib import Path
from typing import Any

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from evaluation.bird.loader import BIRDLoader
from evaluation.bird.runner import BIRDEvaluationRunner, EvaluationConfig
from evaluation.logging import EvaluationLogger


def create_agent_function(dataset_name: str):
    """
    Create a function that calls the AgentOS SQL agent.
    
    Returns a function that takes a question and returns the agent's response.
    """
    # Import AgentOS components
    try:
        from agents.sql.multi_dataset_agent import create_multi_dataset_agent, set_active_dataset
    except ImportError as e:
        print(f"Error importing AgentOS components: {e}")
        print("Make sure you're running from the agentos-railway directory")
        sys.exit(1)
    
    # Create agent and switch to the BIRD dataset
    try:
        agent = create_multi_dataset_agent(initial_dataset=dataset_name)
        print(f"Created agent with dataset: {dataset_name}")
    except Exception as e:
        print(f"Error creating agent: {e}")
        print("Falling back to default dataset...")
        agent = create_multi_dataset_agent()
    
    def agent_fn(question: str) -> Any:
        """Call the agent and return its response object."""
        try:
            # Return the full response object, not just content
            return agent.run(question)
        except Exception as e:
            return f"Error: {e}"
    
    return agent_fn


def create_sql_executor(database_url: str = None):
    """
    Create a function that executes SQL and returns (result, time_ms).
    """
    import time
    
    if database_url is None:
        database_url = os.getenv("DATABASE_URL")
    
    if not database_url:
        try:
            from db.url import get_db_url
            database_url = get_db_url()
        except ImportError:
            pass

    if not database_url:
        print("Error: DATABASE_URL not set")
        print("Please set the DATABASE_URL environment variable")
        sys.exit(1)
    
    # Fix for SQLAlchemy URL formats (postgresql+psycopg:// -> postgresql://)
    if database_url.startswith("postgresql+"):
        database_url = database_url.split("+")[0] + database_url[database_url.find(":"):]
    
    # Try importing psycopg (v3) or psycopg2 (v2)
    try:
        import psycopg
        from psycopg.rows import dict_row
        DB_DRIVER = "psycopg"
    except ImportError:
        try:
            import psycopg2
            from psycopg2.extras import RealDictCursor
            DB_DRIVER = "psycopg2"
        except ImportError:
            print("Error: neither psycopg (v3) nor psycopg2 installed")
            print("Run: pip install psycopg[binary] or pip install psycopg2-binary")
            sys.exit(1)
    
    def execute_sql(sql: str) -> tuple:
        """Execute SQL and return (result, time_ms)."""
        start_time = time.time()
        result = []
        
        try:
            if DB_DRIVER == "psycopg":
                # psycopg v3
                # Use options to set search_path reliably at connection time
                with psycopg.connect(
                    database_url, 
                    row_factory=dict_row,
                    options="-c search_path=bird_california_schools,public"
                ) as conn:
                    with conn.cursor() as cursor:
                        cursor.execute(sql)
                        if sql.strip().upper().startswith("SELECT"):
                            result = cursor.fetchall()
            else:
                # psycopg2 v2
                # Use options argument
                conn = psycopg2.connect(
                    database_url,
                    options="-c search_path=bird_california_schools,public"
                )
                cursor = conn.cursor(cursor_factory=RealDictCursor)
                try:
                    cursor.execute(sql)
                    if sql.strip().upper().startswith("SELECT"):
                        result = cursor.fetchall()
                finally:
                    cursor.close()
                    conn.close()
            
            elapsed_ms = (time.time() - start_time) * 1000
            return result, elapsed_ms
            
        except Exception as e:
            # Re-raise to let the runner handle it
            raise e
    
    return execute_sql


def run_mock_evaluation():
    """
    Run a mock evaluation to test the framework without connecting to a real agent.
    """
    print("\n" + "="*60)
    print("MOCK EVALUATION MODE")
    print("Testing evaluation framework without real agent")
    print("="*60 + "\n")
    
    # Load questions
    loader = BIRDLoader()
    questions = loader.load_questions("california_schools")
    print(f"Loaded {len(questions)} questions")
    
    # Show sample questions
    print("\nSample questions:")
    for q in questions[:3]:
        print(f"  Q{q.question_id} ({q.difficulty}): {q.question[:60]}...")
    
    # Show difficulty distribution
    print(f"\nDifficulty distribution: {loader.get_difficulty_distribution(questions)}")
    
    # Test logger
    print("\nTesting logger...")
    with EvaluationLogger("mock_test") as logger:
        logger.log_question_start(1, "Test question", "simple")
        logger.log_kb_hit(1, "test query", ["result1"], 1)
        logger.log_sql_generated(1, "Test question", "SELECT 1", "SELECT 1")
        logger.log_execution_result(1, "SELECT 1", "SELECT 1", [(1,)], [(1,)], 10, 10, True)
        print(f"  Logs saved to: {logger.log_dir}")
    
    # Test metrics
    print("\nTesting metrics...")
    from evaluation.bird.metrics import EvaluationMetrics
    metrics = EvaluationMetrics()
    
    result = metrics.evaluate(
        question_id=1,
        db_id="california_schools",
        difficulty="simple",
        generated_sql="SELECT 1",
        gold_sql="SELECT 1",
        pred_result=[(1,)],
        gold_result=[(1,)],
        pred_time_ms=10,
        gold_time_ms=10
    )
    print(f"  EX: {result.ex}, F1: {result.soft_f1:.2f}, R-VES: {result.r_ves:.2f}")
    
    print("\n" + "="*60)
    print("Mock evaluation complete!")
    print("="*60)


def main():
    parser = argparse.ArgumentParser(
        description="Run BIRD benchmark evaluation on AgentOS"
    )
    parser.add_argument(
        "--dataset", 
        type=str, 
        default="california_schools",
        help="Dataset to evaluate on (default: california_schools)"
    )
    parser.add_argument(
        "--use-evidence",
        action="store_true",
        help="Include BIRD evidence hints in prompts"
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Run mock evaluation without real agent"
    )
    parser.add_argument(
        "--database-url",
        type=str,
        default=None,
        help="PostgreSQL database URL"
    )
    
    args = parser.parse_args()
    
    # Run mock evaluation if requested
    if args.mock:
        run_mock_evaluation()
        return
    
    print("\n" + "="*60)
    print("BIRD BENCHMARK EVALUATION")
    print("="*60)
    print(f"Dataset: {args.dataset}")
    print(f"Use evidence: {args.use_evidence}")
    print("="*60 + "\n")
    
    # Create configuration
    config = EvaluationConfig(
        dataset_name=args.dataset,
        dialect="postgresql",
        use_evidence=args.use_evidence
    )
    
    # Create runner
    runner = BIRDEvaluationRunner(config)
    
    # Create agent function and SQL executor
    agent_fn = create_agent_function(f"bird_{args.dataset}")
    execute_sql = create_sql_executor(args.database_url)
    
    # Run evaluation
    summary = runner.run(agent_fn, execute_sql)
    
    print("\nEvaluation complete!")
    print(f"Results saved to: {summary['evaluation']['log_directory']}")


if __name__ == "__main__":
    main()
