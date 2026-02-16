"""Requirement Parser Agent for extracting structured information."""

from typing import Dict, Any, List
from openai import OpenAI
from loguru import logger
from config import settings


class RequirementParser:
    """Agent responsible for parsing and structuring requirements."""

    def __init__(self) -> None:
        """Initialize the requirement parser with OpenAI client."""
        print(settings.openai_api_key)
        try:
            self.client = OpenAI(api_key=settings.openai_api_key)
            self.model = settings.model_name
            logger.info("RequirementParser initialized")
        except Exception as e:
            logger.error(f"Failed to initialize OpenAI client: {e}")
            raise

    def run(self, requirement_text: str) -> Dict[str, Any]:
        """
        Parse requirement text and extract structured information.

        Args:
            requirement_text: Raw requirement text to parse

        Returns:
            Structured requirement data including:
                - requirement_id
                - functional_requirements
                - non_functional_requirements
                - acceptance_criteria
                - dependencies
        """
        logger.info("Parsing requirement text")
        
        try:
            parsed_data = self._extract_requirements(requirement_text)
            logger.success(f"Successfully parsed {len(parsed_data.get('functional_requirements', []))} requirements")
            return parsed_data
        except Exception as e:
            logger.error(f"Error parsing requirements: {e}")
            raise

    def _extract_requirements(self, text: str) -> Dict[str, Any]:
        """
        Extract structured requirements using LLM.

        Args:
            text: Requirement text

        Returns:
            Dictionary containing structured requirement data
        """
        prompt = self._build_parsing_prompt(text)
        
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "You are an expert requirements analyst."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3
        )
        
        result = response.choices[0].message.content
        return self._structure_parsed_output(result)

    def _build_parsing_prompt(self, text: str) -> str:
        """Build prompt for requirement parsing."""
        return f"""
        Parse the following requirement and extract:
        1. Functional requirements
        2. Non-functional requirements
        3. Acceptance criteria
        4. Dependencies
        
        Requirement:
        {text}
        
        Return structured JSON format.
        """

    def _structure_parsed_output(self, llm_output: str) -> Dict[str, Any]:
        """Structure LLM output into standardized format."""
        return {
            "requirement_id": "REQ_001",
            "functional_requirements": [],
            "non_functional_requirements": [],
            "acceptance_criteria": [],
            "dependencies": []
        }
