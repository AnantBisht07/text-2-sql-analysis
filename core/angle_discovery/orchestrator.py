"""
Angle Discovery Orchestrator

Coordinates the full angle discovery pipeline:
1. Discover angles from schema
2. Generate questions with answers for each angle
3. Save as YAML reports
4. Run through Report Engine for validation
"""

import json
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from core.auto_knowledge.config import AutoKnowledgeConfig, get_default_config
from core.angle_discovery.discoverer import AngleDiscoverer
from core.angle_discovery.question_generator import QuestionGenerator
from core.angle_discovery.models import (
    AngleDiscoveryResult,
    AngleReport,
    BusinessAngle,
)

logger = logging.getLogger(__name__)


class AngleOrchestrator:
    """
    Orchestrates the complete angle discovery and question generation pipeline.
    """
    
    def __init__(
        self,
        config: Optional[AutoKnowledgeConfig] = None,
        output_dir: Optional[str] = None,
        max_angles: int = 6,
        questions_per_angle: int = 10,
    ):
        self.config = config or get_default_config()
        self.output_dir = output_dir or f"datasets/{self.config.schema}/angle_reports"
        self.max_angles = max_angles
        self.questions_per_angle = questions_per_angle
        
        self.discoverer = AngleDiscoverer(config=self.config)
        self.generator = QuestionGenerator(config=self.config)
    
    def run_discovery(self) -> AngleDiscoveryResult:
        """
        Run the complete angle discovery pipeline.
        
        Returns:
            AngleDiscoveryResult with all discovered angles and generated reports
        """
        start_time = time.time()
        
        logger.info("=" * 60)
        logger.info(f"ANGLE DISCOVERY - Schema: {self.config.schema}")
        logger.info("=" * 60)
        
        # Step 1: Discover angles
        logger.info("\n[Step 1] Discovering business angles from schema...")
        angles = self.discoverer.discover_angles(max_angles=self.max_angles)
        logger.info(f"Discovered {len(angles)} angles:")
        for angle in angles:
            logger.info(f"  - {angle.name} ({len(angle.relevant_tables)} tables)")
        
        # Step 2: Generate questions for each angle
        logger.info("\n[Step 2] Generating questions for each angle...")
        reports_generated = []
        total_questions = 0
        
        for i, angle in enumerate(angles):
            logger.info(f"\n  [{i+1}/{len(angles)}] {angle.name}...")
            
            try:
                report = self.generator.generate_angle_report(
                    angle=angle,
                    num_questions=self.questions_per_angle
                )
                
                if report.questions:
                    # Save as YAML
                    file_path = self.generator.save_report_yaml(
                        report=report,
                        output_dir=self.output_dir
                    )
                    reports_generated.append(file_path)
                    total_questions += len(report.questions)
                    logger.info(f"    ✓ Generated {len(report.questions)} questions")
                else:
                    logger.warning(f"    ✗ No questions generated for {angle.name}")
                    
            except Exception as e:
                logger.error(f"    ✗ Failed: {e}")
        
        # Step 3: Save summary
        summary_path = self._save_summary(angles, reports_generated)
        
        elapsed = time.time() - start_time
        
        logger.info("\n" + "=" * 60)
        logger.info(f"DISCOVERY COMPLETE")
        logger.info(f"  Angles: {len(angles)}")
        logger.info(f"  Questions: {total_questions}")
        logger.info(f"  Reports: {len(reports_generated)}")
        logger.info(f"  Time: {elapsed:.1f}s")
        logger.info("=" * 60)
        
        return AngleDiscoveryResult(
            schema_name=self.config.schema,
            angles_discovered=angles,
            total_questions=total_questions,
            reports_generated=reports_generated,
            discovery_time=elapsed
        )
    
    def _save_summary(self, angles: List[BusinessAngle], reports: List[str]) -> str:
        """Save a summary of discovered angles."""
        output_path = Path(self.output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        summary = {
            "schema": self.config.schema,
            "generated_at": datetime.now().isoformat(),
            "angles": [
                {
                    "id": a.id,
                    "name": a.name,
                    "description": a.description,
                    "tables": a.relevant_tables,
                    "report_file": f"{a.id}_questions.yaml"
                }
                for a in angles
            ],
            "reports": reports
        }
        
        summary_path = output_path / "summary.json"
        with open(summary_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        return str(summary_path)
    
    def run_validation(self, sql_agent) -> dict:
        """
        Run the generated reports through the Report Engine for validation.
        
        Args:
            sql_agent: The SQL Agent to use for query generation
            
        Returns:
            Dictionary with validation results per angle
        """
        from core.report_engine.orchestrator import ReportOrchestrator
        from core.auto_knowledge.knowledge_loader import KnowledgeLoader
        from agno.knowledge.reader.text_reader import TextReader
        import json as json_module
        
        logger.info("\n[Step 3] Running validation through Report Engine...")
        
        # Create save handler for KB
        kb_loader = KnowledgeLoader(self.config)
        
        def save_handler(name, question, query, summary, notes):
            """Save validated query to KB."""
            try:
                knowledge = kb_loader._get_knowledge()
                payload = {
                    "name": name,
                    "question": question,
                    "query": query,
                    "summary": summary,
                    "notes": notes
                }
                knowledge.add_content(
                    name=name,
                    text_content=json_module.dumps(payload, ensure_ascii=False),
                    reader=TextReader(),
                    skip_if_exists=True,
                )
                logger.info(f"✓ Saved to KB: {name}")
            except Exception as e:
                logger.error(f"✗ KB save failed: {e}")
        
        # Create orchestrator
        orchestrator = ReportOrchestrator(
            sql_agent=sql_agent,
            log_dir=Path("logs"),
            save_handler=save_handler
        )
        
        # Process each report
        results = {}
        output_path = Path(self.output_dir)
        
        for report_file in output_path.glob("*_questions.yaml"):
            angle_id = report_file.stem.replace("_questions", "")
            logger.info(f"\n  Validating: {angle_id}")
            
            try:
                processing_report = orchestrator.process_report(str(report_file))
                results[angle_id] = {
                    "total": processing_report.total_insights,
                    "successful": processing_report.successful,
                    "failed": processing_report.failed,
                    "success_rate": f"{processing_report.success_rate:.1f}%"
                }
                logger.info(f"    ✓ {processing_report.successful}/{processing_report.total_insights} passed")
            except Exception as e:
                logger.error(f"    ✗ Failed: {e}")
                results[angle_id] = {"error": str(e)}
        
        return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    config = get_default_config(schema="northwind")
    orchestrator = AngleOrchestrator(
        config=config,
        max_angles=2,
        questions_per_angle=5
    )
    
    result = orchestrator.run_discovery()
    print(f"\nDiscovery complete: {result.total_questions} questions generated")
