"""Coverage and traceability data models."""

from pydantic import BaseModel, Field
from typing import List, Dict, Optional


class RequirementCoverage(BaseModel):
    """Coverage information for a single requirement."""
    
    requirement_id: str = Field(..., description="Requirement identifier")
    requirement_title: str = Field(..., description="Requirement title")
    mapped_test_cases: List[str] = Field(default_factory=list, description="List of test case IDs")
    coverage_percentage: float = Field(ge=0.0, le=100.0, description="Coverage percentage")
    status: str = Field(..., description="Coverage status: full, partial, none")
    gaps: List[str] = Field(default_factory=list, description="Identified coverage gaps")
    test_count: int = Field(default=0, description="Number of mapped tests")


class CoverageMatrix(BaseModel):
    """Complete coverage matrix with metrics."""
    
    total_requirements: int
    covered_requirements: int
    partially_covered: int
    uncovered_requirements: int
    overall_coverage: float = Field(ge=0.0, le=100.0)
    requirement_coverage_list: List[RequirementCoverage]
    untested_requirements: List[str] = Field(default_factory=list)
    over_tested_requirements: List[str] = Field(default_factory=list)
    
    # Risk-based metrics
    high_risk_covered: int = 0
    high_risk_total: int = 0
    high_risk_coverage_pct: float = 0.0


class TraceabilityMapping(BaseModel):
    """Bi-directional traceability mapping."""
    
    test_case_id: str
    test_case_name: str
    mapped_requirements: List[str]
    test_type: str
    priority: str
    risk_level: str
    execution_status: str = "not_executed"
    execution_time: Optional[float] = None
    pass_fail: Optional[str] = None


class TraceabilityMatrix(BaseModel):
    """Complete traceability matrix."""
    
    mappings: List[TraceabilityMapping]
    requirements_to_tests: Dict[str, List[str]] = Field(default_factory=dict)
    tests_to_requirements: Dict[str, List[str]] = Field(default_factory=dict)
    orphaned_tests: List[str] = Field(default_factory=list)
    orphaned_requirements: List[str] = Field(default_factory=list)