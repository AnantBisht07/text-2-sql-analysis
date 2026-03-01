"""Script to inspect vector embeddings in Qdrant collections"""
import requests
import json

QDRANT_URL = "http://13.53.217.206:6333"
API_KEY = "mYKJRv/rn9eTyOTC2GzbFjdixFJ6Je7+3Fe1WExjkCk="

headers = {"api-key": API_KEY}

def inspect_collection(collection_name, limit=5):
    """Retrieve and display points from a collection"""
    print(f"\n{'='*80}")
    print(f"COLLECTION: {collection_name}")
    print(f"{'='*80}")

    # Get collection info
    info_url = f"{QDRANT_URL}/collections/{collection_name}"
    info_response = requests.get(info_url, headers=headers)
    info = info_response.json()["result"]

    points_count = info["points_count"]
    vector_size = info["config"]["params"]["vectors"]["size"]

    print(f"Total Points: {points_count}")
    print(f"Vector Size: {vector_size} dimensions")

    if points_count == 0:
        print("  [EMPTY - No vectors stored]")
        return

    # Scroll/retrieve points
    scroll_url = f"{QDRANT_URL}/collections/{collection_name}/points/scroll"
    scroll_data = {
        "limit": min(limit, points_count),
        "with_payload": True,
        "with_vector": False  # Set to True to see actual vector values
    }

    scroll_response = requests.post(scroll_url, headers=headers, json=scroll_data)
    result = scroll_response.json()["result"]

    points = result["points"]

    print(f"\nShowing {len(points)} of {points_count} points:")
    print("-" * 80)

    for i, point in enumerate(points, 1):
        print(f"\n[Point {i}]")
        print(f"  ID: {point['id']}")

        # Display payload (metadata)
        if point.get('payload'):
            print(f"  Payload:")
            for key, value in point['payload'].items():
                # Truncate long values
                if isinstance(value, str) and len(value) > 100:
                    value = value[:100] + "..."
                print(f"    {key}: {value}")
        else:
            print(f"  Payload: (empty)")

    print("-" * 80)

def main():
    print("=" * 80)
    print("QDRANT VECTOR EMBEDDINGS INSPECTOR")
    print("=" * 80)

    # Get collections with data
    collections_url = f"{QDRANT_URL}/collections"
    collections_response = requests.get(collections_url, headers=headers)
    collections = collections_response.json()["result"]["collections"]

    # Check each collection and display those with data
    collections_with_data = []

    for collection in collections:
        name = collection["name"]
        info_url = f"{QDRANT_URL}/collections/{name}"
        info_response = requests.get(info_url, headers=headers)
        points_count = info_response.json()["result"]["points_count"]

        if points_count > 0:
            collections_with_data.append(name)

    if not collections_with_data:
        print("\nNo collections with data found!")
        return

    print(f"\nFound {len(collections_with_data)} collections with data:")
    for name in collections_with_data:
        print(f"  - {name}")

    # Inspect each collection with data
    for collection_name in collections_with_data:
        inspect_collection(collection_name, limit=10)

    print("\n" + "=" * 80)
    print("INSPECTION COMPLETE")
    print("=" * 80)

if __name__ == "__main__":
    main()
