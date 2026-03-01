
import psycopg2
from psycopg2 import OperationalError

passwords = ["postgres", "ai", "password", "admin"]
user = "postgres"
host = "localhost"
port = "5432"
dbname = "postgres"  # Default DB for postgres user

print(f"Probing passwords for user '{user}' on {host}:{port}/{dbname}...")

for pwd in passwords:
    try:
        conn = psycopg2.connect(
            dbname=dbname,
            user=user,
            password=pwd,
            host=host,
            port=port
        )
        print(f"\n[SUCCESS] Password found: '{pwd}'")
        conn.close()
        break
    except OperationalError as e:
        if "password authentication failed" in str(e):
             print(f"[FAILED] '{pwd}'")
        else:
             print(f"[ERROR] '{pwd}': {e}")
