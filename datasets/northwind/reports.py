"""
Northwind Report Loader
Loads the Northwind sample report from YAML file.
"""

from pathlib import Path


def get_northwind_report_path() -> str:
    """Get the absolute path to the Northwind sample report YAML."""
    return str(Path(__file__).parent / "northwind_sample_report.yaml")


if __name__ == "__main__":
    print(f"Report path: {get_northwind_report_path()}")
