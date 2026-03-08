"""Scenario Generator Agent for creating test scenarios."""

import json
import re
from typing import Dict, Any, List
from loguru import logger
from config import settings
from utils.openai_helper import create_openai_client


class ScenarioGenerator:
    """Agent responsible for generating test scenarios from requirements."""

    def __init__(self) -> None:
        """Initialize the scenario generator with OpenAI client."""
        self.client = create_openai_client(
            settings.openai_api_key,
            settings.openai_base_url
        )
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
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system", 
                        "content": "You are an expert test scenario designer. Create comprehensive test scenarios including positive, negative, and edge cases. Return valid JSON only."
                    },
                    {"role": "user", "content": prompt}
                ],
                temperature=0.4,
                max_tokens=3000
            )
            
            result = response.choices[0].message.content
            logger.debug(f"LLM raw response length: {len(result)} chars")
            
            return self._parse_scenarios(result, requirements)
            
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            return self._create_fallback_scenarios(requirements)

    def _build_scenario_prompt(self, requirements: Dict[str, Any]) -> str:
        """Build prompt for scenario generation."""
        func_reqs = requirements.get('functional_requirements', [])
        non_func_reqs = requirements.get('non_functional_requirements', [])
        edge_cases = requirements.get('edge_cases', [])
        
        # Build requirement list with IDs
        func_reqs_with_ids = '\n'.join([f"  REQ_{i+1:03d}: {req}" for i, req in enumerate(func_reqs)])
        non_func_with_ids = '\n'.join([f"  REQ_{len(func_reqs)+i+1:03d}: {req}" for i, req in enumerate(non_func_reqs)])
        edge_with_ids = '\n'.join([f"  REQ_{len(func_reqs)+len(non_func_reqs)+i+1:03d}: {req}" for i, req in enumerate(edge_cases)])
        
        return f"""Generate comprehensive test scenarios for the following requirements.

Requirement ID: {requirements.get('requirement_id', 'UNKNOWN')}
Title: {requirements.get('title', 'Untitled')}

Functional Requirements:
{func_reqs_with_ids or '  - None specified'}

Non-Functional Requirements:
{non_func_with_ids or '  - None specified'}

Edge Cases to Consider:
{edge_with_ids or '  - None specified'}

Create test scenarios that cover:
1. Happy path (positive scenarios)
2. Error handling (negative scenarios)
3. Edge cases and boundary conditions
4. Security scenarios (if applicable)
5. Performance scenarios (if applicable)

Return ONLY a valid JSON array (no markdown, no code blocks, no explanations) with this structure:

[
  {{
    "scenario_id": "SC_001",
    "scenario_name": "Clear descriptive scenario name",
    "description": "Detailed description of what this scenario tests",
    "test_type": "functional|integration|security|performance|negative|edge_case",
    "priority": "high|medium|low",
    "covered_requirements": ["REQ_001", "REQ_002"]
  }}
]

IMPORTANT: In covered_requirements, use the requirement IDs (REQ_001, REQ_002, etc.) NOT the requirement text.

Generate at least 5-10 scenarios covering different aspects. Return JSON array only:"""

    def _parse_scenarios(self, llm_output: str, requirements: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Parse LLM response and extract scenario list.

        Args:
            llm_output: Raw LLM response
            requirements: Original requirements (for fallback)

        Returns:
            List of scenario dictionaries
        """
        try:
            # Remove markdown code blocks if present
            cleaned = re.sub(r'```json\s*|\s*```', '', llm_output, flags=re.IGNORECASE)
            cleaned = re.sub(r'```\s*|\s*```', '', cleaned)
            cleaned = cleaned.strip()
            
            # Try to find JSON array
            json_match = re.search(r'\[.*\]', cleaned, re.DOTALL)
            
            if json_match:
                parsed = json.loads(json_match.group())
                
                if not isinstance(parsed, list):
                    logger.warning("LLM returned object instead of array, wrapping")
                    parsed = [parsed]
                
                # Validate and normalize each scenario
                scenarios = []
                func_reqs = requirements.get('functional_requirements', [])
                total_reqs = len(func_reqs) + len(requirements.get('non_functional_requirements', [])) + len(requirements.get('edge_cases', []))
                
                for idx, scenario in enumerate(parsed):
                    if isinstance(scenario, dict):
                        # Get covered requirements
                        covered_reqs = scenario.get('covered_requirements', [])
                        
                        # If no covered requirements or they're not in REQ_XXX format, assign based on index
                        if not covered_reqs:
                            if func_reqs:
                                req_idx = idx % len(func_reqs)
                                covered_reqs = [f"REQ_{req_idx+1:03d}"]
                            else:
                                covered_reqs = [f"REQ_{idx+1:03d}"]
                        else:
                            # Ensure all covered requirements are in REQ_XXX format
                            normalized_reqs = []
                            for req in covered_reqs:
                                if isinstance(req, str) and req.startswith('REQ_'):
                                    # Validate that the ID is within range
                                    try:
                                        req_num = int(req.split('_')[1])
                                        if req_num <= total_reqs:
                                            normalized_reqs.append(req)
                                    except:
                                        pass
                            
                            # If none were valid, use index-based
                            if not normalized_reqs:
                                if func_reqs:
                                    req_idx = idx % len(func_reqs)
                                    normalized_reqs = [f"REQ_{req_idx+1:03d}"]
                                else:
                                    normalized_reqs = [f"REQ_{min(idx+1, total_reqs):03d}"]
                            
                            covered_reqs = normalized_reqs
                        
                        normalized = {
                            "scenario_id": scenario.get("scenario_id", f"SC_{idx+1:03d}"),
                            "scenario_name": scenario.get("scenario_name", f"Scenario {idx+1}"),
                            "description": scenario.get("description", "No description provided"),
                            "test_type": scenario.get("test_type", "functional").lower(),
                            "priority": scenario.get("priority", "medium").lower(),
                            "covered_requirements": covered_reqs
                        }
                        scenarios.append(normalized)
                
                if scenarios:
                    logger.info(f"Successfully parsed {len(scenarios)} scenarios")
                    return scenarios
                else:
                    logger.warning("No valid scenarios found in LLM response")
                    return self._create_fallback_scenarios(requirements)
            else:
                logger.warning("No JSON array found in LLM response")
                return self._create_fallback_scenarios(requirements)
                
        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing failed: {e}")
            return self._create_fallback_scenarios(requirements)
        except Exception as e:
            logger.error(f"Unexpected error parsing scenarios: {e}")
            return self._create_fallback_scenarios(requirements)

    def _create_fallback_scenarios(self, requirements: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Create fallback scenarios when LLM parsing fails.

        Args:
            requirements: Parsed requirements

        Returns:
            List of basic scenario dictionaries
        """
        logger.warning("Using fallback scenario generation")
        
        scenarios = []
        func_reqs = requirements.get('functional_requirements', [])
        non_func_reqs = requirements.get('non_functional_requirements', [])
        edge_cases = requirements.get('edge_cases', [])
        
        # Calculate total requirements to ensure we don't exceed
        total_reqs = len(func_reqs) + len(non_func_reqs) + len(edge_cases)
        
        # Create scenarios from functional requirements
        for idx, req in enumerate(func_reqs[:10]):  # Max 10
            req_id = f"REQ_{idx+1:03d}"
            scenarios.append({
                "scenario_id": f"SC_{len(scenarios)+1:03d}",
                "scenario_name": f"Test {req[:50]}",
                "description": f"Verify that {req}",
                "test_type": "functional",
                "priority": "high",
                "covered_requirements": [req_id]
            })
        
        # Create negative scenario - use existing functional requirement IDs only
        if len(func_reqs) >= 2:
            scenarios.append({
                "scenario_id": f"SC_{len(scenarios)+1:03d}",
                "scenario_name": "Negative Testing - Invalid Input",
                "description": "Test system behavior with invalid inputs",
                "test_type": "negative",
                "priority": "high",
                "covered_requirements": ["REQ_001", "REQ_002"]
            })
        elif len(func_reqs) == 1:
            scenarios.append({
                "scenario_id": f"SC_{len(scenarios)+1:03d}",
                "scenario_name": "Negative Testing - Invalid Input",
                "description": "Test system behavior with invalid inputs",
                "test_type": "negative",
                "priority": "high",
                "covered_requirements": ["REQ_001"]
            })
        
        # Create edge case scenarios - map to actual edge case requirement IDs
        for idx, edge_case in enumerate(edge_cases[:3]):
            # Edge cases come after functional and non-functional requirements
            req_id = f"REQ_{len(func_reqs) + len(non_func_reqs) + idx + 1:03d}"
            if len(func_reqs) + len(non_func_reqs) + idx + 1 <= total_reqs:
                scenarios.append({
                    "scenario_id": f"SC_{len(scenarios)+1:03d}",
                    "scenario_name": f"Edge Case - {edge_case[:50]}",
                    "description": f"Test edge case: {edge_case}",
                    "test_type": "edge_case",
                    "priority": "medium",
                    "covered_requirements": [req_id]
                })
        
        # Create performance scenario - map to first non-functional requirement
        if non_func_reqs:
            req_id = f"REQ_{len(func_reqs) + 1:03d}"
            if len(func_reqs) + 1 <= total_reqs:
                scenarios.append({
                    "scenario_id": f"SC_{len(scenarios)+1:03d}",
                    "scenario_name": "Performance Testing",
                    "description": f"Verify performance requirements: {non_func_reqs[0][:100]}",
                    "test_type": "performance",
                    "priority": "medium",
                    "covered_requirements": [req_id]
                })
        
        # Ensure at least one scenario
        if not scenarios:
            scenarios.append({
                "scenario_id": "SC_001",
                "scenario_name": "Basic Functionality Test",
                "description": "Test basic functionality of the system",
                "test_type": "functional",
                "priority": "high",
                "covered_requirements": ["REQ_001"]
            })
        
        logger.info(f"Created {len(scenarios)} fallback scenarios covering requirements REQ_001 to REQ_{total_reqs:03d}")
        return scenarios