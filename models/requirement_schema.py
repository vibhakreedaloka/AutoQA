"""Requirement and risk analysis data models."""

from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum


class RiskLevel(str, Enum):
    """Risk level enumeration."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Priority(str, Enum):
    """Priority level enumeration."""
    P0 = "p0"  # Critical - Must have
    P1 = "p1"  # High - Should have
    P2 = "p2"  # Medium - Could have
    P3 = "p3"  # Low - Nice to have


class ImpactLevel(str, Enum):
    """Impact level enumeration."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ComplexityLevel(str, Enum):
    """Complexity level enumeration."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Requirement(BaseModel):
    """Individual requirement with risk and priority analysis."""
    
    requirement_id: str = Field(..., description="Unique requirement identifier")
    title: str = Field(..., description="Requirement title")
    description: str = Field(..., description="Detailed requirement description")
    category: str = Field(default="functional", description="Requirement category")
    
    # Risk and Priority - Using string values that match enum values
    risk_level: str = Field(default="medium", description="Risk level: high, medium, low")
    priority: str = Field(default="p2", description="Priority level: p0, p1, p2, p3")
    impact: str = Field(default="medium", description="Business impact: critical, high, medium, low")
    complexity: str = Field(default="medium", description="Technical complexity: high, medium, low")
    
    # Additional metadata
    dependencies: List[str] = Field(default_factory=list, description="Dependent requirements")
    acceptance_criteria: List[str] = Field(default_factory=list, description="Acceptance criteria")
    business_value: int = Field(default=5, ge=1, le=10, description="Business value score (1-10)")
    frequency_of_use: str = Field(default="medium", description="Usage frequency: daily, weekly, monthly, rare")
    security_sensitive: bool = Field(default=False, description="Security implications")


class RequirementAnalysis(BaseModel):
    """Analysis result for a requirement."""
    
    requirement: Requirement
    risk_score: float = Field(ge=0.0, le=100.0, description="Calculated risk score")
    risk_factors: List[str] = Field(default_factory=list, description="Contributing risk factors")
    recommended_test_count: int = Field(default=3, description="Recommended number of tests")
    estimated_effort_hours: float = Field(default=2.0, description="Estimated testing effort")


class RequirementSet(BaseModel):
    """Collection of requirements with metadata."""
    
    requirements: List[Requirement]
    total_count: int
    high_risk_count: int = 0
    medium_risk_count: int = 0
    low_risk_count: int = 0
    critical_priority_count: int = 0