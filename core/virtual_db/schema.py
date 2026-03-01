from typing import Dict, List, Any
from dataclasses import dataclass

@dataclass
class Column:
    name: str
    type: str
    description: str

@dataclass
class VirtualTable:
    name: str
    columns: List[Column]
    description: str
    mcp_tool_name: str
    # Map SQL columns to MCP arguments
    # e.g. "sender" -> "from", "limit" -> "max_results"
    arg_mapping: Dict[str, str]

# Define the Virtual Schema for Gmail
GMAIL_EMAILS = VirtualTable(
    name="gmail_emails",
    columns=[
        Column("id", "TEXT", "Unique ID of the email"),
        Column("threadId", "TEXT", "Thread ID"),
        Column("snippet", "TEXT", "Short snippet of the email body"),
        Column("sender", "TEXT", "Email sender (e.g. 'bob@example.com')"),
        Column("recipient", "TEXT", "Email recipient"),
        Column("subject", "TEXT", "Subject line"),
        Column("date", "DATETIME", "Date sent/received"),
        Column("is_unread", "BOOLEAN", "True if unread"),
        Column("is_sent", "BOOLEAN", "True if in sent folder"),
    ],
    description="Virtual table representing the user's Gmail inbox and sent folders.",
    mcp_tool_name="GMAIL_FETCH_EMAILS",
    arg_mapping={
        "sender": "from",
        "recipient": "to",
        "subject": "subject",
        "is_unread": "is:unread", # Special handling for boolean flags in 'q'
        "is_sent": "in:sent",
        "date": "after", # Simplification: date usually means 'after' in search context or exact match
        "limit": "max_results"
    }
)

# Define the Virtual Schema for Slack
SLACK_MESSAGES = VirtualTable(
    name="slack_messages",
    columns=[
        Column("channel_id", "TEXT", "Channel ID"),
        Column("user_id", "TEXT", "User who sent the message"),
        Column("text", "TEXT", "Content of the message"),
        Column("ts", "DATETIME", "Timestamp"),
    ],
    description="Virtual table representing Slack messages.",
    mcp_tool_name="SLACK_LIST_MESSAGES", # Hypothetical, need to check actual tool name
    arg_mapping={
        "channel_id": "channel_id",
        "limit": "limit"
    }
)

VIRTUAL_REGISTRY = {
    "gmail_emails": GMAIL_EMAILS,
    "slack_messages": SLACK_MESSAGES
}

def get_schema_markdown() -> str:
    """Returns the schema in a format the LLM can understand."""
    md = "## Virtual Database Schema\n\n"
    for table in VIRTUAL_REGISTRY.values():
        md += f"### Table: `{table.name}`\n"
        md += f"{table.description}\n\n"
        md += "| Column | Type | Description |\n"
        md += "|--------|------|-------------|\n"
        for col in table.columns:
            md += f"| {col.name} | {col.type} | {col.description} |\n"
        md += "\n"
    return md
