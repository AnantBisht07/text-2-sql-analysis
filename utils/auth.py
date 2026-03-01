"""
Authentication Utility

Helper functions to generate JWT tokens for Service-to-Service authentication.
This allows AgentOS to authenticate with the Compose-U Gateway.
"""

import time
import jwt
from agno.utils.log import logger

def generate_service_token(secret_key: str, user_id: str, email: str, issuer: str = "openanalyst-desktop") -> str:
    """
    Generate a signed JWT token for authentication.
    
    Args:
        secret_key: The shared secret key (OA_JWT_SECRET_KEY)
        user_id: The user ID to impersonate (or service ID)
        email: The email to impersonate
        issuer: The issuer claim (must match what Gateway expects)
        
    Returns:
        Encoded JWT string
    """
    try:
        current_time = int(time.time())
        
        payload = {
            "user_id": user_id,
            "email": email,
            "iat": current_time - 5,  # Backdate slightly for clock skew
            "exp": current_time + 60,  # 60s expiration as per spec
            "iss": issuer
        }
        
        # Sign the token using HS256
        token = jwt.encode(payload, secret_key, algorithm="HS256")
        return token
        
    except Exception as e:
        logger.error(f"Failed to generate JWT token: {e}")
        raise e
