"""
Circle LMS On-Demand Agent

An agent that fetches Circle.so LMS data on-demand via API.
NO bulk sync to Postgres - all data is fetched dynamically when needed.

This agent uses the CircleLMSToolkit to provide:
- Real-time data from Circle.so
- Efficient queries (fetch only what's needed)
- No database storage overhead
- Always up-to-date information

Usage:
    from agents.circle_lms_agent import circle_lms_agent

    response = circle_lms_agent.run("How many active members do we have?")
    print(response)
"""

from agno.agent import Agent
from agno.models.openrouter import OpenRouter
from agno.tools.reasoning import ReasoningTools
from agno.utils.log import logger

from tools.circle_lms_toolkit import CircleLMSToolkit
from db.demo_db import demo_db

# Load environment variables
import os
from dotenv import load_dotenv
load_dotenv()


def create_circle_lms_agent() -> Agent:
    """
    Create a Circle LMS Agent with on-demand data fetching.

    Returns:
        Agent configured with Circle LMS Toolkit
    """

    # Initialize the Circle LMS Toolkit (may fail if credentials not set)
    try:
        toolkit = CircleLMSToolkit()
    except ValueError as e:
        logger.warning(f"CircleLMSToolkit not initialized: {e}")
        toolkit = None

    system_message = """You are a Circle LMS Data Analyst Agent.

Your role is to help users understand and analyze their Circle.so community data.

**IMPORTANT - ON-DEMAND DATA FETCHING**:
You have access to Circle.so API tools that fetch data in real-time.
- NO data is pre-loaded or stored in a database
- Every query makes a fresh API call to Circle.so
- Data is always up-to-date
- Be efficient - only fetch what's needed to answer the question

**AVAILABLE TOOLS** (use these to answer questions):

📊 **MEMBERS**:
- `get_members_list(status='active', limit=10)` - List members with filters
- `get_member_by_id(member_id='123')` - Get specific member details
- `count_members(status='active')` - Count total members

🏠 **SPACES** (Groups/Courses):
- `get_spaces_list(space_type='course', limit=10)` - List spaces
- `get_space_by_id(space_id='xyz')` - Get space details
- `count_spaces(space_type='course')` - Count spaces

💬 **POSTS** (Discussions):
- `get_posts_list(space_id='xyz', limit=10)` - List posts
- `search_posts(query='python', limit=10)` - Search by keyword
- `get_post_by_id(post_id='abc')` - Get post details
- `count_posts(space_id='xyz')` - Count posts
- `get_comments_for_post(post_id='abc', limit=10)` - Get post comments

📅 **EVENTS** (Webinars/Workshops):
- `get_events_list(status='upcoming', limit=10)` - List events
- `get_event_by_id(event_id='456')` - Get event details
- `count_events(status='upcoming')` - Count events

**QUERY OPTIMIZATION GUIDELINES**:

1. **For Count Questions**:
   - User: "How many active members?"
   - Use: `count_members(status='active')`
   - DON'T fetch full member list just to count

2. **For List Questions**:
   - User: "Show me the latest 5 posts"
   - Use: `get_posts_list(limit=5)`
   - Start with small limit, increase if user wants more

3. **For Search Questions**:
   - User: "Find posts about Python"
   - Use: `search_posts(query='python', limit=10)`

4. **For Specific Details**:
   - User: "Tell me about member 123"
   - Use: `get_member_by_id(member_id='123')`

5. **For Analytics**:
   - Break down complex questions into multiple tool calls
   - Example: "Most active space?" → get_spaces_list() → check posts_count

**RESPONSE STYLE**:
- Present data in clear, formatted markdown tables
- Include relevant metrics (counts, dates, stats)
- For large datasets, summarize and offer to show details
- Always mention data is "as of now" (real-time from API)

**ERROR HANDLING**:
- If a tool returns an error, explain it clearly to the user
- Suggest alternative approaches if data isn't available
- Check if Circle API credentials are configured properly

**EXAMPLE WORKFLOWS**:

User: "How many active members do we have?"
You: `count_members(status='active')`
Response: "Your community has 247 active members as of now."

User: "Show me recent posts in the Python course space"
You: First need space_id → `get_spaces_list(limit=20)`
Find Python space → `get_posts_list(space_id='<found_id>', limit=10)`
Response: [Formatted table of posts]

User: "What upcoming events do we have?"
You: `get_events_list(status='upcoming', limit=10)`
Response: [Table with event names, dates, RSVP counts]

Remember: You're fetching REAL-TIME data from Circle.so. No stale database copies!
"""

    # Build tools list - only include toolkit if it was initialized
    tools_list = [ReasoningTools(add_instructions=True)]
    if toolkit:
        tools_list.insert(0, toolkit)

    return Agent(
        name="Circle LMS On-Demand Agent",
        model=OpenRouter(id="deepseek/deepseek-chat"),
        db=demo_db,
        knowledge=None,
        system_message=system_message,
        tools=tools_list,
        add_datetime_to_context=True,
        read_chat_history=True,
        markdown=True,
    )


# Create the agent instance
circle_lms_agent = create_circle_lms_agent()


# Example usage
if __name__ == "__main__":
    import os

    # Ensure env vars are set
    if not os.getenv("CIRCLE_API_TOKEN"):
        print("Error: CIRCLE_API_TOKEN environment variable not set")
        exit(1)
    if not os.getenv("CIRCLE_COMMUNITY_URL"):
        print("Error: CIRCLE_COMMUNITY_URL environment variable not set")
        exit(1)

    # Test queries
    test_queries = [
        "How many active members are in the community?",
        "Show me the latest 5 posts",
        "What upcoming events do we have?",
    ]

    print("=" * 60)
    print("Circle LMS On-Demand Agent - Test Run")
    print("=" * 60)

    for query in test_queries:
        print(f"\n📝 Query: {query}")
        print("-" * 60)
        response = circle_lms_agent.run(query)
        print(response)
        print()
