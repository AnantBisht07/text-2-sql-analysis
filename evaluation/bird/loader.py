"""
BIRD Dataset Loader
===================
Load BIRD benchmark questions and gold SQLs.
"""
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class BIRDQuestion:
    """A single BIRD benchmark question."""
    question_id: int
    db_id: str
    question: str
    evidence: Optional[str]
    gold_sql: str
    difficulty: str

    def __repr__(self) -> str:
        return f"BIRDQuestion(id={self.question_id}, db={self.db_id}, difficulty={self.difficulty})"


class BIRDLoader:
    """Load BIRD benchmark questions."""

    def __init__(self, data_dir: Optional[Path] = None):
        """
        Initialize the loader.
        
        Args:
            data_dir: Path to BIRD data directory. Defaults to datasets/bird_mini_dev/
        """
        if data_dir is None:
            data_dir = Path(__file__).parent.parent.parent / "datasets" / "bird_mini_dev"
        self.data_dir = Path(data_dir)

    def load_questions(self, db_id: str, dialect: str = "postgresql") -> list[BIRDQuestion]:
        """
        Load questions for a specific database.
        
        Args:
            db_id: Database identifier (e.g., "california_schools")
            dialect: SQL dialect ("postgresql", "mysql", "sqlite")
        
        Returns:
            List of BIRDQuestion objects
        """
        # Look for pre-extracted JSON file
        json_file = self.data_dir / f"{db_id}_pg.json"
        
        if not json_file.exists():
            raise FileNotFoundError(
                f"BIRD data file not found: {json_file}\n"
                f"Run datasets/download_bird.py first to download the data."
            )
        
        with open(json_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        questions = []
        for item in data:
            question = BIRDQuestion(
                question_id=item["question_id"],
                db_id=item["db_id"],
                question=item["question"],
                evidence=item.get("evidence"),
                gold_sql=item["SQL"],
                difficulty=item["difficulty"]
            )
            questions.append(question)
        
        return questions

    def load_all_questions(self, dialect: str = "postgresql") -> list[BIRDQuestion]:
        """Load all BIRD Mini-Dev questions."""
        try:
            from datasets import load_dataset
            
            split_name = {
                "postgresql": "mini_dev_pg",
                "mysql": "mini_dev_mysql", 
                "sqlite": "mini_dev_sqlite"
            }.get(dialect, "mini_dev_pg")
            
            dataset = load_dataset("birdsql/bird_mini_dev", split=split_name)
            
            questions = []
            for item in dataset:
                question = BIRDQuestion(
                    question_id=item["question_id"],
                    db_id=item["db_id"],
                    question=item["question"],
                    evidence=item.get("evidence"),
                    gold_sql=item["SQL"],
                    difficulty=item["difficulty"]
                )
                questions.append(question)
            
            return questions
            
        except ImportError:
            raise ImportError("Please install 'datasets' library: pip install datasets")

    def get_database_ids(self) -> list[str]:
        """Get list of available database IDs."""
        return [
            "california_schools",
            "card_games",
            "codebase_community", 
            "debit_card_specializing",
            "european_football_2",
            "financial",
            "formula_1",
            "student_club",
            "superhero",
            "thrombosis_prediction",
            "toxicology"
        ]

    def get_difficulty_distribution(self, questions: list[BIRDQuestion]) -> dict[str, int]:
        """Get the distribution of question difficulties."""
        distribution = {"simple": 0, "moderate": 0, "challenging": 0}
        for q in questions:
            if q.difficulty in distribution:
                distribution[q.difficulty] += 1
        return distribution


if __name__ == "__main__":
    # Test the loader
    loader = BIRDLoader()
    questions = loader.load_questions("california_schools")
    print(f"Loaded {len(questions)} questions for California Schools")
    print(f"Difficulty distribution: {loader.get_difficulty_distribution(questions)}")
    print(f"\nSample question: {questions[0]}")
    print(f"  Question: {questions[0].question}")
    print(f"  Gold SQL: {questions[0].gold_sql[:100]}...")
