"""Requirement Parser Agent for extracting structured information."""

import json
import re
from typing import Dict, Any, List
from loguru import logger
from config import settings
from utils.openai_helper import create_openai_client


class RequirementParser:
    """Agent responsible for parsing and structuring requirements."""

    def __init__(self) -> None:
        """Initialize the requirement parser with OpenAI client."""
        self.client = create_openai_client(
            settings.openai_api_key, 
            settings.openai_base_url
        )
        self.model = settings.model_name
        logger.info("RequirementParser initialized")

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
                - edge_cases
        """
        logger.info("Parsing requirement text")
        
        try:
            parsed_data = self._extract_requirements(requirement_text)
            func_reqs = len(parsed_data.get('functional_requirements', []))
            logger.success(f"Successfully parsed {func_reqs} functional requirements")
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
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system", 
                        "content": "You are an expert requirements analyst. Extract structured information from requirements and return valid JSON only."
                    },
                    {"role": "user", "content": prompt}
                ],
                temperature=0.2,
                max_tokens=2000
            )
            
            result = response.choices[0].message.content
            logger.debug(f"LLM raw response length: {len(result)} chars")
            
            return self._parse_llm_response(result, text)
            
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            return self._create_fallback_structure(text)

    def _build_parsing_prompt(self, text: str) -> str:
        """Build prompt for requirement parsing."""
        return f"""Analyze the following requirement document and extract structured information.

Return ONLY a valid JSON object (no markdown formatting, no code blocks, no explanations) with this structure:

{{
  "requirement_id": "extracted or generated requirement ID",
  "title": "requirement title",
  "functional_requirements": [
    "First functional requirement",
    "Second functional requirement"
  ],
  "non_functional_requirements": [
    "First non-functional requirement",
    "Second non-functional requirement"
  ],
  "acceptance_criteria": [
    "First acceptance criterion",
    "Second acceptance criterion"
  ],
  "edge_cases": [
    "First edge case to test",
    "Second edge case to test"
  ],
  "dependencies": [
    "First dependency",
    "Second dependency"
  ]
}}

Extract as many items as you find in each category. Be thorough.

Requirement Document:
{text}

Return JSON only:"""

    def _parse_llm_response(self, llm_output: str, original_text: str) -> Dict[str, Any]:
        """
        Parse LLM response and extract JSON.

        Args:
            llm_output: Raw LLM response
            original_text: Original requirement text (fallback)

        Returns:
            Structured requirement dictionary
        """
        try:
            # Remove markdown code blocks if present
            cleaned = re.sub(r'```json\s*|\s*```', '', llm_output, flags=re.IGNORECASE)
            cleaned = re.sub(r'```\s*|\s*```', '', cleaned)
            cleaned = cleaned.strip()
            
            # Try to find JSON object
            json_match = re.search(r'\{.*\}', cleaned, re.DOTALL)
            
            if json_match:
                parsed = json.loads(json_match.group())
                
                # Validate and normalize structure
                result = {
                    "requirement_id": parsed.get("requirement_id", self._extract_req_id(original_text)),
                    "title": parsed.get("title", "Untitled Requirement"),
                    "functional_requirements": parsed.get("functional_requirements", []),
                    "non_functional_requirements": parsed.get("non_functional_requirements", []),
                    "acceptance_criteria": parsed.get("acceptance_criteria", []),
                    "edge_cases": parsed.get("edge_cases", []),
                    "dependencies": parsed.get("dependencies", [])
                }
                
                # Ensure we have at least some requirements
                if not result["functional_requirements"] and not result["non_functional_requirements"]:
                    logger.warning("No requirements extracted, using fallback")
                    return self._create_fallback_structure(original_text)
                
                logger.info(f"Successfully parsed: {len(result['functional_requirements'])} functional, "
                          f"{len(result['non_functional_requirements'])} non-functional requirements")
                
                return result
            else:
                logger.warning("No JSON found in LLM response")
                return self._create_fallback_structure(original_text)
                
        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing failed: {e}")
            return self._create_fallback_structure(original_text)
        except Exception as e:
            logger.error(f"Unexpected error parsing LLM response: {e}")
            return self._create_fallback_structure(original_text)

    def _extract_req_id(self, text: str) -> str:
        """
        Extract requirement ID from text or generate one.

        Args:
            text: Requirement text

        Returns:
            Requirement ID
        """
        # Look for patterns like REQ-XXX, REQ_XXX, Requirement ID: XXX
        patterns = [
            r'(?:Requirement\s+ID|REQ)[:\s-]+([A-Z0-9\-_]+)',
            r'(REQ[_-][0-9]+[A-Z0-9\-_]*)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).upper()
        
        # Generate ID based on hash of text
        import hashlib
        hash_id = hashlib.md5(text.encode()).hexdigest()[:6].upper()
        return f"REQ_{hash_id}"

    def _create_fallback_structure(self, text: str) -> Dict[str, Any]:
        """
        Create fallback structure when LLM parsing fails.

        Args:
            text: Original requirement text

        Returns:
            Basic structured dictionary
        """
        logger.warning("Using fallback requirement structure")
        
        # Try to extract some basic info from text
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        
        functional_reqs = []
        non_functional_reqs = []
        acceptance_criteria = []
        
        # Simple heuristic parsing
        current_section = None
        for line in lines:
            line_lower = line.lower()
            
            if 'functional requirement' in line_lower:
                current_section = 'functional'
            elif 'non-functional requirement' in line_lower or 'performance' in line_lower or 'security' in line_lower:
                current_section = 'non-functional'
            elif 'acceptance' in line_lower or 'criteria' in line_lower:
                current_section = 'acceptance'
            elif line.startswith(('-', '*', '•', '1.', '2.', '3.')) or line[0].isdigit():
                if current_section == 'functional':
                    functional_reqs.append(line.lstrip('-*•0123456789. '))
                elif current_section == 'non-functional':
                    non_functional_reqs.append(line.lstrip('-*•0123456789. '))
                elif current_section == 'acceptance':
                    acceptance_criteria.append(line.lstrip('-*•0123456789. '))
        
        # If still empty, use the full text as a single requirement
        if not functional_reqs and not non_functional_reqs:
            functional_reqs = [text[:500]]  # First 500 chars as requirement
        
        return {
            "requirement_id": self._extract_req_id(text),
            "title": lines[0] if lines else "Untitled Requirement",
            "functional_requirements": functional_reqs,
            "non_functional_requirements": non_functional_reqs,
            "acceptance_criteria": acceptance_criteria,
            "edge_cases": [],
            "dependencies": []
        }