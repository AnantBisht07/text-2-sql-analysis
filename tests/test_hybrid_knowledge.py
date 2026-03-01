"""
Unit tests for HybridKnowledge

Tests the Agno Knowledge-compatible wrapper for HybridDBClient.
"""

import json
import pytest
from unittest.mock import Mock, MagicMock, patch
from datetime import datetime

from core.hybrid_knowledge import HybridKnowledge


class MockEmbedder:
    """Mock embedder for testing."""

    def get_embedding(self, text: str):
        """Return a dummy embedding (1536 dimensions)."""
        # Use hash of text to make embeddings deterministic but different
        seed = hash(text) % 1000
        return [seed / 1000.0] * 1536


@pytest.fixture
def mock_hybrid_client():
    """Create mock HybridDBClient."""
    client = Mock()

    # Mock cursor
    cursor = Mock()
    client.doltgres_cursor = cursor
    client.doltgres_conn = Mock()

    # Mock insert_with_embedding
    client.insert_with_embedding.return_value = {
        "db_id": 123,
        "qdrant_point_id": "test-uuid-123",
        "status": "success"
    }

    # Mock search_similar
    client.search_similar.return_value = [
        {
            "qdrant_point_id": "test-uuid-123",
            "score": 0.95,
            "payload": {"name": "Test Query"}
        }
    ]

    # Mock get_commit_history
    client.get_commit_history.return_value = [
        {
            "commit_hash": "abc123def456",
            "committer": "system",
            "message": "Saved query: Test Query",
            "date": datetime.utcnow()
        }
    ]

    return client


@pytest.fixture
def hybrid_knowledge(mock_hybrid_client):
    """Create HybridKnowledge instance with mocked client."""

    with patch('core.hybrid_knowledge.HybridDBClient', return_value=mock_hybrid_client):
        knowledge = HybridKnowledge(
            schema="ai",
            table="sql_agent_knowledge",
            collection="sql_agent_vectors",
            doltgres_url="postgresql://test:test@localhost:5433/test",
            qdrant_url="http://localhost:6333",
            qdrant_api_key="test_key",
            embedder=MockEmbedder(),
            auto_commit=True
        )

        # Manually set client (since we're patching the constructor)
        knowledge.client = mock_hybrid_client

        return knowledge


def test_add_content_success(hybrid_knowledge, mock_hybrid_client):
    """Test successfully adding content to knowledge base."""

    # Mock _exists to return False
    mock_hybrid_client.doltgres_cursor.fetchone.return_value = [False]

    # Add content
    test_payload = {
        "question": "Show me unread emails",
        "query": "SELECT * FROM gmail_emails WHERE is_unread=true",
        "summary": "Fetches unread emails",
        "notes": "Uses virtual table"
    }

    hybrid_knowledge.add_content(
        name="Fetch unread emails",
        text_content=json.dumps(test_payload),
        skip_if_exists=True
    )

    # Verify insert_with_embedding was called
    mock_hybrid_client.insert_with_embedding.assert_called_once()

    # Verify arguments
    call_args = mock_hybrid_client.insert_with_embedding.call_args
    assert call_args[1]["schema"] == "ai"
    assert call_args[1]["table"] == "sql_agent_knowledge"
    assert call_args[1]["collection"] == "sql_agent_vectors"
    assert call_args[1]["commit_message"] == "Saved query: Fetch unread emails"

    # Verify data structure
    data = call_args[1]["data"]
    assert data["name"] == "Fetch unread emails"
    assert data["question"] == "Show me unread emails"
    assert data["query"] == "SELECT * FROM gmail_emails WHERE is_unread=true"
    assert data["summary"] == "Fetches unread emails"
    assert data["notes"] == "Uses virtual table"

    # Verify embedding was generated
    embedding = call_args[1]["embedding"]
    assert isinstance(embedding, list)
    assert len(embedding) == 1536


def test_add_content_skip_if_exists(hybrid_knowledge, mock_hybrid_client):
    """Test skipping add when content already exists."""

    # Mock _exists to return True
    mock_hybrid_client.doltgres_cursor.fetchone.return_value = [True]

    # Add content with skip_if_exists=True
    test_payload = {
        "question": "Test question",
        "query": "SELECT * FROM test"
    }

    hybrid_knowledge.add_content(
        name="Existing Query",
        text_content=json.dumps(test_payload),
        skip_if_exists=True
    )

    # Verify insert was NOT called
    mock_hybrid_client.insert_with_embedding.assert_not_called()


def test_add_content_invalid_json(hybrid_knowledge):
    """Test adding content with invalid JSON."""

    with pytest.raises(ValueError, match="text_content must be valid JSON"):
        hybrid_knowledge.add_content(
            name="Invalid JSON",
            text_content="not a json string {invalid",
            skip_if_exists=False
        )


def test_search_success(hybrid_knowledge, mock_hybrid_client):
    """Test successful search."""

    # Mock Qdrant search results
    mock_hybrid_client.search_similar.return_value = [
        {
            "qdrant_point_id": "uuid-123",
            "score": 0.95,
            "payload": {}
        }
    ]

    # Mock Doltgres row retrieval
    mock_hybrid_client.doltgres_cursor.fetchone.return_value = [
        "Fetch unread emails",  # name
        '{"question": "Show me unread emails"}',  # content
        "Show me unread emails",  # question
        "SELECT * FROM gmail_emails WHERE is_unread=true",  # query
        "Fetches unread emails",  # summary
        "Uses virtual table",  # notes
        datetime.utcnow()  # created_at
    ]

    # Search
    results = hybrid_knowledge.search("unread emails", limit=5)

    # Verify search_similar was called
    mock_hybrid_client.search_similar.assert_called_once()

    # Verify results
    assert len(results) == 1
    assert results[0]["name"] == "Fetch unread emails"
    assert results[0]["score"] == 0.95
    assert results[0]["metadata"]["question"] == "Show me unread emails"
    assert "gmail_emails" in results[0]["metadata"]["query"]


def test_search_no_results(hybrid_knowledge, mock_hybrid_client):
    """Test search with no results."""

    # Mock empty Qdrant results
    mock_hybrid_client.search_similar.return_value = []

    # Search
    results = hybrid_knowledge.search("nonexistent query", limit=5)

    # Verify results are empty
    assert len(results) == 0


def test_search_with_missing_doltgres_row(hybrid_knowledge, mock_hybrid_client):
    """Test search when Qdrant has result but Doltgres row is missing."""

    # Mock Qdrant search results
    mock_hybrid_client.search_similar.return_value = [
        {
            "qdrant_point_id": "uuid-orphaned",
            "score": 0.90,
            "payload": {}
        }
    ]

    # Mock Doltgres row retrieval returning None
    mock_hybrid_client.doltgres_cursor.fetchone.return_value = None

    # Search
    results = hybrid_knowledge.search("test query", limit=5)

    # Verify results are empty (orphaned Qdrant vector ignored)
    assert len(results) == 0


def test_exists_true(hybrid_knowledge, mock_hybrid_client):
    """Test _exists when entry exists."""

    # Mock database response
    mock_hybrid_client.doltgres_cursor.fetchone.return_value = [True]

    # Check exists
    exists = hybrid_knowledge._exists("Existing Query")

    # Verify result
    assert exists is True


def test_exists_false(hybrid_knowledge, mock_hybrid_client):
    """Test _exists when entry doesn't exist."""

    # Mock database response
    mock_hybrid_client.doltgres_cursor.fetchone.return_value = [False]

    # Check exists
    exists = hybrid_knowledge._exists("New Query")

    # Verify result
    assert exists is False


def test_get_row_by_point_id_success(hybrid_knowledge, mock_hybrid_client):
    """Test retrieving row by Qdrant point ID."""

    # Mock database response
    test_time = datetime.utcnow()
    mock_hybrid_client.doltgres_cursor.fetchone.return_value = [
        "Test Query",  # name
        '{"question": "test"}',  # content
        "test question",  # question
        "SELECT * FROM test",  # query
        "Test summary",  # summary
        "Test notes",  # notes
        test_time  # created_at
    ]

    # Get row
    row = hybrid_knowledge._get_row_by_point_id("uuid-123")

    # Verify result
    assert row is not None
    assert row["name"] == "Test Query"
    assert row["question"] == "test question"
    assert row["query"] == "SELECT * FROM test"
    assert row["summary"] == "Test summary"
    assert row["notes"] == "Test notes"
    assert row["created_at"] == test_time.isoformat()


def test_get_row_by_point_id_not_found(hybrid_knowledge, mock_hybrid_client):
    """Test retrieving row that doesn't exist."""

    # Mock database response
    mock_hybrid_client.doltgres_cursor.fetchone.return_value = None

    # Get row
    row = hybrid_knowledge._get_row_by_point_id("uuid-nonexistent")

    # Verify result is None
    assert row is None


def test_get_commit_history(hybrid_knowledge, mock_hybrid_client):
    """Test getting commit history."""

    # Mock commit history
    test_date = datetime.utcnow()
    mock_hybrid_client.get_commit_history.return_value = [
        {
            "commit_hash": "abc123",
            "committer": "system",
            "message": "Saved query: Test",
            "date": test_date
        }
    ]

    # Get history
    commits = hybrid_knowledge.get_commit_history(limit=5)

    # Verify
    assert len(commits) == 1
    assert commits[0]["commit_hash"] == "abc123"
    assert commits[0]["message"] == "Saved query: Test"


def test_count_entries(hybrid_knowledge, mock_hybrid_client):
    """Test counting entries in knowledge base."""

    # Mock count result
    mock_hybrid_client.doltgres_cursor.fetchone.return_value = [42]

    # Count entries
    count = hybrid_knowledge.count_entries()

    # Verify
    assert count == 42


def test_count_entries_error(hybrid_knowledge, mock_hybrid_client):
    """Test count_entries with database error."""

    # Mock database error
    mock_hybrid_client.doltgres_cursor.execute.side_effect = Exception("Database error")

    # Count entries (should return 0 on error)
    count = hybrid_knowledge.count_entries()

    # Verify
    assert count == 0


def test_close(hybrid_knowledge, mock_hybrid_client):
    """Test closing connections."""

    # Close
    hybrid_knowledge.close()

    # Verify client close was called
    mock_hybrid_client.close.assert_called_once()


def test_embedder_integration():
    """Test that MockEmbedder generates consistent embeddings."""

    embedder = MockEmbedder()

    # Generate embeddings for same text twice
    text = "test query"
    embedding1 = embedder.get_embedding(text)
    embedding2 = embedder.get_embedding(text)

    # Verify consistency
    assert embedding1 == embedding2
    assert len(embedding1) == 1536

    # Verify different text produces different embedding
    embedding3 = embedder.get_embedding("different text")
    assert embedding3 != embedding1


def test_add_content_minimal_payload(hybrid_knowledge, mock_hybrid_client):
    """Test adding content with minimal JSON payload."""

    # Mock _exists to return False
    mock_hybrid_client.doltgres_cursor.fetchone.return_value = [False]

    # Add content with only required fields
    minimal_payload = {
        "query": "SELECT * FROM test"
    }

    hybrid_knowledge.add_content(
        name="Minimal Query",
        text_content=json.dumps(minimal_payload),
        skip_if_exists=False
    )

    # Verify insert was called
    mock_hybrid_client.insert_with_embedding.assert_called_once()

    # Verify data has default empty strings for missing fields
    data = mock_hybrid_client.insert_with_embedding.call_args[1]["data"]
    assert data["question"] == ""
    assert data["summary"] == ""
    assert data["notes"] == ""
    assert data["query"] == "SELECT * FROM test"


# Integration test (requires real database connections - skip by default)
@pytest.mark.skip(reason="Requires real Doltgres and Qdrant connections")
def test_integration_full_workflow():
    """
    Full integration test with real HybridDBClient.

    This test requires:
    - Doltgres running on port 5433
    - Qdrant running on port 6333
    - Valid API keys in environment

    To run: pytest -v -m integration tests/test_hybrid_knowledge.py::test_integration_full_workflow
    """
    import os
    from agno.embedder import OpenAIEmbedder

    # Create real HybridKnowledge instance
    knowledge = HybridKnowledge(
        schema="ai",
        table="sql_agent_knowledge",
        collection="sql_agent_vectors",
        doltgres_url=os.getenv("DB_URL"),
        qdrant_url=os.getenv("QDRANT_URL"),
        qdrant_api_key=os.getenv("QDRANT_API_KEY"),
        embedder=OpenAIEmbedder(
            id="openai/text-embedding-3-small",
            base_url="https://openrouter.ai/api/v1",
            api_key=os.getenv("OPENROUTER_API_KEY")
        ),
        auto_commit=True
    )

    # Test 1: Add content
    test_payload = {
        "question": "Integration test query",
        "query": "SELECT * FROM test WHERE id=1",
        "summary": "Test query for integration testing",
        "notes": "This is a test"
    }

    knowledge.add_content(
        name="Integration Test Query",
        text_content=json.dumps(test_payload),
        skip_if_exists=False
    )

    # Test 2: Search
    results = knowledge.search("integration test", limit=5)
    assert len(results) > 0
    assert any("Integration Test" in r["name"] for r in results)

    # Test 3: Count
    count = knowledge.count_entries()
    assert count > 0

    # Test 4: History
    commits = knowledge.get_commit_history(limit=5)
    assert len(commits) > 0
    assert any("Integration Test" in c["message"] for c in commits)

    knowledge.close()


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v", "--tb=short"])
