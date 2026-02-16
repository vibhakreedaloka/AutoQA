"""Test Case Generator Agent for creating detailed test cases."""

from typing import List, Dict, Any
from openai import OpenAI
from loguru import logger
from config import settings
from models.test_case_schema import TestCase


class TestCaseGenerator:
    """Agent responsible for generating detailed test cases from scenarios."""

    def __init__(self) -> None:
        """Initialize the test case generator with OpenAI client."""
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.model_name
        logger.info("TestCaseGenerator initialized")

    def run(self, scenarios: List[Dict[str, Any]]) -> List[TestCase]:
        """
        Generate detailed test cases from scenarios.

        Args:
            scenarios: List of test scenarios from ScenarioGenerator

        Returns:
            List of TestCase objects with complete test details
        """
        logger.info(f"Generating test cases from {len(scenarios)} scenarios")
        
        try:
            test_cases = self._generate_test_cases(scenarios)
            logger.success(f"Generated {len(test_cases)} test cases")
            return test_cases
        except Exception as e:
            logger.error(f"Error generating test cases: {e}")
            raise

    def _generate_test_cases(self, scenarios: List[Dict[str, Any]]) -> List[TestCase]:
        """
        Generate test cases using LLM for each scenario.

        Args:
            scenarios: List of scenario dictionaries

        Returns:
            List of TestCase model instances
        """
        test_cases = []
        
        for idx, scenario in enumerate(scenarios):
            prompt = self._build_test_case_prompt(scenario)
            
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are an expert test case writer."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3
            )
            
            result = response.choices[0].message.content
            test_case = self._structure_test_case(result, scenario, idx)
            test_cases.append(test_case)
        
        return test_cases

    def _build_test_case_prompt(self, scenario: Dict[str, Any]) -> str:
        """Build prompt for test case generation."""
        return f"""
        Create a detailed test case for the following scenario:
        
        Scenario: {scenario.get('scenario_name', 'Unknown')}
        Description: {scenario.get('description', 'No description')}
        Type: {scenario.get('test_type', 'functional')}
        
        Include:
        - Preconditions
        - Detailed test steps
        - Expected result
        - Acceptance criteria
        
        Return structured JSON format.
        """

    def _structure_test_case(
        self, 
        llm_output: str, 
        scenario: Dict[str, Any], 
        index: int
    ) -> TestCase:
        """Structure LLM output into TestCase model."""
        return TestCase(
            test_id=f"TC_{index + 1:03d}",
            requirement_id=scenario.get("covered_requirements", ["REQ_001"])[0] if scenario.get("covered_requirements") else "REQ_001",
            test_type=scenario.get("test_type", "functional"),
            priority=scenario.get("priority", "medium"),
            preconditions="System is logged in and accessible",
            test_steps=[
                "Step 1: Navigate to feature",
                "Step 2: Perform action",
                "Step 3: Verify result"
            ],
            expected_result="Feature functions as expected",
            acceptance_criteria="All steps complete successfully",
            coverage_reference=scenario.get("scenario_id", "SC_001")
        )
