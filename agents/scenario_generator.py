"""Scenario Generator Agent for creating test scenarios."""

from typing import Dict, Any, List
from openai import OpenAI
from loguru import logger
from config import settings


class ScenarioGenerator:
    """Agent responsible for generating test scenarios from requirements."""

    def __init__(self) -> None:
        """Initialize the scenario generator with OpenAI client."""
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.model_name
        logger.info("ScenarioGenerator initialized")

    def run(self, parsed_requirements: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Generate test scenarios from parsed requirements.

        Args:
            parsed_requirements: Structured requirement data from RequirementParser

        Returns:
            List of test scenarios with:
                - scenario_id
                - scenario_name
                - description
                - test_type
                - priority
                - covered_requirements
        """
        logger.info("Generating test scenarios")
        
        try:
            scenarios = self._generate_scenarios(parsed_requirements)
            logger.success(f"Generated {len(scenarios)} test scenarios")
            return scenarios
        except Exception as e:
            logger.error(f"Error generating scenarios: {e}")
            raise

    def _generate_scenarios(self, requirements: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Generate scenarios using LLM based on requirements.

        Args:
            requirements: Parsed requirement data

        Returns:
            List of scenario dictionaries
        """
        prompt = self._build_scenario_prompt(requirements)
        
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "You are an expert test scenario designer."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.5
        )
        
        result = response.choices[0].message.content
        return self._structure_scenarios(result)

    def _build_scenario_prompt(self, requirements: Dict[str, Any]) -> str:
        """Build prompt for scenario generation."""
        return f"""
        Generate comprehensive test scenarios for the following requirements:
        
        Functional Requirements: {requirements.get('functional_requirements', [])}
        Non-Functional Requirements: {requirements.get('non_functional_requirements', [])}
        
        Include positive, negative, and edge case scenarios.
        Return structured JSON format.
        """

    def _structure_scenarios(self, llm_output: str) -> List[Dict[str, Any]]:
        """Structure LLM output into scenario list."""
        return [
            {
                "scenario_id": "SC_001",
                "scenario_name": "Sample Scenario",
                "description": "Description here",
                "test_type": "functional",
                "priority": "high",
                "covered_requirements": []
            }
        ]
