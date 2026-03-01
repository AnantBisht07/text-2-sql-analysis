"""
Integration Service
Handles OAuth connection URLs and integration status checks
"""

import os
import logging
import requests
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


class IntegrationService:
    """
    Service for managing MCP integrations (Gmail, Slack, etc.)
    Provides OAuth URLs and status checks
    """

    def __init__(self, base_url: Optional[str] = None):
        """
        Initialize integration service.

        Args:
            base_url: MCP Gateway base URL (default from env)
        """
        self.base_url = base_url or os.getenv(
            "MCP_SERVER_URL",
            "https://api.openanalyst.com/integrations"
        )
        logger.info(f"IntegrationService initialized with base_url: {self.base_url}")

    def check_integration_status(
        self,
        provider: str,
        access_token: str
    ) -> Dict[str, Any]:
        """
        Check if a provider integration is connected.

        Args:
            provider: Provider name (gmail, slack, etc.)
            access_token: User's OpenAnalyst access token

        Returns:
            Status dict: {"status": "active"|"not_connected", ...}
        """
        url = f"{self.base_url}/api/integrations/{provider}/status"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }

        try:
            response = requests.get(url, headers=headers, timeout=10)
            if response.status_code == 200:
                return response.json()
            else:
                logger.warning(
                    f"Failed to check {provider} status: {response.status_code} - {response.text}"
                )
                return {"status": "unknown", "error": response.text}
        except Exception as e:
            logger.error(f"Error checking {provider} status: {e}")
            return {"status": "error", "error": str(e)}

    def get_oauth_url(
        self,
        provider: str,
        access_token: str,
        redirect_url: Optional[str] = None
    ) -> Optional[str]:
        """
        Get OAuth connection URL for a provider.

        Args:
            provider: Provider name (gmail, slack, etc.)
            access_token: User's OpenAnalyst access token
            redirect_url: OAuth callback URL (default: web.openanalyst.com)

        Returns:
            OAuth URL string or None if failed
        """
        if not redirect_url:
            redirect_url = os.getenv(
                "OA_WEB_URL",
                "https://web.openanalyst.com"
            ) + "/oauth/callback"

        url = f"{self.base_url}/api/integrations/connect"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        payload = {
            "provider": provider,
            "redirect_url": redirect_url
        }

        try:
            response = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                auth_url = data.get("auth_url")

                if auth_url:
                    logger.info(f"Retrieved OAuth URL for {provider}: {auth_url[:50]}...")
                    return auth_url
                else:
                    logger.warning(f"No auth_url in response for {provider}: {data}")
                    return None
            else:
                logger.warning(
                    f"Failed to get OAuth URL for {provider}: {response.status_code} - {response.text}"
                )
                return None

        except Exception as e:
            logger.error(f"Error getting OAuth URL for {provider}: {e}")
            return None

    def create_oauth_action(
        self,
        provider: str,
        access_token: str,
        redirect_url: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create an action_required object for OAuth connection.

        This is the enhanced response that OpenAnalyst frontend expects.

        Args:
            provider: Provider name (gmail, slack, etc.)
            access_token: User's OpenAnalyst access token
            redirect_url: OAuth callback URL

        Returns:
            Action dict with OAuth URL and instructions
        """
        # Provider display names
        provider_names = {
            "gmail": "Gmail",
            "slack": "Slack",
            "googledocs": "Google Docs",
            "googlesheets": "Google Sheets",
            "googledrive": "Google Drive",
            "google_calendar": "Google Calendar",
            "google_analytics": "Google Analytics 4",
            "googlebigquery": "Google BigQuery",
            "notion": "Notion",
            "zoom": "Zoom"
        }

        provider_name = provider_names.get(provider, provider.title())

        # Get OAuth URL
        auth_url = self.get_oauth_url(provider, access_token, redirect_url)

        if not auth_url:
            return {
                "type": "error",
                "provider": provider,
                "error": f"Failed to retrieve OAuth URL for {provider_name}"
            }

        return {
            "type": "oauth_connect",
            "provider": provider,
            "provider_name": provider_name,
            "auth_url": auth_url,
            "instructions": f"Click 'Connect {provider_name}' to authorize access"
        }

    def detect_required_integration(self, query: str) -> Optional[str]:
        """
        Detect which integration is needed based on user query.

        Args:
            query: User's natural language query

        Returns:
            Provider name or None
        """
        query_lower = query.lower()

        # Email keywords → Gmail
        email_keywords = [
            "email", "emails", "inbox", "mail", "gmail",
            "sent", "unread", "sender", "recipient"
        ]
        if any(keyword in query_lower for keyword in email_keywords):
            return "gmail"

        # Slack keywords → Slack
        slack_keywords = [
            "slack", "message", "channel", "workspace",
            "dm", "direct message"
        ]
        if any(keyword in query_lower for keyword in slack_keywords):
            return "slack"

        # Calendar keywords → Google Calendar
        calendar_keywords = [
            "calendar", "meeting", "event", "appointment",
            "schedule"
        ]
        if any(keyword in query_lower for keyword in calendar_keywords):
            return "google_calendar"

        # Google Analytics keywords → google_analytics_4
        if any(k in query_lower for k in ["ga4", "google analytics", "analytics property", "page views", "sessions"]):
            return "google_analytics_4"

        if any(k in query_lower for k in ["bigquery", "google bigquery", "bq", "sql query", "data warehouse"]):
            return "googlebigquery"

        # No integration detected
        return None


# Singleton instance
_integration_service = None


def get_integration_service() -> IntegrationService:
    """Get singleton integration service instance"""
    global _integration_service
    if _integration_service is None:
        _integration_service = IntegrationService()
    return _integration_service
