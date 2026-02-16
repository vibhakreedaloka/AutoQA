"""Streamlit UI for AI Test Case Generator."""

import streamlit as st
from pathlib import Path
from typing import Optional
import tempfile
from docx import Document
import PyPDF2
from loguru import logger

from config import settings
from agents import RequirementParser, ScenarioGenerator, TestCaseGenerator, ValidationAgent
from models.test_case_schema import TestSuite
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
    
    st.divider()
    
    requirement_text = get_requirement_input()
    
    if requirement_text:
        st.divider()
        
        col1, col2, col3 = st.columns([1, 1, 1])
        
        with col2:
            if st.button("🚀 Generate Test Cases", type="primary", use_container_width=True):
                generate_test_cases(requirement_text)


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
    with st.spinner("🔄 Generating test cases... This may take a moment."):
        try:
            parser = RequirementParser()
            parsed_reqs = parser.run(requirement_text)
            
            scenario_gen = ScenarioGenerator()
            scenarios = scenario_gen.run(parsed_reqs)
            
            tc_generator = TestCaseGenerator()
            test_cases = tc_generator.run(scenarios)
            
            validator = ValidationAgent()
            test_suite = validator.run(test_cases, total_requirements=len(parsed_reqs.get('functional_requirements', [1])))
            
            st.session_state['test_suite'] = test_suite
            
            display_results(test_suite)
            
        except Exception as e:
            st.error(f"❌ Error generating test cases: {e}")
            logger.error(f"Generation error: {e}")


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


if __name__ == "__main__":
    main()
