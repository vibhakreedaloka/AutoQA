"""Test Case Generator Agent for creating detailed test cases."""

import json
import re
from typing import List, Dict, Any
from loguru import logger
from config import settings
from models.test_case_schema import TestCase
from utils.openai_helper import create_openai_client


class TestCaseGenerator:
    """Agent responsible for generating detailed test cases from scenarios."""

    def __init__(self) -> None:
        """Initialize the test case generator with OpenAI client."""
        self.client = create_openai_client(
            settings.openai_api_key,
            settings.openai_base_url
        )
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
            try:
                prompt = self._build_test_case_prompt(scenario)
                
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {
                            "role": "system", 
                            "content": "You are an expert test case writer. Create detailed, actionable test cases with clear steps. Return valid JSON only."
                        },
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    max_tokens=1500
                )
                
                result = response.choices[0].message.content
                test_case = self._parse_test_case(result, scenario, idx)
                test_cases.append(test_case)
                
            except Exception as e:
                logger.warning(f"Failed to generate test case for scenario {idx}: {e}")
                # Create fallback test case
                test_case = self._create_fallback_test_case(scenario, idx)
                test_cases.append(test_case)
        
        return test_cases

    def _build_test_case_prompt(self, scenario: Dict[str, Any]) -> str:
        """Build prompt for test case generation."""
        covered_reqs = scenario.get('covered_requirements', [])
        covered_reqs_text = '\n'.join([f"  - {req}" for req in covered_reqs])
        
        return f"""Create a detailed test case for the following scenario.

Scenario ID: {scenario.get('scenario_id', 'UNKNOWN')}
Scenario Name: {scenario.get('scenario_name', 'Unnamed')}
Description: {scenario.get('description', 'No description')}
Test Type: {scenario.get('test_type', 'functional')}
Priority: {scenario.get('priority', 'medium')}

Covered Requirements:
{covered_reqs_text or '  - None specified'}

Return ONLY a valid JSON object (no markdown, no code blocks, no explanations) with this structure:

{{
  "preconditions": "Clear list of preconditions that must be met before executing test",
  "test_steps": [
    "Step 1: Clear, actionable first step",
    "Step 2: Clear, actionable second step",
    "Step 3: Clear, actionable third step"
  ],
  "expected_result": "Specific, measurable expected outcome",
  "acceptance_criteria": "Clear criteria for test to pass"
}}

Requirements:
- Preconditions should be specific and testable
- Test steps should be clear, numbered, and actionable
- Each step should have a single action
- Expected result should be specific and measurable
- Include at least 3-8 test steps
- For negative tests, include the invalid input and expected error
- For edge cases, include the boundary condition being tested

Return JSON only:"""

    def _parse_test_case(
        self, 
        llm_output: str, 
        scenario: Dict[str, Any], 
        index: int
    ) -> TestCase:
        """
        Parse LLM response and create TestCase object.

        Args:
            llm_output: Raw LLM response
            scenario: Scenario dictionary
            index: Test case index

        Returns:
            TestCase model instance
        """
        try:
            # Remove markdown code blocks if present
            cleaned = re.sub(r'```json\s*|\s*```', '', llm_output, flags=re.IGNORECASE)
            cleaned = re.sub(r'```\s*|\s*```', '', cleaned)
            cleaned = cleaned.strip()
            
            # Try to find JSON object
            json_match = re.search(r'\{.*\}', cleaned, re.DOTALL)
            
            if json_match:
                parsed = json.loads(json_match.group())
                
                # FIXED: Extract requirement ID from covered requirements
                covered_reqs = scenario.get('covered_requirements', [])
                
                # Default: use index-based mapping if no valid IDs found
                req_id = f'REQ_{index+1:03d}'
                
                # Try to find valid REQ_XXX IDs in covered requirements.
                # If multiple exist, distribute by index to avoid collapsing to REQ_001.
                if covered_reqs and len(covered_reqs) > 0:
                    valid_req_ids = [
                        req for req in covered_reqs
                        if isinstance(req, str) and re.match(r'^REQ_\d{3}$', req)
                    ]
                    if valid_req_ids:
                        req_id = valid_req_ids[index % len(valid_req_ids)]
                
                logger.debug(f"Test case {index+1} mapped to requirement {req_id}")
                
                # Normalize test steps
                test_steps = parsed.get('test_steps', [])
                if isinstance(test_steps, str):
                    # Split by newlines or numbers
                    test_steps = [
                        step.strip() 
                        for step in re.split(r'\n|(?:\d+[\.\)])', test_steps) 
                        if step.strip()
                    ]
                
                # Ensure we have valid test steps
                if not test_steps or len(test_steps) < 2:
                    logger.warning(f"Insufficient test steps for scenario {index}, using fallback")
                    return self._create_fallback_test_case(scenario, index)
                
                test_case = TestCase(
                    test_id=f"TC_{index + 1:03d}",
                    requirement_id=req_id,
                    test_type=scenario.get('test_type', 'functional'),
                    priority=scenario.get('priority', 'medium'),
                    preconditions=parsed.get('preconditions', 'System is accessible and configured'),
                    test_steps=test_steps,
                    expected_result=parsed.get('expected_result', 'Test completes successfully'),
                    acceptance_criteria=parsed.get('acceptance_criteria', 'All steps execute without errors'),
                    coverage_reference=scenario.get('scenario_id', f'SC_{index+1:03d}')
                )
                
                logger.debug(f"Successfully parsed test case {test_case.test_id} for requirement {req_id}")
                return test_case
            else:
                logger.warning(f"No JSON found in LLM response for scenario {index}")
                return self._create_fallback_test_case(scenario, index)
                
        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing failed for scenario {index}: {e}")
            return self._create_fallback_test_case(scenario, index)
        except Exception as e:
            logger.error(f"Unexpected error parsing test case {index}: {e}")
            return self._create_fallback_test_case(scenario, index)

    def _create_fallback_test_case(
        self, 
        scenario: Dict[str, Any], 
        index: int
    ) -> TestCase:
        """
        Create fallback test case when LLM parsing fails.

        Args:
            scenario: Scenario dictionary
            index: Test case index

        Returns:
            TestCase model instance
        """
        logger.warning(f"Creating fallback test case for scenario {index}")
        
        scenario_name = scenario.get('scenario_name', 'Unnamed Scenario')
        scenario_desc = scenario.get('description', 'No description')
        test_type = scenario.get('test_type', 'functional')
        
        # FIXED: Extract requirement ID from covered requirements
        covered_reqs = scenario.get('covered_requirements', [])
        req_id = f'REQ_{index+1:03d}'
        
        # Try to find valid REQ_XXX IDs in covered requirements.
        # If multiple exist, distribute by index to avoid collapsing to REQ_001.
        if covered_reqs and len(covered_reqs) > 0:
            valid_req_ids = [
                req for req in covered_reqs
                if isinstance(req, str) and re.match(r'^REQ_\d{3}$', req)
            ]
            if valid_req_ids:
                req_id = valid_req_ids[index % len(valid_req_ids)]
        
        # Generate steps based on test type
        if test_type == 'negative':
            test_steps = [
                f"Navigate to the feature under test",
                f"Attempt to perform action: {scenario_name}",
                f"Provide invalid or malformed input",
                f"Verify system handles error gracefully",
                f"Confirm appropriate error message is displayed"
            ]
            expected = "System rejects invalid input with clear error message"
        elif test_type == 'edge_case':
            test_steps = [
                f"Set up test environment for edge case",
                f"Execute scenario: {scenario_name}",
                f"Test boundary condition: {scenario_desc[:100]}",
                f"Verify system handles edge case correctly",
                f"Confirm no unexpected behavior or crashes"
            ]
            expected = "System handles edge case correctly without errors"
        elif test_type == 'performance':
            test_steps = [
                f"Prepare performance test environment",
                f"Execute operation: {scenario_name}",
                f"Measure response time and resource usage",
                f"Verify performance meets requirements",
                f"Log performance metrics"
            ]
            expected = "Operation completes within acceptable performance thresholds"
        else:  # functional
            test_steps = [
                f"Open application and navigate to relevant section",
                f"Execute test scenario: {scenario_name}",
                f"Perform required actions as described",
                f"Verify functionality works as expected",
                f"Confirm results match acceptance criteria"
            ]
            expected = "Functionality works correctly and meets requirements"
        
        return TestCase(
            test_id=f"TC_{index + 1:03d}",
            requirement_id=req_id,
            test_type=test_type,
            priority=scenario.get('priority', 'medium'),
            preconditions=f"System is configured and accessible for testing {scenario_name}",
            test_steps=test_steps,
            expected_result=expected,
            acceptance_criteria=f"Test passes if: {scenario_desc[:150]}",
            coverage_reference=scenario.get('scenario_id', f'SC_{index+1:03d}')
        )
