#!/usr/bin/env python3
"""
Database Migration Runner
Executes SQL migration files against the PostgreSQL database
"""

import os
import sys
from pathlib import Path
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# Load environment
load_dotenv()

def run_migration(migration_file: Path):
    """Run a single migration file"""
    db_url = os.getenv("DB_URL")
    if not db_url:
        print("❌ Error: DB_URL not set in environment")
        return False
    
    print(f"📄 Running migration: {migration_file.name}")
    print(f"🔗 Database: {db_url.split('@')[1] if '@' in db_url else 'localhost'}")
    
    try:
        # Read migration SQL
        with open(migration_file, 'r') as f:
            sql = f.read()
        
        # Execute migration
        engine = create_engine(db_url)
        with engine.connect() as conn:
            # Execute entire migration file as one statement
            # This properly handles multi-line PL/pgSQL functions
            conn.execute(text(sql))
            conn.commit()
        
        print(f"✅ Migration {migration_file.name} completed successfully\n")
        return True
        
    except Exception as e:
        print(f"❌ Migration failed: {e}\n")
        return False

def main():
    """Main migration runner"""
    print("=" * 80)
    print("🚀 Database Migration Runner")
    print("=" * 80)
    
    # Find migration directory
    script_dir = Path(__file__).parent.parent
    migrations_dir = script_dir / "db" / "migrations"
    
    if not migrations_dir.exists():
        print(f"❌ Error: Migration directory not found: {migrations_dir}")
        return 1
    
    # Get all .sql files
    migration_files = sorted(migrations_dir.glob("*.sql"))
    
    if not migration_files:
        print(f"⚠️  No migration files found in {migrations_dir}")
        return 0
    
    print(f"Found {len(migration_files)} migration(s):\n")
    for mf in migration_files:
        print(f"  • {mf.name}")
    print()
    
    # Run migrations
    success_count = 0
    for mf in migration_files:
        if run_migration(mf):
            success_count += 1
    
    # Summary
    print("=" * 80)
    print(f"✅ Completed: {success_count}/{len(migration_files)} migrations")
    print("=" * 80)
    
    return 0 if success_count == len(migration_files) else 1

if __name__ == "__main__":
    sys.exit(main())
