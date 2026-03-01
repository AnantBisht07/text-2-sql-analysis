"""
Metadata definitions (names, actions, KB tables)

Integration Registry - Central configuration for all available integrations.

Each integration has:
- Provider name (gmail, slack, googledocs, etc.)
- Knowledge base table name
- Available actions with schemas
- Timeout configurations
- Common workflows and use cases

Phase 2: Integration Knowledge Base System
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List


@dataclass
class ActionConfig:
    """Configuration for a single integration action."""

    # Identity
    name: str                               # Action name (e.g., "GMAIL_FETCH_EMAILS")
    display_name: str                       # Human-readable name
    description: str                        # What this action does

    # Parameters
    required_params: List[str] = field(default_factory=list)  # Required parameter names
    optional_params: List[str] = field(default_factory=list)  # Optional parameter names

    # Parameter hints (examples)
    param_hints: Dict[str, str] = field(default_factory=dict)  # param_name -> example/description

    # Examples
    example_params: Dict[str, Any] = field(default_factory=dict)  # Example parameter values

    # Performance
    typical_response_time_ms: int = 2000    # Typical response time in ms
    timeout_override: Optional[int] = None  # Override default timeout (seconds)

    # Categories
    categories: List[str] = field(default_factory=list)  # ["read", "write", "search"]


@dataclass
class IntegrationConfig:
    """Configuration for a single integration (provider)."""

    # Identity
    name: str                               # Unique identifier (e.g., "gmail", "slack")
    display_name: str                       # Human-readable name
    description: str                        # Brief description
    provider_type: str                      # Type: "email", "messaging", "docs", "calendar"

    # Knowledge Base
    kb_table: str                           # Knowledge base table name
    kb_schema: str = "ai"                   # PostgreSQL schema for KB table

    # Actions
    actions: List[ActionConfig] = field(default_factory=list)

    # Common workflows (for suggestions)
    common_workflows: List[str] = field(default_factory=list)

    # Domain keywords (for context)
    domain_keywords: List[str] = field(default_factory=list)

    # Timeouts
    timeout_default: int = 60               # Default timeout in seconds
    timeout_slow_ops: int = 120             # Timeout for slow operations

    # Status
    requires_oauth: bool = True             # Requires OAuth connection

    def get_kb_qualified_name(self) -> str:
        """Get fully qualified KB table name."""
        return f"{self.kb_schema}.{self.kb_table}"

    def get_action_by_name(self, action_name: str) -> Optional[ActionConfig]:
        """Get action configuration by name."""
        for action in self.actions:
            if action.name == action_name:
                return action
        return None

    def get_system_message_intro(self) -> str:
        """Get system message introduction for this integration."""
        action_names = [a.name for a in self.actions[:5]]
        more = f" and {len(self.actions) - 5} more" if len(self.actions) > 5 else ""

        return f"""You are an MCP Data Agent with access to **{self.display_name}**.

Integration: {self.display_name}
Provider: {self.name}
Type: {self.provider_type}
Description: {self.description}
Available Actions: {', '.join(action_names)}{more}
"""


# =============================================================================
# Gmail Integration
# =============================================================================

GMAIL = IntegrationConfig(
    name="gmail",
    display_name="Gmail",
    description="Google Gmail email service - send, receive, search, and manage emails",
    provider_type="email",
    kb_table="gmail_integration_knowledge",
    actions=[
        ActionConfig(
            name="GMAIL_FETCH_EMAILS",
            display_name="Fetch Emails",
            description="Search and retrieve emails from Gmail. IMPORTANT: Returns full email content. For summaries, use max_results=10 or less.",
            required_params=[],
            optional_params=["q", "max_results", "label_ids", "format"],
            param_hints={
                "q": "Gmail search query (e.g., 'in:sent', 'is:unread', 'from:user@example.com')",
                "max_results": "Maximum number of emails to return (default: 10, CRITICAL: use small values for summaries)",
                "label_ids": "Filter by label IDs (e.g., ['INBOX', 'UNREAD'])",
                "format": "Response format: 'full' (default), 'metadata' (subject/from/date only), 'minimal' (IDs only)"
            },
            example_params={
                "q": "in:sent",
                "max_results": 5,
                "format": "metadata"
            },
            typical_response_time_ms=3000,
            categories=["read", "search"]
        ),
        ActionConfig(
            name="GMAIL_GET_EMAIL_STATS",
            display_name="Get Email Statistics",
            description="Get email count and statistics without fetching full content. Use this for summaries.",
            required_params=[],
            optional_params=["q", "label_ids"],
            param_hints={
                "q": "Gmail search query (e.g., 'is:unread', 'in:inbox')",
                "label_ids": "Filter by label IDs (e.g., ['INBOX', 'SENT'])"
            },
            example_params={
                "q": "in:inbox",
                "label_ids": ["INBOX"]
            },
            typical_response_time_ms=1000,
            categories=["read", "stats", "count"]
        ),
        ActionConfig(
            name="GMAIL_SEND_EMAIL",
            display_name="Send Email",
            description="Send an email via Gmail",
            required_params=["to", "subject", "body"],
            optional_params=["cc", "bcc", "attachments"],
            param_hints={
                "to": "Recipient email address or comma-separated addresses",
                "subject": "Email subject line",
                "body": "Email body content (plain text or HTML)",
                "cc": "CC recipients (comma-separated)",
                "bcc": "BCC recipients (comma-separated)"
            },
            example_params={
                "to": "recipient@example.com",
                "subject": "Test Email",
                "body": "This is a test email sent via API."
            },
            typical_response_time_ms=2000,
            categories=["write", "send"]
        ),
        ActionConfig(
            name="GMAIL_READ_EMAIL",
            display_name="Read Email",
            description="Read a specific email by ID",
            required_params=["message_id"],
            optional_params=["format"],
            param_hints={
                "message_id": "The Gmail message ID",
                "format": "Response format: 'full', 'metadata', 'minimal' (default: 'full')"
            },
            example_params={
                "message_id": "18c1a2b3d4e5f6g7",
                "format": "full"
            },
            typical_response_time_ms=1500,
            categories=["read"]
        ),
        ActionConfig(
            name="GMAIL_DELETE_EMAIL",
            display_name="Delete Email",
            description="Move an email to trash",
            required_params=["message_id"],
            optional_params=[],
            param_hints={
                "message_id": "The Gmail message ID to delete"
            },
            example_params={
                "message_id": "18c1a2b3d4e5f6g7"
            },
            typical_response_time_ms=1000,
            categories=["write", "delete"]
        ),
    ],
    common_workflows=[
        "Get email count and statistics",
        "Fetch unread emails (use format=metadata for summaries)",
        "Search emails from specific sender",
        "Send email to recipient",
        "Get latest sent emails",
        "Read specific email by ID",
        "Delete or archive email",
        "Search emails by subject or date",
        "Get email summary without full content"
    ],
    domain_keywords=[
        "email", "inbox", "sent", "unread", "draft", "spam", "trash",
        "label", "thread", "attachment", "recipient", "sender", "subject"
    ],
    timeout_default=60,
    timeout_slow_ops=120,
    requires_oauth=True
)


# =============================================================================
# Slack Integration
# =============================================================================

SLACK = IntegrationConfig(
    name="slack",
    display_name="Slack",
    description="Slack messaging platform - send messages, read channels, manage workspaces",
    provider_type="messaging",
    kb_table="slack_integration_knowledge",
    actions=[
        ActionConfig(
            name="SLACK_SEND_MESSAGE",
            display_name="Send Message",
            description="Send a message to a Slack channel or user",
            required_params=["channel", "text"],
            optional_params=["thread_ts", "blocks"],
            param_hints={
                "channel": "Channel ID or name (e.g., '#general', '@username')",
                "text": "Message text content",
                "thread_ts": "Thread timestamp to reply to a thread"
            },
            example_params={
                "channel": "#general",
                "text": "Hello from the API!"
            },
            typical_response_time_ms=1500,
            categories=["write", "send"]
        ),
        ActionConfig(
            name="SLACK_LIST_CHANNELS",
            display_name="List Channels",
            description="List all channels in the workspace",
            required_params=[],
            optional_params=["limit", "types"],
            param_hints={
                "limit": "Maximum number of channels to return",
                "types": "Channel types: 'public_channel', 'private_channel', 'im', 'mpim'"
            },
            example_params={
                "limit": 100,
                "types": "public_channel"
            },
            typical_response_time_ms=2000,
            categories=["read", "list"]
        ),
        ActionConfig(
            name="SLACK_READ_MESSAGES",
            display_name="Read Messages",
            description="Read messages from a channel",
            required_params=["channel"],
            optional_params=["limit", "oldest", "latest"],
            param_hints={
                "channel": "Channel ID or name",
                "limit": "Number of messages to retrieve (default: 10)",
                "oldest": "Only messages after this timestamp",
                "latest": "Only messages before this timestamp"
            },
            example_params={
                "channel": "#general",
                "limit": 20
            },
            typical_response_time_ms=2500,
            categories=["read"]
        ),
    ],
    common_workflows=[
        "Send message to channel",
        "Read recent messages from channel",
        "List all channels",
        "Reply to thread",
        "Search messages"
    ],
    domain_keywords=[
        "channel", "message", "thread", "workspace", "user", "mention",
        "direct_message", "dm", "conversation", "reaction"
    ],
    timeout_default=60,
    timeout_slow_ops=90,
    requires_oauth=True
)


# =============================================================================
# Google Docs Integration
# =============================================================================

GOOGLE_DOCS = IntegrationConfig(
    name="googledocs",
    display_name="Google Docs",
    description="Google Docs document service - create, read, and edit documents",
    provider_type="docs",
    kb_table="googledocs_integration_knowledge",
    actions=[
        ActionConfig(
            name="GOOGLEDOCS_LIST_DOCUMENTS",
            display_name="List Documents",
            description="List all Google Docs documents",
            required_params=[],
            optional_params=["max_results", "query"],
            param_hints={
                "max_results": "Maximum number of documents to return",
                "query": "Search query to filter documents"
            },
            example_params={
                "max_results": 10
            },
            typical_response_time_ms=3000,
            categories=["read", "list"]
        ),
        ActionConfig(
            name="GOOGLEDOCS_READ_DOCUMENT",
            display_name="Read Document",
            description="Read the content of a Google Docs document",
            required_params=["document_id"],
            optional_params=[],
            param_hints={
                "document_id": "The Google Docs document ID"
            },
            example_params={
                "document_id": "1abc2def3ghi4jkl5mno"
            },
            typical_response_time_ms=2000,
            categories=["read"]
        ),
        ActionConfig(
            name="GOOGLEDOCS_CREATE_DOCUMENT",
            display_name="Create Document",
            description="Create a new Google Docs document",
            required_params=["title"],
            optional_params=["content"],
            param_hints={
                "title": "Document title",
                "content": "Initial document content"
            },
            example_params={
                "title": "New Document",
                "content": "This is the initial content."
            },
            typical_response_time_ms=2500,
            categories=["write", "create"]
        ),
    ],
    common_workflows=[
        "List recent documents",
        "Read document content",
        "Create new document",
        "Search documents",
        "Update document content"
    ],
    domain_keywords=[
        "document", "doc", "content", "edit", "create", "title",
        "paragraph", "text", "formatting"
    ],
    timeout_default=60,
    timeout_slow_ops=120,
    requires_oauth=True
)


# =============================================================================
# Google Analytics 4 Integration (via ComposeIO)
# =============================================================================

GA4_GET_REALTIME_DATA = ActionConfig(
    name="GA4_GET_REALTIME_DATA",
    display_name="Get Real-time Data",
    description="Retrieve real-time analytics data for specified metrics",
    required_params=[],
    optional_params=["metrics", "dimensions", "limit"],
    param_hints={
        "metrics": "Metrics to retrieve (e.g., 'activeUsers,screenPageViews')",
        "dimensions": "Dimensions to group by (e.g., 'country,deviceCategory')",
        "limit": "Maximum number of results"
    },
    example_params={
        "metrics": "activeUsers",
        "limit": 10
    },
    typical_response_time_ms=2000,
    categories=["analytics", "realtime", "read"]
)

GA4_GENERATE_REPORT = ActionConfig(
    name="GA4_GENERATE_CUSTOM_REPORT",
    display_name="Generate Custom Report",
    description="Create custom analytics reports with dimensions and metrics",
    required_params=["start_date", "end_date"],
    optional_params=["metrics", "dimensions", "limit", "order_by"],
    param_hints={
        "start_date": "Start date (e.g., '7daysAgo', '2024-01-01')",
        "end_date": "End date (e.g., 'today', 'yesterday')",
        "metrics": "Comma-separated metrics (e.g., 'activeUsers,sessions,screenPageViews')",
        "dimensions": "Comma-separated dimensions (e.g., 'date,country,deviceCategory')",
        "limit": "Maximum number of rows",
        "order_by": "Sort order (e.g., 'activeUsers desc')"
    },
    example_params={
        "start_date": "7daysAgo",
        "end_date": "today",
        "metrics": "activeUsers,sessions",
        "dimensions": "date"
    },
    typical_response_time_ms=3000,
    categories=["analytics", "reporting", "read"]
)

GA4_TRACK_EVENT = ActionConfig(
    name="GA4_TRACK_EVENT",
    display_name="Track Custom Event",
    description="Send custom events to Google Analytics 4",
    required_params=["event_name"],
    optional_params=["event_params", "user_id"],
    param_hints={
        "event_name": "Name of the event to track",
        "event_params": "JSON object with event parameters",
        "user_id": "User identifier"
    },
    example_params={
        "event_name": "button_click",
        "event_params": {"button_id": "signup", "page": "homepage"}
    },
    typical_response_time_ms=1500,
    categories=["analytics", "tracking", "write"]
)

GA4_SET_USER_PROPERTY = ActionConfig(
    name="GA4_SET_USER_PROPERTY",
    display_name="Set User Property",
    description="Set user properties for segmentation in GA4",
    required_params=["property_name", "property_value"],
    optional_params=["user_id"],
    param_hints={
        "property_name": "Name of the user property",
        "property_value": "Value to set",
        "user_id": "User identifier"
    },
    example_params={
        "property_name": "user_type",
        "property_value": "premium"
    },
    typical_response_time_ms=1500,
    categories=["analytics", "user", "write"]
)

GOOGLE_ANALYTICS_4 = IntegrationConfig(
    name="google_analytics_4",  # This is the provider name used with ComposeIO
    display_name="Google Analytics 4",
    description="Google Analytics 4 - Track website traffic, user behavior, and conversion data via ComposeIO Gateway",
    provider_type="analytics",
    kb_table="google_analytics_4_integration_knowledge",
    actions=[
        GA4_GET_REALTIME_DATA,
        GA4_GENERATE_REPORT,
        GA4_TRACK_EVENT,
        GA4_SET_USER_PROPERTY,
    ],
    common_workflows=[
        "Get real-time active users",
        "Generate weekly traffic report",
        "Track custom events",
        "Set user segmentation properties",
        "Get traffic by country"
    ],
    domain_keywords=[
        "analytics", "tracking", "metrics", "dimensions", "events",
        "users", "sessions", "pageviews", "traffic", "report"
    ],
    timeout_default=60,
    timeout_slow_ops=120,
    requires_oauth=True
)


# =============================================================================
# Integration Registry
# =============================================================================

INTEGRATIONS: Dict[str, IntegrationConfig] = {
    "gmail": GMAIL,
    "slack": SLACK,
    "googledocs": GOOGLE_DOCS,
    "google_analytics_4": GOOGLE_ANALYTICS_4,
}

DEFAULT_INTEGRATION = "gmail"


def get_integration(name: str) -> Optional[IntegrationConfig]:
    """Get integration configuration by name."""
    return INTEGRATIONS.get(name)


def list_integrations() -> List[str]:
    """List all available integration names."""
    return list(INTEGRATIONS.keys())
