"""
Hierarchical Summarization for Large Datasets

This module enables comprehensive analysis of large result sets (1000+ items)
by processing data in chunks and generating hierarchical summaries.

Key Features:
- Chunk-based processing to handle any dataset size
- Progressive summarization with progress tracking
- LLM-powered content analysis
- Final meta-summary combining all insights
- Memory efficient (processes and discards chunks)

Use Case:
User: "Summarize ALL my emails from January"
→ Fetches 1000 emails
→ Processes in 10 chunks of 100
→ Generates comprehensive summary

Note: Still NO data storage - all emails deleted after summary generated.
"""

import pandas as pd
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass
from agno.utils.log import logger


@dataclass
class ChunkSummary:
    """Summary of a single chunk of data."""
    chunk_num: int
    total_chunks: int
    item_count: int
    summary_text: str
    key_themes: List[str]
    important_items: List[str]


@dataclass
class HierarchicalSummaryResult:
    """Final result of hierarchical summarization."""
    total_items: int
    chunks_processed: int
    chunk_summaries: List[ChunkSummary]
    final_summary: str
    key_insights: List[str]
    processing_time: float


class HierarchicalSummarizer:
    """
    Hierarchical summarization for large datasets.

    Processes data in chunks, generates summaries for each chunk,
    then combines into a comprehensive meta-summary.
    """

    def __init__(
        self,
        chunk_size: int = 100,
        llm_generate_fn: Optional[Callable[[str], str]] = None,
        progress_callback: Optional[Callable[[int, int], None]] = None
    ):
        """
        Initialize hierarchical summarizer.

        Args:
            chunk_size: Number of items per chunk (default: 100)
            llm_generate_fn: Function to call LLM for summary generation
            progress_callback: Optional callback for progress updates (chunk_num, total_chunks)
        """
        self.chunk_size = chunk_size
        self.llm_generate_fn = llm_generate_fn
        self.progress_callback = progress_callback

    def summarize(
        self,
        data: pd.DataFrame,
        content_columns: List[str],
        query_context: Optional[str] = None
    ) -> HierarchicalSummaryResult:
        """
        Generate hierarchical summary of large dataset.

        Args:
            data: DataFrame with items to summarize
            content_columns: Column names containing content to analyze (e.g., ['subject', 'snippet'])
            query_context: Optional context about the original query

        Returns:
            HierarchicalSummaryResult with comprehensive summary
        """
        import time
        start_time = time.time()

        total_items = len(data)
        num_chunks = (total_items + self.chunk_size - 1) // self.chunk_size

        logger.info(f"Starting hierarchical summarization: {total_items} items in {num_chunks} chunks")

        if total_items == 0:
            return HierarchicalSummaryResult(
                total_items=0,
                chunks_processed=0,
                chunk_summaries=[],
                final_summary="No data to summarize.",
                key_insights=[],
                processing_time=0.0
            )

        # Process each chunk
        chunk_summaries = []
        for chunk_idx in range(num_chunks):
            chunk_num = chunk_idx + 1
            start_idx = chunk_idx * self.chunk_size
            end_idx = min(start_idx + self.chunk_size, total_items)

            chunk_data = data.iloc[start_idx:end_idx]

            # Progress callback
            if self.progress_callback:
                self.progress_callback(chunk_num, num_chunks)

            logger.info(f"Processing chunk {chunk_num}/{num_chunks} (items {start_idx+1}-{end_idx})")

            # Generate summary for this chunk
            chunk_summary = self._summarize_chunk(
                chunk_data,
                content_columns,
                chunk_num,
                num_chunks,
                query_context
            )

            chunk_summaries.append(chunk_summary)

        # Generate final meta-summary
        logger.info("Generating final meta-summary...")
        final_summary, key_insights = self._generate_meta_summary(
            chunk_summaries,
            total_items,
            query_context
        )

        processing_time = time.time() - start_time

        result = HierarchicalSummaryResult(
            total_items=total_items,
            chunks_processed=num_chunks,
            chunk_summaries=chunk_summaries,
            final_summary=final_summary,
            key_insights=key_insights,
            processing_time=processing_time
        )

        logger.info(f"Hierarchical summarization complete: {total_items} items in {processing_time:.1f}s")

        return result

    def _summarize_chunk(
        self,
        chunk_data: pd.DataFrame,
        content_columns: List[str],
        chunk_num: int,
        total_chunks: int,
        query_context: Optional[str]
    ) -> ChunkSummary:
        """
        Generate summary for a single chunk of data.

        Args:
            chunk_data: DataFrame with chunk items
            content_columns: Columns to analyze
            chunk_num: Current chunk number
            total_chunks: Total number of chunks
            query_context: Query context

        Returns:
            ChunkSummary with analysis of this chunk
        """
        item_count = len(chunk_data)

        # Build text representation of chunk
        chunk_text = self._format_chunk_for_llm(chunk_data, content_columns)

        # Generate prompt for LLM
        prompt = self._build_chunk_summary_prompt(
            chunk_text,
            item_count,
            chunk_num,
            total_chunks,
            query_context
        )

        # Call LLM to generate summary
        if self.llm_generate_fn:
            summary_text = self.llm_generate_fn(prompt)
        else:
            # Fallback: simple statistical summary
            summary_text = self._generate_simple_summary(chunk_data, content_columns)

        # Extract key themes and important items
        key_themes = self._extract_themes(chunk_data, content_columns)
        important_items = self._extract_important_items(chunk_data, content_columns)

        return ChunkSummary(
            chunk_num=chunk_num,
            total_chunks=total_chunks,
            item_count=item_count,
            summary_text=summary_text,
            key_themes=key_themes,
            important_items=important_items
        )

    def _format_chunk_for_llm(
        self,
        chunk_data: pd.DataFrame,
        content_columns: List[str]
    ) -> str:
        """
        Format chunk data as text for LLM analysis.

        Args:
            chunk_data: DataFrame with chunk items
            content_columns: Columns to include

        Returns:
            Formatted text representation
        """
        lines = []

        for idx, row in chunk_data.iterrows():
            item_lines = [f"Item {idx + 1}:"]

            for col in content_columns:
                if col in row and pd.notna(row[col]):
                    value = str(row[col])
                    # Truncate long values
                    if len(value) > 500:
                        value = value[:500] + "..."
                    item_lines.append(f"  {col}: {value}")

            lines.append("\n".join(item_lines))

        return "\n\n".join(lines)

    def _build_chunk_summary_prompt(
        self,
        chunk_text: str,
        item_count: int,
        chunk_num: int,
        total_chunks: int,
        query_context: Optional[str]
    ) -> str:
        """
        Build LLM prompt for chunk summarization.

        Args:
            chunk_text: Formatted chunk data
            item_count: Number of items in chunk
            chunk_num: Current chunk number
            total_chunks: Total chunks
            query_context: Query context

        Returns:
            LLM prompt
        """
        context_str = f"\nQuery context: {query_context}" if query_context else ""

        prompt = f"""Analyze this batch of {item_count} items (chunk {chunk_num}/{total_chunks}).{context_str}

Data to analyze:
{chunk_text}

Provide a concise summary including:
1. Main themes or topics (3-5 key themes)
2. Important patterns or trends
3. Notable items requiring attention
4. Key statistics (if applicable)

Focus on actionable insights and key information."""

        return prompt

    def _generate_simple_summary(
        self,
        chunk_data: pd.DataFrame,
        content_columns: List[str]
    ) -> str:
        """
        Generate simple statistical summary (fallback when no LLM).

        Args:
            chunk_data: DataFrame with chunk items
            content_columns: Columns to analyze

        Returns:
            Simple summary text
        """
        summary_parts = [
            f"Chunk contains {len(chunk_data)} items."
        ]

        # Count unique values in each column
        for col in content_columns:
            if col in chunk_data.columns:
                unique_count = chunk_data[col].nunique()
                summary_parts.append(f"{col}: {unique_count} unique values")

        return " ".join(summary_parts)

    def _extract_themes(
        self,
        chunk_data: pd.DataFrame,
        content_columns: List[str]
    ) -> List[str]:
        """
        Extract key themes from chunk (simple keyword extraction).

        Args:
            chunk_data: DataFrame with chunk items
            content_columns: Columns to analyze

        Returns:
            List of themes
        """
        themes = []

        # Simple approach: most common words in content columns
        from collections import Counter
        words = Counter()

        for col in content_columns:
            if col in chunk_data.columns:
                for value in chunk_data[col].dropna():
                    # Simple word extraction (improve with NLP if needed)
                    value_words = str(value).lower().split()
                    words.update([w for w in value_words if len(w) > 4])

        # Get top 5 most common words as themes
        themes = [word for word, count in words.most_common(5)]

        return themes

    def _extract_important_items(
        self,
        chunk_data: pd.DataFrame,
        content_columns: List[str]
    ) -> List[str]:
        """
        Extract important items from chunk.

        Args:
            chunk_data: DataFrame with chunk items
            content_columns: Columns to analyze

        Returns:
            List of important items
        """
        important = []

        # Look for markers of importance (customize based on data type)
        importance_markers = ['urgent', 'important', 'critical', 'asap', 'deadline']

        for idx, row in chunk_data.iterrows():
            for col in content_columns:
                if col in row and pd.notna(row[col]):
                    value_lower = str(row[col]).lower()
                    if any(marker in value_lower for marker in importance_markers):
                        important.append(f"Item {idx + 1}: {str(row[col])[:100]}")
                        break

        return important[:5]  # Return top 5

    def _generate_meta_summary(
        self,
        chunk_summaries: List[ChunkSummary],
        total_items: int,
        query_context: Optional[str]
    ) -> tuple[str, List[str]]:
        """
        Generate final meta-summary combining all chunk summaries.

        Args:
            chunk_summaries: List of chunk summaries
            total_items: Total items analyzed
            query_context: Query context

        Returns:
            Tuple of (final_summary, key_insights)
        """
        # Combine all chunk summaries
        combined_summaries = "\n\n".join([
            f"Chunk {cs.chunk_num}/{cs.total_chunks} ({cs.item_count} items):\n{cs.summary_text}"
            for cs in chunk_summaries
        ])

        # Collect all themes
        all_themes = []
        for cs in chunk_summaries:
            all_themes.extend(cs.key_themes)

        # Count theme frequency
        from collections import Counter
        theme_counts = Counter(all_themes)
        top_themes = [theme for theme, count in theme_counts.most_common(10)]

        # Collect important items
        all_important = []
        for cs in chunk_summaries:
            all_important.extend(cs.important_items)

        # Build meta-summary prompt
        context_str = f"\nOriginal query: {query_context}" if query_context else ""

        prompt = f"""Generate a comprehensive final summary based on analysis of {total_items} items processed in {len(chunk_summaries)} batches.{context_str}

Chunk summaries:
{combined_summaries}

Top recurring themes:
{', '.join(top_themes[:5])}

Important items identified:
{chr(10).join(all_important[:10])}

Provide:
1. Executive summary of key findings
2. Main themes and patterns across all data
3. Critical insights and actionable items
4. Statistical overview if applicable
5. Recommendations or next steps

Be comprehensive but concise."""

        # Generate final summary using LLM
        if self.llm_generate_fn:
            final_summary = self.llm_generate_fn(prompt)
        else:
            # Fallback: simple combination
            final_summary = f"""Analysis of {total_items} items processed in {len(chunk_summaries)} chunks.

Key Themes: {', '.join(top_themes[:5])}

Summary: Processed {total_items} items across {len(chunk_summaries)} batches. Key patterns and themes have been identified in the chunk summaries above.

Important Items: {len(all_important)} items marked as important or urgent."""

        # Extract key insights
        key_insights = [
            f"Analyzed {total_items} total items",
            f"Processed in {len(chunk_summaries)} chunks",
            f"Top themes: {', '.join(top_themes[:3])}",
            f"{len(all_important)} important items identified"
        ]

        return final_summary, key_insights


def format_hierarchical_summary_for_display(result: HierarchicalSummaryResult) -> str:
    """
    Format hierarchical summary result for user display.

    Args:
        result: HierarchicalSummaryResult to format

    Returns:
        Formatted summary text
    """
    output = []

    # Header
    output.append("=" * 70)
    output.append(f"COMPREHENSIVE ANALYSIS: {result.total_items} Items")
    output.append("=" * 70)
    output.append("")

    # Processing info
    output.append(f"📊 Processed {result.chunks_processed} chunks in {result.processing_time:.1f} seconds")
    output.append("")

    # Key insights
    output.append("🔑 Key Insights:")
    for insight in result.key_insights:
        output.append(f"  • {insight}")
    output.append("")

    # Final summary
    output.append("📋 Summary:")
    output.append(result.final_summary)
    output.append("")

    # Chunk details (optional - can be verbose)
    if len(result.chunk_summaries) <= 5:
        output.append("📦 Chunk Breakdown:")
        for cs in result.chunk_summaries:
            output.append(f"\n  Chunk {cs.chunk_num}/{cs.total_chunks} ({cs.item_count} items):")
            output.append(f"    {cs.summary_text}")
            if cs.key_themes:
                output.append(f"    Themes: {', '.join(cs.key_themes[:3])}")

    output.append("")
    output.append("=" * 70)
    output.append("✅ Analysis Complete - All data processed and discarded (no storage)")
    output.append("=" * 70)

    return "\n".join(output)
