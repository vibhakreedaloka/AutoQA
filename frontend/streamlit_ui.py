"""Streamlit UI for AI Test Case Generator."""

import streamlit as st
from pathlib import Path
from typing import Optional, Dict, Any, List
import tempfile
import sys

# Add parent directory to Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

from docx import Document
import PyPDF2
from loguru import logger
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

from config import settings
from agents import (
    RequirementParser, ScenarioGenerator, 
    TestCaseGenerator, ValidationAgent, RiskAnalyzer
)
from analytics import CoverageMatrixGenerator
from models.test_case_schema import TestSuite
from models.requirement_schema import RequirementAnalysis
from models.coverage_schema import CoverageMatrix, TraceabilityMatrix
from utils.exporter import export_to_json, export_to_csv
from utils.logger import setup_logger


setup_logger()


def main() -> None:
    """Main Streamlit application."""
    st.set_page_config(
        page_title="AI Test Case Generator",
        page_icon="🤖",
        layout="wide"
    )
    
    st.title("🤖 AI-Driven Test Case Generation System")
    st.markdown("Generate comprehensive test cases from requirements using AI agents")
    
    # Create tabs
    tab1, tab2, tab3 = st.tabs(["📝 Input & Generate", "📊 Analytics & Coverage", "📥 Export"])
    
    with tab1:
        render_input_tab()
    
    with tab2:
        render_analytics_tab()
    
    with tab3:
        render_export_tab()


def render_input_tab() -> None:
    """Render the input and generation tab."""
    st.divider()
    
    requirement_text = get_requirement_input()
    
    if requirement_text:
        st.divider()
        
        col1, col2, col3 = st.columns([1, 1, 1])
        
        with col2:
            if st.button("🚀 Generate Test Cases", type="primary", use_container_width=True):
                generate_test_cases(requirement_text)
        
        # Display results if available
        if 'test_suite' in st.session_state:
            st.divider()
            display_test_results(
                st.session_state['test_suite'],
                st.session_state.get('parsed_requirements'),
                st.session_state.get('requirement_analyses')
            )


def get_requirement_input() -> Optional[str]:
    """
    Get requirement input from user via text area or file upload.

    Returns:
        Requirement text or None
    """
    st.subheader("📝 Input Requirements")
    
    input_method = st.radio(
        "Choose input method:",
        ["Text Input", "File Upload"],
        horizontal=True
    )
    
    requirement_text = None
    
    if input_method == "Text Input":
        requirement_text = st.text_area(
            "Enter your requirements:",
            height=200,
            placeholder="Paste your requirement text here..."
        )
    else:
        uploaded_file = st.file_uploader(
            "Upload requirement file",
            type=["txt", "docx", "pdf"]
        )
        
        if uploaded_file:
            requirement_text = extract_text_from_file(uploaded_file)
            
            if requirement_text:
                with st.expander("📄 View Uploaded Content"):
                    st.text(requirement_text[:1000] + "..." if len(requirement_text) > 1000 else requirement_text)
    
    return requirement_text

def display_test_results(
    test_suite: TestSuite,
    parsed_reqs: Optional[Dict[str, Any]] = None,
    requirement_analyses: Optional[List[RequirementAnalysis]] = None
) -> None:
    """
    Display test generation results in the input tab.

    Args:
        test_suite: Generated test suite
        parsed_reqs: Parsed requirements dictionary
        requirement_analyses: Risk analyses
    """
    st.success("✅ Test cases generated successfully!")
    
    # Quick Summary Metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Test Cases", len(test_suite.test_cases))
    
    with col2:
        st.metric("Coverage", f"{test_suite.coverage_percentage:.1f}%")
    
    with col3:
        st.metric(
            "Requirements", 
            f"{test_suite.covered_requirements}/{test_suite.total_requirements}"
        )
    
    with col4:
        if requirement_analyses:
            high_risk = sum(1 for a in requirement_analyses if a.requirement.risk_level == 'high')
            st.metric("High Risk", high_risk, delta="Critical" if high_risk > 0 else "None")
    
    st.divider()
    
    # Test Cases Accordion
    st.subheader("📋 Generated Test Cases")
    
    for idx, test_case in enumerate(test_suite.test_cases, 1):
        with st.expander(
            f"**{test_case.test_id}** - {test_case.test_type.capitalize()} ({test_case.priority})",
            expanded=(idx == 1)  # Expand first one by default
        ):
            col1, col2 = st.columns([2, 1])
            
            with col1:
                st.markdown(f"**Requirement ID:** {test_case.requirement_id}")
                st.markdown(f"**Type:** {test_case.test_type}")
            
            with col2:
                st.markdown(f"**Priority:** {test_case.priority.upper()}")
                st.markdown(f"**Coverage Ref:** {test_case.coverage_reference}")
            
            st.markdown("**Preconditions:**")
            st.info(test_case.preconditions)
            
            st.markdown("**Test Steps:**")
            for step_idx, step in enumerate(test_case.test_steps, 1):
                st.write(f"{step_idx}. {step}")
            
            st.markdown("**Expected Result:**")
            st.success(test_case.expected_result)
            
            st.markdown("**Acceptance Criteria:**")
            st.write(test_case.acceptance_criteria)

def extract_text_from_file(uploaded_file) -> Optional[str]:
    """
    Extract text from uploaded file.

    Args:
        uploaded_file: Streamlit uploaded file object

    Returns:
        Extracted text or None
    """
    try:
        file_extension = uploaded_file.name.split('.')[-1].lower()
        
        if file_extension == 'txt':
            return uploaded_file.read().decode('utf-8')
        
        elif file_extension == 'docx':
            with tempfile.NamedTemporaryFile(delete=False, suffix='.docx') as tmp_file:
                tmp_file.write(uploaded_file.read())
                tmp_path = tmp_file.name
            
            doc = Document(tmp_path)
            text = '\n'.join([para.text for para in doc.paragraphs])
            Path(tmp_path).unlink()
            return text
        
        elif file_extension == 'pdf':
            pdf_reader = PyPDF2.PdfReader(uploaded_file)
            text = ''
            for page in pdf_reader.pages:
                text += page.extract_text() + '\n'
            return text
        
    except Exception as e:
        st.error(f"Error reading file: {e}")
        logger.error(f"File extraction error: {e}")
        return None


def generate_test_cases(requirement_text: str) -> None:
    """
    Generate test cases using multi-agent system.

    Args:
        requirement_text: Input requirement text
    """
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    try:
        # Step 1: Parse requirements (20%)
        status_text.info("📝 Step 1/5: Parsing requirements...")
        progress_bar.progress(20)
        parser = RequirementParser()
        parsed_reqs = parser.run(requirement_text)
        
        # Step 2: Risk analysis (40%)
        status_text.info("⚠️ Step 2/5: Analyzing risks and priorities...")
        progress_bar.progress(40)
        risk_analyzer = RiskAnalyzer()
        requirement_analyses = risk_analyzer.run(parsed_reqs)
        
        # Step 3: Generate scenarios (60%)
        status_text.info("🎯 Step 3/5: Generating test scenarios...")
        progress_bar.progress(60)
        scenario_gen = ScenarioGenerator()
        scenarios = scenario_gen.run(parsed_reqs)
        
        # Step 4: Generate test cases (80%)
        status_text.info("✍️ Step 4/5: Creating detailed test cases...")
        progress_bar.progress(80)
        tc_generator = TestCaseGenerator()
        test_cases = tc_generator.run(scenarios)
        
        # Step 5: Validate and generate analytics (100%)
        status_text.info("✅ Step 5/5: Validating and generating analytics...")
        progress_bar.progress(90)
        validator = ValidationAgent()
        test_suite = validator.run(test_cases, parsed_reqs)
        
        # Generate coverage matrix
        coverage_gen = CoverageMatrixGenerator()
        coverage_matrix = coverage_gen.generate_coverage_matrix(
            test_cases, 
            requirement_analyses
        )
        traceability_matrix = coverage_gen.generate_traceability_matrix(
            test_cases,
            requirement_analyses
        )
        
        progress_bar.progress(100)
        status_text.success("✅ Generation complete!")
        
        # Store in session state
        st.session_state['test_suite'] = test_suite
        st.session_state['parsed_requirements'] = parsed_reqs
        st.session_state['requirement_analyses'] = requirement_analyses
        st.session_state['coverage_matrix'] = coverage_matrix
        st.session_state['traceability_matrix'] = traceability_matrix
        
        st.rerun()
        
    except Exception as e:
        progress_bar.empty()
        status_text.error(f"❌ Error generating test cases: {e}")
        logger.error(f"Generation error: {e}")
        import traceback
        st.code(traceback.format_exc())

def render_analytics_tab() -> None:
    """Render analytics and coverage tab."""
    if 'coverage_matrix' not in st.session_state:
        st.info("👆 Generate test cases first to view analytics")
        return
    
    coverage_matrix: CoverageMatrix = st.session_state['coverage_matrix']
    traceability_matrix: TraceabilityMatrix = st.session_state['traceability_matrix']
    requirement_analyses: List[RequirementAnalysis] = st.session_state['requirement_analyses']
    
    # Coverage Overview
    st.subheader("📈 Coverage Overview")
    render_coverage_overview(coverage_matrix)
    
    st.divider()
    
    # Risk Analysis
    st.subheader("⚠️ Risk Analysis")
    render_risk_analysis(requirement_analyses, coverage_matrix)
    
    st.divider()
    
    # Coverage Matrix Table
    st.subheader("🔍 Requirement Coverage Matrix")
    render_coverage_matrix_table(coverage_matrix)
    
    st.divider()
    
    # Traceability Matrix
    st.subheader("🔗 Traceability Matrix")
    render_traceability_matrix(traceability_matrix)
    
    st.divider()
    
    # Gaps and Recommendations
    st.subheader("💡 Gaps & Recommendations")
    render_gaps_and_recommendations(coverage_matrix, requirement_analyses)


def render_coverage_overview(coverage_matrix: CoverageMatrix) -> None:
    """Render coverage overview with metrics and charts."""
    
    covered_or_partial = (
        coverage_matrix.covered_requirements + coverage_matrix.partially_covered
    )

    # Metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            "Overall Coverage",
            f"{coverage_matrix.overall_coverage:.1f}%",
            delta=f"{covered_or_partial}/{coverage_matrix.total_requirements} reqs"
        )
    
    with col2:
        st.metric(
            "Fully Covered",
            coverage_matrix.covered_requirements,
            delta=f"{(coverage_matrix.covered_requirements/coverage_matrix.total_requirements*100):.0f}%"
        )
    
    with col3:
        st.metric(
            "Partially Covered",
            coverage_matrix.partially_covered,
            delta="Needs attention" if coverage_matrix.partially_covered > 0 else "None"
        )
    
    with col4:
        st.metric(
            "Not Covered",
            coverage_matrix.uncovered_requirements,
            delta="Critical!" if coverage_matrix.uncovered_requirements > 0 else "Complete",
            delta_color="inverse"
        )
    
    st.markdown("---")
    
    # Charts
    col1, col2 = st.columns(2)
    
    with col1:
        # Coverage Pie Chart
        fig = go.Figure(data=[go.Pie(
            labels=['Fully Covered', 'Partially Covered', 'Not Covered'],
            values=[
                coverage_matrix.covered_requirements,
                coverage_matrix.partially_covered,
                coverage_matrix.uncovered_requirements
            ],
            marker_colors=['#00D26A', '#FFB700', '#FF4B4B'],
            hole=0.4
        )])
        fig.update_layout(
            title="Coverage Distribution",
            height=350,
            showlegend=True
        )
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        # Coverage Bar Chart
        coverage_data = {
            'Status': ['Fully Covered', 'Partially Covered', 'Not Covered'],
            'Count': [
                coverage_matrix.covered_requirements,
                coverage_matrix.partially_covered,
                coverage_matrix.uncovered_requirements
            ]
        }
        fig = px.bar(
            coverage_data,
            x='Status',
            y='Count',
            color='Status',
            color_discrete_map={
                'Fully Covered': '#00D26A',
                'Partially Covered': '#FFB700',
                'Not Covered': '#FF4B4B'
            },
            title="Coverage by Status"
        )
        fig.update_layout(height=350, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    
    # High-Risk Coverage
    if coverage_matrix.high_risk_total > 0:
        st.markdown("### 🔴 High-Risk Requirement Coverage")
        col1, col2 = st.columns([1, 2])
        
        with col1:
            st.metric(
                "High-Risk Coverage",
                f"{coverage_matrix.high_risk_coverage_pct:.1f}%",
                delta=f"{coverage_matrix.high_risk_covered}/{coverage_matrix.high_risk_total} covered"
            )
        
        with col2:
            progress_val = coverage_matrix.high_risk_coverage_pct / 100.0
            st.progress(progress_val)
            if coverage_matrix.high_risk_coverage_pct < 80:
                st.warning("⚠️ High-risk requirements need more test coverage!")
            else:
                st.success("✅ High-risk requirements well covered")


def render_risk_analysis(
    requirement_analyses: List[RequirementAnalysis],
    coverage_matrix: CoverageMatrix
) -> None:
    """Render risk analysis section."""
    
    # Risk Distribution
    risk_counts = {'high': 0, 'medium': 0, 'low': 0}
    priority_counts = {'p0': 0, 'p1': 0, 'p2': 0, 'p3': 0}
    
    for analysis in requirement_analyses:
        risk_counts[analysis.requirement.risk_level] += 1
        priority_counts[analysis.requirement.priority] += 1
    
    col1, col2 = st.columns(2)
    
    with col1:
        # Risk Level Distribution
        fig = go.Figure(data=[go.Bar(
            x=['High Risk', 'Medium Risk', 'Low Risk'],
            y=[risk_counts['high'], risk_counts['medium'], risk_counts['low']],
            marker_color=['#FF4B4B', '#FFB700', '#00D26A']
        )])
        fig.update_layout(
            title="Risk Level Distribution",
            xaxis_title="Risk Level",
            yaxis_title="Number of Requirements",
            height=350
        )
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        # Priority Distribution
        fig = go.Figure(data=[go.Bar(
            x=['P0 (Critical)', 'P1 (High)', 'P2 (Medium)', 'P3 (Low)'],
            y=[priority_counts['p0'], priority_counts['p1'], priority_counts['p2'], priority_counts['p3']],
            marker_color=['#8B0000', '#FF4B4B', '#FFB700', '#00D26A']
        )])
        fig.update_layout(
            title="Priority Distribution",
            xaxis_title="Priority Level",
            yaxis_title="Number of Requirements",
            height=350
        )
        st.plotly_chart(fig, use_container_width=True)
    
    # High-Risk Requirements Table
    st.markdown("### 🔴 High-Risk Requirements")
    
    high_risk_analyses = [
        a for a in requirement_analyses 
        if a.requirement.risk_level == 'high'
    ]
    
    if high_risk_analyses:
        high_risk_data = []
        for analysis in high_risk_analyses:
            # Find coverage for this requirement
            coverage = next(
                (c for c in coverage_matrix.requirement_coverage_list 
                 if c.requirement_id == analysis.requirement.requirement_id),
                None
            )
            
            high_risk_data.append({
                'Requirement ID': analysis.requirement.requirement_id,
                'Title': analysis.requirement.title[:60] + '...' if len(analysis.requirement.title) > 60 else analysis.requirement.title,
                'Priority': analysis.requirement.priority.upper(),
                'Risk Score': f"{analysis.risk_score:.0f}",
                'Test Count': coverage.test_count if coverage else 0,
                'Coverage': f"{coverage.coverage_percentage:.0f}%" if coverage else "0%",
                'Status': '✅' if coverage and coverage.status == 'full' else '⚠️' if coverage and coverage.status == 'partial' else '❌'
            })
        
        df = pd.DataFrame(high_risk_data)
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("No high-risk requirements identified")


def render_coverage_matrix_table(coverage_matrix: CoverageMatrix) -> None:
    """Render detailed coverage matrix table."""
    
    coverage_data = []
    for cov in coverage_matrix.requirement_coverage_list:
        coverage_data.append({
            'Requirement ID': cov.requirement_id,
            'Title': cov.requirement_title[:50] + '...' if len(cov.requirement_title) > 50 else cov.requirement_title,
            'Test Cases': ', '.join(cov.mapped_test_cases) if cov.mapped_test_cases else 'None',
            'Test Count': cov.test_count,
            'Coverage %': f"{cov.coverage_percentage:.1f}%",
            'Status': '✅ Full' if cov.status == 'full' else '⚠️ Partial' if cov.status == 'partial' else '❌ None',
            'Gaps': ', '.join(cov.gaps) if cov.gaps else 'None'
        })
    
    df = pd.DataFrame(coverage_data)
    
    # Add filters
    col1, col2 = st.columns(2)
    
    with col1:
        status_filter = st.multiselect(
            'Filter by Status',
            options=['✅ Full', '⚠️ Partial', '❌ None'],
            default=['✅ Full', '⚠️ Partial', '❌ None']
        )
    
    with col2:
        search_term = st.text_input('Search in Title', '')
    
    # Apply filters
    filtered_df = df[df['Status'].isin(status_filter)]
    if search_term:
        filtered_df = filtered_df[
            filtered_df['Title'].str.contains(search_term, case=False, na=False)
        ]
    
    st.dataframe(filtered_df, use_container_width=True, hide_index=True)
    
    # Download button
    csv = filtered_df.to_csv(index=False)
    st.download_button(
        label="📥 Download Coverage Matrix (CSV)",
        data=csv,
        file_name="coverage_matrix.csv",
        mime="text/csv"
    )


def render_traceability_matrix(traceability_matrix: TraceabilityMatrix) -> None:
    """Render traceability matrix."""
    
    trace_data = []
    for mapping in traceability_matrix.mappings:
        trace_data.append({
            'Test Case ID': mapping.test_case_id,
            'Test Case Name': mapping.test_case_name[:60] + '...' if len(mapping.test_case_name) > 60 else mapping.test_case_name,
            'Requirement(s)': ', '.join(mapping.mapped_requirements),
            'Type': mapping.test_type.capitalize(),
            'Priority': mapping.priority.upper(),
            'Risk': mapping.risk_level.upper(),
            'Status': '✅ Pass' if mapping.pass_fail == 'pass' else '❌ Fail' if mapping.pass_fail == 'fail' else '⏸️ Not Run'
        })
    
    df = pd.DataFrame(trace_data)
    
    # Filters
    col1, col2, col3 = st.columns(3)
    
    with col1:
        type_filter = st.multiselect(
            'Filter by Type',
            options=df['Type'].unique().tolist(),
            default=df['Type'].unique().tolist()
        )
    
    with col2:
        priority_filter = st.multiselect(
            'Filter by Priority',
            options=df['Priority'].unique().tolist(),
            default=df['Priority'].unique().tolist()
        )
    
    with col3:
        risk_filter = st.multiselect(
            'Filter by Risk',
            options=df['Risk'].unique().tolist(),
            default=df['Risk'].unique().tolist()
        )
    
    # Apply filters
    filtered_df = df[
        (df['Type'].isin(type_filter)) &
        (df['Priority'].isin(priority_filter)) &
        (df['Risk'].isin(risk_filter))
    ]
    
    st.dataframe(filtered_df, use_container_width=True, hide_index=True)
    
    # Bi-directional mapping info
    st.markdown("### 🔄 Bi-directional Mapping")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**Requirements → Tests**")
        req_to_test_data = []
        for req_id, test_ids in traceability_matrix.requirements_to_tests.items():
            req_to_test_data.append({
                'Requirement ID': req_id,
                'Test Count': len(test_ids),
                'Test IDs': ', '.join(test_ids[:3]) + ('...' if len(test_ids) > 3 else '')
            })
        if req_to_test_data:
            st.dataframe(pd.DataFrame(req_to_test_data), use_container_width=True, hide_index=True)
    
    with col2:
        st.markdown("**Tests → Requirements**")
        test_to_req_data = []
        for test_id, req_ids in list(traceability_matrix.tests_to_requirements.items())[:10]:
            test_to_req_data.append({
                'Test ID': test_id,
                'Requirement IDs': ', '.join(req_ids)
            })
        if test_to_req_data:
            st.dataframe(pd.DataFrame(test_to_req_data), use_container_width=True, hide_index=True)
    
    # Download
    csv = filtered_df.to_csv(index=False)
    st.download_button(
        label="📥 Download Traceability Matrix (CSV)",
        data=csv,
        file_name="traceability_matrix.csv",
        mime="text/csv"
    )


def render_gaps_and_recommendations(
    coverage_matrix: CoverageMatrix,
    requirement_analyses: List[RequirementAnalysis]
) -> None:
    """Render gaps analysis and recommendations."""
    
    # Critical Gaps
    st.markdown("### 🔴 Critical Gaps")
    
    untested_reqs = coverage_matrix.untested_requirements
    if untested_reqs:
        st.error(f"Found {len(untested_reqs)} untested requirements!")
        
        untested_data = []
        for req_id in untested_reqs:
            analysis = next(
                (a for a in requirement_analyses if a.requirement.requirement_id == req_id),
                None
            )
            if analysis:
                untested_data.append({
                    'Requirement ID': req_id,
                    'Title': analysis.requirement.title[:60],
                    'Priority': analysis.requirement.priority.upper(),
                    'Risk': analysis.requirement.risk_level.upper(),
                    'Recommended Tests': analysis.recommended_test_count,
                    'Impact': analysis.requirement.impact.upper()
                })
        
        if untested_data:
            df = pd.DataFrame(untested_data)
            st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.success("✅ No untested requirements!")
    
    st.markdown("---")
    
    # Partial Coverage
    st.markdown("### ⚠️ Partial Coverage")
    
    partial_coverage = [
        cov for cov in coverage_matrix.requirement_coverage_list
        if cov.status == 'partial'
    ]
    
    if partial_coverage:
        st.warning(f"Found {len(partial_coverage)} partially covered requirements")
        
        partial_data = []
        for cov in partial_coverage:
            analysis = next(
                (a for a in requirement_analyses 
                 if a.requirement.requirement_id == cov.requirement_id),
                None
            )
            
            partial_data.append({
                'Requirement ID': cov.requirement_id,
                'Title': cov.requirement_title[:60],
                'Current Tests': cov.test_count,
                'Recommended Tests': analysis.recommended_test_count if analysis else 'N/A',
                'Coverage %': f"{cov.coverage_percentage:.1f}%",
                'Gaps': ', '.join(cov.gaps) if cov.gaps else 'None'
            })
        
        df = pd.DataFrame(partial_data)
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.success("✅ No partially covered requirements!")
    
    st.markdown("---")
    
    # Over-tested Requirements
    st.markdown("### 📊 Over-tested Requirements")
    
    if coverage_matrix.over_tested_requirements:
        st.info(f"Found {len(coverage_matrix.over_tested_requirements)} potentially over-tested requirements")
        
        over_tested_data = []
        for req_id in coverage_matrix.over_tested_requirements:
            cov = next(
                (c for c in coverage_matrix.requirement_coverage_list 
                 if c.requirement_id == req_id),
                None
            )
            analysis = next(
                (a for a in requirement_analyses 
                 if a.requirement.requirement_id == req_id),
                None
            )
            
            if cov and analysis:
                over_tested_data.append({
                    'Requirement ID': req_id,
                    'Title': cov.requirement_title[:60],
                    'Test Count': cov.test_count,
                    'Recommended': analysis.recommended_test_count,
                    'Excess Tests': cov.test_count - analysis.recommended_test_count,
                    'Note': 'Consider consolidating duplicate tests'
                })
        
        if over_tested_data:
            df = pd.DataFrame(over_tested_data)
            st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.success("✅ No over-tested requirements!")
    
    st.markdown("---")
    
    # Recommendations
    st.markdown("### 💡 Recommendations")
    
    recommendations = []
    
    # High-risk untested
    high_risk_untested = [
        req_id for req_id in untested_reqs
        if any(a.requirement.requirement_id == req_id and a.requirement.risk_level == 'high' 
               for a in requirement_analyses)
    ]
    
    if high_risk_untested:
        recommendations.append({
            'Priority': '🔴 CRITICAL',
            'Action': f'Add tests for {len(high_risk_untested)} high-risk untested requirements',
            'Requirements': ', '.join(high_risk_untested[:5]) + ('...' if len(high_risk_untested) > 5 else '')
        })
    
    # Partial coverage high-priority
    high_priority_partial = [
        cov for cov in partial_coverage
        if any(a.requirement.requirement_id == cov.requirement_id and a.requirement.priority in ['p0', 'p1']
               for a in requirement_analyses)
    ]
    
    if high_priority_partial:
        recommendations.append({
            'Priority': '🟡 HIGH',
            'Action': f'Complete testing for {len(high_priority_partial)} high-priority requirements',
            'Requirements': ', '.join([c.requirement_id for c in high_priority_partial[:5]])
        })
    
    # Add edge case tests
    missing_edge_cases = [
        cov for cov in coverage_matrix.requirement_coverage_list
        if any('edge case' in gap.lower() for gap in cov.gaps)
    ]
    
    if missing_edge_cases:
        recommendations.append({
            'Priority': '🟢 MEDIUM',
            'Action': f'Add edge case tests for {len(missing_edge_cases)} requirements',
            'Requirements': ', '.join([c.requirement_id for c in missing_edge_cases[:5]])
        })
    
    if recommendations:
        df = pd.DataFrame(recommendations)
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.success("🎉 No major recommendations - coverage looks good!")


def display_results(test_suite: TestSuite) -> None:
    """
    Display test generation results.

    Args:
        test_suite: Generated test suite
    """
    st.success("✅ Test cases generated successfully!")
    
    st.divider()
    st.subheader("📊 Summary")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.metric("Coverage", f"{test_suite.coverage_percentage:.1f}%")
    
    with col2:
        st.metric("Test Cases", len(test_suite.test_cases))
    
    with col3:
        st.metric("Requirements Covered", test_suite.covered_requirements)
    
    st.divider()
    st.subheader("📋 Generated Test Cases")
    
    for idx, test_case in enumerate(test_suite.test_cases, 1):
        with st.expander(f"**{test_case.test_id}** - {test_case.test_type.capitalize()} ({test_case.priority})"):
            st.markdown(f"**Requirement ID:** {test_case.requirement_id}")
            st.markdown(f"**Priority:** {test_case.priority}")
            st.markdown(f"**Type:** {test_case.test_type}")
            
            st.markdown("**Preconditions:**")
            st.write(test_case.preconditions)
            
            st.markdown("**Test Steps:**")
            for step_idx, step in enumerate(test_case.test_steps, 1):
                st.write(f"{step_idx}. {step}")
            
            st.markdown("**Expected Result:**")
            st.write(test_case.expected_result)
            
            st.markdown("**Acceptance Criteria:**")
            st.write(test_case.acceptance_criteria)
    
    st.divider()
    display_export_options(test_suite)


def display_export_options(test_suite: TestSuite) -> None:
    """
    Display export options for test suite.

    Args:
        test_suite: Test suite to export
    """
    st.subheader("💾 Export Options")
    
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("📄 Download JSON", use_container_width=True):
            json_path = Path(tempfile.gettempdir()) / "test_suite.json"
            if export_to_json(test_suite, json_path):
                with open(json_path, 'rb') as f:
                    st.download_button(
                        label="⬇️ Download JSON File",
                        data=f,
                        file_name="test_suite.json",
                        mime="application/json",
                        use_container_width=True
                    )
    
    with col2:
        if st.button("📊 Download CSV", use_container_width=True):
            csv_path = Path(tempfile.gettempdir()) / "test_suite.csv"
            if export_to_csv(test_suite, csv_path):
                with open(csv_path, 'rb') as f:
                    st.download_button(
                        label="⬇️ Download CSV File",
                        data=f,
                        file_name="test_suite.csv",
                        mime="text/csv",
                        use_container_width=True
                    )

def render_export_tab() -> None:
    """Render export options tab."""
    if 'test_suite' not in st.session_state:
        st.info("👆 Generate test cases first to export results")
        return
    
    test_suite: TestSuite = st.session_state['test_suite']
    coverage_matrix: CoverageMatrix = st.session_state.get('coverage_matrix')
    traceability_matrix: TraceabilityMatrix = st.session_state.get('traceability_matrix')
    requirement_analyses: List[RequirementAnalysis] = st.session_state.get('requirement_analyses')
    
    st.subheader("💾 Export Options")
    
    st.markdown("### 📄 Test Cases Export")
    
    col1, col2 = st.columns(2)
    
    with col1:
        # JSON Export
        json_path = Path(tempfile.gettempdir()) / "test_suite.json"
        if export_to_json(test_suite, json_path):
            with open(json_path, 'rb') as f:
                st.download_button(
                    label="📥 Download Test Cases (JSON)",
                    data=f,
                    file_name="test_cases.json",
                    mime="application/json",
                    use_container_width=True
                )
    
    with col2:
        # CSV Export
        csv_path = Path(tempfile.gettempdir()) / "test_suite.csv"
        if export_to_csv(test_suite, csv_path):
            with open(csv_path, 'rb') as f:
                st.download_button(
                    label="📥 Download Test Cases (CSV)",
                    data=f,
                    file_name="test_cases.csv",
                    mime="text/csv",
                    use_container_width=True
                )
    
    st.markdown("---")
    
    # Analytics Export
    if coverage_matrix:
        st.markdown("### 📊 Analytics Export")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            # Coverage Matrix Excel
            coverage_excel = export_coverage_matrix_excel(
                coverage_matrix,
                requirement_analyses
            )
            st.download_button(
                label="📥 Coverage Matrix (Excel)",
                data=coverage_excel,
                file_name="coverage_matrix.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )
        
        with col2:
            # Traceability Matrix Excel
            if traceability_matrix:
                trace_excel = export_traceability_matrix_excel(traceability_matrix)
                st.download_button(
                    label="📥 Traceability Matrix (Excel)",
                    data=trace_excel,
                    file_name="traceability_matrix.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
        
        with col3:
            # Risk Analysis Report
            risk_report = export_risk_analysis_excel(requirement_analyses)
            st.download_button(
                label="📥 Risk Analysis (Excel)",
                data=risk_report,
                file_name="risk_analysis.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )
        
        st.markdown("---")
        
        # Comprehensive Report
        st.markdown("### 📑 Comprehensive Report")
        
        comprehensive_report = export_comprehensive_excel_report(
            test_suite,
            coverage_matrix,
            traceability_matrix,
            requirement_analyses
        )
        
        st.download_button(
            label="📥 Download Complete Report (Excel)",
            data=comprehensive_report,
            file_name="complete_test_report.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            type="primary"
        )


def export_coverage_matrix_excel(
    coverage_matrix: CoverageMatrix,
    requirement_analyses: List[RequirementAnalysis]
) -> bytes:
    """Export coverage matrix to Excel."""
    import io
    from xlsxwriter import Workbook
    
    output = io.BytesIO()
    workbook = Workbook(output, {'in_memory': True})
    worksheet = workbook.add_worksheet('Coverage Matrix')
    
    # Formats
    header_format = workbook.add_format({
        'bold': True,
        'bg_color': '#4472C4',
        'font_color': 'white',
        'border': 1
    })
    
    # Headers
    headers = ['Requirement ID', 'Title', 'Test Cases', 'Test Count', 
               'Coverage %', 'Status', 'Risk', 'Priority', 'Gaps']
    
    for col, header in enumerate(headers):
        worksheet.write(0, col, header, header_format)
    
    # Data
    for row, cov in enumerate(coverage_matrix.requirement_coverage_list, start=1):
        analysis = next(
            (a for a in requirement_analyses 
             if a.requirement.requirement_id == cov.requirement_id),
            None
        )
        
        worksheet.write(row, 0, cov.requirement_id)
        worksheet.write(row, 1, cov.requirement_title)
        worksheet.write(row, 2, ', '.join(cov.mapped_test_cases))
        worksheet.write(row, 3, cov.test_count)
        worksheet.write(row, 4, cov.coverage_percentage)
        worksheet.write(row, 5, cov.status)
        worksheet.write(row, 6, analysis.requirement.risk_level if analysis else 'N/A')
        worksheet.write(row, 7, analysis.requirement.priority if analysis else 'N/A')
        worksheet.write(row, 8, ', '.join(cov.gaps))
    
    # Adjust column widths
    worksheet.set_column(0, 0, 15)
    worksheet.set_column(1, 1, 40)
    worksheet.set_column(2, 2, 30)
    worksheet.set_column(3, 8, 12)
    
    workbook.close()
    output.seek(0)
    return output.getvalue()


def export_traceability_matrix_excel(traceability_matrix: TraceabilityMatrix) -> bytes:
    """Export traceability matrix to Excel."""
    import io
    from xlsxwriter import Workbook
    
    output = io.BytesIO()
    workbook = Workbook(output, {'in_memory': True})
    worksheet = workbook.add_worksheet('Traceability Matrix')
    
    # Formats
    header_format = workbook.add_format({
        'bold': True,
        'bg_color': '#70AD47',
        'font_color': 'white',
        'border': 1
    })
    
    # Headers
    headers = ['Test Case ID', 'Test Case Name', 'Requirements', 
               'Type', 'Priority', 'Risk', 'Status']
    
    for col, header in enumerate(headers):
        worksheet.write(0, col, header, header_format)
    
    # Data
    for row, mapping in enumerate(traceability_matrix.mappings, start=1):
        worksheet.write(row, 0, mapping.test_case_id)
        worksheet.write(row, 1, mapping.test_case_name)
        worksheet.write(row, 2, ', '.join(mapping.mapped_requirements))
        worksheet.write(row, 3, mapping.test_type)
        worksheet.write(row, 4, mapping.priority)
        worksheet.write(row, 5, mapping.risk_level)
        worksheet.write(row, 6, mapping.execution_status)
    
    # Adjust column widths
    worksheet.set_column(0, 0, 12)
    worksheet.set_column(1, 1, 50)
    worksheet.set_column(2, 6, 15)
    
    workbook.close()
    output.seek(0)
    return output.getvalue()


def export_risk_analysis_excel(requirement_analyses: List[RequirementAnalysis]) -> bytes:
    """Export risk analysis to Excel."""
    import io
    from xlsxwriter import Workbook
    
    output = io.BytesIO()
    workbook = Workbook(output, {'in_memory': True})
    worksheet = workbook.add_worksheet('Risk Analysis')
    
    # Formats
    header_format = workbook.add_format({
        'bold': True,
        'bg_color': '#C00000',
        'font_color': 'white',
        'border': 1
    })
    
    high_risk_format = workbook.add_format({'bg_color': '#FFC7CE'})
    medium_risk_format = workbook.add_format({'bg_color': '#FFEB9C'})
    low_risk_format = workbook.add_format({'bg_color': '#C6EFCE'})
    
    # Headers
    headers = ['Requirement ID', 'Title', 'Risk Level', 'Risk Score', 
               'Priority', 'Impact', 'Complexity', 'Recommended Tests', 
               'Effort (hrs)', 'Risk Factors']
    
    for col, header in enumerate(headers):
        worksheet.write(0, col, header, header_format)
    
    # Data
    for row, analysis in enumerate(requirement_analyses, start=1):
        req = analysis.requirement
        
        # Determine row format based on risk
        if req.risk_level == 'high':
            row_format = high_risk_format
        elif req.risk_level == 'medium':
            row_format = medium_risk_format
        else:
            row_format = low_risk_format
        
        worksheet.write(row, 0, req.requirement_id, row_format)
        worksheet.write(row, 1, req.title, row_format)
        worksheet.write(row, 2, req.risk_level, row_format)
        worksheet.write(row, 3, analysis.risk_score, row_format)
        worksheet.write(row, 4, req.priority, row_format)
        worksheet.write(row, 5, req.impact, row_format)
        worksheet.write(row, 6, req.complexity, row_format)
        worksheet.write(row, 7, analysis.recommended_test_count, row_format)
        worksheet.write(row, 8, analysis.estimated_effort_hours, row_format)
        worksheet.write(row, 9, ', '.join(analysis.risk_factors), row_format)
    
    # Adjust column widths
    worksheet.set_column(0, 0, 15)
    worksheet.set_column(1, 1, 40)
    worksheet.set_column(2, 8, 12)
    worksheet.set_column(9, 9, 50)
    
    workbook.close()
    output.seek(0)
    return output.getvalue()


def export_comprehensive_excel_report(
    test_suite: TestSuite,
    coverage_matrix: CoverageMatrix,
    traceability_matrix: TraceabilityMatrix,
    requirement_analyses: List[RequirementAnalysis]
) -> bytes:
    """Export comprehensive report with all data."""
    import io
    from xlsxwriter import Workbook
    from datetime import datetime
    
    output = io.BytesIO()
    workbook = Workbook(output, {'in_memory': True})
    
    # Sheet 1: Summary
    summary_sheet = workbook.add_worksheet('Summary')
    header_format = workbook.add_format({'bold': True, 'bg_color': '#366092', 'font_color': 'white'})
    
    summary_sheet.write(0, 0, 'AI Test Case Generation Report', header_format)
    summary_sheet.write(1, 0, 'Generated:', header_format)
    summary_sheet.write(1, 1, datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
    
    summary_sheet.write(3, 0, 'Overall Metrics', header_format)
    summary_sheet.write(4, 0, 'Total Requirements:')
    summary_sheet.write(4, 1, coverage_matrix.total_requirements)
    summary_sheet.write(5, 0, 'Overall Coverage:')
    summary_sheet.write(5, 1, f"{coverage_matrix.overall_coverage:.1f}%")
    summary_sheet.write(6, 0, 'Total Test Cases:')
    summary_sheet.write(6, 1, len(test_suite.test_cases))
    summary_sheet.write(7, 0, 'High-Risk Coverage:')
    summary_sheet.write(7, 1, f"{coverage_matrix.high_risk_coverage_pct:.1f}%")
    
    # Sheet 2: Test Cases
    test_sheet = workbook.add_worksheet('Test Cases')
    test_headers = ['Test ID', 'Requirement', 'Type', 'Priority', 'Preconditions', 
                   'Steps', 'Expected Result', 'Acceptance Criteria']
    for col, header in enumerate(test_headers):
        test_sheet.write(0, col, header, header_format)
    
    for row, tc in enumerate(test_suite.test_cases, start=1):
        test_sheet.write(row, 0, tc.test_id)
        test_sheet.write(row, 1, tc.requirement_id)
        test_sheet.write(row, 2, tc.test_type)
        test_sheet.write(row, 3, tc.priority)
        test_sheet.write(row, 4, tc.preconditions)
        test_sheet.write(row, 5, '\n'.join([f"{i+1}. {step}" for i, step in enumerate(tc.test_steps)]))
        test_sheet.write(row, 6, tc.expected_result)
        test_sheet.write(row, 7, tc.acceptance_criteria)
    
    test_sheet.set_column(0, 0, 12)
    test_sheet.set_column(1, 3, 12)
    test_sheet.set_column(4, 7, 40)
    
    # Sheet 3: Coverage Matrix (reuse function logic)
    # Sheet 4: Traceability (reuse function logic)
    # Sheet 5: Risk Analysis (reuse function logic)
    
    workbook.close()
    output.seek(0)
    return output.getvalue()

if __name__ == "__main__":
    main()
