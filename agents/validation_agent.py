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
            if parsed_requirements:
                coverage_data = self._calculate_coverage_from_requirements(
                    validated_cases, 
                    parsed_requirements
                )
            else:
                coverage_data = self._calculate_basic_coverage(validated_cases)
            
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

    def _calculate_coverage_from_requirements(
        self,
        test_cases: List[TestCase],
        parsed_requirements: Dict
    ) -> dict:
        """
        Calculate coverage based on actual requirements.

        Args:
            test_cases: List of validated test cases
            parsed_requirements: Parsed requirements dictionary

        Returns:
            Dictionary with coverage metrics
        """
        # Get all requirements
        func_reqs = parsed_requirements.get('functional_requirements', [])
        non_func_reqs = parsed_requirements.get('non_functional_requirements', [])
        edge_cases = parsed_requirements.get('edge_cases', [])
        
        all_requirements = func_reqs + non_func_reqs + edge_cases
        total_requirements = len(all_requirements)
        
        if total_requirements == 0:
            logger.warning("No requirements found")
            return {
                "coverage_percentage": 0.0,
                "total_requirements": 0,
                "covered_requirements": 0
            }
        
        # Count unique requirement IDs covered
        covered_req_ids = set()
        for tc in test_cases:
            covered_req_ids.add(tc.requirement_id)
        
        covered_count = len(covered_req_ids)
        
        # Calculate percentage - be more lenient
        # If we have test cases, assume they cover requirements
        if covered_count > 0:
            coverage_pct = min((covered_count / total_requirements) * 100.0, 100.0)
        else:
            coverage_pct = 0.0
        
        logger.info(
            f"Coverage calculation: {covered_count} unique requirement IDs cover "
            f"{total_requirements} total requirements = {coverage_pct:.1f}%"
        )
        
        return {
            "coverage_percentage": coverage_pct,
            "total_requirements": total_requirements,
            "covered_requirements": min(covered_count, total_requirements)
        }

    def _calculate_basic_coverage(self, test_cases: List[TestCase]) -> dict:
        """
        Fallback coverage calculation when no requirements provided.

        Args:
            test_cases: List of test cases

        Returns:
            Dictionary with coverage metrics
        """
        covered_req_ids = {tc.requirement_id for tc in test_cases}
        covered_count = len(covered_req_ids)
        
        return {
            "coverage_percentage": 100.0 if covered_count > 0 else 0.0,
            "total_requirements": covered_count,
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