"""Validation Agent for test case validation and coverage calculation."""

from typing import List, Set, Tuple, Dict
from loguru import logger
from models.test_case_schema import TestCase, TestSuite


class ValidationAgent:
    """Agent responsible for validating test cases and calculating coverage."""

    def __init__(self) -> None:
        """Initialize the validation agent."""
        logger.info("ValidationAgent initialized")

    def run(
        self, 
        test_cases: List[TestCase],
        parsed_requirements: Dict = None
    ) -> TestSuite:
        """
        Validate test cases and calculate coverage.

        Args:
            test_cases: List of generated test cases
            parsed_requirements: Original parsed requirements for accurate coverage

        Returns:
            TestSuite object with validated test cases and coverage metrics
        """
        logger.info(f"Validating {len(test_cases)} test cases")
        
        try:
            # Remove duplicates
            validated_cases = self._remove_duplicates(test_cases)
            
            # Validate schema
            self._validate_schema(validated_cases)
            
            # Calculate accurate coverage
            coverage_data = self._calculate_coverage(validated_cases, parsed_requirements)
            
            test_suite = TestSuite(
                test_cases=validated_cases,
                coverage_percentage=coverage_data["coverage_percentage"],
                total_requirements=coverage_data["total_requirements"],
                covered_requirements=coverage_data["covered_requirements"]
            )
            
            logger.success(
                f"Validation complete: {len(validated_cases)} test cases, "
                f"{coverage_data['coverage_percentage']:.1f}% coverage "
                f"({coverage_data['covered_requirements']}/{coverage_data['total_requirements']} requirements)"
            )
            return test_suite
            
        except Exception as e:
            logger.error(f"Validation error: {e}")
            raise

    def _remove_duplicates(self, test_cases: List[TestCase]) -> List[TestCase]:
        """
        Remove duplicate test cases based on test steps and expected results.

        Args:
            test_cases: List of test cases to deduplicate

        Returns:
            List of unique test cases
        """
        seen_signatures: Set[str] = set()
        unique_cases: List[TestCase] = []
        
        for test_case in test_cases:
            signature = self._create_test_signature(test_case)
            
            if signature not in seen_signatures:
                seen_signatures.add(signature)
                unique_cases.append(test_case)
            else:
                logger.debug(f"Duplicate test case removed: {test_case.test_id}")
        
        removed_count = len(test_cases) - len(unique_cases)
        if removed_count > 0:
            logger.info(f"Removed {removed_count} duplicate test cases")
        
        return unique_cases

    def _create_test_signature(self, test_case: TestCase) -> str:
        """
        Create unique signature for test case comparison.

        Args:
            test_case: TestCase to create signature for

        Returns:
            String signature for comparison
        """
        # Normalize steps for comparison
        normalized_steps = [step.lower().strip() for step in test_case.test_steps]
        steps_str = "||".join(normalized_steps)
        
        # Include test type and expected result
        normalized_result = test_case.expected_result.lower().strip()
        
        return f"{test_case.test_type}::{steps_str}::{normalized_result}"

    def _validate_schema(self, test_cases: List[TestCase]) -> None:
        """
        Validate test cases against Pydantic schema.

        Args:
            test_cases: List of test cases to validate

        Raises:
            ValueError: If any test case fails validation
        """
        for test_case in test_cases:
            try:
                # Pydantic v2 validation
                test_case.model_validate(test_case)
                
                # Additional business logic validation
                if not test_case.test_steps or len(test_case.test_steps) < 1:
                    raise ValueError(f"Test case {test_case.test_id} has no test steps")
                
                if len(test_case.expected_result) < 10:
                    logger.warning(
                        f"Test case {test_case.test_id} has very short expected result"
                    )
                
            except Exception as e:
                logger.error(f"Schema validation failed for {test_case.test_id}: {e}")
                raise ValueError(f"Invalid test case schema: {test_case.test_id}") from e

    def _calculate_coverage(
        self, 
        test_cases: List[TestCase],
        parsed_requirements: Dict = None
    ) -> dict:
        """
        Calculate requirement coverage percentage with improved accuracy.

        Args:
            test_cases: List of validated test cases
            parsed_requirements: Original parsed requirements dictionary

        Returns:
            Dictionary with coverage metrics
        """
        if not parsed_requirements:
            # Fallback: use unique requirement IDs
            covered_req_ids: Set[str] = {tc.requirement_id for tc in test_cases}
            covered_count = len(covered_req_ids)
            total_requirements = max(covered_count, 1)
            
            logger.warning("No parsed requirements provided, using fallback coverage calculation")
        else:
            # Calculate based on actual requirements
            func_reqs = parsed_requirements.get('functional_requirements', [])
            non_func_reqs = parsed_requirements.get('non_functional_requirements', [])
            edge_cases = parsed_requirements.get('edge_cases', [])
            
            # Total unique requirements
            all_requirements = set(func_reqs + non_func_reqs + edge_cases)
            total_requirements = len(all_requirements)
            
            if total_requirements == 0:
                total_requirements = 1
                logger.warning("No requirements found in parsed data")
            
            # Find which requirements are covered
            covered_requirements = set()
            
            for test_case in test_cases:
                # Check test steps and expected results for requirement mentions
                test_content = ' '.join(test_case.test_steps).lower()
                test_content += ' ' + test_case.expected_result.lower()
                test_content += ' ' + test_case.acceptance_criteria.lower()
                
                for req in all_requirements:
                    req_lower = req.lower()
                    # Check if requirement is mentioned or implicitly covered
                    if (req_lower in test_content or 
                        self._fuzzy_match(req_lower, test_content)):
                        covered_requirements.add(req)
            
            covered_count = len(covered_requirements)
            
            logger.info(
                f"Coverage details: {covered_count} out of {total_requirements} requirements covered"
            )
            logger.debug(f"Covered: {covered_requirements}")
            logger.debug(f"Not covered: {all_requirements - covered_requirements}")
        
        coverage_pct = (covered_count / total_requirements) * 100.0
        
        return {
            "coverage_percentage": min(coverage_pct, 100.0),
            "total_requirements": total_requirements,
            "covered_requirements": covered_count
        }

    def _fuzzy_match(self, requirement: str, test_content: str) -> bool:
        """
        Fuzzy match requirement to test content.

        Args:
            requirement: Requirement text
            test_content: Test case content

        Returns:
            True if requirement is likely covered
        """
        # Extract key words from requirement (more than 4 chars)
        req_words = [
            word for word in requirement.split() 
            if len(word) > 4 and word.isalnum()
        ]
        
        if not req_words:
            return False
        
        # Check if at least 60% of key words are in test content
        matches = sum(1 for word in req_words if word in test_content)
        match_ratio = matches / len(req_words)
        
        return match_ratio >= 0.6