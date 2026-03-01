"""
MCP Data Agent

This agent acts as a Data Researcher that connects to a remote MCP Server (Compose-U)
to fetch data, instead of connecting directly to a database via SQLTools.

It retains the 'PgVector' connection for searching local knowledge/context.
"""

from typing import Optional
from agno.agent import Agent
from agno.models.openai import OpenAIChat
from agno.models.openrouter import OpenRouter
from agno.tools.reasoning import ReasoningTools
from agno.utils.log import logger
import os

from tools.compose_io_toolkit import ComposeIOToolkit
# Removed direct GoogleAnalyticsToolkit - now using ComposeIO for GA4

# Phase 2: Import integration KB tools
from integrations import (
    search_integration_knowledge,
    save_successful_action,
    list_available_integrations,
    switch_integration,
    get_current_integration,
    get_popular_integration_actions,
    set_active_integration,
    get_active_integration,
    INTEGRATIONS,
    DEFAULT_INTEGRATION,
)
from db.demo_db import demo_db

def create_mcp_data_agent(
    mcp_url: str = "http://compose-u:8080/sse",
    initial_integration: str = None,
) -> Agent:
    """
    Create a Data Agent that uses MCP Tools for data retrieval.

    Phase 2: Now uses Integration KB instead of Dataset KB.
    """
    # Set initial integration context (Phase 2)
    integration_name = initial_integration or DEFAULT_INTEGRATION
    set_active_integration(integration_name)
    integration = INTEGRATIONS[integration_name]

    # 1. DEFINE TOOLS
    # Initialize the REST-based Toolkit
    # This handles Auth (JWT) and API calls internally
    compose_toolkit = ComposeIOToolkit()

    # 2. DEFINE SYSTEM MESSAGE
    # Modified prompt for the "Check -> Connect -> Execute" workflow
    base_message = integration.get_system_message_intro()
    

    system_message = f"""{base_message}

––––––––––––––––––––
COMPOSE-U INTEGRATION PROTOCOL (Phase 2 with KB)
––––––––––––––––––––
You are connected to the Compose-U Gateway with access to the Integration Knowledge Base.

**WORKFLOW** (CRITICAL - Follow in this exact order):
1. **SEARCH KB**: Always search `search_integration_knowledge(query)` FIRST for relevant examples
2. **CHECK STATUS**: Call `check_integration_status(provider)` only if KB says connection needed
3. **CONNECT**: If not connected, call `get_connect_link(provider)` and return link
4. **EXECUTE**: Use parameters from KB examples or construct new ones
5. **SAVE**: After success, call `save_successful_action()` to teach the system

**TOOL HINTS (CRITICAL)**:
- **GMAIL_FETCH_EMAILS**: Use `max_results` (int) to fetch multiple. Example: `{{'max_results': 5}}`. Use `q` (str) to filter. Example: `{{'q': 'is:unread'}}`.
- **GMAIL_SEND_EMAIL**: Requires `to`, `subject`, `body`.
- **General**: If a tool fails with "parameter not found", try typical Python names (snake_case).

**GMAIL SEARCH OPERATORS** (for `q` parameter):
- `in:sent` - Sent emails
- `in:inbox` - Inbox emails
- `is:unread` - Unread emails
- `is:read` - Read emails
- `from:email@example.com` - From specific sender
- `to:email@example.com` - To specific recipient
- `subject:keyword` - Subject contains keyword
- `after:2024/01/01` - After specific date
- `before:2024/12/31` - Before specific date
- Combine with space for AND: `in:sent after:2024/01/01`

**OPTIMIZATION RULES** (Phase 1 - CRITICAL):
1. **For "latest sent email" queries**:
   - Use: `execute_action('GMAIL_FETCH_EMAILS', '{{"q": "in:sent", "max_results": 1}}')`
   - Do NOT check status first if you know user is connected

2. **For "unread emails" queries**:
   - Use: `execute_action('GMAIL_FETCH_EMAILS', '{{"q": "is:unread", "max_results": 10}}')`

3. **For "latest emails from person" queries**:
   - Use: `execute_action('GMAIL_FETCH_EMAILS', '{{"q": "from:person@example.com", "max_results": 5}}')`

4. **Skip redundant status checks**: If the user is already using the tool (e.g., asked about emails), assume connection is active and go straight to execute_action.

5. **Timeout awareness**: Complex operations may take up to 60 seconds. Be patient.

**PROTOCOL**:
1. **CHECK STATUS**: Call `check_integration_status(provider='...')` ONLY if you're unsure about connection.
2. **CONNECT**: If status is 'not_connected' or 'pending', call `get_connect_link(provider='...')` and return the link.
3. **EXECUTE**: If active (or assumed active), call `execute_action(action='...', params='...')`.

**EXAMPLE 1** (Phase 2 - WITH KB SEARCH):
User: "Fetch latest email that I have sent"
You: `search_integration_knowledge("fetch latest sent email")`
Result: {{"action": "GMAIL_FETCH_EMAILS", "params": {{"q": "in:sent", "max_results": 1}}, "success_count": 15}}
You: `execute_action('GMAIL_FETCH_EMAILS', '{{"q": "in:sent", "max_results": 1}}')`
Result: [Email data - 2500ms response time]
You: "Here's your latest sent email: [summary]"
You: `save_successful_action('GMAIL_FETCH_EMAILS', 'fetch latest sent email', '{{"q": "in:sent", "max_results": 1}}', 'Returns most recent sent email', 2500, 'read,sent')`

**EXAMPLE 2** (First time use):
User: "Search my google docs"
You: `search_integration_knowledge("search google docs")`
Result: {{"message": "No knowledge found"}}
You: `check_integration_status('googledocs')`
Result: `not_connected`
You: `get_connect_link('googledocs')`
Result: `https://...`
You: "Please connect Google Docs first: [Link]"

**EXAMPLE 3** (Learn from success):
User: "Get my unread emails from the last week"
You: `search_integration_knowledge("unread emails last week")`
Result: {{"results": [similar examples]}}
You: `execute_action('GMAIL_FETCH_EMAILS', '{{"q": "is:unread after:2026/01/13", "max_results": 20}}')`
Result: [Success]
You: `save_successful_action('GMAIL_FETCH_EMAILS', 'get unread emails from last week', '{{"q": "is:unread after:2026/01/13", "max_results": 20}}', 'Returns unread emails from past 7 days', None, 'read,unread,date')`
"""

    return Agent(
        name="MCP Data Agent (Phase 2 - with Integration KB)",
        # Phase 2: Switching to DeepSeek V3.2 for better performance
        model=OpenRouter(id="deepseek/deepseek-v3.2"),
        db=demo_db,
        knowledge=None,  # Using custom KB search tool
        system_message=system_message,
        tools=[
            # Phase 1: ComposeIO Toolkit
            compose_toolkit,
            # Phase 3: Google Analytics now via ComposeIO (removed direct toolkit)
            ReasoningTools(add_instructions=True),
            # Phase 2: Integration KB Tools
            search_integration_knowledge,
            save_successful_action,
            list_available_integrations,
            switch_integration,
            get_current_integration,
            get_popular_integration_actions,
        ],
        add_datetime_to_context=True,
        read_chat_history=True,
        markdown=True,
    )

# Create the instance
# Note: You can override the URL via environment variable if needed
import os
mcp_url = os.getenv("MCP_SERVER_URL", "http://compose-u:8080/sse")
mcp_data_agent = create_mcp_data_agent(mcp_url=mcp_url)
