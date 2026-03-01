"""
HybridKnowledge - Agno Knowledge-compatible wrapper for HybridDBClient

This module provides a VectorDB interface compatible with Agno's Knowledge framework,
while using the Doltgres + Qdrant hybrid architecture underneath.

Key Features:
- Stores vectors in Qdrant (optimized for semantic search)
- Stores metadata in Doltgres (with version control)
- Links them via qdrant_point_id column
- Automatic Dolt commits for knowledge base tracking

Usage:
    from core.hybrid_knowledge import HybridKnowledge
    from agno.embedder import OpenAIEmbedder

    knowledge = HybridKnowledge(
        schema="ai",
        table="sql_agent_knowledge",
        collection="sql_agent_vectors",
        doltgres_url="postgresql://user:pass@host:5433/db",
        qdrant_url="http://host:6333",
        qdrant_api_key="key",
        embedder=OpenAIEmbedder(...),
        auto_commit=True
    )

    # Add content (saves to both Doltgres and Qdrant)
    knowledge.add_content(
        name="Fetch unread emails",
        text_content=json.dumps({
            "question": "Show me unread emails",
            "query": "SELECT * FROM gmail_emails WHERE is_unread=true"
        }),
        skip_if_exists=True
    )

    # Search for similar content
    results = knowledge.search("unread emails", limit=5)
"""

import json
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

from core.hybrid_db_client import HybridDBClient

logger = logging.getLogger(__name__)


class HybridKnowledge:
    """
    Agno Knowledge-compatible wrapper for HybridDBClient.

    Implements the VectorDB interface expected by Agno's Knowledge framework,
    while storing vectors in Qdrant and metadata in Doltgres.
    """

    def __init__(
        self,
        schema: str,
        table: str,
        collection: str,
        doltgres_url: str,
        qdrant_url: str,
        qdrant_api_key: str,
        embedder,  # OpenAIEmbedder or compatible
        auto_commit: bool = True,
        max_results: int = 5
    ):
        """
        Initialize HybridKnowledge.

        Args:
            schema: Database schema (e.g., "ai")
            table: Doltgres table name (e.g., "sql_agent_knowledge")
            collection: Qdrant collection name (e.g., "sql_agent_vectors")
            doltgres_url: PostgreSQL connection URL for Doltgres
            qdrant_url: Qdrant HTTP URL
            qdrant_api_key: Qdrant API key
            embedder: Embedder instance (OpenAIEmbedder via OpenRouter)
            auto_commit: Auto-commit to Doltgres version control after inserts
            max_results: Maximum number of results to return in searches (default: 5)
        """
        self.schema = schema
        self.table = table
        self.collection = collection
        self.embedder = embedder
        self.max_results = max_results  # Required by Agno's Knowledge framework

        # Initialize HybridDBClient
        self.client = HybridDBClient(
            doltgres_url=doltgres_url,
            qdrant_url=qdrant_url,
            qdrant_api_key=qdrant_api_key,
            auto_commit=auto_commit
        )

        logger.info(f"[OK] HybridKnowledge initialized: {schema}.{table} -> {collection}")

    def add_content(
        self,
        name: str,
        text_content: str,
        reader=None,  # Not used, kept for Agno API compatibility
        skip_if_exists: bool = True
    ) -> None:
        """
        Add content to knowledge base (Agno API).

        This method:
        1. Generates embedding for text_content
        2. Inserts to Qdrant (vector)
        3. Inserts to Doltgres (metadata + qdrant_point_id)
        4. Creates Dolt commit

        Args:
            name: Unique identifier for this content
            text_content: JSON string containing query metadata
                Expected format: {
                    "question": "user question",
                    "query": "SQL query",
                    "summary": "what the query does",
                    "notes": "caveats or assumptions"
                }
            reader: Not used (kept for Agno API compatibility)
            skip_if_exists: Skip if entry with this name already exists

        Example:
            knowledge.add_content(
                name="Fetch unread emails",
                text_content=json.dumps({
                    "question": "Show me unread emails",
                    "query": "SELECT * FROM gmail_emails WHERE is_unread=true",
                    "summary": "Fetches unread emails from Gmail",
                    "notes": "Uses virtual table via MCP"
                }),
                skip_if_exists=True
            )
        """
        try:
            # Check if exists (if skip_if_exists=True)
            if skip_if_exists:
                if self._exists(name):
                    logger.info(f"⏭️  Skipping: '{name}' already exists in knowledge base")
                    return

            # Parse JSON payload
            try:
                payload = json.loads(text_content)
            except json.JSONDecodeError as e:
                logger.error(f"[FAIL] Invalid JSON in text_content: {e}")
                raise ValueError(f"text_content must be valid JSON: {e}")

            # Generate embedding
            logger.debug(f"Generating embedding for: {name}")
            embedding = self.embedder.get_embedding(text_content)

            if not embedding or not isinstance(embedding, list):
                raise ValueError(f"Invalid embedding returned from embedder: {type(embedding)}")

            logger.debug(f"Generated embedding with {len(embedding)} dimensions")

            # Prepare data for Doltgres
            # Use existing schema: store query details in meta_data JSON column
            data = {
                "name": name,
                "content": text_content,
                "meta_data": payload,  # Store all query metadata as JSON
                "created_at": datetime.utcnow()
            }

            # Insert to Doltgres + Qdrant
            result = self.client.insert_with_embedding(
                schema=self.schema,
                table=self.table,
                collection=self.collection,
                data=data,
                embedding=embedding,
                commit_message=f"Saved query: {name}"
            )

            logger.info(
                f"[OK] Saved to hybrid DB: '{name}' "
                f"(Doltgres ID={result['db_id']}, Qdrant ID={result['qdrant_point_id'][:8]}...)"
            )

        except Exception as e:
            logger.error(f"[FAIL] Failed to add content '{name}': {e}")
            raise

    def search(
        self,
        query: str,
        limit: int = 5,
        score_threshold: float = 0.7
    ) -> List[Dict[str, Any]]:
        """
        Search knowledge base by semantic similarity (Agno API).

        This method:
        1. Generates embedding for query
        2. Searches Qdrant for similar vectors
        3. Retrieves matching rows from Doltgres
        4. Returns results in Agno format

        Args:
            query: Search query string
            limit: Maximum number of results to return
            score_threshold: Minimum similarity score (0-1)

        Returns:
            List of results with format:
            [
                {
                    "name": "Fetch unread emails",
                    "content": "{...json...}",
                    "score": 0.95,
                    "metadata": {
                        "question": "Show me unread emails",
                        "query": "SELECT * FROM gmail_emails...",
                        "summary": "Fetches unread emails",
                        "notes": "Uses virtual table"
                    }
                },
                ...
            ]

        Example:
            results = knowledge.search("unread emails", limit=5)
            for result in results:
                print(f"{result['name']}: {result['score']}")
                print(f"  Query: {result['metadata']['query']}")
        """
        try:
            # Generate query embedding
            logger.debug(f"Searching knowledge base for: '{query}'")
            query_embedding = self.embedder.get_embedding(query)

            if not query_embedding or not isinstance(query_embedding, list):
                logger.warning(f"Invalid embedding for query, returning empty results")
                return []

            # Search Qdrant
            qdrant_results = self.client.search_similar(
                collection=self.collection,
                query_vector=query_embedding,
                limit=limit,
                score_threshold=score_threshold
            )

            logger.debug(f"Found {len(qdrant_results)} results from Qdrant")

            # Retrieve full rows from Doltgres
            enriched_results = []
            for result in qdrant_results:
                point_id = result["qdrant_point_id"]

                # Query Doltgres for row with this qdrant_point_id
                row = self._get_row_by_point_id(point_id)

                if row:
                    # Extract metadata from meta_data JSON column
                    meta_data = row.get("meta_data", {})
                    enriched_results.append({
                        "name": row["name"],
                        "content": row["content"],
                        "score": result["score"],
                        "metadata": {
                            "question": meta_data.get("question", ""),
                            "query": meta_data.get("query", ""),
                            "summary": meta_data.get("summary", ""),
                            "notes": meta_data.get("notes", ""),
                            "created_at": row.get("created_at", "")
                        }
                    })
                else:
                    logger.warning(f"Row not found in Doltgres for Qdrant point {point_id[:8]}...")

            logger.info(f"[OK] Search returned {len(enriched_results)} results for query: '{query}'")
            return enriched_results

        except Exception as e:
            logger.error(f"[FAIL] Search failed for query '{query}': {e}")
            return []

    def _exists(self, name: str) -> bool:
        """
        Check if entry with this name already exists in Doltgres.

        Args:
            name: Name to check

        Returns:
            True if exists, False otherwise
        """
        try:
            self.client.doltgres_cursor.execute(
                f'SELECT EXISTS(SELECT 1 FROM "{self.schema}"."{self.table}" WHERE name = %s)',
                (name,)
            )
            exists = self.client.doltgres_cursor.fetchone()[0]
            return exists

        except Exception as e:
            logger.error(f"[FAIL] Failed to check if '{name}' exists: {e}")
            # If check fails, assume it doesn't exist to allow insert attempt
            return False

    def _get_row_by_point_id(self, point_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve row from Doltgres by qdrant_point_id.

        Args:
            point_id: Qdrant point ID (UUID string)

        Returns:
            Dictionary with row data, or None if not found
        """
        try:
            self.client.doltgres_cursor.execute(
                f'''
                SELECT name, content, meta_data, created_at
                FROM "{self.schema}"."{self.table}"
                WHERE qdrant_point_id = %s
                ''',
                (point_id,)
            )

            row = self.client.doltgres_cursor.fetchone()

            if not row:
                return None

            return {
                "name": row[0],
                "content": row[1],
                "meta_data": row[2] if row[2] else {},
                "created_at": row[3].isoformat() if row[3] else None
            }

        except Exception as e:
            logger.error(f"[FAIL] Failed to get row by point_id {point_id[:8]}...: {e}")
            return None

    def get_commit_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get version control history for knowledge base.

        This shows how the knowledge base has evolved over time.

        Args:
            limit: Maximum number of commits to return

        Returns:
            List of commits with format:
            [
                {
                    "commit_hash": "abc123...",
                    "committer": "system",
                    "message": "Saved query: Fetch unread emails",
                    "date": "2024-01-15T10:30:00"
                },
                ...
            ]

        Example:
            commits = knowledge.get_commit_history(limit=5)
            for commit in commits:
                print(f"{commit['date']}: {commit['message']}")
        """
        return self.client.get_commit_history(limit=limit)

    def count_entries(self) -> int:
        """
        Count total entries in knowledge base.

        Returns:
            Number of entries in Doltgres table
        """
        try:
            self.client.doltgres_cursor.execute(
                f'SELECT COUNT(*) FROM "{self.schema}"."{self.table}"'
            )
            count = self.client.doltgres_cursor.fetchone()[0]
            return count

        except Exception as e:
            logger.error(f"[FAIL] Failed to count entries: {e}")
            return 0

    def close(self):
        """Close database connections."""
        self.client.close()
        logger.info("[OK] HybridKnowledge connections closed")


# Example usage
if __name__ == "__main__":
    import os
    from agno.embedder import OpenAIEmbedder

    # Initialize HybridKnowledge
    knowledge = HybridKnowledge(
        schema="ai",
        table="sql_agent_knowledge",
        collection="sql_agent_vectors",
        doltgres_url=os.getenv("DB_URL", "postgresql://postgres:password@localhost:5433/ai"),
        qdrant_url=os.getenv("QDRANT_URL", "http://13.53.217.206:6333"),
        qdrant_api_key=os.getenv("QDRANT_API_KEY", ""),
        embedder=OpenAIEmbedder(
            id="openai/text-embedding-3-small",
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY")
        ),
        auto_commit=True
    )

    print("\n" + "="*80)
    print("HYBRID KNOWLEDGE - EXAMPLE USAGE")
    print("="*80)

    # Example 1: Add content
    print("\n📤 Example 1: Add content to knowledge base")
    knowledge.add_content(
        name="Fetch unread emails",
        text_content=json.dumps({
            "question": "Show me my unread emails",
            "query": "SELECT * FROM gmail_emails WHERE is_unread = true LIMIT 10",
            "summary": "Fetches up to 10 unread emails from Gmail inbox",
            "notes": "Uses virtual table via MCP integration"
        }),
        skip_if_exists=True
    )

    # Example 2: Search knowledge base
    print("\n🔍 Example 2: Search knowledge base")
    results = knowledge.search("unread emails", limit=5)
    print(f"Found {len(results)} results:")
    for i, result in enumerate(results, 1):
        print(f"\n  [{i}] {result['name']} (score: {result['score']:.3f})")
        print(f"      Query: {result['metadata']['query'][:60]}...")

    # Example 3: View commit history
    print("\n📜 Example 3: View commit history")
    commits = knowledge.get_commit_history(limit=5)
    print(f"Recent commits:")
    for commit in commits:
        print(f"  • {commit['commit_hash'][:8]}: {commit['message']}")

    # Example 4: Count entries
    print("\n📊 Example 4: Count entries")
    count = knowledge.count_entries()
    print(f"Total entries in knowledge base: {count}")

    knowledge.close()

    print("\n" + "="*80)
    print("EXAMPLE COMPLETE")
    print("="*80 + "\n")
