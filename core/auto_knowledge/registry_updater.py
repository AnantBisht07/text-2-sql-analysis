"""
Registry Updater - Automatically adds datasets to datasets/registry.py

This module handles the automation of dataset registration during pipeline execution.
After knowledge generation, this updates the registry file so the dataset appears in UI.
"""

import re
from pathlib import Path
from typing import Optional
from agno.utils.log import logger


REGISTRY_FILE = Path(__file__).parent.parent.parent / "datasets" / "registry.py"


def ensure_dataset_registered(
    name: str,
    display_name: str,
    description: str,
    schema: str,
    kb_table: str,
    semantic_model_module: str,
    tables: list[str],
    domain_keywords: Optional[list[str]] = None
) -> bool:
    """
    Ensure a dataset is registered in datasets/registry.py.
    
    If the dataset already exists, returns False.
    If added successfully, returns True.
    
    Args:
        name: Unique identifier (e.g., "meta_ads")
        display_name: Human-readable name (e.g., "Meta Ads (Facebook/Instagram)")
        description: Brief description
        schema: PostgreSQL schema name
        kb_table: Knowledge base table name
        semantic_model_module: Python module path for semantic model
        tables: List of table names
        domain_keywords: Optional list of domain keywords
    
    Returns:
        True if dataset was added, False if already exists
    """
    if not REGISTRY_FILE.exists():
        logger.error(f"Registry file not found: {REGISTRY_FILE}")
        return False
    
    content = REGISTRY_FILE.read_text(encoding="utf-8")
    
    # Check if dataset already exists
    if f'"{name}"' in content or f"'{name}'" in content:
        logger.info(f"Dataset '{name}' already registered")
        return False
    
    # Generate the variable name (uppercase)
    var_name = name.upper().replace("-", "_")
    
    # Generate domain_keywords string
    keywords = domain_keywords or []
    keywords_str = ",\n        ".join([f'"{k}"' for k in keywords])
    
    # Generate tables string
    tables_str = ",\n        ".join([f'"{t}"' for t in tables])
    
    # Create the DatasetConfig entry
    new_entry = f'''

# =============================================================================
# {display_name} (Auto-registered by pipeline)
# =============================================================================

{var_name} = DatasetConfig(
    name="{name}",
    display_name="{display_name}",
    description="{description}",
    schema="{schema}",
    kb_table="{kb_table}",
    semantic_model_module="{semantic_model_module}",
    tables=[
        {tables_str}
    ],
    domain_keywords=[
        {keywords_str}
    ]
)

'''
    
    # Find the Registry section and insert before it
    registry_marker = "# =============================================================================\n# Registry\n# ============================================================================="
    
    if registry_marker not in content:
        logger.error("Could not find Registry section in registry.py")
        return False
    
    # Insert the new entry before Registry section
    content = content.replace(registry_marker, new_entry + registry_marker)
    
    # Now add to DATASETS dict
    datasets_pattern = r'(DATASETS:\s*dict\[str,\s*DatasetConfig\]\s*=\s*\{[^}]+)'
    
    def add_to_datasets(match):
        existing = match.group(1).rstrip()
        # Check if ends with comma
        if not existing.rstrip().endswith(","):
            existing = existing.rstrip() + ","
        return existing + f'\n    "{name}": {var_name},'
    
    content = re.sub(datasets_pattern, add_to_datasets, content)
    
    # Write back
    REGISTRY_FILE.write_text(content, encoding="utf-8")
    logger.info(f"✓ Registered dataset '{name}' in {REGISTRY_FILE}")
    
    return True


def is_dataset_registered(name: str) -> bool:
    """Check if a dataset is already registered."""
    if not REGISTRY_FILE.exists():
        return False
    content = REGISTRY_FILE.read_text(encoding="utf-8")
    return f'"{name}"' in content or f"'{name}'" in content


if __name__ == "__main__":
    # Test registration
    print(f"Registry file: {REGISTRY_FILE}")
    print(f"Exists: {REGISTRY_FILE.exists()}")
    
    # Test check
    print(f"meta_ads registered: {is_dataset_registered('meta_ads')}")
    print(f"test_dataset registered: {is_dataset_registered('test_dataset')}")
