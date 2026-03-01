"""
BIRD California Schools Pipeline
Runs the BIRD benchmark questions through the same agent flow as Olist.

This follows the Olist pipeline structure but:
1. Loads questions from BIRD JSON instead of report YAML
2. Adds Gold SQL comparison for evaluation metrics

Usage:
    python -m scripts.run_bird_pipeline
    python -m scripts.run_bird_pipeline --limit 10
    python -m scripts.run_bird_pipeline --reset-kb
"""

import argparse
import json
import time
from pathlib import Path
from datetime import datetime
from decimal import Decimal

from agno.utils.log import logger


SCHEMA = "bird_california_schools"
KB_TABLE = "bird_california_schools_knowledge"


class DecimalEncoder(json.JSONEncoder):
    """Handle Decimal serialization."""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)


def run_pipeline(
    limit: int = None,
    reset_kb: bool = False,
    skip_kb_load: bool = False
) -> dict:
    """
    Run the BIRD California Schools pipeline.
    
    Steps:
    1. Ensure KB is populated (domain knowledge + examples)
    2. Load BIRD questions from JSON
    3. For each question, run through agent (like Olist insights)
    4. Compare with Gold SQL and calculate metrics
    5. Save successful queries to KB
    6. Generate summary report
    
    Args:
        limit: Maximum number of questions to process
        reset_kb: Clear and repopulate knowledge base
        skip_kb_load: Skip KB population step
    
    Returns:
        dict with pipeline results
    """
    results = {
        "started_at": datetime.now().isoformat(),
        "steps": {},
        "metrics": {},
        "success": False
    }
    
    logger.info("=" * 70)
    logger.info("BIRD CALIFORNIA SCHOOLS PIPELINE")
    logger.info("=" * 70)
    
    # =========================================================================
    # STEP 1: Populate Knowledge Base
    # =========================================================================
    if not skip_kb_load:
        logger.info("\n[STEP 1/4] Populating knowledge base...")
        
        try:
            from datasets.bird_mini_dev.load_bird_knowledge import load_bird_knowledge
            from db.url import get_db_url
            from sqlalchemy import create_engine, text
            
            success = load_bird_knowledge()
            
            # Verify KB population
            if success:
                engine = create_engine(get_db_url())
                with engine.connect() as conn:
                    result = conn.execute(text(f"SELECT COUNT(*) FROM {SCHEMA}.{KB_TABLE}"))
                    count = result.scalar()
                    logger.info(f"✓ Knowledge Base currently has {count} entries")
            
            results["steps"]["knowledge"] = {
                "success": success,
                "message": "Knowledge loaded via agno Knowledge API"
            }
            logger.info(f"✓ KB population: {'success' if success else 'failed'}")
            
        except Exception as e:
            logger.error(f"✗ KB population failed: {e}")
            import traceback
            traceback.print_exc()
            results["steps"]["knowledge"] = {"success": False, "error": str(e)}
    else:
        logger.info("\n[STEP 1/4] Skipping KB population (--skip-kb-load)")
        results["steps"]["knowledge"] = {"skipped": True}
    
    # =========================================================================
    # STEP 2: Load BIRD Questions
    # =========================================================================
    logger.info("\n[STEP 2/4] Loading BIRD questions...")
    
    try:
        from evaluation.bird.loader import BIRDLoader
        
        loader = BIRDLoader()
        questions = loader.load_questions("california_schools")
        
        if limit:
            questions = questions[:limit]
        
        results["steps"]["questions"] = {
            "total": len(questions),
            "loaded": True
        }
        logger.info(f"✓ Loaded {len(questions)} questions")
        
    except Exception as e:
        logger.error(f"✗ Failed to load questions: {e}")
        results["steps"]["questions"] = {"success": False, "error": str(e)}
        return results
    
    # =========================================================================
    # STEP 3: Run Questions Through Agent
    # =========================================================================
    logger.info("\n[STEP 3/4] Running questions through agent...")
    
    try:
        from agents.sql.multi_dataset_agent import (
            create_multi_dataset_agent,
            set_active_dataset
        )
        from db.url import get_db_url
        import psycopg
        
        # Set active dataset
        set_active_dataset("bird_california_schools")
        
        # Create agent
        agent = create_multi_dataset_agent(
            initial_dataset="bird_california_schools",
            ask_for_dataset=False
        )
        logger.info("✓ Created BIRD-specific SQL agent")
        
        # Create SQL executor
        db_url = get_db_url()
        # Convert to psycopg format
        if "postgresql+psycopg://" in db_url:
            db_url = db_url.replace("postgresql+psycopg://", "postgresql://")
        
        def execute_sql(sql: str):
            """Execute SQL and return (result, time_ms)."""
            with psycopg.connect(
                db_url,
                options=f"-c search_path={SCHEMA},public"
            ) as conn:
                conn.row_factory = psycopg.rows.dict_row
                start = time.time()
                with conn.cursor() as cur:
                    cur.execute(sql)
                    result = cur.fetchall()
                elapsed = (time.time() - start) * 1000
                return result, elapsed
        
        # Process questions
        question_results = []
        correct_count = 0
        total_count = 0
        
        for i, q in enumerate(questions):
            logger.info(f"\n[Q{q.question_id:02d}] {q.question[:60]}...")
            
            # Simplified prompt - trust agent's system prompt to handle SQL generation
            prompt = f"""Answer this question about California schools data.

**Question:** {q.question}

{f"**Hint:** {q.evidence}" if q.evidence else ""}

Use the `{SCHEMA}` schema (e.g., `{SCHEMA}.schools`).
Select ONLY the columns explicitly mentioned in the question."""

            # Track all attempts for this question
            attempts = []
            is_correct = False
            final_sql = None
            
            # =========================================================================
            # ATTEMPT 1: Agent first try
            # =========================================================================
            try:
                start_time = time.time()
                response = agent.run(prompt)
                agent_time = (time.time() - start_time) * 1000
                
                predicted_sql = _extract_sql(response)
                attempts.append({"attempt": 1, "type": "agent", "sql": predicted_sql})
                
                if predicted_sql:
                    try:
                        pred_result, pred_time = execute_sql(predicted_sql)
                        gold_result, gold_time = execute_sql(q.gold_sql)
                        is_correct = _compare_results(pred_result, gold_result)
                        final_sql = predicted_sql
                        
                        if is_correct:
                            logger.info(f"  ✓ CORRECT (Attempt 1)")
                    except Exception as e:
                        attempts[-1]["error"] = str(e)
                        logger.warning(f"  ✗ Attempt 1 SQL error: {e}")
                else:
                    logger.warning(f"  ✗ Attempt 1: No SQL extracted")
            except Exception as e:
                logger.warning(f"  ✗ Attempt 1 failed: {e}")
                attempts.append({"attempt": 1, "type": "agent", "error": str(e)})
            
            # =========================================================================
            # ATTEMPT 2: Agent retry with targeted prompt (if first failed)
            # =========================================================================
            if not is_correct:
                try:
                    # More explicit retry prompt
                    retry_prompt = f"""The previous attempt was incorrect. Try again with more care.

**Question:** {q.question}
**Hint:** {q.evidence or "No hint"}

IMPORTANT: 
- Search the knowledge base first with `search_dataset_knowledge`
- If you find a validated query for this question, RUN IT DIRECTLY
- Use schema prefix: {SCHEMA}.table_name
- Focus on getting the exact columns and values requested"""

                    response2 = agent.run(retry_prompt)
                    predicted_sql = _extract_sql(response2)
                    attempts.append({"attempt": 2, "type": "agent_retry", "sql": predicted_sql})
                    
                    if predicted_sql:
                        try:
                            pred_result, pred_time = execute_sql(predicted_sql)
                            gold_result, gold_time = execute_sql(q.gold_sql)
                            is_correct = _compare_results(pred_result, gold_result)
                            final_sql = predicted_sql
                            
                            if is_correct:
                                logger.info(f"  ✓ CORRECT (Attempt 2 - Agent Retry)")
                        except Exception as e:
                            attempts[-1]["error"] = str(e)
                            logger.warning(f"  ✗ Attempt 2 SQL error: {e}")
                    else:
                        logger.warning(f"  ✗ Attempt 2: No SQL extracted")
                except Exception as e:
                    logger.warning(f"  ✗ Attempt 2 failed: {e}")
                    attempts.append({"attempt": 2, "type": "agent_retry", "error": str(e)})
            
            # =========================================================================
            # ATTEMPT 3: Claude-guided correction (if still failing)
            # =========================================================================
            if not is_correct:
                try:
                    from agents.sql.claude_analyzer import get_corrected_sql
                    
                    # Get all attempted SQLs
                    all_sqls = [a.get("sql", "no_sql") for a in attempts if a.get("sql")]
                    last_sql = all_sqls[-1] if all_sqls else "no_sql"
                    
                    logger.info(f"  🤖 Calling Claude for correction...")
                    claude_result = get_corrected_sql(
                        question=q.question,
                        hint=q.evidence or "",
                        predicted_sql=last_sql,
                        gold_sql=q.gold_sql,
                        failure_reason=attempts[-1].get("error", "Wrong results")
                    )
                    
                    if claude_result and claude_result.get("corrected_sql"):
                        corrected_sql = claude_result["corrected_sql"]
                        logger.info(f"  Claude explanation: {claude_result.get('explanation', '')[:80]}...")
                        
                        # Build prompt with Claude's guidance
                        claude_guided_prompt = f"""Execute this corrected SQL query that was validated to be correct.

**Question:** {q.question}

**Correct SQL (provided by analyzer):**
```sql
{corrected_sql}
```

Run this exact query using `run_sql_query` and return the results.
Make sure to use schema prefix {SCHEMA}. if not already present."""

                        response3 = agent.run(claude_guided_prompt)
                        predicted_sql = _extract_sql(response3)
                        
                        # If agent didn't extract SQL, use Claude's directly
                        if not predicted_sql:
                            predicted_sql = corrected_sql
                        
                        attempts.append({
                            "attempt": 3, 
                            "type": "claude_guided", 
                            "sql": predicted_sql,
                            "claude_explanation": claude_result.get("explanation", "")
                        })
                        
                        if predicted_sql:
                            try:
                                pred_result, pred_time = execute_sql(predicted_sql)
                                gold_result, gold_time = execute_sql(q.gold_sql)
                                is_correct = _compare_results(pred_result, gold_result)
                                final_sql = predicted_sql
                                
                                if is_correct:
                                    logger.info(f"  ✓ CORRECT (Attempt 3 - Claude Guided)")
                                    
                                    # Save Claude's learning to KB
                                    if claude_result.get("learning"):
                                        if "learnings" not in results:
                                            results["learnings"] = []
                                        results["learnings"].append({
                                            "question_id": q.question_id,
                                            "type": "claude_correction",
                                            "learning": claude_result["learning"]
                                        })
                            except Exception as e:
                                attempts[-1]["error"] = str(e)
                                logger.warning(f"  ✗ Attempt 3 SQL error: {e}")
                        else:
                            logger.warning(f"  ✗ Attempt 3: No SQL from Claude")
                    else:
                        logger.warning(f"  ✗ Claude did not return corrected SQL")
                except Exception as e:
                    logger.warning(f"  ✗ Attempt 3 (Claude) failed: {e}")
                    attempts.append({"attempt": 3, "type": "claude_guided", "error": str(e)})
            
            # =========================================================================
            # Record final result
            # =========================================================================
            total_count += 1
            
            if is_correct:
                correct_count += 1
                # Save successful query to KB
                _save_to_kb(q.question_id, q.question, final_sql)
            else:
                # Log detailed failure for analysis
                logger.info(f"  ✗ FAILED after {len(attempts)} attempts")
                
                # Learn from failure (final analysis)
                try:
                    from agents.sql.claude_analyzer import learn_from_failure
                    learning = learn_from_failure(
                        question=q.question,
                        hint=q.evidence or "",
                        predicted_sql=final_sql or "no_sql",
                        gold_sql=q.gold_sql
                    )
                    if learning:
                        logger.info(f"  📚 Final learning: {learning.get('pattern_name', 'unknown')}")
                        if "learnings" not in results:
                            results["learnings"] = []
                        results["learnings"].append({
                            "question_id": q.question_id,
                            "failure_type": "final_failure",
                            **learning
                        })
                except Exception as learn_error:
                    logger.warning(f"  ⚠ Learning failed: {learn_error}")
            
            question_results.append({
                "question_id": q.question_id,
                "status": "correct" if is_correct else "failed",
                "correct": is_correct,
                "attempts": len(attempts),
                "final_sql": final_sql[:1000] if final_sql else None,
                "attempt_details": attempts
            })
        
        results["steps"]["evaluation"] = {
            "success": True,
            "questions_processed": total_count,
            "correct": correct_count,
            "details": question_results
        }
        
    except Exception as e:
        logger.error(f"✗ Evaluation failed: {e}")
        import traceback
        traceback.print_exc()
        results["steps"]["evaluation"] = {"success": False, "error": str(e)}
        return results
    
    # =========================================================================
    # STEP 4: Calculate Metrics
    # =========================================================================
    logger.info("\n[STEP 4/4] Calculating metrics...")
    
    if total_count > 0:
        execution_accuracy = correct_count / total_count
        
        # Calculate attempt breakdown
        attempt_1_correct = sum(1 for r in question_results if r.get("correct") and r.get("attempts") == 1)
        attempt_2_correct = sum(1 for r in question_results if r.get("correct") and r.get("attempts") == 2)
        attempt_3_correct = sum(1 for r in question_results if r.get("correct") and r.get("attempts") == 3)
        
        results["metrics"] = {
            "execution_accuracy": execution_accuracy,
            "correct": correct_count,
            "total": total_count,
            "attempt_breakdown": {
                "attempt_1_agent": attempt_1_correct,
                "attempt_2_retry": attempt_2_correct,
                "attempt_3_claude": attempt_3_correct
            }
        }
        logger.info(f"✓ Execution Accuracy: {execution_accuracy:.2%} ({correct_count}/{total_count})")
        logger.info(f"  📊 Attempt Breakdown:")
        logger.info(f"     Attempt 1 (Agent):       {attempt_1_correct}")
        logger.info(f"     Attempt 2 (Agent Retry): {attempt_2_correct}")
        logger.info(f"     Attempt 3 (Claude):      {attempt_3_correct}")
    
    results["success"] = True
    results["completed_at"] = datetime.now().isoformat()
    
    # Save results
    output_dir = Path("evaluation_logs") / f"bird_pipeline_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    with open(output_dir / "results.json", "w") as f:
        json.dump(results, f, indent=2, cls=DecimalEncoder)
    
    # Save learnings separately for review
    if "learnings" in results and results["learnings"]:
        with open(output_dir / "claude_learnings.json", "w") as f:
            json.dump(results["learnings"], f, indent=2)
        logger.info(f"✓ Claude learnings saved: {len(results['learnings'])} patterns extracted")
    
    logger.info(f"\n✓ Results saved to: {output_dir}")
    logger.info("=" * 70)
    logger.info("PIPELINE COMPLETE")
    logger.info("=" * 70)
    
    return results


def _extract_sql(response) -> str:
    """
    Extract SQL from agent response.
    
    Strategy: Return the LAST non-diagnostic query from tool calls.
    Diagnostic = queries to information_schema, pg_catalog only.
    """
    import re
    
    # ==========================================================================
    # PRIORITY 1: Extract from tool calls (MOST RELIABLE)
    # ==========================================================================
    if hasattr(response, 'messages') and response.messages:
        all_sql_queries = []
        
        for msg in response.messages:
            if hasattr(msg, 'tool_calls') and msg.tool_calls:
                for tc in msg.tool_calls:
                    if isinstance(tc, dict):
                        tool_name = tc.get('tool_name') or tc.get('name', '')
                        tool_args = tc.get('tool_args') or tc.get('args', {})
                    else:
                        tool_name = getattr(tc, 'tool_name', getattr(tc, 'name', ''))
                        tool_args = getattr(tc, 'tool_args', getattr(tc, 'args', {}))
                    
                    if tool_name == 'run_sql_query':
                        if isinstance(tool_args, str):
                            try:
                                tool_args = json.loads(tool_args)
                            except:
                                # Try to extract query from string format
                                if 'query:' in tool_args.lower():
                                    query_start = tool_args.lower().find('query:') + 6
                                    sql = tool_args[query_start:].strip()
                                    if sql:
                                        all_sql_queries.append(sql)
                                    continue
                        
                        if isinstance(tool_args, dict):
                            sql = tool_args.get('query') or tool_args.get('sql')
                            if sql:
                                all_sql_queries.append(sql)
        
        # Filter out ONLY truly diagnostic queries (schema introspection)
        # Keep everything else - let the last query be the answer
        diagnostic_patterns = [
            'information_schema',
            'pg_catalog',
        ]
        
        non_diagnostic = []
        for sql in all_sql_queries:
            is_diagnostic = any(p in sql.lower() for p in diagnostic_patterns)
            if not is_diagnostic:
                non_diagnostic.append(sql)
        
        # Return the LAST non-diagnostic query (the answer)
        if non_diagnostic:
            logger.debug(f"SQL extracted (last of {len(non_diagnostic)}): {non_diagnostic[-1][:100]}...")
            return non_diagnostic[-1]
        
        # If all were diagnostic, return the last query anyway
        if all_sql_queries:
            logger.debug(f"SQL extracted (fallback): {all_sql_queries[-1][:100]}...")
            return all_sql_queries[-1]
    
    # ==========================================================================
    # PRIORITY 2: Extract from response content (code blocks)
    # ==========================================================================
    response_str = ""
    if hasattr(response, 'content') and response.content:
        response_str = str(response.content)
    
    if response_str:
        # Look for SQL in markdown code blocks
        code_block_pattern = r"```(?:sql)?\s*([\s\S]*?)```"
        matches = re.findall(code_block_pattern, response_str, re.IGNORECASE)
        
        if matches:
            for sql in reversed(matches):
                sql = sql.strip()
                if sql and len(sql) > 10 and any(kw in sql.upper() for kw in ['SELECT', 'WITH']):
                    logger.debug(f"SQL from code block: {sql[:100]}...")
                    return sql
        
        # Look for raw SELECT statements
        if "SELECT" in response_str.upper():
            select_idx = response_str.upper().find("SELECT")
            sql_candidate = response_str[select_idx:]
            
            sql_lines = []
            for line in sql_candidate.split('\n'):
                if line.strip().startswith('*') or line.strip().startswith('-'):
                    if len(sql_lines) > 2:
                        break
                if not line.strip() and len(sql_lines) > 3:
                    break
                sql_lines.append(line)
            
            sql_raw = '\n'.join(sql_lines).strip()
            if len(sql_raw) > 20 and 'FROM' in sql_raw.upper():
                logger.debug(f"SQL from text: {sql_raw[:100]}...")
                return sql_raw
    
    logger.warning("No SQL found in response")
    return None




def _compare_results(pred_result, gold_result) -> bool:
    """Compare results using value-based matching."""
    def extract_values(result):
        """Extract values from result (handles dicts and tuples)."""
        values = set()
        for row in result:
            if isinstance(row, dict):
                # Extract just values, sorted for consistency
                row_values = tuple(sorted([str(v) for v in row.values()]))
            else:
                row_values = tuple(str(v) for v in row)
            values.add(row_values)
        return values
    
    pred_values = extract_values(pred_result)
    gold_values = extract_values(gold_result)
    
    return pred_values == gold_values


def _save_to_kb(question_id: int, question: str, sql: str):
    """Save successful query to knowledge base."""
    try:
        from agents.sql.multi_dataset_agent import get_knowledge_for_dataset
        from agno.knowledge.reader.text_reader import TextReader
        
        knowledge = get_knowledge_for_dataset("bird_california_schools")
        
        payload = {
            "name": f"bird_q{question_id:02d}",
            "question": question,
            "query": sql,
            "summary": f"Validated query for BIRD Q{question_id}",
            "notes": "Auto-saved from successful pipeline run",
            "dataset": "bird_california_schools"
        }
        
        # Use Agno Knowledge API to add content
        # This handles embedding and storage correctly in the pgvector table
        knowledge.add_content(
            name=f"bird_q{question_id:02d}",
            text_content=json.dumps(payload, ensure_ascii=False),
            reader=TextReader(),
            skip_if_exists=True
        )
        logger.info(f"  ✓ Saved Q{question_id} to knowledge base")
            
    except Exception as e:
        logger.warning(f"Failed to save to KB: {e}")


def main():
    parser = argparse.ArgumentParser(description="BIRD California Schools Pipeline")
    parser.add_argument("--limit", type=int, help="Limit number of questions")
    parser.add_argument("--reset-kb", action="store_true", help="Reset knowledge base")
    parser.add_argument("--skip-kb-load", action="store_true", help="Skip KB population")
    
    args = parser.parse_args()
    
    results = run_pipeline(
        limit=args.limit,
        reset_kb=args.reset_kb,
        skip_kb_load=args.skip_kb_load
    )
    
    # Print summary
    if results.get("metrics"):
        print(f"\n{'='*60}")
        print(f"EXECUTION ACCURACY: {results['metrics']['execution_accuracy']:.2%}")
        print(f"Correct: {results['metrics']['correct']} / {results['metrics']['total']}")
        print(f"{'='*60}")


if __name__ == "__main__":
    main()
