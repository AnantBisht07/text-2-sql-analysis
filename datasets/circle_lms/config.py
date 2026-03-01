"""
Circle LMS Dataset Configuration

Configuration is now defined in datasets/registry.py as CIRCLE_LMS.
This file is kept for backwards compatibility and to reference environment variables.
"""

import os

# Circle.so API Configuration
CIRCLE_API_TOKEN = os.getenv("CIRCLE_API_TOKEN")
CIRCLE_COMMUNITY_URL = os.getenv("CIRCLE_COMMUNITY_URL")

# Validate environment variables
def validate_config():
    """Validate Circle.so configuration."""
    if not CIRCLE_API_TOKEN:
        raise ValueError(
            "CIRCLE_API_TOKEN environment variable is required. "
            "Get your token from Circle.so settings."
        )
    if not CIRCLE_COMMUNITY_URL:
        raise ValueError(
            "CIRCLE_COMMUNITY_URL environment variable is required. "
            "Format: https://your-community.circle.so"
        )
    return True
