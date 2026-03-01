#!/usr/bin/env python
"""
Report Processor - CLI Entry Point
Process a YAML report and reverse engineer SQL queries for each insight.

Usage:
    python process_report.py --report path/to/report.yaml
    python process_report.py --report sample_report.yaml --log-dir ./logs
"""

import argparse
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from agno.utils.log import logger

from agents.sql.sql_agent import sql_agent
from core.report_engine.orchestrator import ReportOrchestrator


def main():
    """Main entry point for the report processor."""
    
    parser = argparse.ArgumentParser(
        description="Process a YAML report and reverse engineer SQL queries"
    )
    parser.add_argument(
        "--report",
        "-r",
        required=True,
        help="Path to the YAML report file",
    )
    parser.add_argument(
        "--log-dir",
        "-l",
        default="./logs",
        help="Directory to save execution logs (default: ./logs)",
    )
    parser.add_argument(
        "--max-retries",
        "-m",
        type=int,
        default=2,
        help="Maximum retry attempts per insight (default: 2)",
    )
    
    args = parser.parse_args()
    
    # Validate report file exists
    report_path = Path(args.report)
    if not report_path.exists():
        logger.error(f"Report file not found: {report_path}")
        sys.exit(1)
    
    # Initialize orchestrator
    orchestrator = ReportOrchestrator(
        sql_agent=sql_agent,
        log_dir=Path(args.log_dir),
        max_retries=args.max_retries,
    )
    
    try:
        # Process the report
        result = orchestrator.process_report(str(report_path))
        
        # Exit with appropriate code
        if result.success_rate == 100:
            sys.exit(0)
        elif result.successful > 0:
            sys.exit(1)  # Partial success
        else:
            sys.exit(2)  # Complete failure
            
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(3)


if __name__ == "__main__":
    main()
