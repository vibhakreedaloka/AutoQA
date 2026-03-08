"""Debug script to trace coverage calculation issue."""

import sys
from pathlib import Path

# Add project to path
sys.path.insert(0, str(Path(__file__).parent))

from agents import RequirementParser, RiskAnalyzer, ScenarioGenerator, TestCaseGenerator, ValidationAgent
from analytics import CoverageMatrixGenerator

# Sample requirement text (use the user permissions one)
requirement_text = """
Requirement ID: REQ-2026-PERM-003
Title: Role-Based Access Control System

Description:
Implement a comprehensive role-based access control (RBAC) system to manage user permissions across the application.

Functional Requirements:

1. User Roles
   - Super Admin: Full system access
   - Admin: Manage users and content
   - Manager: View reports, manage team
   - User: Basic application access
"""

print("=" * 80)
print("🔍 DEBUG: Tracing Coverage Calculation")
print("=" * 80)

# Step 1: Parse requirements
print("\n📝 STEP 1: Parsing Requirements...")
parser = RequirementParser()
parsed_reqs = parser.run(requirement_text)

func_reqs = parsed_reqs.get('functional_requirements', [])
non_func_reqs = parsed_reqs.get('non_functional_requirements', [])
edge_cases = parsed_reqs.get('edge_cases', [])

print(f"✅ Functional Requirements: {len(func_reqs)}")
for i, req in enumerate(func_reqs[:3], 1):
    print(f"   {i}. {req[:80]}...")

print(f"✅ Non-Functional Requirements: {len(non_func_reqs)}")
print(f"✅ Edge Cases: {len(edge_cases)}")
print(f"✅ TOTAL REQUIREMENTS: {len(func_reqs) + len(non_func_reqs) + len(edge_cases)}")

# Step 2: Risk Analysis
print("\n⚠️ STEP 2: Risk Analysis...")
risk_analyzer = RiskAnalyzer()
requirement_analyses = risk_analyzer.run(parsed_reqs)

print(f"✅ Requirement Analyses Created: {len(requirement_analyses)}")
print("\nRequirement Analysis IDs:")
for i, analysis in enumerate(requirement_analyses[:5], 1):
    print(f"   {i}. {analysis.requirement.requirement_id} - {analysis.requirement.title[:60]}")

# Step 3: Generate Scenarios
print("\n🎯 STEP 3: Generating Scenarios...")
scenario_gen = ScenarioGenerator()
scenarios = scenario_gen.run(parsed_reqs)

print(f"✅ Scenarios Created: {len(scenarios)}")
print("\nScenario Details:")
for i, scenario in enumerate(scenarios[:5], 1):
    covered = scenario.get('covered_requirements', [])
    print(f"   {i}. {scenario.get('scenario_id')} - Covers: {covered}")

# Step 4: Generate Test Cases
print("\n✍️ STEP 4: Generating Test Cases...")
tc_generator = TestCaseGenerator()
test_cases = tc_generator.run(scenarios)

print(f"✅ Test Cases Created: {len(test_cases)}")
print("\nTest Case -> Requirement Mapping:")
for i, tc in enumerate(test_cases[:5], 1):
    print(f"   {i}. {tc.test_id} -> {tc.requirement_id}")

# Step 5: Validation
print("\n✅ STEP 5: Validation...")
validator = ValidationAgent()
test_suite = validator.run(test_cases, parsed_reqs)

print(f"✅ ValidationAgent Coverage: {test_suite.coverage_percentage:.1f}%")
print(f"   Total Requirements: {test_suite.total_requirements}")
print(f"   Covered Requirements: {test_suite.covered_requirements}")

# Step 6: Coverage Matrix
print("\n📊 STEP 6: Coverage Matrix...")
coverage_gen = CoverageMatrixGenerator()
coverage_matrix = coverage_gen.generate_coverage_matrix(test_cases, requirement_analyses)

print(f"✅ CoverageMatrix Coverage: {coverage_matrix.overall_coverage:.1f}%")
print(f"   Total Requirements: {coverage_matrix.total_requirements}")
print(f"   Covered Requirements: {coverage_matrix.covered_requirements}")
print(f"   Partially Covered: {coverage_matrix.partially_covered}")
print(f"   Uncovered: {coverage_matrix.uncovered_requirements}")

# Step 7: Compare
print("\n" + "=" * 80)
print("🔍 COMPARISON")
print("=" * 80)

print(f"\nValidationAgent says: {test_suite.coverage_percentage:.1f}% coverage")
print(f"CoverageMatrix says:  {coverage_matrix.overall_coverage:.1f}% coverage")

if abs(test_suite.coverage_percentage - coverage_matrix.overall_coverage) > 1.0:
    print("❌ MISMATCH DETECTED!")
else:
    print("✅ Coverage matches!")

# Step 8: Detailed Mapping Check
print("\n" + "=" * 80)
print("🔍 DETAILED MAPPING CHECK")
print("=" * 80)

print("\nRequirement IDs from Analyses:")
analysis_req_ids = set(a.requirement.requirement_id for a in requirement_analyses)
print(f"   {sorted(analysis_req_ids)}")

print("\nRequirement IDs from Test Cases:")
test_req_ids = set(tc.requirement_id for tc in test_cases)
print(f"   {sorted(test_req_ids)}")

print("\nIntersection (IDs that match):")
matching_ids = analysis_req_ids.intersection(test_req_ids)
print(f"   {sorted(matching_ids)}")
print(f"   Count: {len(matching_ids)}")

print("\nTest Case IDs NOT in Analysis:")
orphan_test_ids = test_req_ids - analysis_req_ids
print(f"   {sorted(orphan_test_ids)}")

print("\nAnalysis IDs NOT covered by Tests:")
uncovered_analysis_ids = analysis_req_ids - test_req_ids
print(f"   {sorted(uncovered_analysis_ids)}")

print("\n" + "=" * 80)
print("🎯 ROOT CAUSE")
print("=" * 80)

if len(matching_ids) == 0:
    print("❌ NO MATCHING IDs! Test cases use different IDs than requirement analyses.")
    print("   This is why coverage shows 0%!")
elif len(matching_ids) < len(analysis_req_ids):
    print(f"⚠️ PARTIAL MATCH! Only {len(matching_ids)}/{len(analysis_req_ids)} requirements have tests.")
else:
    print("✅ All requirement IDs match!")