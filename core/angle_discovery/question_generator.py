"""
Question Generator

Generates business questions for each angle and gets actual answers from the database.
"""

import json
import logging
import os
from pathlib import Path
from typing import List, Optional

import yaml
from openai import OpenAI
from sqlalchemy import create_engine, text

from core.auto_knowledge.config import AutoKnowledgeConfig, get_default_config
from core.angle_discovery.models import (
    AngleQuestion,
    AngleReport,
    BusinessAngle,
    ComplexityLevel,
    ValueType,
)

logger = logging.getLogger(__name__)


class QuestionGenerator:
    """
    Generates questions for a business angle and executes SQL to get actual answers.
    
    The questions with answers are stored in YAML format for later validation.
    """
    
    def __init__(self, config: Optional[AutoKnowledgeConfig] = None):
        self.config = config or get_default_config()
        self.engine = create_engine(self.config.db_url)
        self.client = OpenAI(
            api_key=os.getenv("OPENROUTER_API_KEY"),
            base_url=self.config.llm_base_url
        )
    
    def _call_llm(self, prompt: str, max_tokens: int = 3000) -> str:
        """Make a call to the LLM."""
        try:
            response = self.client.chat.completions.create(
                model=self.config.llm_model,
                messages=[
                    {"role": "system", "content": "You are a database analyst. Always respond with valid JSON only."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=max_tokens,
                temperature=0.3
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            raise
    
    def generate_questions_for_angle(
        self,
        angle: BusinessAngle,
        num_questions: int = 10
    ) -> List[AngleQuestion]:
        """
        Generate questions for a business angle with actual answers.
        
        Args:
            angle: The business angle to generate questions for
            num_questions: Number of questions to generate
            
        Returns:
            List of AngleQuestion objects with expected values
        """
        schema = self.config.schema
        
        # Get table details for relevant tables
        table_details = self._get_table_details(angle.relevant_tables)
        
        # Build prompt
        tables_str = "\n".join([
            f"- {table}: {', '.join([c['name'] + ' (' + c['type'] + ')' for c in cols])}"
            for table, cols in table_details.items()
        ])
        
        prompt = f"""You are generating business questions for {angle.name}.

ANGLE: {angle.name}
DESCRIPTION: {angle.description}
SCHEMA: {schema}

AVAILABLE TABLES:
{tables_str}

Generate exactly {num_questions} business questions that a {angle.name.replace(' Analysis', '')} analyst would ask.

Distribute complexity:
- 3 SIMPLE questions (single table, COUNT/SUM/AVG)
- 4 MEDIUM questions (2-table JOIN, GROUP BY)
- 3 COMPLEX questions (3+ tables, ranking, trends)

For EACH question, also provide a simple SQL query to get the answer.
Use schema prefix: {schema}.table_name

Return as JSON array:
[
  {{
    "question": "How many orders were placed?",
    "sql": "SELECT COUNT(*) FROM {schema}.orders",
    "value_type": "numeric",
    "complexity": "simple"
  }},
  {{
    "question": "What is the top-selling product?",
    "sql": "SELECT p.product_name FROM {schema}.products p JOIN {schema}.order_details od ON p.product_id = od.product_id GROUP BY p.product_name ORDER BY SUM(od.quantity) DESC LIMIT 1",
    "value_type": "text",
    "complexity": "medium"
  }}
]

Return ONLY the JSON array.
"""
        
        # Call LLM
        response = self._call_llm(prompt)
        
        try:
            content = response
            
            # Extract JSON
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            
            questions_data = json.loads(content.strip())
            
            # Process each question and get actual answer
            questions = []
            for i, data in enumerate(questions_data[:num_questions]):
                question = self._create_question_with_answer(
                    angle=angle,
                    index=i + 1,
                    question_text=data["question"],
                    sql=data["sql"],
                    value_type=data.get("value_type", "numeric"),
                    complexity=data.get("complexity", "medium")
                )
                if question:
                    questions.append(question)
                    logger.info(f"Generated Q{i+1}: {question.statement[:50]}... = {question.expected_value}")
            
            return questions
            
        except Exception as e:
            logger.error(f"Failed to generate questions: {e}")
            logger.error(f"Raw response: {content if 'content' in dir() else 'N/A'}")
            return []
    
    def _get_table_details(self, tables: List[str]) -> dict:
        """Get column details for specified tables."""
        schema = self.config.schema
        details = {}
        
        with self.engine.connect() as conn:
            for table in tables:
                result = conn.execute(text(f"""
                    SELECT column_name, data_type
                    FROM information_schema.columns
                    WHERE table_schema = '{schema}'
                    AND table_name = '{table}'
                """))
                details[table] = [{"name": row[0], "type": row[1]} for row in result]
        
        return details
    
    def _create_question_with_answer(
        self,
        angle: BusinessAngle,
        index: int,
        question_text: str,
        sql: str,
        value_type: str,
        complexity: str
    ) -> Optional[AngleQuestion]:
        """Create a question and execute SQL to get actual answer."""
        
        try:
            with self.engine.connect() as conn:
                result = conn.execute(text(sql))
                rows = result.fetchall()
                
                if not rows:
                    logger.warning(f"No results for: {sql}")
                    return None
                
                # Determine expected value based on value_type
                vtype = ValueType(value_type.lower())
                
                if vtype == ValueType.NUMERIC:
                    expected = float(rows[0][0]) if rows[0][0] is not None else 0
                elif vtype == ValueType.TEXT:
                    expected = str(rows[0][0]).strip() if rows[0][0] else ""
                elif vtype == ValueType.LIST:
                    expected = [str(row[0]).strip() for row in rows[:10]]
                else:
                    expected = str(rows[0][0]) if rows[0][0] else ""
                
                return AngleQuestion(
                    id=f"{angle.id}_{index:03d}",
                    angle_id=angle.id,
                    statement=question_text,
                    expected_value=expected,
                    value_type=vtype,
                    complexity=ComplexityLevel(complexity.lower()),
                    answer_sql=sql,
                    tolerance=0.02 if vtype == ValueType.NUMERIC else None
                )
                
        except Exception as e:
            logger.error(f"Failed to execute SQL: {sql}")
            logger.error(f"Error: {e}")
            return None
    
    def generate_angle_report(
        self,
        angle: BusinessAngle,
        num_questions: int = 10
    ) -> AngleReport:
        """
        Generate a complete report for an angle.
        
        Args:
            angle: The business angle
            num_questions: Number of questions to generate
            
        Returns:
            AngleReport with all questions and answers
        """
        questions = self.generate_questions_for_angle(angle, num_questions)
        
        return AngleReport(
            title=f"{angle.name} Report",
            subtitle=angle.description,
            angle=angle,
            questions=questions
        )
    
    def save_report_yaml(self, report: AngleReport, output_dir: str) -> str:
        """
        Save the angle report as a YAML file for the Report Engine.
        
        Args:
            report: The AngleReport to save
            output_dir: Directory to save to
            
        Returns:
            Path to the saved file
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        file_path = output_path / f"{report.angle.id}_questions.yaml"
        
        # Convert to Report Engine format
        yaml_content = {
            "report": {
                "title": report.title,
                "subtitle": report.subtitle,
            },
            "insights": [
                {
                    "id": q.id,
                    "statement": q.statement,
                    "expected_value": q.expected_value,
                    "value_type": q.value_type.value,
                    "complexity": q.complexity.value,
                    "section": report.angle.name,
                }
                for q in report.questions
            ]
        }
        
        with open(file_path, "w", encoding="utf-8") as f:
            yaml.dump(yaml_content, f, default_flow_style=False, allow_unicode=True)
        
        logger.info(f"Saved report to: {file_path}")
        return str(file_path)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    from core.angle_discovery.discoverer import AngleDiscoverer
    
    config = get_default_config(schema="northwind")
    
    # Discover angles
    discoverer = AngleDiscoverer(config)
    angles = discoverer.discover_angles(max_angles=2)
    
    if angles:
        # Generate questions for first angle
        generator = QuestionGenerator(config)
        report = generator.generate_angle_report(angles[0], num_questions=5)
        
        print(f"\nGenerated {len(report.questions)} questions for {report.angle.name}:")
        for q in report.questions:
            print(f"  - {q.statement}")
            print(f"    Expected: {q.expected_value}")
