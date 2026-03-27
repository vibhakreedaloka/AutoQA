"""Streamlit UI for AI-Driven Test Case Generation System."""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from pathlib import Path
from typing import Dict, Any
from loguru import logger

from agents import (
    RequirementParser,
    ScenarioGenerator,
    TestCaseGenerator,
    ValidationAgent,
    RiskAnalyzer,
    PlaywrightScriptGenerator
)
from analytics import CoverageMatrixGenerator
from models.test_case_schema import TestSuite, TestCase
from utils.exporter import Exporter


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
    tab1, tab2, tab3, tab4 = st.tabs([
        "📝 Input & Generate", 
        "📊 Analytics & Coverage", 
        "📥 Export",
        "▶️ Execute Tests"
    ])
    
    with tab1:
        render_input_tab()
    
    with tab2:
        render_analytics_tab()
    
    with tab3:
        render_export_tab()
    
    with tab4:
        render_execute_tab()


def render_input_tab() -> None:
    """Render input and generation tab."""
    st.subheader("📝 Input Requirements")
    
    # Input method selection
    input_method = st.radio(
        "Choose input method:",
        ["📄 Upload File", "✍️ Paste Text"],
        horizontal=True
    )
    
    requirement_text = None
    
    if input_method == "📄 Upload File":
        uploaded_file = st.file_uploader(
            "Upload requirement document",
            type=['txt', 'md', 'pdf', 'docx'],
            help="Supported formats: TXT, Markdown, PDF, DOCX"
        )
        
        if uploaded_file:
            try:
                if uploaded_file.type == "application/pdf":
                    import PyPDF2
                    pdf_reader = PyPDF2.PdfReader(uploaded_file)
                    requirement_text = ""
                    for page in pdf_reader.pages:
                        requirement_text += page.extract_text()
                
                elif uploaded_file.type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
                    from docx import Document
                    doc = Document(uploaded_file)
                    requirement_text = "\n".join([para.text for para in doc.paragraphs])
                
                else:
                    requirement_text = uploaded_file.read().decode('utf-8')
                
                st.success(f"✅ File uploaded: {uploaded_file.name}")
                
            except Exception as e:
                st.error(f"❌ Error reading file: {e}")
    
    else:
        requirement_text = st.text_area(
            "Paste your requirements here:",
            height=300,
            placeholder="Requirement ID: REQ-001\nTitle: User Authentication\n\nDescription:\nImplement user authentication system..."
        )
    
    # Generate button
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        if st.button("🚀 Generate Test Cases", type="primary", use_container_width=True):
            if not requirement_text or len(requirement_text.strip()) < 50:
                st.error("⚠️ Please provide sufficient requirement details (minimum 50 characters)")
            else:
                generate_test_cases(requirement_text)
    
    # Display generated test cases
    if 'test_suite' in st.session_state:
        st.divider()
        display_test_cases()


def generate_test_cases(requirement_text: str) -> None:
    """Generate test cases using multi-agent system."""
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    try:
        # Step 1: Parse requirements (20%)
        status_text.info("📝 Step 1/5: Parsing requirements...")
        progress_bar.progress(20)
        parser = RequirementParser()
        parsed_reqs = parser.run(requirement_text)
        
        func_count = len(parsed_reqs.get('functional_requirements', []))
        non_func_count = len(parsed_reqs.get('non_functional_requirements', []))
        edge_count = len(parsed_reqs.get('edge_cases', []))
        total_reqs = func_count + non_func_count + edge_count
        
        st.info(f"📊 Parsed: {func_count} functional, {non_func_count} non-functional, {edge_count} edge cases = **{total_reqs} total requirements**")
        
        # Step 2: Risk analysis (40%)
        status_text.info("⚠️ Step 2/5: Analyzing risks and priorities...")
        progress_bar.progress(40)
        risk_analyzer = RiskAnalyzer()
        requirement_analyses = risk_analyzer.run(parsed_reqs)
        
        st.info(f"✅ Analyzed {len(requirement_analyses)} requirements for risk")
        
        # Step 3: Generate scenarios (60%)
        status_text.info("🎯 Step 3/5: Generating test scenarios...")
        progress_bar.progress(60)
        scenario_gen = ScenarioGenerator()
        scenarios = scenario_gen.run(parsed_reqs)
        
        st.info(f"✅ Generated {len(scenarios)} test scenarios")
        
        # Step 4: Generate test cases (80%)
        status_text.info("✍️ Step 4/5: Creating detailed test cases...")
        progress_bar.progress(80)
        tc_generator = TestCaseGenerator()
        test_cases = tc_generator.run(scenarios)
        
        st.info(f"✅ Created {len(test_cases)} test cases")
        
        # Step 5: Validate and generate analytics (100%)
        status_text.info("✅ Step 5/5: Validating and generating analytics...")
        progress_bar.progress(90)
        validator = ValidationAgent()
        test_suite = validator.run(test_cases, parsed_reqs)
        
        st.info(f"✅ Validation complete: {test_suite.coverage_percentage:.1f}% coverage")
        
        # Generate coverage matrix
        coverage_gen = CoverageMatrixGenerator()
        coverage_matrix = coverage_gen.generate_coverage_matrix(test_cases, requirement_analyses)
        
        st.info(f"✅ Coverage matrix: {coverage_matrix.overall_coverage:.1f}% coverage")
        
        traceability_matrix = coverage_gen.generate_traceability_matrix(test_cases, requirement_analyses)
        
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


def display_test_cases() -> None:
    """Display generated test cases."""
    test_suite: TestSuite = st.session_state['test_suite']
    
    st.subheader("📋 Generated Test Cases")
    
    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Test Cases", len(test_suite.test_cases))
    
    with col2:
        avg_coverage = (test_suite.coverage_percentage + st.session_state.get('coverage_matrix', test_suite).overall_coverage) / 2
        st.metric("Coverage", f"{avg_coverage:.1f}%")
    
    with col3:
        st.metric("Requirements", test_suite.total_requirements)
    
    with col4:
        high_risk = sum(1 for analysis in st.session_state.get('requirement_analyses', []) 
                       if analysis.requirement.risk_level == "high")
        st.metric("High Risk", high_risk, delta="Critical" if high_risk > 0 else None)
    
    st.divider()
    
    # Filter options
    col1, col2 = st.columns(2)
    
    with col1:
        filter_type = st.multiselect(
            "Filter by Test Type",
            options=['functional', 'negative', 'edge_case', 'performance', 'security', 'integration'],
            default=[]
        )
    
    with col2:
        filter_priority = st.multiselect(
            "Filter by Priority",
            options=['high', 'medium', 'low'],
            default=[]
        )
    
    # Apply filters
    filtered_cases = test_suite.test_cases
    
    if filter_type:
        filtered_cases = [tc for tc in filtered_cases if tc.test_type in filter_type]
    
    if filter_priority:
        filtered_cases = [tc for tc in filtered_cases if tc.priority in filter_priority]
    
    st.info(f"Showing {len(filtered_cases)} of {len(test_suite.test_cases)} test cases")
    
    # Display test cases
    for idx, test_case in enumerate(filtered_cases, 1):
        with st.expander(f"**{test_case.test_id}** - {test_case.test_type.capitalize()} Test (Priority: {test_case.priority.upper()})"):
            col1, col2 = st.columns([2, 1])
            
            with col1:
                st.markdown(f"**Requirement ID:** {test_case.requirement_id}")
                st.markdown(f"**Type:** {test_case.test_type}")
            
            with col2:
                st.markdown(f"**Priority:** {test_case.priority}")
                st.markdown(f"**Coverage Ref:** {test_case.coverage_reference}")
            
            st.markdown("**Preconditions:**")
            st.write(test_case.preconditions)
            
            st.markdown("**Test Steps:**")
            for i, step in enumerate(test_case.test_steps, 1):
                st.write(f"{i}. {step}")
            
            st.markdown("**Expected Result:**")
            st.success(test_case.expected_result)
            
            st.markdown("**Acceptance Criteria:**")
            st.info(test_case.acceptance_criteria)


def render_analytics_tab() -> None:
    """Render analytics and coverage tab."""
    if 'coverage_matrix' not in st.session_state:
        st.info("👆 Generate test cases first to view analytics")
        return
    
    coverage_matrix = st.session_state['coverage_matrix']
    requirement_analyses = st.session_state['requirement_analyses']
    
    st.subheader("📊 Coverage Overview")
    
    # Coverage metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            "Overall Coverage",
            f"{coverage_matrix.overall_coverage:.1f}%",
            delta=f"{coverage_matrix.covered_requirements}/{coverage_matrix.total_requirements} reqs"
        )
    
    with col2:
        st.metric(
            "Fully Covered",
            coverage_matrix.covered_requirements - coverage_matrix.partially_covered,
            delta="0%" if coverage_matrix.total_requirements == 0 else f"{((coverage_matrix.covered_requirements - coverage_matrix.partially_covered) / coverage_matrix.total_requirements * 100):.0f}%"
        )
    
    with col3:
        st.metric(
            "Partially Covered",
            coverage_matrix.partially_covered,
            delta="None" if coverage_matrix.partially_covered == 0 else None
        )
    
    with col4:
        st.metric(
            "Not Covered",
            coverage_matrix.uncovered_requirements,
            delta="Critical!" if coverage_matrix.uncovered_requirements > 0 else None,
            delta_color="inverse"
        )
    
    st.divider()
    
    # Visualizations
    col1, col2 = st.columns(2)
    
    with col1:
        # Coverage pie chart
        fig_pie = go.Figure(data=[go.Pie(
            labels=['Fully Covered', 'Partially Covered', 'Not Covered'],
            values=[
                coverage_matrix.covered_requirements - coverage_matrix.partially_covered,
                coverage_matrix.partially_covered,
                coverage_matrix.uncovered_requirements
            ],
            marker=dict(colors=['#28a745', '#ffc107', '#dc3545'])
        )])
        fig_pie.update_layout(title="Coverage Distribution")
        st.plotly_chart(fig_pie, use_container_width=True)
    
    with col2:
        # Risk distribution
        risk_counts = {'high': 0, 'medium': 0, 'low': 0}
        for analysis in requirement_analyses:
            risk_level = analysis.requirement.risk_level
            if risk_level in risk_counts:
                risk_counts[risk_level] += 1
        
        fig_bar = go.Figure(data=[go.Bar(
            x=['High Risk', 'Medium Risk', 'Low Risk'],
            y=[risk_counts['high'], risk_counts['medium'], risk_counts['low']],
            marker=dict(color=['#dc3545', '#ffc107', '#28a745'])
        )])
        fig_bar.update_layout(title="Risk Analysis", yaxis_title="Count")
        st.plotly_chart(fig_bar, use_container_width=True)
    
    st.divider()
    
    # Coverage matrix table
    st.subheader("📋 Detailed Coverage Matrix")
    
    # Filter options
    col1, col2 = st.columns(2)
    
    with col1:
        status_filter = st.multiselect(
            "Filter by Status",
            options=['full', 'partial', 'none'],
            default=['full', 'partial', 'none']
        )
    
    with col2:
        sort_by = st.selectbox(
            "Sort by",
            options=['Requirement ID', 'Coverage %', 'Test Count']
        )
    
    # Build dataframe
    coverage_data = []
    for cov in coverage_matrix.requirement_coverage_list:
        if cov.status in status_filter:
            coverage_data.append({
                'Requirement ID': cov.requirement_id,
                'Title': cov.requirement_title[:50] + '...' if len(cov.requirement_title) > 50 else cov.requirement_title,
                'Status': cov.status.upper(),
                'Coverage %': f"{cov.coverage_percentage:.1f}%",
                'Test Count': cov.test_count,
                'Gaps': ', '.join(cov.gaps) if cov.gaps else 'None'
            })
    
    df_coverage = pd.DataFrame(coverage_data)
    
    if not df_coverage.empty:
        # Sort
        if sort_by == 'Requirement ID':
            df_coverage = df_coverage.sort_values('Requirement ID')
        elif sort_by == 'Coverage %':
            df_coverage = df_coverage.sort_values('Coverage %', ascending=False)
        else:
            df_coverage = df_coverage.sort_values('Test Count', ascending=False)
        
        # Style the dataframe
        def highlight_status(row):
            if row['Status'] == 'FULL':
                return ['background-color: #d4edda'] * len(row)
            elif row['Status'] == 'PARTIAL':
                return ['background-color: #fff3cd'] * len(row)
            else:
                return ['background-color: #f8d7da'] * len(row)
        
        styled_df = df_coverage.style.apply(highlight_status, axis=1)
        styled_df = styled_df.set_properties(**{"color": "#111"})
        st.dataframe(styled_df, use_container_width=True, hide_index=True)
    else:
        st.info("No coverage data available")


def render_export_tab() -> None:
    """Render export tab."""
    if 'test_suite' not in st.session_state:
        st.info("👆 Generate test cases first to export")
        return
    
    st.subheader("📥 Export Test Cases & Reports")
    
    test_suite: TestSuite = st.session_state['test_suite']
    coverage_matrix = st.session_state.get('coverage_matrix')
    traceability_matrix = st.session_state.get('traceability_matrix')
    requirement_analyses = st.session_state.get('requirement_analyses', [])
    
    exporter = Exporter()
    
    # Export options
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### 📄 Test Cases")
        
        # JSON export
        if st.button("📦 Export as JSON", use_container_width=True):
            json_data = exporter.export_to_json(test_suite)
            st.download_button(
                label="⬇️ Download JSON",
                data=json_data,
                file_name="test_cases.json",
                mime="application/json",
                use_container_width=True
            )
        
        # CSV export
        if st.button("📊 Export as CSV", use_container_width=True):
            csv_data = exporter.export_to_csv(test_suite)
            st.download_button(
                label="⬇️ Download CSV",
                data=csv_data,
                file_name="test_cases.csv",
                mime="text/csv",
                use_container_width=True
            )
    
    with col2:
        st.markdown("### 📈 Reports (Excel)")
        
        # Coverage Matrix
        if st.button("📋 Coverage Matrix", use_container_width=True):
            if coverage_matrix:
                excel_data = exporter.export_coverage_matrix_excel(coverage_matrix)
                st.download_button(
                    label="⬇️ Download Coverage Matrix",
                    data=excel_data,
                    file_name="coverage_matrix.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
        
        # Traceability Matrix
        if st.button("🔗 Traceability Matrix", use_container_width=True):
            if traceability_matrix:
                excel_data = exporter.export_traceability_matrix_excel(traceability_matrix)
                st.download_button(
                    label="⬇️ Download Traceability Matrix",
                    data=excel_data,
                    file_name="traceability_matrix.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
    
    st.divider()
    
    # Comprehensive Report
    st.markdown("### 📑 Comprehensive Report")
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        if st.button("📊 Generate Complete Excel Report", type="primary", use_container_width=True):
            with st.spinner("Generating comprehensive report..."):
                try:
                    excel_data = exporter.export_comprehensive_report(
                        test_suite,
                        coverage_matrix,
                        traceability_matrix,
                        requirement_analyses
                    )
                    
                    st.success("✅ Report generated successfully!")
                    
                    st.download_button(
                        label="⬇️ Download Complete Report",
                        data=excel_data,
                        file_name="test_case_comprehensive_report.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        type="primary",
                        use_container_width=True
                    )
                except Exception as e:
                    st.error(f"❌ Error generating report: {e}")


def render_execute_tab() -> None:
    """Render test execution tab."""
    if 'test_suite' not in st.session_state:
        st.info("👆 Generate test cases first in the 'Input & Generate' tab")
        return
    
    from agents import PlaywrightScriptGenerator
    from executor import PlaywrightRunner, test_config, ReportGenerator
    
    st.subheader("🎭 Playwright Test Execution")
    
    test_suite: TestSuite = st.session_state['test_suite']
    
    # Configuration
    st.markdown("### ⚙️ Configuration")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**Test Site Settings**")
        st.success(f"✅ URL: {test_config.base_url}")
        st.success(f"✅ Username: {test_config.username}")
        st.info("🌐 Using OrangeHRM Demo Site")
    
    with col2:
        st.markdown("**Execution Settings**")
        headless = st.checkbox("Headless Mode", value=test_config.headless)
        parallel = st.checkbox("Parallel Execution", value=False)
        st.text(f"Timeout: {test_config.timeout}ms")
        st.text(f"Slow Motion: {test_config.slow_mo}ms")
    
    st.divider()
    
    # Step 1: Generate Scripts
    st.markdown("### 📝 Step 1: Generate Playwright Scripts")
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        if st.button("🎬 Generate Playwright Scripts", type="primary", use_container_width=True):
            with st.spinner("Generating Playwright scripts..."):
                try:
                    script_gen = PlaywrightScriptGenerator()
                    result = script_gen.generate_all_scripts(test_suite.test_cases)
                    
                    st.session_state['generated_scripts'] = result
                    st.success(f"✅ Generated {result['total_scripts']} Playwright scripts")
                    
                    # Debug output
                    st.info("📋 Script generation result:")
                    st.json({
                        'total_scripts': result.get('total_scripts'),
                        'output_directory': result.get('output_directory'),
                        'script_count': len(result.get('script_paths', [])),
                    })
                    
                    # Verify files exist
                    missing_files = []
                    for path in result.get('script_paths', []):
                        if not Path(path).exists():
                            missing_files.append(path)
                    
                    if missing_files:
                        st.warning(f"⚠️ {len(missing_files)} script files not found on disk")
                    
                    # Show generated scripts
                    with st.expander("📄 View Generated Scripts"):
                        for idx, script_path in enumerate(result['script_paths'], 1):
                            script_file = Path(script_path)
                            if script_file.exists():
                                st.markdown(f"**Script {idx}: {script_file.name}**")
                                st.code(script_file.read_text(), language='python')
                                st.download_button(
                                    label=f"⬇️ Download {script_file.name}",
                                    data=script_file.read_text(),
                                    file_name=script_file.name,
                                    mime="text/x-python",
                                    key=f"download_{idx}"
                                )
                            else:
                                st.error(f"❌ File not found: {script_path}")
                    
                except Exception as e:
                    st.error(f"❌ Script generation failed: {e}")
                    import traceback
                    st.code(traceback.format_exc())
    
    # Show generated scripts info
    if 'generated_scripts' in st.session_state:
        scripts_info = st.session_state['generated_scripts']
        st.info(f"📁 {scripts_info['total_scripts']} scripts ready in: {scripts_info['output_directory']}")
    
    st.divider()
    
    # Step 2: Execute Tests
    st.markdown("### ▶️ Step 2: Execute Tests")
    
    if 'generated_scripts' not in st.session_state:
        st.warning("⚠️ Generate scripts first before executing")
        return
    
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        if st.button("🚀 Run All Tests", type="primary", use_container_width=True):
            # Validate generated_scripts exists
            if 'generated_scripts' not in st.session_state:
                st.error("❌ No scripts generated. Please generate scripts first.")
                return
            
            scripts_info = st.session_state['generated_scripts']
            
            # Validate script_paths exists and is not empty
            if 'script_paths' not in scripts_info or not scripts_info['script_paths']:
                st.error("❌ No script paths found in generated_scripts")
                st.json(scripts_info)
                return
            
            # Convert to Path objects with validation
            try:
                script_paths = []
                for p in scripts_info['script_paths']:
                    path = Path(p)
                    if path.exists():
                        script_paths.append(path)
                    else:
                        st.warning(f"⚠️ Script not found: {p}")
                
                if not script_paths:
                    st.error("❌ No valid script files found")
                    return
                
                st.info(f"📝 Found {len(script_paths)} valid scripts")
                
            except Exception as e:
                st.error(f"❌ Error processing script paths: {e}")
                st.json(scripts_info)
                return
            
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            with st.spinner("Executing tests..."):
                try:
                    status_text.info("🎭 Initializing Playwright...")
                    progress_bar.progress(10)
                    
                    runner = PlaywrightRunner()
                    
                    status_text.info(f"▶️ Running {len(script_paths)} tests on OrangeHRM...")
                    progress_bar.progress(30)
                    
                    results = runner.run_tests(
                        script_paths, 
                        headless=headless,
                        parallel=parallel
                    )
                    
                    # Check if results contain error
                    if results.get('error'):
                        st.error(f"❌ Execution error: {results['error']}")
                        st.json(results)
                        return
                    
                    progress_bar.progress(80)
                    status_text.info("📊 Generating report...")
                    
                    # Generate report
                    report_gen = ReportGenerator()
                    report_path = report_gen.generate_report(results, "OrangeHRM Test Suite")
                    
                    progress_bar.progress(100)
                    status_text.success("✅ Execution complete!")
                    
                    # Store results
                    st.session_state['test_results'] = results
                    st.session_state['report_path'] = report_path
                    
                    st.rerun()
                    
                except Exception as e:
                    progress_bar.empty()
                    status_text.error(f"❌ Execution failed: {e}")
                    import traceback
                    st.code(traceback.format_exc())
    
    st.divider()
    
    # Step 3: View Results
    if 'test_results' in st.session_state:
        st.markdown("### 📊 Execution Results")
        
        results = st.session_state['test_results']
        
        # Metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Tests", results['total'])
        
        with col2:
            st.metric("✅ Passed", results['passed'], delta=f"{(results['passed']/max(results['total'],1)*100):.0f}%")
        
        with col3:
            st.metric("❌ Failed", results['failed'], delta_color="inverse")
        
        with col4:
            st.metric("Duration", f"{results['duration']:.1f}s")
        
        # Progress bar
        if results['total'] > 0:
            pass_rate = (results['passed'] / results['total']) * 100
            st.progress(pass_rate / 100)
            st.markdown(f"**Pass Rate: {pass_rate:.1f}%**")
        
        # Test details
        st.markdown("### 📋 Test Details")
        
        for test in results.get('tests', []):
            if test['outcome'] == 'passed':
                icon = "✅"
            elif test['outcome'] == 'failed':
                icon = "❌"
            else:
                icon = "⏭️"
            
            with st.expander(f"{icon} {test['name']} - {test['outcome'].upper()}", expanded=(test['outcome']=='failed')):
                st.write(f"**Duration:** {test['duration']:.2f}s")
                
                if test.get('error'):
                    st.error("**Error:**")
                    st.code(test['error'])
        
        # Download report
        st.divider()
        st.markdown("### 📥 Download Report")
        
        if 'report_path' in st.session_state:
            report_path = Path(st.session_state['report_path'])
            
            with open(report_path, 'rb') as f:
                st.download_button(
                    label="📄 Download HTML Report",
                    data=f,
                    file_name=report_path.name,
                    mime="text/html",
                    type="primary",
                    use_container_width=True
                )


if __name__ == "__main__":
    main()
