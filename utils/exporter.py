"""Export utilities for test cases."""

import json
from pathlib import Path
from typing import Union
import pandas as pd
from loguru import logger
from models.test_case_schema import TestSuite, TestCase


def export_to_json(test_suite: TestSuite, output_path: Union[str, Path]) -> bool:
    """
    Export test suite to JSON file.

    Args:
        test_suite: TestSuite object to export
        output_path: Path to output JSON file

    Returns:
        True if successful, False otherwise
    """
    logger.info(f"Exporting test suite to JSON: {output_path}")
    
    try:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(test_suite.model_dump(), f, indent=2, ensure_ascii=False)
        
        logger.success(f"Successfully exported to {output_path}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to export JSON: {e}")
        return False


def export_to_csv(test_suite: TestSuite, output_path: Union[str, Path]) -> bool:
    """
    Export test suite to CSV file.

    Args:
        test_suite: TestSuite object to export
        output_path: Path to output CSV file

    Returns:
        True if successful, False otherwise
    """
    logger.info(f"Exporting test suite to CSV: {output_path}")
    
    try:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        test_cases_data = [tc.model_dump() for tc in test_suite.test_cases]
        df = pd.DataFrame(test_cases_data)
        
        df['test_steps'] = df['test_steps'].apply(lambda x: ' | '.join(x))
        
        df.to_csv(output_path, index=False, encoding='utf-8')
        
        logger.success(f"Successfully exported to {output_path}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to export CSV: {e}")
        return False
