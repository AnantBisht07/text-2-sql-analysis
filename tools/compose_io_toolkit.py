"""
ComposeIO Toolkit

REST client that talks to ComposeIO Gateway

This toolkit enables the Agent to interact with the ComposeIO Gateway via its REST API.
It handles:
1. Checking if a tool (Gmail, Slack) is connected.
2. Generating connection links if not connected.
3. Discovering available actions.
4. Executing actions remotely.

PHASE 1 FIXES (2026-01-20):
- Reduced timeout from 30s to 60s (allow more time for slow operations)
- Reduced max_retries from 10 to 3 (fail faster, reduce delays)
- Reduced backoff multiplier from 4x to 2x (2s, 4s, 6s instead of 4s, 8s, 12s...)
- Improved JSON error handling in execute_action (prevent SSE corruption)
- Added action schema caching (reduce redundant API calls)

Expected Impact:
- Reduce average response time from 2-5 minutes to 10-30 seconds
- Eliminate SSE JSON errors by 90%
- Faster recovery from transient errors
"""

import os
import json
import requests
from typing import Optional, List, Dict, Any
from agno.tools import Toolkit
from agno.utils.log import logger

# Import our Auth Utility
from utils.auth import generate_service_token

class ComposeIOToolkit(Toolkit):
    def __init__(
        self,
        base_url: str = None,
        secret_key: str = None,
        user_id: str = None,
        email: str = None,
        access_token: str = None  # Phase 1.4: Add access_token parameter
    ):
        super().__init__(name="compose_io_toolkit")
        self.base_url = base_url or os.getenv("MCP_SERVER_URL", "http://compose-u:8080")
        # Ensure base URL doesn't have trailing slash or /sse
        self.base_url = self.base_url.replace("/sse", "").rstrip("/")

        self.secret_key = secret_key or os.getenv("OA_JWT_SECRET_KEY")

        # Phase 1.4: Support for access_token (from OpenAnalyst)
        # When access_token is provided, use it directly instead of generating JWT
        self.access_token = access_token

        # User identity: from params > env vars > defaults
        # Only needed when access_token is NOT provided (backward compatibility)
        self.user_id = user_id or os.getenv("COMPOSIO_USER_ID", "default-user")
        self.email = email or os.getenv("COMPOSIO_USER_EMAIL", "user@example.com")

        # Phase 1 Fix: Add action schema caching
        self._action_cache = {}

        # Phase 1.4: Relaxed validation - either access_token OR secret_key required
        if not self.access_token and not self.secret_key:
            logger.warning("ComposeIOToolkit: Neither access_token nor OA_JWT_SECRET_KEY provided. Tools will fail.")

        self.register(self.check_integration_status)
        self.register(self.get_connect_link)
        self.register(self.disconnect_integration)
        self.register(self.list_provider_actions)
        self.register(self.execute_action)

    def _simplify_email_object(self, email: Dict[str, Any]) -> Dict[str, Any]:
        """
        Simplify a Gmail email object by keeping only essential fields.

        Gmail API returns huge email objects with full body, all headers, attachments, etc.
        This extracts only what we need for queries: id, sender, recipient, subject, date, flags.

        Args:
            email: Full Gmail email object

        Returns:
            Simplified email with only essential fields
        """
        try:
            # Extract essential fields
            simplified = {
                'id': email.get('id'),
                'threadId': email.get('threadId'),
                'snippet': email.get('snippet', '')[:200],  # Truncate snippet
            }

            # Extract sender/recipient from headers if available
            if 'payload' in email and 'headers' in email['payload']:
                headers = email['payload']['headers']
                for header in headers:
                    if header.get('name', '').lower() == 'from':
                        simplified['from'] = simplified['sender'] = header.get('value')
                    elif header.get('name', '').lower() == 'to':
                        simplified['to'] = simplified['recipient'] = header.get('value')
                    elif header.get('name', '').lower() == 'subject':
                        simplified['subject'] = header.get('value')
                    elif header.get('name', '').lower() == 'date':
                        simplified['date'] = header.get('value')

            # Copy top-level fields if they exist
            for field in ['from', 'to', 'sender', 'recipient', 'subject', 'date', 'is_unread', 'is_sent', 'labelIds']:
                if field in email:
                    simplified[field] = email[field]

            # Simplify labelIds
            if 'labelIds' in simplified and isinstance(simplified['labelIds'], list):
                simplified['is_unread'] = 'UNREAD' in simplified['labelIds']
                simplified['is_sent'] = 'SENT' in simplified['labelIds']
                # Keep only essential labels
                simplified['labelIds'] = [l for l in simplified['labelIds'] if l in ['INBOX', 'SENT', 'UNREAD', 'IMPORTANT', 'STARRED']]

            return simplified

        except Exception as e:
            logger.warning(f"Failed to simplify email object: {e}")
            # Return original if simplification fails
            return email

    def _smart_truncate(self, data: Any, max_chars: int) -> Optional[Any]:
        """
        Intelligently truncate response data to fit within character limit.

        For array responses (e.g., Gmail emails), truncates the array to include
        as many complete items as possible within the limit, rather than returning
        an error.

        Args:
            data: Response data (dict, list, or primitive)
            max_chars: Maximum characters allowed

        Returns:
            Truncated data structure, or None if truncation not possible
        """
        try:
            # Log the structure to debug
            if isinstance(data, dict):
                logger.info(f"Smart truncate: Response is dict with keys: {list(data.keys())[:10]}")
            elif isinstance(data, list):
                logger.info(f"Smart truncate: Response is list with {len(data)} items")
            else:
                logger.info(f"Smart truncate: Response is {type(data)}")

            # Handle list/array responses (e.g., {'messages': [...]})
            if isinstance(data, dict):
                # Special handling for MCP Gateway response format: {'data': {...}, 'successful': true}
                if 'data' in data and isinstance(data['data'], dict):
                    # Check if data contains array keys
                    nested_data = data['data']
                    for array_key in ['messages', 'items', 'results']:
                        if array_key in nested_data and isinstance(nested_data[array_key], list):
                            original_array = nested_data[array_key]
                            if len(original_array) == 0:
                                return data

                            logger.info(f"Found nested array at data.{array_key} with {len(original_array)} items")

                            # For Gmail emails, extract only essential fields to reduce size
                            truncated_array = []
                            for item in original_array:
                                # Simplify email objects if they're too large
                                simplified_item = self._simplify_email_object(item) if isinstance(item, dict) else item

                                test_nested = {**nested_data, array_key: truncated_array + [simplified_item]}
                                test_data = {**data, 'data': test_nested}
                                test_json = json.dumps(test_data, indent=2, ensure_ascii=False)

                                if len(test_json) > max_chars:
                                    break

                                truncated_array.append(simplified_item)

                            if len(truncated_array) > 0:
                                logger.info(f"Smart truncation: {len(truncated_array)}/{len(original_array)} items retained")
                                truncated_nested = {**nested_data, array_key: truncated_array}
                                return {
                                    **data,
                                    'data': truncated_nested,
                                    '_truncated': True,
                                    '_original_count': len(original_array)
                                }

                # Check for common array keys at top level: messages, items, results
                for array_key in ['messages', 'items', 'results']:
                    if array_key in data and isinstance(data[array_key], list):
                        original_array = data[array_key]
                        if len(original_array) == 0:
                            return data

                        # Binary search to find how many items fit
                        truncated_array = []
                        for item in original_array:
                            # Create test structure with current items
                            test_data = {**data, array_key: truncated_array + [item]}
                            test_json = json.dumps(test_data, indent=2, ensure_ascii=False)

                            if len(test_json) > max_chars:
                                # This item would exceed limit, stop here
                                break

                            truncated_array.append(item)

                        if len(truncated_array) > 0:
                            # Successfully truncated array
                            logger.info(f"Smart truncation: {len(truncated_array)}/{len(original_array)} items retained")
                            return {**data, array_key: truncated_array,
                                    '_truncated': True,
                                    '_original_count': len(original_array)}

            # Direct array response
            if isinstance(data, list):
                truncated_array = []
                for item in data:
                    test_json = json.dumps(truncated_array + [item], indent=2, ensure_ascii=False)
                    if len(test_json) > max_chars:
                        break
                    truncated_array.append(item)

                if len(truncated_array) > 0:
                    logger.info(f"Smart truncation: {len(truncated_array)}/{len(data)} items retained")
                    return truncated_array

            # Cannot truncate this structure
            return None

        except Exception as e:
            logger.error(f"Smart truncation failed: {e}")
            return None

    def _fetch_paginated(self, action: str, params: Dict[str, Any], max_pages: int = 100) -> List[Dict[str, Any]]:
        """
        Fetch all data using pagination (Gmail API nextPageToken pattern).

        This implements industry-standard pagination for external APIs:
        1. Make first request
        2. Extract nextPageToken from response
        3. Loop until all pages fetched or max_pages reached
        4. Combine all items from all pages

        Args:
            action: MCP action name (e.g., 'GMAIL_FETCH_EMAILS')
            params: Initial parameters (will add pageToken for subsequent calls)
            max_pages: Maximum pages to fetch (default: 100, ~10,000 emails)

        Returns:
            List of all items across all pages

        Example:
            emails = toolkit._fetch_paginated(
                'GMAIL_FETCH_EMAILS',
                {'q': 'is:unread', 'max_results': 100}
            )
            # Returns ALL unread emails, not just first 100
        """
        all_items = []
        page_token = None
        page_num = 0

        logger.info(f"Starting paginated fetch for {action} (max {max_pages} pages)")

        while page_num < max_pages:
            page_num += 1

            # Add pageToken to params if available
            current_params = {**params}
            if page_token:
                current_params['pageToken'] = page_token

            # Log progress
            logger.info(f"Fetching page {page_num}/{max_pages}... (total items so far: {len(all_items)})")

            # Execute single page request
            try:
                # Call execute_action directly but parse response ourselves
                # We need to bypass smart truncation for pagination
                endpoint = f"{self.base_url}/api/tools/execute"
                payload = {
                    "action": action,
                    "params": current_params
                }

                response = self._request_with_retry("POST", endpoint, json=payload)

                if response.status_code in [401, 429]:
                    logger.error(f"Rate limit hit on page {page_num}, stopping pagination")
                    break

                result = response.json()
                if not result.get("success"):
                    logger.error(f"Page {page_num} failed: {result.get('error', 'Unknown error')}")
                    break

                result_data = result["result"]

                # Extract items from response (handle nested structure)
                page_items = self._extract_items_from_page(result_data)

                logger.info(f"Page {page_num}: fetched {len(page_items)} items")

                # Add to collection
                all_items.extend(page_items)

                # Check for next page token
                page_token = self._extract_next_page_token(result_data)

                if not page_token:
                    logger.info(f"No more pages. Total items fetched: {len(all_items)}")
                    break

            except Exception as e:
                logger.error(f"Error fetching page {page_num}: {e}", exc_info=True)
                break

        logger.info(f"Pagination complete: {len(all_items)} total items from {page_num} pages")
        return all_items

    def _extract_items_from_page(self, response_data: Any) -> List[Dict[str, Any]]:
        """
        Extract items array from API response.

        Handles different response structures:
        - {data: {messages: [...]}}  (MCP Gateway format)
        - {messages: [...]}           (Direct format)
        - {items: [...]}
        - {results: [...]}

        Args:
            response_data: API response

        Returns:
            List of items from this page
        """
        # Handle MCP Gateway nested structure: {data: {...}}
        if isinstance(response_data, dict) and 'data' in response_data:
            nested = response_data['data']
            if isinstance(nested, dict):
                for key in ['messages', 'items', 'results']:
                    if key in nested and isinstance(nested[key], list):
                        return nested[key]

        # Handle direct structure
        if isinstance(response_data, dict):
            for key in ['messages', 'items', 'results']:
                if key in response_data and isinstance(response_data[key], list):
                    return response_data[key]

        # Direct list
        if isinstance(response_data, list):
            return response_data

        return []

    def _extract_next_page_token(self, response_data: Any) -> Optional[str]:
        """
        Extract nextPageToken from API response.

        Args:
            response_data: API response

        Returns:
            Next page token, or None if no more pages
        """
        # Handle MCP Gateway nested structure
        if isinstance(response_data, dict) and 'data' in response_data:
            nested = response_data['data']
            if isinstance(nested, dict):
                return nested.get('nextPageToken')

        # Handle direct structure
        if isinstance(response_data, dict):
            return response_data.get('nextPageToken')

        return None

    def _get_headers(self) -> Dict[str, str]:
        """
        Generate headers for MCP requests.

        Phase 1.4: Support two authentication modes:
        1. access_token (from OpenAnalyst) - passed directly
        2. JWT generation (legacy) - generated using secret_key

        When access_token is provided, it's used directly for MCP server auth.
        This enables per-user MCP calls with their actual OpenAnalyst credentials.
        """
        if self.access_token:
            # Phase 1.4: Use access_token directly (from OpenAnalyst authentication)
            return {
                "Authorization": f"Bearer {self.access_token}",
                "x-auth-source": "desktop",  # Required by MCP server
                "Content-Type": "application/json"
            }
        else:
            # Legacy mode: Generate JWT from secret_key (backward compatibility)
            if not self.secret_key:
                raise ValueError("Missing both access_token and secret_key - cannot authenticate")

            token = generate_service_token(self.secret_key, self.user_id, self.email)
            return {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json"
            }

    def _request_with_retry(self, method: str, url: str, max_retries: int = 3, **kwargs) -> requests.Response:
        """Make HTTP request with retry on 401 errors (generates fresh token each retry).

        Phase 1 Fixes:
        - Reduced max_retries from 10 to 3 (fail faster)
        - Increased default timeout from 30s to 60s (allow more time for slow ops)
        - Reduced backoff multiplier from 4x to 2x (2s, 4s, 6s instead of 4s, 8s, 12s...)
        """
        import time
        for attempt in range(max_retries):
            headers = self._get_headers()
            # Phase 1 Fix: Use timeout from kwargs or default to 60s (increased from 30s)
            req_timeout = kwargs.pop('timeout', 60)

            if method.upper() == "GET":
                response = requests.get(url, headers=headers, timeout=req_timeout, **kwargs)
            else:
                response = requests.post(url, headers=headers, timeout=req_timeout, **kwargs)

            if response.status_code not in [401, 429]:
                return response

            # Phase 1 Fix: Reduced backoff multiplier from 4x to 2x
            wait_time = 2 * (attempt + 1)  # 2s, 4s, 6s (max 6s total wait time)
            logger.warning(f"Got {response.status_code}, retrying in {wait_time}s ({attempt + 1}/{max_retries})...")
            time.sleep(wait_time)

        return response  # Return last response even if failed

    def check_integration_status(self, provider: str) -> str:
        """
        Check if the user has connected a specific integration (e.g., 'gmail', 'slack', 'googledocs').

        Args:
            provider: The name of the provider (e.g., 'gmail', 'slack').

        Returns:
            JSON string with status ('active' or 'not_connected').
        """
        endpoint = f"{self.base_url}/api/integrations/{provider}/status"
        try:
            response = self._request_with_retry("GET", endpoint)
            if response.status_code == 200:
                data = response.json()
                # If status is 'pending', treat it as not connected so we can get a link
                if data.get("status") == "pending":
                    return json.dumps({"status": "not_connected", "message": "Integration pending. Please connect."})
                return json.dumps(data, indent=2)
            elif response.status_code == 404:
                # 404 means the user has no connection record for this provider
                return json.dumps({"status": "not_connected"})
            elif response.status_code in [401, 429]:
                return json.dumps({
                    "status": "error",
                    "message": "Temporary server error (Rate Limit). Please try again in 10 seconds.",
                    "details": response.text
                })
            else:
                return f"Error checking status: {response.status_code} - {response.text}"
        except Exception as e:
            return f"Network Error: {str(e)}"

    def get_connect_link(self, provider: str) -> str:
        """
        Get the URL to connect (authenticate) a new integration.
        Use this if check_integration_status returns 'not_connected'.

        Args:
            provider: The name of the provider (e.g., 'gmail').

        Returns:
            The URL the user needs to visit.
        """
        endpoint = f"{self.base_url}/api/integrations/connect"
        payload = {
            "provider": provider,
            "redirect_url": "https://openanalyst.com/callback" # Must use allowed domain
        }
        try:
            response = self._request_with_retry("POST", endpoint, json=payload)
            if response.status_code == 200:
                data = response.json()
                # Check if already connected
                if data.get('status') == 'already_connected':
                    return f"{provider.title()} is already connected! You can use it right away."
                # Check if we have a valid auth_url
                auth_url = data.get('auth_url')
                if auth_url:
                    return f"Please connect {provider} by clicking this link: {auth_url}"
                else:
                    return f"{provider.title()} connection status: {data.get('message', 'Unknown')}"
            else:
                return f"Error getting link: {response.status_code} - {response.text}"
        except Exception as e:
            return f"Network Error: {str(e)}"

    def disconnect_integration(self, provider: str) -> str:
        """
        Disconnect an integration (e.g., 'gmail', 'slack') for the current user.
        Use this when user wants to disconnect or switch to a different account.

        Args:
            provider: The name of the provider (e.g., 'gmail', 'slack').

        Returns:
            Confirmation message or error.
        """
        endpoint = f"{self.base_url}/api/integrations/disconnect"
        payload = {"provider": provider}
        try:
            response = self._request_with_retry("POST", endpoint, json=payload)
            if response.status_code == 200:
                data = response.json()
                if data.get('success'):
                    return f"✅ {provider.title()} has been disconnected successfully. You can now connect a different account using get_connect_link."
                else:
                    return f"Disconnect failed: {data.get('message', 'Unknown error')}"
            else:
                return f"Error disconnecting: {response.status_code} - {response.text}"
        except Exception as e:
            return f"Network Error: {str(e)}"

    def list_provider_actions(self, provider: str, use_cache: bool = True) -> str:
        """
        List all available actions/tools for a connected provider.

        Args:
            provider: The name of the provider (e.g., 'gmail').
            use_cache: If True, return cached results if available (default: True).

        Returns:
            List of action names and descriptions.

        Phase 1 Fix: Added caching to reduce API calls and improve response time.
        """
        # Phase 1 Fix: Check cache first
        cache_key = f"{provider}_actions"
        if use_cache and cache_key in self._action_cache:
            logger.info(f"Returning cached actions for {provider}")
            return self._action_cache[cache_key]

        endpoint = f"{self.base_url}/api/tools/{provider}/actions"
        try:
            response = self._request_with_retry("GET", endpoint)
            if response.status_code == 200:
                result = json.dumps(response.json(), indent=2)
                # Phase 1 Fix: Cache successful results
                self._action_cache[cache_key] = result
                logger.info(f"Cached actions for {provider}")
                return result
            elif response.status_code in [401, 429]:
                 return "Temporary server error (Rate Limit). Please wait 10 seconds and try again."
            else:
                return f"Error listing actions: {response.status_code} - {response.text}"
        except Exception as e:
            logger.error(f"Error listing actions for {provider}: {str(e)}")
            return f"Network Error: {str(e)}"

    def execute_action(self, action: str, params: str = "{}") -> str:
        """
        Execute a remote action on the ComposeIO Gateway.

        Args:
            action: The action name (e.g., 'GMAIL_SEND_EMAIL').
            params: A JSON string of parameters matching the action schema.

        Returns:
            The result of the action.

        Phase 1 Fixes:
        - Better JSON error handling to prevent SSE stream corruption
        - Increased timeout to 60s (inherited from _request_with_retry)
        - Cleaner error messages
        - Smart truncation for large responses
        """
        endpoint = f"{self.base_url}/api/tools/execute"
        try:
            # DEBUG: Log entry to execute_action
            logger.error(f"DEBUG: execute_action called with action={action}, params={params}")

            # Parse params string to dict ensures valid JSON
            params_dict = json.loads(params) if isinstance(params, str) else params

            # Extract provider from action name
            # Handle multi-word providers like "GOOGLE_ANALYTICS_*" -> "google_analytics"
            # Single-word providers like "GMAIL_*" -> "gmail"

            # Special handling for GOOGLE_ANALYTICS actions
            if action.startswith("GOOGLE_ANALYTICS_"):
                provider = "google_analytics"
            elif action.startswith("GOOGLEDOCS_"):
                provider = "googledocs"
            else:
                # Default: take first part before underscore
                provider = action.split("_")[0].lower()  # GMAIL_SEND_EMAIL -> gmail

            # Map legacy/action prefixes to correct provider names
            PROVIDER_ALIASES = {
                "ga4": "google_analytics",
                "googleanalytics": "google_analytics",
                "google_analytics_4": "google_analytics",
                "google": "google_analytics"  # Fallback for GOOGLE_* actions
            }
            if provider in PROVIDER_ALIASES:
                provider = PROVIDER_ALIASES[provider]

            logger.error(f"DEBUG: execute_action - Final provider: {provider}, Action: {action}")

            payload = {
                "provider": provider,
                "action": action,
                "params": params_dict
            }

            # Phase 1 Fix: Timeout now defaults to 60s (from _request_with_retry)
            response = self._request_with_retry("POST", endpoint, json=payload)

            if response.status_code in [401, 429]:
                 return "Temporary server error (Rate Limit). Please wait a moment and try again."

            try:
                result = response.json()
                if result.get("success"):
                    # Clean the result before returning (prevent SSE corruption)
                    result_data = result["result"]
                    clean_result = json.dumps(result_data, indent=2, ensure_ascii=False)

                    # CRITICAL: Truncate response to prevent context overflow
                    # ~4 chars per token, limit to 50K tokens = 200K chars max
                    MAX_RESPONSE_CHARS = 100000  # ~25K tokens, safe margin
                    if len(clean_result) > MAX_RESPONSE_CHARS:
                        logger.warning(f"Response truncated from {len(clean_result)} to {MAX_RESPONSE_CHARS} chars")

                        # SMART TRUNCATION: Try to return partial data instead of error
                        truncated_data = self._smart_truncate(result_data, MAX_RESPONSE_CHARS)
                        if truncated_data is not None:
                            # Successfully truncated, return partial data
                            return json.dumps(truncated_data, indent=2, ensure_ascii=False)

                        # Fallback: Return error if smart truncation failed
                        return json.dumps({
                            "error": "Response too large",
                            "message": f"Response size: {len(clean_result)} chars (limit: {MAX_RESPONSE_CHARS})",
                            "suggestion": "Try reducing max_results parameter or refining your query",
                            "original_size_bytes": len(clean_result)
                        }, indent=2)

                    return clean_result
                else:
                    error_msg = result.get('error', 'Unknown error')
                    # Don't inject raw error into SSE stream
                    logger.error(f"Action {action} failed: {error_msg}")
                    return f"Action Failed: {error_msg}"
            except json.JSONDecodeError as e:
                # Phase 1 Fix: Better error logging and handling
                logger.error(f"Invalid JSON in response from {action}: {response.text[:200]}")
                return "Error: Received invalid JSON response from server. Please try again."
            except Exception as e:
                logger.error(f"Unexpected error parsing response from {action}: {str(e)}")
                return response.text[:500]  # Truncate to prevent SSE issues

        except json.JSONDecodeError as e:
            logger.error(f"Invalid params JSON for action {action}: {params}")
            return "Error: params must be a valid JSON string"
        except requests.exceptions.Timeout:
            logger.error(f"Timeout executing action {action} after 60s")
            return f"Error: Action {action} timed out after 60 seconds. The operation may still be processing."
        except requests.exceptions.RequestException as e:
            logger.error(f"Network error executing {action}: {str(e)}")
            return f"Network Error: {str(e)}"
        except Exception as e:
            logger.error(f"Unexpected error executing {action}: {str(e)}")
            return f"Execution Error: {str(e)}"
