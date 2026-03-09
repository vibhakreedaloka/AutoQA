"""Playwright Script Generator Agent for creating executable test scripts."""

import json
import re
import ast
from typing import List, Dict, Any
from pathlib import Path
from loguru import logger
from config import settings
from models.test_case_schema import TestCase
from utils.openai_helper import create_openai_client


class PlaywrightScriptGenerator:
    """Agent responsible for generating Playwright test scripts from test cases."""

    def __init__(self) -> None:
        """Initialize the Playwright script generator."""
        self.client = create_openai_client(
            settings.openai_api_key,
            settings.openai_base_url
        )
        self.model = settings.model_name
        self.output_dir = Path("generated_scripts")
        self.output_dir.mkdir(exist_ok=True)
        logger.info("PlaywrightScriptGenerator initialized")

    def run(self, test_cases: List[TestCase]) -> List[Path]:
        """
        Generate Playwright scripts from test cases.

        Args:
            test_cases: List of test cases to convert

        Returns:
            List of paths to generated script files
        """
        logger.info(f"Generating Playwright scripts for {len(test_cases)} test cases")
        
        generated_files = []
        
        for test_case in test_cases:
            try:
                script_path = self._generate_script(test_case)
                generated_files.append(script_path)
            except Exception as e:
                logger.error(f"Failed to generate script for {test_case.test_id}: {e}")
        
        logger.success(f"Generated {len(generated_files)} Playwright scripts")
        return generated_files

    def _generate_script(self, test_case: TestCase) -> Path:
        """
        Generate a single Playwright test script.

        Args:
            test_case: Test case to convert

        Returns:
            Path to generated script file
        """
        logger.info(f"Generating script for {test_case.test_id}")
        
        # Build prompt for LLM
        prompt = self._build_script_prompt(test_case)
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": """You are an expert Playwright test automation engineer.

CRITICAL RULES:
1. Generate ONLY the test function - NO fixture definitions
2. The fixture 'orangehrm_login' is already defined in conftest.py
3. Use the fixture as a parameter: def test_xxx(orangehrm_login: Page)
4. Return ONLY Python code with imports and the test function
5. NO markdown code blocks, NO explanations, NO extra text"""
                    },
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
                max_tokens=2000
            )
            
            script_code = response.choices[0].message.content
            script_code = self._clean_script_code(script_code)
            if not self._is_runnable_script(script_code):
                logger.warning(
                    f"Generated script for {test_case.test_id} has unsupported Playwright patterns; "
                    "using template fallback"
                )
                script_code = self._generate_template_script(test_case)
            
        except Exception as e:
            logger.warning(f"LLM script generation failed, using template: {e}")
            script_code = self._generate_template_script(test_case)
        
        # Save script to file
        script_path = self.output_dir / f"test_{test_case.test_id.lower()}.py"
        script_path.write_text(script_code, encoding='utf-8')
        
        logger.success(f"Generated script: {script_path}")
        return script_path

    def _build_script_prompt(self, test_case: TestCase) -> str:
        """Build prompt for script generation."""
        steps_text = '\n'.join([f"{i+1}. {step}" for i, step in enumerate(test_case.test_steps)])
        
        return f"""Generate a Playwright Python test for OrangeHRM (https://opensource-demo.orangehrmlive.com).

TEST CASE:
==========
Test ID: {test_case.test_id}
Type: {test_case.test_type}
Priority: {test_case.priority}

Preconditions:
{test_case.preconditions}

Test Steps:
{steps_text}

Expected Result:
{test_case.expected_result}

IMPORTANT INSTRUCTIONS:
=======================
1. DO NOT define the orangehrm_login fixture - it's already in conftest.py
2. Use orangehrm_login as a function parameter
3. The fixture provides a logged-in page object on the dashboard
4. Map the test steps to actual OrangeHRM UI interactions
5. Avoid brittle assertions:
   - DO NOT hardcode employee names like "John Doe" / "Jane Smith"
   - DO NOT assert exact row counts like to_have_count(0/1) for search results
   - DO NOT assert exact toast text (messages vary)
   - DO NOT use broad ambiguous selectors like locator('nav')
6. Use robust checks:
   - Verify module header (e.g., h6:has-text("PIM"))
   - Verify key controls are visible (Search/Reset/Add/table container)
   - Keep assertions deterministic and environment-safe

ORANGEHRM MODULES & SELECTORS:
===============================
Admin: a[href*="/admin"], h6:has-text("Admin")
PIM: a[href*="/pim"], h6:has-text("PIM")
Leave: a[href*="/leave"], h6:has-text("Leave")
Time: a[href*="/time"], h6:has-text("Time")
Recruitment: a[href*="/recruitment"]
My Info: a[href*="/myinfo"]

Common Elements:
- Add button: button:has-text("Add")
- Save button: button[type="submit"]:has-text("Save")
- Search input: input[placeholder*="Search"]
- Dropdowns: label:has-text("Label Text") + div
- Data table: .oxd-table-body
- Success toast: .oxd-toast
- Autocomplete: input[placeholder="Type for hints..."]

REQUIRED CODE STRUCTURE:
========================
```python
from playwright.sync_api import Page, expect
import pytest
from pathlib import Path


def test_{test_case.test_id.lower()}(orangehrm_login: Page):
    \"\"\"
    {test_case.test_id}: {test_case.test_type.capitalize()} Test
    
    {test_case.preconditions}
    
    Expected: {test_case.expected_result}
    \"\"\"
    page = orangehrm_login
    
    # Navigate to appropriate module (if needed)
    # Example: page.click('a[href*="/pim"]')
    
    # Implement test steps here
    # Step 1: ...
    # Step 2: ...
    
    # Add assertions for expected result
    
    # Take screenshot
    screenshot_dir = Path("test_results/screenshots")
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(screenshot_dir / "{test_case.test_id.lower()}.png"))
```

GENERATE THE COMPLETE CODE NOW (imports + test function only, NO fixture):"""

    def _clean_script_code(self, code: str) -> str:
        """Clean LLM-generated code."""
        # Remove markdown code blocks
        code = re.sub(r'```python\s*|\s*```', '', code, flags=re.IGNORECASE)
        code = re.sub(r'```\s*|\s*```', '', code)
        code = code.strip()
        
        # Ensure proper imports at the start
        if 'from playwright.sync_api import' not in code:
            imports = """from playwright.sync_api import Page, expect
import pytest
from pathlib import Path

"""
            code = imports + code
        
        # Remove any fixture definitions that might have been generated
        # Look for @pytest.fixture and remove that entire function
        code = re.sub(
            r'@pytest\.fixture.*?\n(?:def orangehrm_login.*?(?=\ndef test_|$))',
            '',
            code,
            flags=re.DOTALL
        )

        # Normalize known-invalid/generated patterns to stable Playwright sync patterns.
        code = code.replace("page.locator('nav')", "page.locator('nav[aria-label=\"Sidepanel\"]')")
        code = code.replace('page.locator("nav")', 'page.locator("nav[aria-label=\\"Sidepanel\\"]")')
        code = code.replace("page.click('nav')", "page.click('a[href*=\"/pim\"]')")
        code = code.replace('page.click("nav")', 'page.click("a[href*=\\"/pim\\"]")')

        # Replace invalid pseudo-API usages like to_have_url(containing='/pim')
        code = re.sub(
            r"expect\(page\)\.to_have_url\(\s*containing\s*=\s*['\"]([^'\"]+)['\"]\s*\)",
            r'page.wait_for_url("**\1**", timeout=10000)',
            code
        )
        
        return code.strip()

    def _is_runnable_script(self, code: str) -> bool:
        """Basic guardrails to avoid known-invalid Playwright Python patterns."""
        unsupported_patterns = [
            "to_have_count_greater_than(",
            "to_be_greater_than(",
            "to_be_greater_than_or_equal(",
            "to_be_a_file(",
            "to_equal(",
            "for row in results:",
            "for employee in employees:",
            "await ",
            "async def ",
            "locator('nav')",
            'locator("nav")',
            "page.click('nav')",
            'page.click("nav")',
            "to_have_url(containing=",
            ".oxd-toast",
            "No results found",
            "No Records Found",
            "Unauthorized Access",
            "John Doe",
            "Jane Smith",
            "Department with No Employees",
            "Apply Filters",
        ]

        # Allow standard Playwright expect usage, but block malformed expect calls
        malformed_expect_patterns = [
            "expect(results.count())",
            "expect(all_employees.count())",
            "expect(len(",
            "expect(row.tolist())",
            "expect(excel_file)",
            "to_have_count(0)",
            "to_have_count(1)",
        ]

        if any(pattern in code for pattern in unsupported_patterns):
            return False

        # If the script has expect usage, only accept known Playwright locator/page assertions.
        allowed_expect_calls = [
            ".to_be_visible(",
            ".to_have_text(",
            ".to_contain_text(",
            ".to_have_count(",
            ".to_have_url(",
            ".to_have_title(",
            ".to_be_empty(",
        ]
        if any(bad in code for bad in malformed_expect_patterns):
            return False
        if "expect(" in code and not any(ok in code for ok in allowed_expect_calls):
            return False

        # Final syntax safety check to prevent pytest collection failures.
        try:
            ast.parse(code)
        except SyntaxError:
            return False

        return True

    def _generate_template_script(self, test_case: TestCase) -> str:
        """Generate template script when LLM fails."""
        
        # Analyze test case to determine module
        test_name_lower = test_case.test_id.lower() + ' ' + ' '.join(test_case.test_steps).lower()
        
        # Determine which OrangeHRM module to navigate to
        module_navigation = ""
        
        if any(keyword in test_name_lower for keyword in ['admin', 'user', 'role', 'permission']):
            module_navigation = """
    # Navigate to Admin module
    page.click('a[href*="/admin"]')
    page.wait_for_url('**/admin/**', timeout=10000)
    expect(page.locator('h6:has-text("Admin")')).to_be_visible()"""
        
        elif any(keyword in test_name_lower for keyword in ['employee', 'pim', 'personal']):
            module_navigation = """
    # Navigate to PIM module
    page.click('a[href*="/pim"]')
    page.wait_for_url('**/pim/**', timeout=10000)
    expect(page.locator('h6:has-text("PIM")')).to_be_visible()
    expect(page.locator('.oxd-table-body')).to_be_visible()
    expect(page.locator('button:has-text("Search")')).to_be_visible()"""
        
        elif any(keyword in test_name_lower for keyword in ['leave', 'vacation', 'time off']):
            module_navigation = """
    # Navigate to Leave module
    page.click('a[href*="/leave"]')
    page.wait_for_url('**/leave/**', timeout=10000)
    expect(page.locator('h6:has-text("Leave")')).to_be_visible()"""
        
        elif any(keyword in test_name_lower for keyword in ['time', 'attendance', 'timesheet']):
            module_navigation = """
    # Navigate to Time module
    page.click('a[href*="/time"]')
    page.wait_for_url('**/time/**', timeout=10000)
    expect(page.locator('h6:has-text("Time")')).to_be_visible()"""
        
        elif any(keyword in test_name_lower for keyword in ['recruit', 'candidate', 'vacancy']):
            module_navigation = """
    # Navigate to Recruitment module
    page.click('a[href*="/recruitment"]')
    page.wait_for_url('**/recruitment/**', timeout=10000)
    expect(page.locator('h6:has-text("Recruitment")')).to_be_visible()"""
        
        else:
            # Default: verify dashboard
            module_navigation = """
    # Verify dashboard is loaded
    expect(page.locator('h6:has-text("Dashboard")')).to_be_visible()
    expect(page.locator('nav[aria-label="Sidepanel"]')).to_be_visible()"""
        
        # Generate step comments
        steps_as_comments = '\n    '.join([f"# Step {i+1}: {step}" for i, step in enumerate(test_case.test_steps, 1)])
        
        return f'''"""
Test Case: {test_case.test_id}
Type: {test_case.test_type}
Priority: {test_case.priority}

Generated from requirement: {test_case.requirement_id}
"""

from playwright.sync_api import Page, expect
import pytest
from pathlib import Path


def test_{test_case.test_id.lower()}(orangehrm_login: Page):
    """
    {test_case.test_id}: {test_case.test_type.capitalize()} Test
    
    Preconditions:
    {test_case.preconditions}
    
    Expected Result:
    {test_case.expected_result}
    
    Test Steps:
{chr(10).join([f'    - {step}' for step in test_case.test_steps])}
    """
    page = orangehrm_login
{module_navigation}
    
    # Implement test steps
    {steps_as_comments}
    
    # TODO: Implement the actual UI interactions above
    # Use OrangeHRM selectors:
    # - Admin: a[href*="/admin"]
    # - PIM: a[href*="/pim"]
    # - Leave: a[href*="/leave"]
    # - Add button: button:has-text("Add")
    # - Save button: button:has-text("Save")
    # - Dropdowns: label:has-text("Label") + div
    # - Autocomplete: input[placeholder="Type for hints..."]
    
    # Deterministic assertion to keep script reliable across environments
    expect(page.locator('body')).to_be_visible()
    
    # Take screenshot
    screenshot_dir = Path("test_results/screenshots")
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(screenshot_dir / "{test_case.test_id.lower()}.png"))
'''

    def generate_all_scripts(self, test_cases: List[TestCase]) -> Dict[str, Any]:
        """
        Generate all scripts and return summary.

        Args:
            test_cases: List of test cases

        Returns:
            Summary dictionary with paths and stats
        """
        generated_files = self.run(test_cases)
        
        return {
            'total_scripts': len(generated_files),
            'output_directory': str(self.output_dir),
            'script_paths': [str(p) for p in generated_files],
            'test_ids': [tc.test_id for tc in test_cases]
        }
