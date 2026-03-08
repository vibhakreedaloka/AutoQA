"""Coverage Matrix Generator for requirement traceability."""

from typing import List, Dict, Set
from loguru import logger
from models.test_case_schema import TestCase
from models.coverage_schema import (
    RequirementCoverage, CoverageMatrix, 
    TraceabilityMapping, TraceabilityMatrix
)
from models.requirement_schema import RequirementAnalysis


class CoverageMatrixGenerator:
    """Generate coverage matrix and traceability mappings."""

    def __init__(self) -> None:
        """Initialize the coverage matrix generator."""
        logger.info("CoverageMatrixGenerator initialized")

    def generate_coverage_matrix(
        self,
        test_cases: List[TestCase],
        requirement_analyses: List[RequirementAnalysis]
    ) -> CoverageMatrix:
        """
        Generate comprehensive coverage matrix.

        Args:
            test_cases: List of test cases
            requirement_analyses: List of requirement analyses

        Returns:
            CoverageMatrix object
        """
        logger.info("Generating coverage matrix")
        
        # Build requirement ID map
        req_map = {
            analysis.requirement.requirement_id: analysis.requirement.title
            for analysis in requirement_analyses
        }
        
        # Build test to requirement mapping
        test_req_map: Dict[str, List[str]] = {}
        for test_case in test_cases:
            req_id = test_case.requirement_id
            if req_id not in test_req_map:
                test_req_map[req_id] = []
            test_req_map[req_id].append(test_case.test_id)
        
        logger.debug(f"Test case requirement IDs: {set(tc.requirement_id for tc in test_cases)}")
        logger.debug(f"Requirement analysis IDs: {set(a.requirement.requirement_id for a in requirement_analyses)}")
        
        # Generate coverage for each requirement
        coverage_list = []
        full_covered_count = 0
        covered_or_partial_count = 0
        partially_covered = 0
        uncovered_count = 0
        
        for analysis in requirement_analyses:
            req_id = analysis.requirement.requirement_id
            mapped_tests = test_req_map.get(req_id, [])
            test_count = len(mapped_tests)
            
            # Determine coverage status
            if test_count == 0:
                status = "none"
                coverage_pct = 0.0
                uncovered_count += 1
            elif test_count >= analysis.recommended_test_count:
                status = "full"
                coverage_pct = 100.0
                full_covered_count += 1
                covered_or_partial_count += 1
            else:
                # Has some tests but less than recommended
                status = "partial"
                coverage_pct = (test_count / analysis.recommended_test_count) * 100.0
                partially_covered += 1
                covered_or_partial_count += 1
            
            coverage = RequirementCoverage(
                requirement_id=req_id,
                requirement_title=analysis.requirement.title,
                mapped_test_cases=mapped_tests,
                coverage_percentage=coverage_pct,
                status=status,
                test_count=test_count,
                gaps=self._identify_gaps(analysis, test_cases, mapped_tests)
            )
            coverage_list.append(coverage)
        
        # Calculate overall metrics
        total_reqs = len(requirement_analyses)
        overall_coverage = (
            (covered_or_partial_count / total_reqs * 100.0) if total_reqs > 0 else 0.0
        )
        
        # Identify untested and over-tested requirements
        untested = [
            cov.requirement_id 
            for cov in coverage_list 
            if cov.status == "none"
        ]
        
        over_tested = [
            cov.requirement_id 
            for cov in coverage_list 
            if cov.test_count > (
                next(
                    (a.recommended_test_count * 2 
                    for a in requirement_analyses 
                    if a.requirement.requirement_id == cov.requirement_id), 
                    10
                )
            )
        ]
        
        # Calculate risk-based coverage
        high_risk_analyses = [
            a for a in requirement_analyses 
            if a.requirement.risk_level == "high"
        ]
        high_risk_total = len(high_risk_analyses)
        high_risk_covered = sum(
            1 for a in high_risk_analyses 
            if any(
                cov.requirement_id == a.requirement.requirement_id and 
                cov.status in ["full", "partial"]
                for cov in coverage_list
            )
        )
        high_risk_coverage_pct = (
            (high_risk_covered / high_risk_total * 100.0) 
            if high_risk_total > 0 else 0.0
        )
        
        matrix = CoverageMatrix(
            total_requirements=total_reqs,
            covered_requirements=full_covered_count,
            partially_covered=partially_covered,
            uncovered_requirements=uncovered_count,
            overall_coverage=overall_coverage,
            requirement_coverage_list=coverage_list,
            untested_requirements=untested,
            over_tested_requirements=over_tested,
            high_risk_covered=high_risk_covered,
            high_risk_total=high_risk_total,
            high_risk_coverage_pct=high_risk_coverage_pct
        )
        
        logger.success(
            f"Coverage matrix generated: {overall_coverage:.1f}% overall "
            f"({covered_or_partial_count}/{total_reqs} requirements covered or partial, "
            f"{full_covered_count} full, {partially_covered} partial), "
            f"{high_risk_coverage_pct:.1f}% high-risk coverage"
        )
        
        logger.info(f"Covered IDs: {[c.requirement_id for c in coverage_list if c.status in ['full', 'partial']]}")
        logger.info(f"Uncovered IDs: {untested}")
        
        return matrix

    def generate_traceability_matrix(
        self,
        test_cases: List[TestCase],
        requirement_analyses: List[RequirementAnalysis]
    ) -> TraceabilityMatrix:
        """
        Generate bi-directional traceability matrix.

        Args:
            test_cases: List of test cases
            requirement_analyses: List of requirement analyses

        Returns:
            TraceabilityMatrix object
        """
        logger.info("Generating traceability matrix")
        
        mappings = []
        requirements_to_tests: Dict[str, List[str]] = {}
        tests_to_requirements: Dict[str, List[str]] = {}
        
        # Build requirement risk/priority map
        req_info_map = {
            analysis.requirement.requirement_id: {
                'risk': analysis.requirement.risk_level,
                'priority': analysis.requirement.priority
            }
            for analysis in requirement_analyses
        }
        
        for test_case in test_cases:
            req_id = test_case.requirement_id
            req_info = req_info_map.get(req_id, {'risk': 'medium', 'priority': 'p2'})
            
            mapping = TraceabilityMapping(
                test_case_id=test_case.test_id,
                test_case_name=f"{test_case.test_type}: {test_case.test_steps[0][:50] if test_case.test_steps else 'N/A'}",
                mapped_requirements=[req_id],
                test_type=test_case.test_type,
                priority=test_case.priority,
                risk_level=req_info['risk']
            )
            mappings.append(mapping)
            
            # Build bi-directional maps
            if req_id not in requirements_to_tests:
                requirements_to_tests[req_id] = []
            requirements_to_tests[req_id].append(test_case.test_id)
            
            tests_to_requirements[test_case.test_id] = [req_id]
        
        # Identify orphaned items
        all_req_ids = {a.requirement.requirement_id for a in requirement_analyses}
        covered_req_ids = set(requirements_to_tests.keys())
        orphaned_requirements = list(all_req_ids - covered_req_ids)
        
        matrix = TraceabilityMatrix(
            mappings=mappings,
            requirements_to_tests=requirements_to_tests,
            tests_to_requirements=tests_to_requirements,
            orphaned_requirements=orphaned_requirements,
            orphaned_tests=[]  # All tests should map to requirements
        )
        
        logger.success(f"Traceability matrix generated with {len(mappings)} mappings")
        
        return matrix

    def _identify_gaps(
        self,
        analysis: RequirementAnalysis,
        test_cases: List[TestCase],
        mapped_tests: List[str]
    ) -> List[str]:
        """Identify testing gaps for a requirement."""
        gaps = []
        
        # Check if recommended test count not met
        if len(mapped_tests) < analysis.recommended_test_count:
            gaps.append(
                f"Missing {analysis.recommended_test_count - len(mapped_tests)} test(s)"
            )
        
        # Check for missing test types
        mapped_test_cases = [tc for tc in test_cases if tc.test_id in mapped_tests]
        test_types = {tc.test_type for tc in mapped_test_cases}
        
        if 'negative' not in test_types and analysis.requirement.risk_level == "high":
            gaps.append("Missing negative test cases for high-risk requirement")
        
        if 'edge_case' not in test_types:
            gaps.append("Missing edge case tests")
        
        return gaps
