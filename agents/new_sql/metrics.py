"""
Evaluation Metrics - Statistics and Monitoring

This module tracks evaluation statistics and generates reports:
1. Track evaluation performance
2. Monitor success rates
3. Identify common failures
4. Generate metrics reports

Phase 3 Step 7: Evaluation Metrics
"""

import os
import sys
from typing import Dict, Any, Optional, List
from pathlib import Path
from datetime import datetime, timedelta
from dotenv import load_dotenv
from agno.utils.log import logger

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# Load environment variables
load_dotenv(project_root / '.env')


# ============================================================================
# Metrics Collection
# ============================================================================

async def get_evaluation_metrics(
    time_period: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get evaluation metrics from knowledge base.

    Args:
        time_period: Time period filter (e.g., "24h", "7d", "30d", None for all time)

    Returns:
        Dict with metrics:
        {
            "total_queries": int,
            "successful_queries": int,
            "failed_queries": int,
            "success_rate": float,
            "avg_confidence_score": float,
            "avg_attempts": float,
            "retry_rate": float,
            "score_distribution": Dict[str, int],
            "common_patterns": List[Dict]
        }

    Example:
        >>> metrics = await get_evaluation_metrics("24h")
        >>> print(f"Success rate: {metrics['success_rate']}%")
    """
    logger.info(f"[Metrics] Getting evaluation metrics (period: {time_period or 'all time'})")

    try:
        # Import KB stats function
        from agents.new_sql.kb_manager import get_kb_stats

        # Get basic stats from KB
        stats = await get_kb_stats()

        # Calculate additional metrics
        total = stats["total_queries"]
        successful = stats["successful_queries"]
        failed = total - successful

        metrics = {
            "total_queries": total,
            "successful_queries": successful,
            "failed_queries": failed,
            "success_rate": (successful / total * 100) if total > 0 else 0.0,
            "avg_confidence_score": stats["avg_confidence_score"],
            "avg_attempts": stats["avg_attempts"],
            "retry_rate": ((stats["avg_attempts"] - 1.0) / stats["avg_attempts"] * 100) if stats["avg_attempts"] > 0 else 0.0,
            "score_distribution": await get_score_distribution(),
            "common_patterns": await get_common_patterns(limit=5)
        }

        logger.info(f"[Metrics] Collected metrics: {total} total queries, {metrics['success_rate']:.1f}% success rate")

        return metrics

    except Exception as e:
        logger.error(f"[Metrics] Failed to get metrics: {e}", exc_info=True)

        return {
            "total_queries": 0,
            "successful_queries": 0,
            "failed_queries": 0,
            "success_rate": 0.0,
            "avg_confidence_score": 0.0,
            "avg_attempts": 0.0,
            "retry_rate": 0.0,
            "score_distribution": {},
            "common_patterns": []
        }


# ============================================================================
# Score Distribution
# ============================================================================

async def get_score_distribution() -> Dict[str, int]:
    """
    Get distribution of evaluation scores.

    Returns:
        Dict mapping score ranges to counts:
        {
            "1-3": 5,
            "4-6": 10,
            "7-8": 20,
            "9-10": 15
        }

    Example:
        >>> dist = await get_score_distribution()
        >>> print(f"High scores (9-10): {dist.get('9-10', 0)}")
    """
    logger.info("[Metrics] Getting score distribution...")

    try:
        import psycopg2
        from agents.new_sql.kb_manager import get_db_connection, ensure_kb_table_exists

        await ensure_kb_table_exists()

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                CASE
                    WHEN confidence_score >= 9 THEN '9-10'
                    WHEN confidence_score >= 7 THEN '7-8'
                    WHEN confidence_score >= 4 THEN '4-6'
                    ELSE '1-3'
                END as score_range,
                COUNT(*) as count
            FROM ai.query_knowledge
            GROUP BY score_range
            ORDER BY score_range DESC
        """)

        rows = cursor.fetchall()

        distribution = {}
        for row in rows:
            distribution[row[0]] = row[1]

        cursor.close()
        conn.close()

        logger.info(f"[Metrics] Score distribution: {distribution}")

        return distribution

    except Exception as e:
        logger.error(f"[Metrics] Failed to get score distribution: {e}", exc_info=True)
        return {}


# ============================================================================
# Common Patterns Analysis
# ============================================================================

async def get_common_patterns(limit: int = 10) -> List[Dict[str, Any]]:
    """
    Identify common query patterns and their success rates.

    Args:
        limit: Maximum number of patterns to return

    Returns:
        List of patterns with statistics:
        [
            {
                "pattern": str,
                "count": int,
                "success_rate": float,
                "avg_score": float
            }
        ]

    Example:
        >>> patterns = await get_common_patterns(5)
        >>> for pattern in patterns:
        ...     print(f"{pattern['pattern']}: {pattern['success_rate']}% success")
    """
    logger.info("[Metrics] Identifying common patterns...")

    try:
        import psycopg2
        from agents.new_sql.kb_manager import get_db_connection, ensure_kb_table_exists

        await ensure_kb_table_exists()

        conn = get_db_connection()
        cursor = conn.cursor()

        # Analyze common SQL keywords/patterns
        cursor.execute(f"""
            WITH pattern_analysis AS (
                SELECT
                    CASE
                        WHEN UPPER(generated_sql) LIKE '%GROUP BY%' THEN 'Aggregation (GROUP BY)'
                        WHEN UPPER(generated_sql) LIKE '%JOIN%' THEN 'Multi-table (JOIN)'
                        WHEN UPPER(generated_sql) LIKE '%WHERE%' THEN 'Filtered (WHERE)'
                        WHEN UPPER(generated_sql) LIKE '%ORDER BY%' THEN 'Sorted (ORDER BY)'
                        ELSE 'Simple SELECT'
                    END as pattern,
                    success,
                    confidence_score
                FROM ai.query_knowledge
            )
            SELECT
                pattern,
                COUNT(*) as count,
                AVG(CASE WHEN success THEN 100.0 ELSE 0.0 END) as success_rate,
                AVG(confidence_score) as avg_score
            FROM pattern_analysis
            GROUP BY pattern
            ORDER BY count DESC
            LIMIT {limit}
        """)

        rows = cursor.fetchall()

        patterns = []
        for row in rows:
            patterns.append({
                "pattern": row[0],
                "count": row[1],
                "success_rate": round(float(row[2]), 1) if row[2] else 0.0,
                "avg_score": round(float(row[3]), 1) if row[3] else 0.0
            })

        cursor.close()
        conn.close()

        logger.info(f"[Metrics] Found {len(patterns)} common patterns")

        return patterns

    except Exception as e:
        logger.error(f"[Metrics] Failed to get common patterns: {e}", exc_info=True)
        return []


# ============================================================================
# Metrics Report Generation
# ============================================================================

async def generate_metrics_report() -> str:
    """
    Generate a formatted metrics report.

    Returns:
        Formatted report string (markdown)

    Example:
        >>> report = await generate_metrics_report()
        >>> print(report)
    """
    logger.info("[Metrics] Generating metrics report...")

    try:
        # Get metrics
        metrics = await get_evaluation_metrics()

        # Format report
        report_lines = [
            "# SQL Query Evaluation Metrics",
            "",
            "## Overview",
            f"- **Total Queries:** {metrics['total_queries']:,}",
            f"- **Successful:** {metrics['successful_queries']:,} ({metrics['success_rate']:.1f}%)",
            f"- **Failed:** {metrics['failed_queries']:,}",
            "",
            "## Performance",
            f"- **Average Confidence Score:** {metrics['avg_confidence_score']:.2f}/10",
            f"- **Average Attempts:** {metrics['avg_attempts']:.2f}",
            f"- **Retry Rate:** {metrics['retry_rate']:.1f}%",
            ""
        ]

        # Score distribution
        if metrics['score_distribution']:
            report_lines.extend([
                "## Score Distribution",
                ""
            ])

            for score_range in ["9-10", "7-8", "4-6", "1-3"]:
                count = metrics['score_distribution'].get(score_range, 0)
                percentage = (count / metrics['total_queries'] * 100) if metrics['total_queries'] > 0 else 0
                bar = "█" * int(percentage / 5)  # Scale to ~20 chars max
                report_lines.append(f"- **{score_range}:** {count:3d} queries ({percentage:5.1f}%) {bar}")

            report_lines.append("")

        # Common patterns
        if metrics['common_patterns']:
            report_lines.extend([
                "## Common Query Patterns",
                ""
            ])

            for pattern in metrics['common_patterns']:
                report_lines.append(
                    f"- **{pattern['pattern']}:** {pattern['count']} queries, "
                    f"{pattern['success_rate']:.1f}% success, "
                    f"avg score {pattern['avg_score']:.1f}/10"
                )

            report_lines.append("")

        # Recommendations
        report_lines.extend([
            "## Recommendations",
            ""
        ])

        if metrics['success_rate'] < 70:
            report_lines.append("⚠️  Success rate is below 70%. Consider:")
            report_lines.append("   - Improving schema documentation")
            report_lines.append("   - Adding more examples to knowledge base")
            report_lines.append("   - Reviewing common failure patterns")
        elif metrics['success_rate'] < 85:
            report_lines.append("✓  Success rate is good but can be improved:")
            report_lines.append("   - Continue building knowledge base")
            report_lines.append("   - Monitor queries scoring 4-6")
        else:
            report_lines.append("✓  Excellent success rate! Keep up the good work.")

        report_lines.append("")

        if metrics['avg_attempts'] > 2.0:
            report_lines.append("⚠️  High retry rate. Consider:")
            report_lines.append("   - Improving RAG context quality")
            report_lines.append("   - Enhancing query refinement logic")
            report_lines.append("")

        report_lines.extend([
            "---",
            f"*Report generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*"
        ])

        report = "\n".join(report_lines)

        logger.info("[Metrics] Report generated successfully")

        return report

    except Exception as e:
        logger.error(f"[Metrics] Failed to generate report: {e}", exc_info=True)

        return f"Error generating metrics report: {str(e)}"


# ============================================================================
# Test Function
# ============================================================================

async def test_metrics():
    """Test metrics functionality"""
    print("\n" + "="*80)
    print("TESTING EVALUATION METRICS")
    print("="*80)

    # Test 1: Get metrics
    print("\n[Test 1] Getting evaluation metrics...")
    metrics = await get_evaluation_metrics()

    print(f"  [OK] Total queries: {metrics['total_queries']}")
    print(f"  [OK] Success rate: {metrics['success_rate']:.1f}%")
    print(f"  [OK] Avg score: {metrics['avg_confidence_score']:.2f}/10")
    print(f"  [OK] Avg attempts: {metrics['avg_attempts']:.2f}")

    # Test 2: Score distribution
    print("\n[Test 2] Getting score distribution...")
    dist = await get_score_distribution()

    print(f"  [OK] Score ranges: {len(dist)}")
    for score_range, count in dist.items():
        print(f"    {score_range}: {count} queries")

    # Test 3: Common patterns
    print("\n[Test 3] Getting common patterns...")
    patterns = await get_common_patterns(5)

    print(f"  [OK] Found {len(patterns)} patterns")
    for pattern in patterns:
        print(f"    {pattern['pattern']}: {pattern['count']} queries ({pattern['success_rate']:.1f}% success)")

    # Test 4: Generate report
    print("\n[Test 4] Generating metrics report...")
    report = await generate_metrics_report()

    print(f"  [OK] Report generated ({len(report)} chars)")
    print("\n" + "-"*80)
    print(report)
    print("-"*80)

    print("\n" + "="*80 + "\n")


if __name__ == "__main__":
    """Test metrics"""
    import asyncio

    asyncio.run(test_metrics())
