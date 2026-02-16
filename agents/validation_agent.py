"""Validation Agent for test case validation and coverage calculation."""

from typing import List, Set, Tuple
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
        total_requirements: int = 1
    ) -> TestSuite:
        """
        Validate test cases and calculate coverage.

        Args:
            test_cases: List of generated test cases
            total_requirements: Total number of requirements to cover

        Returns:
            TestSuite object with validated test cases and coverage metrics
        """
        logger.info(f"Validating {len(test_cases)} test cases")
        
        try:
            validated_cases = self._remove_duplicates(test_cases)
            self._validate_schema(validated_cases)
            coverage_data = self._calculate_coverage(validated_cases, total_requirements)
            
            test_suite = TestSuite(
                test_cases=validated_cases,
                coverage_percentage=coverage_data["coverage_percentage"],
                total_requirements=coverage_data["total_requirements"],
                covered_requirements=coverage_data["covered_requirements"]
            )
            
            logger.success(
                f"Validation complete: {len(validated_cases)} test cases, "
                f"{coverage_data['coverage_percentage']:.1f}% coverage"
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
        steps_str = "||".join(test_case.test_steps)
        return f"{test_case.test_type}::{steps_str}::{test_case.expected_result}"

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
                test_case.model_validate(test_case)
            except Exception as e:
                logger.error(f"Schema validation failed for {test_case.test_id}: {e}")
                raise ValueError(f"Invalid test case schema: {test_case.test_id}") from e

    def _calculate_coverage(
        self, 
        test_cases: List[TestCase], 
        total_requirements: int
    ) -> dict:
        """
        Calculate requirement coverage percentage.

        Args:
            test_cases: List of validated test cases
            total_requirements: Total number of requirements

        Returns:
            Dictionary with coverage metrics
        """
        covered_req_ids: Set[str] = {tc.requirement_id for tc in test_cases}
        covered_count = len(covered_req_ids)
        
        if total_requirements == 0:
            total_requirements = max(covered_count, 1)
        
        coverage_pct = (covered_count / total_requirements) * 100.0
        
        return {
            "coverage_percentage": min(coverage_pct, 100.0),
            "total_requirements": total_requirements,
            "covered_requirements": covered_count
        }
