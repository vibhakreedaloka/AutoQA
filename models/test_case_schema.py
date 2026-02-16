"""Pydantic models for test case data structures."""

from typing import List
from pydantic import BaseModel, Field


class TestCase(BaseModel):
    """Individual test case model."""

    test_id: str = Field(..., description="Unique test case identifier")
    requirement_id: str = Field(..., description="Associated requirement ID")
    test_type: str = Field(..., description="Type of test (functional, integration, etc.)")
    priority: str = Field(..., description="Test priority (high, medium, low)")
    preconditions: str = Field(..., description="Required preconditions for test execution")
    test_steps: List[str] = Field(..., description="Ordered list of test steps")
    expected_result: str = Field(..., description="Expected outcome of the test")
    acceptance_criteria: str = Field(..., description="Acceptance criteria for test pass")
    coverage_reference: str = Field(..., description="Reference to requirement coverage")


class TestSuite(BaseModel):
    """Collection of test cases with metadata."""

    test_cases: List[TestCase] = Field(..., description="List of generated test cases")
    coverage_percentage: float = Field(
        ..., 
        ge=0.0, 
        le=100.0, 
        description="Percentage of requirement coverage"
    )
    total_requirements: int = Field(default=0, description="Total number of requirements")
    covered_requirements: int = Field(default=0, description="Number of covered requirements")
