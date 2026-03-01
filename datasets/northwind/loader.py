"""
Northwind Dataset Loader
Loads Northwind data into PostgreSQL in the 'northwind' schema.
"""

from sqlalchemy import create_engine, text
from agno.utils.log import logger

from db.url import get_db_url
from .download import get_sql_content, download_northwind


SCHEMA_NAME = "northwind"


def create_schema(db_url: str = None) -> bool:
    """Create the northwind schema if it doesn't exist."""
    db_url = db_url or get_db_url()
    engine = create_engine(db_url)
    
    try:
        with engine.connect() as conn:
            conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA_NAME}"))
            conn.commit()
            logger.info(f"✓ Schema '{SCHEMA_NAME}' ready")
            return True
    except Exception as e:
        logger.error(f"Failed to create schema: {e}")
        return False


def drop_schema(db_url: str = None) -> bool:
    """Drop the northwind schema and all its contents."""
    db_url = db_url or get_db_url()
    engine = create_engine(db_url)
    
    try:
        with engine.connect() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMA_NAME} CASCADE"))
            conn.commit()
            logger.info(f"✓ Schema '{SCHEMA_NAME}' dropped")
            return True
    except Exception as e:
        logger.error(f"Failed to drop schema: {e}")
        return False


def load_northwind(db_url: str = None, reset: bool = False) -> dict:
    """
    Load Northwind data into PostgreSQL.
    
    Args:
        db_url: Database URL (uses default if not provided)
        reset: Drop and recreate schema before loading
        
    Returns:
        dict with load results
    """
    db_url = db_url or get_db_url()
    engine = create_engine(db_url)
    
    results = {
        "schema": SCHEMA_NAME,
        "tables_created": 0,
        "success": False
    }
    
    logger.info("=" * 60)
    logger.info("Northwind Data Loader")
    logger.info("=" * 60)
    
    # Download if needed
    download_northwind()
    
    # Reset schema if requested
    if reset:
        drop_schema(db_url)
    
    # Create schema
    create_schema(db_url)
    
    # Get SQL content
    sql_content = get_sql_content()
    
    try:
        # Use raw connection for multi-statement SQL
        with engine.connect() as conn:
            # Set search path to northwind schema
            conn.execute(text(f"SET search_path TO {SCHEMA_NAME}"))
            conn.commit()
            
            # Execute the entire SQL file as one transaction
            # Split by semicolon but handle edge cases
            conn.execute(text(sql_content))
            conn.commit()
            
            # Count tables created
            result = conn.execute(text(f"""
                SELECT COUNT(*) FROM information_schema.tables 
                WHERE table_schema = '{SCHEMA_NAME}'
            """))
            table_count = result.scalar()
            
            results["tables_created"] = table_count
            results["success"] = table_count > 0
            
            logger.info(f"✓ Created {table_count} tables in '{SCHEMA_NAME}' schema")
            
    except Exception as e:
        logger.error(f"Failed to load data: {e}")
        
        # Try alternative approach: execute statements one by one
        logger.info("Trying alternative loading method...")
        try:
            with engine.connect() as conn:
                conn.execute(text(f"SET search_path TO {SCHEMA_NAME}"))
                
                # Split SQL and execute each statement
                statements = sql_content.replace('\r', '').split(';\n')
                for stmt in statements:
                    stmt = stmt.strip()
                    if stmt and not stmt.startswith('--') and len(stmt) > 5:
                        try:
                            conn.execute(text(stmt))
                        except Exception as stmt_e:
                            # Skip failed statements (like DROP IF EXISTS)
                            pass
                conn.commit()
                
                # Count tables
                result = conn.execute(text(f"""
                    SELECT COUNT(*) FROM information_schema.tables 
                    WHERE table_schema = '{SCHEMA_NAME}'
                """))
                table_count = result.scalar()
                results["tables_created"] = table_count
                results["success"] = table_count > 0
                logger.info(f"✓ Created {table_count} tables in '{SCHEMA_NAME}' schema")
                
        except Exception as e2:
            logger.error(f"Alternative method also failed: {e2}")
            results["error"] = str(e2)
    
    return results


def get_tables(db_url: str = None) -> list[str]:
    """Get list of tables in northwind schema."""
    db_url = db_url or get_db_url()
    engine = create_engine(db_url)
    
    with engine.connect() as conn:
        result = conn.execute(text(f"""
            SELECT table_name FROM information_schema.tables 
            WHERE table_schema = '{SCHEMA_NAME}'
            ORDER BY table_name
        """))
        return [row[0] for row in result.fetchall()]


if __name__ == "__main__":
    results = load_northwind(reset=True)
    print(f"\nResults: {results}")
    print(f"\nTables: {get_tables()}")
