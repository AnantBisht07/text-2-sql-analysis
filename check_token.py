#!/usr/bin/env python3
"""
Check if access token is valid and inspect its claims
"""
import jwt
import json
import sys
from datetime import datetime

if len(sys.argv) < 2:
    print("Usage: python check_token.py <access_token>")
    sys.exit(1)

token = sys.argv[1]

try:
    # Decode without verification (we just want to inspect the token)
    decoded = jwt.decode(token, options={"verify_signature": False})

    print("=" * 60)
    print("TOKEN CLAIMS:")
    print("=" * 60)
    print(json.dumps(decoded, indent=2))
    print()

    # Check expiration
    if "exp" in decoded:
        exp_timestamp = decoded["exp"]
        exp_datetime = datetime.fromtimestamp(exp_timestamp)
        now = datetime.now()

        print("=" * 60)
        print("EXPIRATION CHECK:")
        print("=" * 60)
        print(f"Expires at:  {exp_datetime}")
        print(f"Current time: {now}")

        if now > exp_datetime:
            print("[EXPIRED] TOKEN IS EXPIRED!")
            time_diff = now - exp_datetime
            print(f"   Expired {time_diff} ago")
        else:
            time_diff = exp_datetime - now
            print(f"[VALID] TOKEN IS VALID (expires in {time_diff})")

    # Check issued at
    if "iat" in decoded:
        iat_timestamp = decoded["iat"]
        iat_datetime = datetime.fromtimestamp(iat_timestamp)
        print(f"\nIssued at: {iat_datetime}")

except jwt.DecodeError as e:
    print(f"[FAIL] Failed to decode token: {e}")
    sys.exit(1)
except Exception as e:
    print(f"[ERROR] Error: {e}")
    sys.exit(1)
