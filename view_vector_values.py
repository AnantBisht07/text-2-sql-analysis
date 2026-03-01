"""View actual vector embedding values"""
import requests
import json

QDRANT_URL = "http://13.53.217.206:6333"
API_KEY = "mYKJRv/rn9eTyOTC2GzbFjdixFJ6Je7+3Fe1WExjkCk="

headers = {"api-key": API_KEY}

# Get a point with its vector
collection = "sql_agent_knowledge_vectors"
point_id = "c99fb75f-6812-4094-a8f8-20cc768b5fb1"

url = f"{QDRANT_URL}/collections/{collection}/points/{point_id}"
response = requests.get(url, headers=headers)
point = response.json()["result"]

print("=" * 80)
print(f"VECTOR EMBEDDING FOR POINT: {point_id}")
print("=" * 80)

print("\nPayload (Metadata):")
for key, value in point['payload'].items():
    print(f"  {key}: {value}")

print(f"\nVector (Embedding):")
vector = point['vector']
print(f"  Dimensions: {len(vector)}")
print(f"  First 10 values: {vector[:10]}")
print(f"  Last 10 values: {vector[-10:]}")
print(f"  Sample values (every 100th): {[round(vector[i], 4) for i in range(0, len(vector), 100)]}")

# Calculate some stats
import statistics
print(f"\nVector Statistics:")
print(f"  Min value: {min(vector):.6f}")
print(f"  Max value: {max(vector):.6f}")
print(f"  Mean: {statistics.mean(vector):.6f}")
print(f"  Std Dev: {statistics.stdev(vector):.6f}")

print("\n" + "=" * 80)
