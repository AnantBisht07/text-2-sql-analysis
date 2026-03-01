"""Quick script to check Qdrant collections and point counts"""
import requests

QDRANT_URL = "http://13.53.217.206:6333"
API_KEY = "mYKJRv/rn9eTyOTC2GzbFjdixFJ6Je7+3Fe1WExjkCk="

headers = {"api-key": API_KEY}

# Get all collections
response = requests.get(f"{QDRANT_URL}/collections", headers=headers)
collections = response.json()["result"]["collections"]

print("=" * 70)
print("QDRANT COLLECTIONS STATUS")
print("=" * 70)
print()

total_points = 0
for collection in collections:
    name = collection["name"]

    # Get collection details
    detail_response = requests.get(f"{QDRANT_URL}/collections/{name}", headers=headers)
    details = detail_response.json()["result"]

    points = details["points_count"]
    status = details["status"]
    vector_size = details["config"]["params"]["vectors"]["size"]

    total_points += points

    status_icon = "[OK]" if status == "green" else "[WARN]"
    points_icon = "[DATA]" if points > 0 else "[EMPTY]"

    print(f"{status_icon} {name}")
    print(f"   {points_icon} Points: {points}")
    print(f"   Vector size: {vector_size}")
    print()

print("=" * 70)
print(f"TOTAL: {len(collections)} collections, {total_points} total points")
print("=" * 70)
