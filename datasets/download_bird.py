"""
Script to download and explore BIRD Mini-Dev dataset from HuggingFace.
"""
from datasets import load_dataset
import json
from pathlib import Path

# Load the dataset from HuggingFace
print("Loading BIRD Mini-Dev dataset from HuggingFace...")
dataset = load_dataset("birdsql/bird_mini_dev")

print("\nDataset structure:")
print(dataset)

# Check PostgreSQL split
print("\n\nPostgreSQL split structure:")
pg_data = dataset["mini_dev_pg"]
print(f"Number of examples: {len(pg_data)}")
print(f"Features: {pg_data.features}")

# Show a sample
print("\n\nSample PostgreSQL example:")
sample = pg_data[0]
for key, value in sample.items():
    print(f"  {key}: {str(value)[:200]}...")

# Count by database
print("\n\nDatabase distribution:")
db_counts = {}
for ex in pg_data:
    db_id = ex.get("db_id", "unknown")
    db_counts[db_id] = db_counts.get(db_id, 0) + 1

for db, count in sorted(db_counts.items(), key=lambda x: -x[1]):
    print(f"  {db}: {count} questions")

# Filter for California Schools
print("\n\nCalifornia Schools questions:")
ca_schools = [ex for ex in pg_data if ex.get("db_id") == "california_schools"]
print(f"Found {len(ca_schools)} questions for California Schools")

# Save to JSON for easier access
output_path = Path(__file__).parent / "bird_mini_dev" / "california_schools_pg.json"
output_path.parent.mkdir(exist_ok=True)
with open(output_path, "w", encoding="utf-8") as f:
    json.dump(ca_schools, f, indent=2, ensure_ascii=False)
print(f"\nSaved California Schools questions to: {output_path}")
