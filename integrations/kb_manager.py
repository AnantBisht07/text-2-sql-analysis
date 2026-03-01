"""
Integration Knowledge Base Manager

Handles all operations on integration knowledge bases:
- Searching for relevant examples
- Saving successful actions
- Updating success/failure counts
- Managing embeddings

Phase 2: Integration KB System
"""

import json
import os
from typing import List, Dict, Any, Optional
from datetime import datetime
from sqlalchemy import text
from agno.utils.log import logger

from integrations.registry import IntegrationConfig


class IntegrationKBManager:
    """Manager for integration knowledge base operations."""

    def __init__(self, integration: IntegrationConfig):
        """
        Initialize KB manager for a specific integration.

        Args:
            integration: Integration configuration
        """
        self.integration = integration
        self.kb_table = integration.get_kb_qualified_name()
        self.embedder = None  # Lazy load embedder
        self._demo_db = None  # Lazy load database

    def _get_db(self):
        """Lazy load database connection."""
        if self._demo_db is None:
            from db.demo_db import demo_db
            self._demo_db = demo_db
            logger.info(f"Initialized database connection for {self.integration.name}")
        return self._demo_db

    def _get_embedder(self):
        """Lazy load OpenRouter embedder."""
        if self.embedder is None:
            try:
                from agno.knowledge.embedder.openai import OpenAIEmbedder
                self.embedder = OpenAIEmbedder(
                    id="openai/text-embedding-3-small",  # OpenAI model via OpenRouter
                    api_key=os.getenv("OPENROUTER_API_KEY"),
                    base_url="https://openrouter.ai/api/v1"
                )
                logger.info(f"Initialized OpenRouter embedder for {self.integration.name}")
            except Exception as e:
                logger.error(f"Failed to initialize embedder: {e}")
                raise

        return self.embedder
    


    def search(
        self,
        query: str,
        limit: int = 5,
        action_filter: Optional[str] = None,
        category_filter: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search integration knowledge base using hybrid search.

        Args:
            query: Natural language search query
            limit: Maximum number of results
            action_filter: Filter by specific action name
            category_filter: Filter by categories (e.g., ['read', 'search'])

        Returns:
            List of knowledge base entries with similarity scores
        """
        try:
            # Generate embedding for query
            embedder = self._get_embedder()
            query_embedding = embedder.get_embedding(query)

            # Build SQL query with filters
            sql_filters = []
            params = {
                "query_embedding": str(query_embedding),
                "limit": limit
            }

            if action_filter:
                sql_filters.append("action = :action_filter")
                params["action_filter"] = action_filter

            if category_filter:
                sql_filters.append("categories && ARRAY[:category_filter]::text[]")
                params["category_filter"] = category_filter

            where_clause = f"WHERE {' AND '.join(sql_filters)}" if sql_filters else ""

            # Hybrid search: semantic (vector) + keyword (full-text)
            sql = f"""
            WITH semantic_search AS (
                SELECT
                    id,
                    action,
                    use_case,
                    params,
                    result_summary,
                    success_count,
                    failure_count,
                    avg_response_time_ms,
                    last_success_at,
                    categories,
                    notes,
                    (embedding <=> CAST(:query_embedding AS vector)) AS semantic_distance
                FROM {self.kb_table}
                {where_clause}
                ORDER BY embedding <=> CAST(:query_embedding AS vector)
                LIMIT :limit * 2
            ),
            keyword_search AS (
                SELECT
                    id,
                    action,
                    use_case,
                    params,
                    result_summary,
                    success_count,
                    failure_count,
                    avg_response_time_ms,
                    last_success_at,
                    categories,
                    notes,
                    ts_rank(to_tsvector('english', use_case || ' ' || COALESCE(notes, '')),
                            plainto_tsquery('english', :query)) AS keyword_rank
                FROM {self.kb_table}
                {where_clause}
                WHERE to_tsvector('english', use_case || ' ' || COALESCE(notes, '')) @@
                      plainto_tsquery('english', :query)
                ORDER BY keyword_rank DESC
                LIMIT :limit * 2
            )
            SELECT DISTINCT
                COALESCE(s.id, k.id) as id,
                COALESCE(s.action, k.action) as action,
                COALESCE(s.use_case, k.use_case) as use_case,
                COALESCE(s.params, k.params) as params,
                COALESCE(s.result_summary, k.result_summary) as result_summary,
                COALESCE(s.success_count, k.success_count) as success_count,
                COALESCE(s.failure_count, k.failure_count) as failure_count,
                COALESCE(s.avg_response_time_ms, k.avg_response_time_ms) as avg_response_time_ms,
                COALESCE(s.last_success_at, k.last_success_at) as last_success_at,
                COALESCE(s.categories, k.categories) as categories,
                COALESCE(s.notes, k.notes) as notes,
                COALESCE(s.semantic_distance, 999) as semantic_distance,
                COALESCE(k.keyword_rank, 0) as keyword_rank,
                (COALESCE(1.0 / (1.0 + s.semantic_distance), 0) * 0.7 +
                 COALESCE(k.keyword_rank, 0) * 0.3) as combined_score
            FROM semantic_search s
            FULL OUTER JOIN keyword_search k ON s.id = k.id
            ORDER BY combined_score DESC
            LIMIT :limit
            """

            params["query"] = query

            with self._get_db().Session() as session:
                result = session.execute(text(sql), params)
                rows = result.fetchall()

                results = []
                for row in rows:
                    results.append({
                        "id": row.id,
                        "action": row.action,
                        "use_case": row.use_case,
                        "params": row.params,
                        "result_summary": row.result_summary,
                        "success_count": row.success_count,
                        "failure_count": row.failure_count,
                        "avg_response_time_ms": row.avg_response_time_ms,
                        "last_success_at": row.last_success_at,
                        "categories": row.categories,
                        "notes": row.notes,
                        "similarity_score": float(row.combined_score)
                    })

                logger.info(f"Found {len(results)} results for query: {query[:50]}...")
                return results

        except Exception as e:
            logger.error(f"Failed to search integration KB: {e}")
            import traceback
            traceback.print_exc()
            return []

    def save_action(
        self,
        action: str,
        use_case: str,
        params: Dict[str, Any],
        result_summary: Optional[str] = None,
        full_result: Optional[str] = None,
        response_time_ms: Optional[int] = None,
        categories: Optional[List[str]] = None,
        notes: Optional[str] = None,
        user_id: Optional[str] = None
    ) -> bool:
        """
        Save a successful action to the knowledge base.

        Args:
            action: Action name (e.g., 'GMAIL_FETCH_EMAILS')
            use_case: Natural language description
            params: Parameters that worked
            result_summary: Brief summary of result
            full_result: Full result content (for deep analysis)
            response_time_ms: Response time in milliseconds
            categories: Action categories
            notes: Additional notes
            user_id: User who validated this

        Returns:
            True if saved successfully
        """
        try:
            # Generate embedding from FULL CONTENT (not just summary)
            embedder = self._get_embedder()
            # Use full_result if available, otherwise fall back to summary
            content_for_embedding = full_result or result_summary or ""
            embedding_text = f"{use_case} {action} {content_for_embedding} {notes or ''}"
            try:
                embedding = embedder.get_embedding(embedding_text)
            except Exception as embed_err:
                logger.warning(f"Embedding failed (using fallback): {embed_err}")
                # Fallback to zero vector (dimension 1536 for text-embedding-3-small)
                embedding = [0.0] * 1536

            # Check if similar entry exists
            existing = self._find_similar_entry(action, params)

            if existing:
                # Update existing entry (increment success count)
                return self._update_existing_entry(
                    existing["id"],
                    response_time_ms,
                    result_summary,
                    full_result
                )
            else:
                # Insert new entry
                sql = f"""
                INSERT INTO {self.kb_table} (
                    action,
                    use_case,
                    params,
                    result_summary,
                    full_result,
                    success_count,
                    avg_response_time_ms,
                    last_success_at,
                    user_id,
                    notes,
                    categories,
                    embedding,
                    created_at,
                    updated_at
                ) VALUES (
                    :action,
                    :use_case,
                    CAST(:params AS jsonb),
                    :result_summary,
                    :full_result,
                    1,
                    :response_time_ms,
                    NOW(),
                    :user_id,
                    :notes,
                    :categories,
                    CAST(:embedding AS vector),
                    NOW(),
                    NOW()
                )
                """

                with self._get_db().Session() as session:
                    session.execute(text(sql), {
                        "action": action,
                        "use_case": use_case,
                        "params": json.dumps(params),
                        "result_summary": result_summary,
                        "full_result": full_result,
                        "response_time_ms": response_time_ms,
                        "user_id": user_id,
                        "notes": notes,
                        "categories": categories or [],
                        "embedding": str(embedding)
                    })
                    session.commit()

                logger.info(f"✓ Saved new knowledge: {action} - {use_case[:50]}...")
                return True

        except Exception as e:
            logger.error(f"Failed to save action to KB: {e}")
            import traceback
            traceback.print_exc()
            return False

    def _find_similar_entry(
        self,
        action: str,
        params: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Find existing entry with same action and similar params."""
        try:
            sql = f"""
            SELECT id, action, params, success_count, avg_response_time_ms
            FROM {self.kb_table}
            WHERE action = :action
            AND params = CAST(:params AS jsonb)
            LIMIT 1
            """

            with self._get_db().Session() as session:
                result = session.execute(text(sql), {
                    "action": action,
                    "params": json.dumps(params)
                })
                row = result.fetchone()

                if row:
                    return {
                        "id": row.id,
                        "action": row.action,
                        "params": row.params,
                        "success_count": row.success_count,
                        "avg_response_time_ms": row.avg_response_time_ms
                    }

                return None

        except Exception as e:
            logger.error(f"Failed to find similar entry: {e}")
            return None

    def _update_existing_entry(
        self,
        entry_id: int,
        response_time_ms: Optional[int],
        result_summary: Optional[str],
        full_result: Optional[str] = None
    ) -> bool:
        """Update existing entry with new success."""
        try:
            sql = f"""
            UPDATE {self.kb_table}
            SET
                success_count = success_count + 1,
                avg_response_time_ms = CASE
                    WHEN :response_time_ms IS NOT NULL THEN
                        (COALESCE(avg_response_time_ms, 0) * success_count + :response_time_ms) / (success_count + 1)
                    ELSE avg_response_time_ms
                END,
                last_success_at = NOW(),
                updated_at = NOW(),
                result_summary = COALESCE(:result_summary, result_summary),
                full_result = COALESCE(:full_result, full_result)
            WHERE id = :entry_id
            """

            with self._get_db().Session() as session:
                session.execute(text(sql), {
                    "entry_id": entry_id,
                    "response_time_ms": response_time_ms,
                    "result_summary": result_summary,
                    "full_result": full_result
                })
                session.commit()

            logger.info(f"✓ Updated existing knowledge entry (id={entry_id})")
            return True

        except Exception as e:
            logger.error(f"Failed to update existing entry: {e}")
            return False

    def record_failure(
        self,
        action: str,
        params: Dict[str, Any],
        error_message: str
    ) -> bool:
        """Record a failed action attempt."""
        try:
            # Find existing entry
            existing = self._find_similar_entry(action, params)

            if existing:
                sql = f"""
                UPDATE {self.kb_table}
                SET
                    failure_count = failure_count + 1,
                    notes = COALESCE(notes || '\n', '') || 'Failure: {error_message}',
                    updated_at = NOW()
                WHERE id = :entry_id
                """

                with self._get_db().Session() as session:
                    session.execute(text(sql), {"entry_id": existing["id"]})
                    session.commit()

                logger.info(f"✓ Recorded failure for entry (id={existing['id']})")
                return True
            else:
                # Don't create new entries for failures
                logger.info(f"No existing entry to record failure for: {action}")
                return False

        except Exception as e:
            logger.error(f"Failed to record failure: {e}")
            return False

    def get_popular_actions(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get most frequently used actions."""
        try:
            sql = f"""
            SELECT
                action,
                use_case,
                params,
                result_summary,
                success_count,
                avg_response_time_ms,
                categories
            FROM {self.kb_table}
            ORDER BY success_count DESC
            LIMIT :limit
            """

            with self._get_db().Session() as session:
                result = session.execute(text(sql), {"limit": limit})
                rows = result.fetchall()

                return [{
                    "action": row.action,
                    "use_case": row.use_case,
                    "params": row.params,
                    "result_summary": row.result_summary,
                    "success_count": row.success_count,
                    "avg_response_time_ms": row.avg_response_time_ms,
                    "categories": row.categories
                } for row in rows]

        except Exception as e:
            logger.error(f"Failed to get popular actions: {e}")
            return []

    def save_recent_query(
        self,
        user_query: str,
        action: str,
        params: Dict[str, Any],
        result_summary: Optional[str] = None,
        full_result: Optional[str] = None,
        response_time_ms: Optional[int] = None,
        user_id: Optional[str] = None
    ) -> bool:
        """
        Save a recent query to the knowledge base for future reference.

        This is a convenience method that automatically categorizes as 'recent_query'
        and uses the query itself as the use_case.

        Args:
            user_query: The natural language query from the user
            action: Action that was executed
            params: Parameters used
            result_summary: Brief summary of results
            full_result: Full result content
            response_time_ms: Response time in milliseconds
            user_id: User who ran the query

        Returns:
            True if saved successfully

        Example:
            >>> kb_manager.save_recent_query(
            ...     user_query="Show me emails from last week",
            ...     action="GMAIL_FETCH_EMAILS",
            ...     params={"q": "after:2026/02/09", "max_results": 10},
            ...     result_summary="10 emails found",
            ...     full_result="<full email data...>",
            ...     user_id="user_123"
            ... )
        """
        try:
            logger.info(f"[KB Manager] Saving recent query: '{user_query[:50]}...'")

            return self.save_action(
                action=action,
                use_case=user_query,  # Use the query as the use_case
                params=params,
                result_summary=result_summary,
                full_result=full_result,
                response_time_ms=response_time_ms,
                categories=["recent_query"],  # Tag as recent query
                notes=f"Query saved at {datetime.now().isoformat()}",
                user_id=user_id
            )

        except Exception as e:
            logger.error(f"Failed to save recent query: {e}")
            import traceback
            traceback.print_exc()
            return False
