"""
Google Analytics 4 Data API - Direct HTTP Integration

Uses ComposeIO OAuth authentication but calls GA Data API directly via HTTP.
This bypasses ComposeIO's limited action set and gives full access to GA reports.

Based on: ga4.md documentation
API Docs: https://developers.google.com/analytics/devguides/reporting/data/v1
"""
import os
import json
import requests
from typing import Dict, Any, List, Optional
from agno.utils.log import logger


class GoogleAnalyticsDataAPI:
    """
    Direct GA4 Data API client using ComposeIO OAuth tokens.

    This class makes direct HTTP calls to Google Analytics Data API v1beta
    using the OAuth token from ComposeIO for authentication.
    """

    BASE_URL = "https://analyticsdata.googleapis.com/v1beta"

    def __init__(self, access_token: str, property_id: str = "21729668"):
        """
        Initialize GA Data API client.

        Args:
            access_token: ComposeIO access token (will be exchanged for GA OAuth token)
            property_id: GA4 property ID (default: 21729668 for 10x.in)
        """
        self.access_token = access_token
        self.property_id = property_id
        self.mcp_url = os.getenv("MCP_SERVER_URL", "https://api.openanalyst.com/integrations")

    def _get_ga_oauth_token(self) -> Optional[str]:
        """
        Get the Google OAuth token from ComposeIO for the connected google_analytics account.

        ComposeIO stores the user's OAuth token and we need to retrieve it
        to make direct calls to GA Data API.

        Returns:
            Google OAuth access token or None
        """
        # Try to get the OAuth token from ComposeIO
        # This might require a special endpoint like /integrations/google_analytics/token
        # For now, we'll use the ComposeIO access token and let ComposeIO proxy handle it

        # TODO: Check if ComposeIO provides a token endpoint
        # For now, return None and we'll make calls through ComposeIO proxy
        return None

    def run_report(
        self,
        metrics: List[str],
        dimensions: List[str],
        start_date: str = "7daysAgo",
        end_date: str = "today",
        limit: int = 10000
    ) -> Dict[str, Any]:
        """
        Run a GA4 report using the Data API.

        API Endpoint: POST /properties/{property_id}:runReport

        Args:
            metrics: List of metric names (e.g., ['sessions', 'activeUsers'])
            dimensions: List of dimension names (e.g., ['date', 'sessionSource'])
            start_date: Start date (e.g., '7daysAgo', '2024-01-01')
            end_date: End date (e.g., 'today', 'yesterday')
            limit: Maximum number of rows

        Returns:
            Dict with report data

        Example:
            >>> api = GoogleAnalyticsDataAPI(access_token, "21729668")
            >>> result = api.run_report(
            ...     metrics=['sessions', 'activeUsers'],
            ...     dimensions=['date', 'sessionSource'],
            ...     start_date='7daysAgo',
            ...     end_date='today'
            ... )
        """
        logger.info(f"[GA Data API] Running report for property {self.property_id}")
        logger.info(f"[GA Data API] Metrics: {metrics}, Dimensions: {dimensions}")
        logger.info(f"[GA Data API] Date range: {start_date} to {end_date}")

        # Build request payload per GA4 Data API spec
        payload = {
            "dateRanges": [{"startDate": start_date, "endDate": end_date}],
            "dimensions": [{"name": dim} for dim in dimensions],
            "metrics": [{"name": metric} for metric in metrics],
            "limit": limit
        }

        # Make direct call to GA Data API
        url = f"{self.BASE_URL}/properties/{self.property_id}:runReport"

        # Try to get GA OAuth token
        ga_token = self._get_ga_oauth_token()

        if ga_token:
            # Use direct Google OAuth token
            headers = {
                "Authorization": f"Bearer {ga_token}",
                "Content-Type": "application/json"
            }

            try:
                response = requests.post(url, json=payload, headers=headers, timeout=30)
                response.raise_for_status()
                return self._parse_report_response(response.json())
            except Exception as e:
                logger.error(f"[GA Data API] Direct call failed: {e}")
                return {"status": "error", "message": str(e)}
        else:
            # Fallback: Try via ComposeIO proxy (if available)
            logger.info("[GA Data API] No direct OAuth token, trying ComposeIO proxy...")
            return self._call_via_composeio_proxy(payload)

    def run_realtime_report(
        self,
        metrics: List[str],
        dimensions: Optional[List[str]] = None,
        limit: int = 100
    ) -> Dict[str, Any]:
        """
        Get real-time analytics data.

        API Endpoint: POST /properties/{property_id}:runRealtimeReport

        Args:
            metrics: List of metric names (e.g., ['activeUsers'])
            dimensions: Optional list of dimensions (e.g., ['country', 'deviceCategory'])
            limit: Maximum number of rows

        Returns:
            Dict with real-time data

        Example:
            >>> result = api.run_realtime_report(
            ...     metrics=['activeUsers'],
            ...     dimensions=['country']
            ... )
        """
        logger.info(f"[GA Data API] Running real-time report for property {self.property_id}")

        payload = {
            "metrics": [{"name": metric} for metric in metrics],
            "limit": limit
        }

        if dimensions:
            payload["dimensions"] = [{"name": dim} for dim in dimensions]

        url = f"{self.BASE_URL}/properties/{self.property_id}:runRealtimeReport"

        ga_token = self._get_ga_oauth_token()

        if ga_token:
            headers = {
                "Authorization": f"Bearer {ga_token}",
                "Content-Type": "application/json"
            }

            try:
                response = requests.post(url, json=payload, headers=headers, timeout=30)
                response.raise_for_status()
                return self._parse_report_response(response.json())
            except Exception as e:
                logger.error(f"[GA Data API] Real-time call failed: {e}")
                return {"status": "error", "message": str(e)}
        else:
            logger.info("[GA Data API] No direct OAuth token, trying ComposeIO proxy...")
            return self._call_via_composeio_proxy(payload, realtime=True)

    def _call_via_composeio_proxy(self, payload: Dict, realtime: bool = False) -> Dict[str, Any]:
        """
        Fallback: Call GA Data API via ComposeIO proxy/execute endpoint.

        This creates a custom action that makes the HTTP call through ComposeIO.
        """
        logger.info("[GA Data API] Attempting call via ComposeIO proxy...")

        # ComposeIO might not support this, but worth trying
        # We'd need a custom action that forwards to GA Data API

        return {
            "status": "error",
            "message": "Direct GA Data API calls not yet implemented. Need OAuth token from ComposeIO."
        }

    def _parse_report_response(self, response: Dict) -> Dict[str, Any]:
        """
        Parse GA Data API response into flat format.

        GA API Response Format:
        {
          "dimensionHeaders": [{"name": "date"}, {"name": "sessionSource"}],
          "metricHeaders": [{"name": "sessions"}, {"name": "activeUsers"}],
          "rows": [
            {
              "dimensionValues": [{"value": "20240204"}, {"value": "google"}],
              "metricValues": [{"value": "1234"}, {"value": "567"}]
            }
          ]
        }

        Converts to flat rows:
        [
          {"date": "20240204", "sessionSource": "google", "sessions": "1234", "activeUsers": "567"}
        ]
        """
        if "error" in response:
            return {
                "status": "error",
                "message": response["error"].get("message", "Unknown error")
            }

        dimension_headers = [h["name"] for h in response.get("dimensionHeaders", [])]
        metric_headers = [h["name"] for h in response.get("metricHeaders", [])]

        rows = []
        for row in response.get("rows", []):
            flat_row = {}

            # Add dimension values
            for i, dim_value in enumerate(row.get("dimensionValues", [])):
                if i < len(dimension_headers):
                    flat_row[dimension_headers[i]] = dim_value.get("value", "")

            # Add metric values
            for i, metric_value in enumerate(row.get("metricValues", [])):
                if i < len(metric_headers):
                    value = metric_value.get("value", "0")
                    # Try to parse as number
                    try:
                        if "." in value:
                            flat_row[metric_headers[i]] = float(value)
                        else:
                            flat_row[metric_headers[i]] = int(value)
                    except (ValueError, TypeError):
                        flat_row[metric_headers[i]] = value

            rows.append(flat_row)

        return {
            "status": "success",
            "property_id": self.property_id,
            "row_count": len(rows),
            "data": rows,
            "dimensions": dimension_headers,
            "metrics": metric_headers
        }


# ============================================================================
# Helper Functions
# ============================================================================

def get_ga_data_via_api(
    access_token: str,
    property_id: str,
    metrics: List[str],
    dimensions: List[str],
    start_date: str = "7daysAgo",
    end_date: str = "today"
) -> Dict[str, Any]:
    """
    Convenience function to fetch GA data via Data API.

    Args:
        access_token: ComposeIO access token
        property_id: GA4 property ID
        metrics: List of metrics
        dimensions: List of dimensions
        start_date: Start date
        end_date: End date

    Returns:
        Dict with report data
    """
    api = GoogleAnalyticsDataAPI(access_token, property_id)
    return api.run_report(metrics, dimensions, start_date, end_date)
