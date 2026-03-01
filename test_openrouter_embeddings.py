#!/usr/bin/env python3
"""Test if OpenRouter supports embeddings"""
import os
import requests

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

# Try OpenRouter embeddings endpoint
response = requests.get(
    "https://openrouter.ai/api/v1/models",
    headers={
        "Authorization": f"Bearer {OPENROUTER_API_KEY}"
    }
)

if response.status_code == 200:
    models = response.json().get("data", [])
    embedding_models = [m for m in models if "embed" in m.get("id", "").lower()]
    
    print("OpenRouter Embedding Models:")
    for model in embedding_models:
        print(f"  - {model['id']}")
    
    if not embedding_models:
        print("\n⚠️ No embedding models found in OpenRouter")
        print("Recommendation: Use local embeddings instead (fastembed)")
else:
    print(f"Error: {response.status_code}")
    print(response.text)
