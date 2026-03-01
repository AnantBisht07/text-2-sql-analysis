"""
Hybrid Database Client
Unified interface for working with Doltgres (relational) + Qdrant (vectors)

This client ensures new data uploads work with both databases automatically.
"""

import psycopg
from psycopg.types.json import Jsonb
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct
import uuid
from typing import Dict, List, Any, Optional
import subprocess

class HybridDBClient:
    """
    Unified client for Doltgres + Qdrant hybrid architecture.

    Automatically:
    - Inserts relational data to Doltgres
    - Inserts vector embeddings to Qdrant
    - Links them via qdrant_point_id
    - Creates version control commits
    """

    def __init__(
        self,
        doltgres_url: str,
        qdrant_url: str,
        qdrant_api_key: str,
        auto_commit: bool = True
    ):
        """
        Initialize hybrid database client.

        Args:
            doltgres_url: PostgreSQL connection URL for Doltgres
                         (e.g., "postgresql://postgres:password@localhost:5433/postgres")
            qdrant_url: Qdrant HTTP URL (e.g., "http://13.53.217.206:6333")
            qdrant_api_key: Qdrant API key
            auto_commit: Auto-commit to Doltgres version control after inserts
        """
        # Parse Doltgres URL
        # Format: postgresql://user:password@host:port/database
        import urllib.parse
        parsed = urllib.parse.urlparse(doltgres_url)

        self.doltgres_config = {
            "host": parsed.hostname,
            "port": parsed.port or 5432,
            "user": parsed.username,
            "password": parsed.password,
            "dbname": parsed.path.lstrip('/')  # psycopg3 uses 'dbname' not 'database'
        }

        # Connect to Doltgres (psycopg3 uses connect() with conninfo string or kwargs)
        self.doltgres_conn = psycopg.connect(**self.doltgres_config, autocommit=False)
        self.doltgres_cursor = self.doltgres_conn.cursor()

        # Commit any pending transaction to ensure clean state
        self.doltgres_conn.commit()

        # Connect to Qdrant
        self.qdrant_client = QdrantClient(url=qdrant_url, api_key=qdrant_api_key)

        self.auto_commit = auto_commit

        print(f"[OK] Connected to Doltgres: {self.doltgres_config['host']}:{self.doltgres_config['port']}")
        print(f"[OK] Connected to Qdrant: {qdrant_url}")

    def insert_with_embedding(
        self,
        schema: str,
        table: str,
        collection: str,
        data: Dict[str, Any],
        embedding: List[float],
        commit_message: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Insert a row with embedding into both Doltgres and Qdrant.

        Args:
            schema: Database schema (e.g., "ai")
            table: Table name (e.g., "sql_agent_knowledge")
            collection: Qdrant collection name (e.g., "sql_agent_vectors")
            data: Dictionary of column values (without embedding)
            embedding: Vector embedding (list of floats)
            commit_message: Optional Doltgres commit message

        Returns:
            Dict with db_id and qdrant_point_id

        Example:
            result = client.insert_with_embedding(
                schema="ai",
                table="sql_agent_knowledge",
                collection="sql_agent_vectors",
                data={
                    "use_case": "fetch unread emails",
                    "params": {"q": "is:unread"},
                },
                embedding=[0.1, 0.2, ..., 0.9]
            )
            # Returns: {"db_id": 123, "qdrant_point_id": "uuid-xxx"}
        """

        try:
            # 1. Insert to Qdrant first
            point_id = str(uuid.uuid4())

            point = PointStruct(
                id=point_id,
                vector=embedding,
                payload=data  # Store metadata in Qdrant
            )

            self.qdrant_client.upsert(
                collection_name=collection,
                points=[point]
            )

            print(f"   [OK] Vector inserted to Qdrant: {collection} ({point_id})")

            # 2. Insert to Doltgres with qdrant_point_id
            # Auto-generate id if not provided
            if 'id' not in data:
                data['id'] = str(uuid.uuid4())

            data_with_point_id = {**data, "qdrant_point_id": point_id}

            columns = list(data_with_point_id.keys())
            # Convert dict values to Jsonb for proper PostgreSQL adaptation
            values = [
                Jsonb(v) if isinstance(v, dict) else v
                for v in data_with_point_id.values()
            ]
            placeholders = ', '.join(['%s'] * len(values))

            insert_sql = f'''
                INSERT INTO "{schema}"."{table}" ({', '.join([f'"{col}"' for col in columns])})
                VALUES ({placeholders})
                RETURNING id;
            '''

            self.doltgres_cursor.execute(insert_sql, values)
            db_id = self.doltgres_cursor.fetchone()[0]
            self.doltgres_conn.commit()

            print(f"   [OK] Row inserted to Doltgres: {schema}.{table} (id={db_id})")

            # 3. Create version control commit
            if self.auto_commit:
                message = commit_message or f"Insert row to {schema}.{table}"
                self.create_dolt_commit(message)

            return {
                "db_id": db_id,
                "qdrant_point_id": point_id,
                "status": "success"
            }

        except Exception as e:
            # Rollback on error
            self.doltgres_conn.rollback()
            print(f"   [FAIL] Error: {e}")
            raise

    def insert_without_embedding(
        self,
        schema: str,
        table: str,
        data: Dict[str, Any],
        commit_message: Optional[str] = None
    ) -> int:
        """
        Insert a row without embedding (regular table insert).

        Args:
            schema: Database schema (e.g., "olist_ecommerce")
            table: Table name (e.g., "orders")
            data: Dictionary of column values
            commit_message: Optional Doltgres commit message

        Returns:
            Row ID

        Example:
            db_id = client.insert_without_embedding(
                schema="olist_ecommerce",
                table="orders",
                data={
                    "order_id": "abc123",
                    "customer_id": 456,
                    "total": 99.99
                }
            )
        """

        try:
            # Auto-generate id if not provided
            if 'id' not in data:
                data['id'] = str(uuid.uuid4())

            columns = list(data.keys())
            # Convert dict values to Jsonb for proper PostgreSQL adaptation
            values = [
                Jsonb(v) if isinstance(v, dict) else v
                for v in data.values()
            ]
            placeholders = ', '.join(['%s'] * len(values))

            insert_sql = f'''
                INSERT INTO "{schema}"."{table}" ({', '.join([f'"{col}"' for col in columns])})
                VALUES ({placeholders})
                RETURNING id;
            '''

            self.doltgres_cursor.execute(insert_sql, values)
            db_id = self.doltgres_cursor.fetchone()[0]
            self.doltgres_conn.commit()

            print(f"   [OK] Row inserted to Doltgres: {schema}.{table} (id={db_id})")

            # Create version control commit
            if self.auto_commit:
                message = commit_message or f"Insert row to {schema}.{table}"
                self.create_dolt_commit(message)

            return db_id

        except Exception as e:
            self.doltgres_conn.rollback()
            print(f"   [FAIL] Error: {e}")
            raise

    def search_similar(
        self,
        collection: str,
        query_vector: List[float],
        limit: int = 5,
        score_threshold: float = 0.7
    ) -> List[Dict[str, Any]]:
        """
        Search for similar vectors in Qdrant.

        Args:
            collection: Qdrant collection name
            query_vector: Query embedding
            limit: Max number of results
            score_threshold: Minimum similarity score (0-1)

        Returns:
            List of results with scores and payloads

        Example:
            results = client.search_similar(
                collection="sql_agent_vectors",
                query_vector=[0.1, 0.2, ..., 0.9],
                limit=5
            )
        """

        from qdrant_client.models import SearchRequest, PointRequest

        search_result = self.qdrant_client.query_points(
            collection_name=collection,
            query=query_vector,
            limit=limit,
            score_threshold=score_threshold
        ).points

        results = []
        for point in search_result:
            results.append({
                "qdrant_point_id": point.id,
                "score": point.score,
                "payload": point.payload
            })

        return results

    def get_row_with_vector(
        self,
        schema: str,
        table: str,
        collection: str,
        row_id: int
    ) -> Optional[Dict[str, Any]]:
        """
        Get a row from Doltgres along with its vector from Qdrant.

        Args:
            schema: Database schema
            table: Table name
            collection: Qdrant collection name
            row_id: Row ID in Doltgres

        Returns:
            Dictionary with row data and vector
        """

        # Get row from Doltgres
        self.doltgres_cursor.execute(
            f'SELECT * FROM "{schema}"."{table}" WHERE id = %s',
            (row_id,)
        )
        row = self.doltgres_cursor.fetchone()

        if not row:
            return None

        col_names = [desc[0] for desc in self.doltgres_cursor.description]
        row_dict = dict(zip(col_names, row))

        # Get vector from Qdrant
        point_id = row_dict.get('qdrant_point_id')
        if point_id:
            try:
                point = self.qdrant_client.retrieve(
                    collection_name=collection,
                    ids=[point_id]
                )[0]
                row_dict['embedding'] = point.vector
            except:
                row_dict['embedding'] = None

        return row_dict

    def create_dolt_commit(self, message: str):
        """Create a Doltgres version control commit."""

        try:
            # Add all changes
            self.doltgres_cursor.execute("SELECT DOLT_ADD('-A');")

            # Create commit
            self.doltgres_cursor.execute(
                "SELECT DOLT_COMMIT('-m', %s);",
                (message,)
            )
            self.doltgres_conn.commit()

            print(f"   📝 Doltgres commit: {message}")

        except Exception as e:
            print(f"   [WARN]  Commit failed: {e}")

    def get_commit_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get Doltgres commit history."""

        self.doltgres_cursor.execute(
            f"SELECT commit_hash, committer, message, date FROM dolt_log LIMIT {limit};"
        )

        commits = []
        for row in self.doltgres_cursor.fetchall():
            commits.append({
                "commit_hash": row[0],
                "committer": row[1],
                "message": row[2],
                "date": row[3]
            })

        return commits

    def close(self):
        """Close database connections."""
        if self.doltgres_cursor:
            self.doltgres_cursor.close()
        if self.doltgres_conn:
            self.doltgres_conn.close()
        print("[OK] Connections closed")


# Example usage
if __name__ == "__main__":
    # Initialize client
    client = HybridDBClient(
        doltgres_url="postgresql://postgres:password@localhost:5433/postgres",
        qdrant_url="http://13.53.217.206:6333",
        qdrant_api_key="mYKJRv/rn9eTyOTC2GzbFjdixFJ6Je7+3Fe1WExjkCk=",
        auto_commit=True
    )

    # Example 1: Insert with embedding
    print("\n📤 Example 1: Insert with embedding")
    result = client.insert_with_embedding(
        schema="ai",
        table="sql_agent_knowledge",
        collection="sql_agent_vectors",
        data={
            "use_case": "Fetch unread emails from Gmail",
            "params": {"q": "is:unread", "max_results": 10},
        },
        embedding=[0.1] * 1536  # Dummy embedding
    )
    print(f"   Result: {result}")

    # Example 2: Search similar vectors
    print("\n🔍 Example 2: Search similar vectors")
    results = client.search_similar(
        collection="sql_agent_vectors",
        query_vector=[0.1] * 1536,
        limit=3
    )
    print(f"   Found {len(results)} similar vectors")

    # Example 3: View commit history
    print("\n📜 Example 3: View commit history")
    commits = client.get_commit_history(limit=5)
    for commit in commits:
        print(f"   • {commit['commit_hash'][:8]}: {commit['message']}")

    client.close()
