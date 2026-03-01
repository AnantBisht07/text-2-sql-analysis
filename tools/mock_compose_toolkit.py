"""
Mock ComposeIO Toolkit for Testing Without Real MCP Server

This toolkit provides fake Gmail/Slack data for testing the Virtual DB layer
when the real MCP server is unavailable or misconfigured.

Usage:
    from tools.mock_compose_toolkit import MockComposeIOToolkit

    # Use in place of ComposeIOToolkit
    executor = VirtualQueryExecutor(compose_toolkit=MockComposeIOToolkit())
"""

import json
from datetime import datetime, timedelta
from typing import Dict, Any
from agno.tools import Toolkit
from agno.utils.log import logger


class MockComposeIOToolkit(Toolkit):
    """Mock toolkit that returns sample data instead of calling real MCP server."""

    def __init__(self):
        super().__init__(name="mock_compose_io_toolkit")
        self.register(self.check_integration_status)
        self.register(self.get_connect_link)
        self.register(self.disconnect_integration)
        self.register(self.list_provider_actions)
        self.register(self.execute_action)
        logger.info("MockComposeIOToolkit initialized - using fake data")

    def check_integration_status(self, provider: str) -> str:
        """Mock: Always return connected status."""
        logger.info(f"[MOCK] Checking {provider} status - returning 'active'")
        return json.dumps({
            "status": "active",
            "message": f"Mock: {provider} is connected (fake data mode)",
            "mock": True
        })

    def get_connect_link(self, provider: str) -> str:
        """Mock: Return fake connection message."""
        logger.info(f"[MOCK] Getting connection link for {provider}")
        return f"Mock: {provider} is already connected. Using fake data for testing."

    def disconnect_integration(self, provider: str) -> str:
        """Mock: Return fake disconnect message."""
        logger.info(f"[MOCK] Disconnecting {provider}")
        return f"Mock: {provider} disconnected (fake data mode)."

    def list_provider_actions(self, provider: str, use_cache: bool = True) -> str:
        """Mock: Return fake action list."""
        logger.info(f"[MOCK] Listing actions for {provider}")

        if provider.lower() == "gmail":
            actions = [
                {
                    "name": "GMAIL_FETCH_EMAILS",
                    "description": "Fetch emails from Gmail (mock data)"
                },
                {
                    "name": "GMAIL_SEND_EMAIL",
                    "description": "Send an email (mock - not actually sent)"
                }
            ]
        elif provider.lower() == "slack":
            actions = [
                {
                    "name": "SLACK_LIST_MESSAGES",
                    "description": "List Slack messages (mock data)"
                }
            ]
        else:
            actions = []

        return json.dumps({"actions": actions, "mock": True})

    def execute_action(self, action: str, params: str = "{}") -> str:
        """Mock: Return fake data based on action type."""
        logger.info(f"[MOCK] Executing action: {action} with params: {params}")

        try:
            params_dict = json.loads(params) if isinstance(params, str) else params
        except json.JSONDecodeError:
            params_dict = {}

        if "GMAIL" in action.upper():
            return self._mock_gmail_action(action, params_dict)
        elif "SLACK" in action.upper():
            return self._mock_slack_action(action, params_dict)
        else:
            return json.dumps({
                "success": False,
                "error": f"Mock: Action {action} not supported"
            })

    def _mock_gmail_action(self, action: str, params: Dict[str, Any]) -> str:
        """Generate fake Gmail data."""

        # Extract parameters
        max_results = params.get("max_results", 10)
        query_filter = params.get("q", "")

        # Generate fake emails
        base_date = datetime.now()
        emails = []

        for i in range(min(max_results, 20)):  # Cap at 20 emails
            email_date = base_date - timedelta(days=i, hours=i)

            # Determine email properties based on filter
            is_unread = "is:unread" in query_filter.lower() if query_filter else (i % 3 == 0)
            is_sent = "in:sent" in query_filter.lower() if query_filter else (i % 2 == 0)

            # Generate sender based on filter
            if "from:" in query_filter.lower():
                # Extract the sender from query
                import re
                match = re.search(r'from:(\S+)', query_filter, re.IGNORECASE)
                sender = match.group(1) if match else f"user{i}@example.com"
            else:
                senders = [
                    "alice@example.com",
                    "bob@company.com",
                    "charlie@startup.io",
                    "diana@university.edu",
                    "eve@nonprofit.org"
                ]
                sender = senders[i % len(senders)]

            # Generate subject based on filter
            subjects = [
                "Meeting Tomorrow at 3PM",
                "Q4 Report Ready for Review",
                "Invoice #12345 - Payment Due",
                "Weekly Team Update",
                "Question about the Project",
                "Follow-up on Yesterday's Call",
                "New Feature Release Notes",
                "Invitation: Coffee Chat Next Week",
                "Budget Approval Request",
                "Customer Feedback Summary"
            ]
            subject = subjects[i % len(subjects)]

            # Modify subject if filter has keywords
            if "subject:" in query_filter.lower():
                import re
                match = re.search(r'subject:(\S+)', query_filter, re.IGNORECASE)
                if match:
                    keyword = match.group(1)
                    subject = f"{subject} - {keyword}"

            email = {
                "id": f"mock-email-{i+1:03d}",
                "threadId": f"thread-{i+1:03d}",
                "sender": sender,
                "recipient": "you@example.com",
                "subject": subject,
                "date": email_date.strftime("%Y-%m-%d %H:%M:%S"),
                "is_unread": is_unread,
                "is_sent": is_sent,
                "snippet": f"This is a mock email snippet for testing. Email #{i+1}. " + \
                          f"The content discusses various topics related to {subject.lower()}..."
            }
            emails.append(email)

        logger.info(f"[MOCK] Generated {len(emails)} fake emails")

        return json.dumps({
            "success": True,
            "result": emails,
            "mock": True,
            "message": f"Mock data: {len(emails)} fake emails generated"
        })

    def _mock_slack_action(self, action: str, params: Dict[str, Any]) -> str:
        """Generate fake Slack data."""

        max_results = params.get("limit", 10)
        channel_id = params.get("channel_id", "C12345")

        # Generate fake Slack messages
        base_time = datetime.now()
        messages = []

        for i in range(min(max_results, 20)):
            msg_time = base_time - timedelta(hours=i)

            users = ["U001", "U002", "U003", "U004", "U005"]
            texts = [
                "Hey team, quick update on the project",
                "Can someone review the PR?",
                "Meeting notes from today",
                "Great work everyone!",
                "Question about the deployment",
                "Thanks for the help!",
                "Let's discuss this tomorrow",
                "Added new feature to staging",
                "Bug fix is ready for testing",
                "Weekend plans anyone?"
            ]

            message = {
                "channel_id": channel_id,
                "user_id": users[i % len(users)],
                "text": texts[i % len(texts)],
                "ts": msg_time.strftime("%Y-%m-%d %H:%M:%S")
            }
            messages.append(message)

        logger.info(f"[MOCK] Generated {len(messages)} fake Slack messages")

        return json.dumps({
            "success": True,
            "result": messages,
            "mock": True,
            "message": f"Mock data: {len(messages)} fake messages generated"
        })


# Convenience function
def create_mock_toolkit() -> MockComposeIOToolkit:
    """Factory function to create MockComposeIOToolkit instance."""
    return MockComposeIOToolkit()
