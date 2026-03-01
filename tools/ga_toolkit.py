"""
Google Analytics Toolkit (Direct Integration)

This toolkit enables the Agent to interact with Google Analytics 4 directly,
bypassing the ComposeIO Gateway.

Features:
1. OAuth2 Desktop Flow Authentication
2. Run Basic Reports (Pageviews, Sessions, Users)
3. Query Custom Metrics and Dimensions
4. Date Range Filtering

Property ID: Configured at init or via environment variable.
"""

import os
import json
from typing import Optional, Dict, Any, List
from agno.tools import Toolkit
from agno.utils.log import logger

# Google Analytics Data API
from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    RunReportRequest,
    DateRange,
    Dimension,
    Metric,
)

# OAuth Flow
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials

# Scopes required for GA4 Data API
SCOPES = ["https://www.googleapis.com/auth/analytics.readonly"]

# Default paths
DEFAULT_CREDENTIALS_PATH = "credentials.json"
DEFAULT_TOKEN_PATH = "ga_token.json"


class GoogleAnalyticsToolkit(Toolkit):
    """Toolkit for direct Google Analytics 4 integration."""

    def __init__(
        self,
        property_id: str = None,
        credentials_path: str = None,
        token_path: str = None,
    ):
        """
        Initialize the Google Analytics Toolkit.

        Args:
            property_id: GA4 Property ID (e.g., "520544346"). Reads from GA_PROPERTY_ID env var if not provided.
            credentials_path: Path to OAuth credentials JSON. Defaults to "credentials.json".
            token_path: Path to store/read refresh token. Defaults to "ga_token.json".
        """
        super().__init__(name="google_analytics_toolkit")

        self.property_id = property_id or os.getenv("GA_PROPERTY_ID", "520544346")
        self.credentials_path = credentials_path or os.getenv("GA_CREDENTIALS_PATH", DEFAULT_CREDENTIALS_PATH)
        self.token_path = token_path or os.getenv("GA_TOKEN_PATH", DEFAULT_TOKEN_PATH)

        self._client: Optional[BetaAnalyticsDataClient] = None
        self._credentials: Optional[Credentials] = None

        # Register tools
        self.register(self.check_ga_connection)
        self.register(self.connect_google_analytics)
        self.register(self.run_ga_report)
        self.register(self.get_realtime_users)

    def _load_or_refresh_credentials(self) -> Optional[Credentials]:
        """Load credentials from env var or token file. Env var takes priority for Docker compatibility."""
        token_data = None
        
        # First, try loading from environment variable (Docker-friendly)
        ga_token_json = os.getenv("GA_TOKEN_JSON")
        if ga_token_json:
            try:
                token_data = json.loads(ga_token_json)
                logger.info("Loaded GA credentials from GA_TOKEN_JSON env var")
            except json.JSONDecodeError as e:
                logger.warning(f"Failed to parse GA_TOKEN_JSON env var: {e}")
        
        # Fall back to file if env var not set
        if not token_data and os.path.exists(self.token_path):
            try:
                with open(self.token_path, "r") as f:
                    token_data = json.load(f)
                logger.info(f"Loaded GA credentials from {self.token_path}")
            except Exception as e:
                logger.warning(f"Failed to load GA credentials from file: {e}")
        
        if token_data:
            try:
                creds = Credentials.from_authorized_user_info(token_data, SCOPES)
                if creds.valid:
                    return creds
                elif creds.expired and creds.refresh_token:
                    from google.auth.transport.requests import Request
                    creds.refresh(Request())
                    # Try to save, but don't fail if we can't (Docker permission issue)
                    try:
                        self._save_credentials(creds)
                    except Exception as save_err:
                        logger.warning(f"Could not save refreshed credentials (OK in Docker): {save_err}")
                    return creds
            except Exception as e:
                logger.warning(f"Failed to create credentials: {e}")
        
        return None

    def _save_credentials(self, creds: Credentials):
        """Save credentials to token file."""
        token_data = {
            "token": creds.token,
            "refresh_token": creds.refresh_token,
            "token_uri": creds.token_uri,
            "client_id": creds.client_id,
            "client_secret": creds.client_secret,
            "scopes": creds.scopes,
        }
        with open(self.token_path, "w") as f:
            json.dump(token_data, f)
        logger.info(f"GA credentials saved to {self.token_path}")

    def _get_client(self) -> Optional[BetaAnalyticsDataClient]:
        """Get or create the Analytics client."""
        if self._client:
            return self._client

        creds = self._load_or_refresh_credentials()
        if creds:
            self._client = BetaAnalyticsDataClient(credentials=creds)
            return self._client
        return None

    def check_ga_connection(self) -> str:
        """
        Check if Google Analytics is connected and authenticated.

        Returns:
            JSON string with connection status.
        """
        client = self._get_client()
        if client:
            return json.dumps({
                "status": "connected",
                "property_id": self.property_id,
                "message": "Google Analytics is connected and ready."
            })
        else:
            return json.dumps({
                "status": "not_connected",
                "message": "Google Analytics is not connected. Please run connect_google_analytics() to authenticate."
            })

    def connect_google_analytics(self) -> str:
        """
        Start the OAuth2 authentication flow for Google Analytics.
        This will open a browser window for the user to log in.

        Returns:
            Success or failure message.
        """
        if not os.path.exists(self.credentials_path):
            return f"Error: credentials.json not found at {self.credentials_path}. Please download it from Google Cloud Console."

        try:
            flow = InstalledAppFlow.from_client_secrets_file(
                self.credentials_path, SCOPES
            )
            # Use run_local_server for browser-based auth
            creds = flow.run_local_server(port=8085, prompt="consent")

            self._save_credentials(creds)
            self._credentials = creds
            self._client = BetaAnalyticsDataClient(credentials=creds)

            return json.dumps({
                "status": "success",
                "message": "Successfully connected to Google Analytics!",
                "property_id": self.property_id
            })

        except Exception as e:
            logger.error(f"Failed to authenticate with Google Analytics: {e}")
            return f"Authentication failed: {str(e)}"

    def run_ga_report(
        self,
        metrics: str = "activeUsers,sessions",
        dimensions: str = "date",
        start_date: str = "7daysAgo",
        end_date: str = "today",
    ) -> str:
        """
        Run a Google Analytics 4 report.

        Args:
            metrics: Comma-separated string or list of metrics (e.g., "activeUsers,sessions" or ["activeUsers", "sessions"]).
            dimensions: Comma-separated string or list of dimensions (e.g., "date,country" or ["date", "country"]).
            start_date: Start date (e.g., "7daysAgo", "30daysAgo", "2024-01-01").
            end_date: End date (e.g., "today", "yesterday", "2024-01-31").

        Returns:
            JSON string with report data.
        """
        client = self._get_client()
        if not client:
            return json.dumps({
                "status": "error",
                "message": "Not connected. Please run connect_google_analytics() first."
            })

        try:
            # Parse metrics and dimensions
            # Handle both string (comma-separated) and list inputs
            if isinstance(metrics, str):
                metric_list = [Metric(name=m.strip()) for m in metrics.split(",")]
            else:
                metric_list = [Metric(name=m.strip()) for m in metrics]

            if isinstance(dimensions, str):
                dimension_list = [Dimension(name=d.strip()) for d in dimensions.split(",")]
            else:
                dimension_list = [Dimension(name=d.strip()) for d in dimensions]

            request = RunReportRequest(
                property=f"properties/{self.property_id}",
                date_ranges=[DateRange(start_date=start_date, end_date=end_date)],
                metrics=metric_list,
                dimensions=dimension_list,
            )

            response = client.run_report(request)

            # Parse response into readable format
            results = []
            for row in response.rows:
                row_data = {}
                for i, dim_value in enumerate(row.dimension_values):
                    row_data[response.dimension_headers[i].name] = dim_value.value
                for i, metric_value in enumerate(row.metric_values):
                    row_data[response.metric_headers[i].name] = metric_value.value
                results.append(row_data)

            return json.dumps({
                "status": "success",
                "property_id": self.property_id,
                "date_range": f"{start_date} to {end_date}",
                "row_count": len(results),
                "data": results
            }, indent=2)

        except Exception as e:
            logger.error(f"Failed to run GA report: {e}")
            return f"Report failed: {str(e)}"

    def get_realtime_users(self) -> str:
        """
        Get the current number of active users on the website (real-time).

        Returns:
            JSON string with real-time user count.
        """
        client = self._get_client()
        if not client:
            return json.dumps({
                "status": "error",
                "message": "Not connected. Please run connect_google_analytics() first."
            })

        try:
            from google.analytics.data_v1beta.types import RunRealtimeReportRequest

            request = RunRealtimeReportRequest(
                property=f"properties/{self.property_id}",
                metrics=[Metric(name="activeUsers")],
            )

            response = client.run_realtime_report(request)

            active_users = 0
            if response.rows:
                active_users = int(response.rows[0].metric_values[0].value)

            return json.dumps({
                "status": "success",
                "property_id": self.property_id,
                "active_users_now": active_users,
                "message": f"There are currently {active_users} active users on your site."
            })

        except Exception as e:
            logger.error(f"Failed to get real-time users: {e}")
            return f"Real-time report failed: {str(e)}"
