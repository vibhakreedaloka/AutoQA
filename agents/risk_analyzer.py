"""Risk Analyzer Agent for assessing requirement risk levels."""

import json
import re
from typing import Dict, Any, List
from loguru import logger
from config import settings
from utils.openai_helper import create_openai_client
from models.requirement_schema import (
    Requirement, RequirementAnalysis
)


class RiskAnalyzer:
    """Agent responsible for analyzing and scoring requirement risks."""

    def __init__(self) -> None:
        """Initialize the risk analyzer with OpenAI client."""
        self.client = create_openai_client(
            settings.openai_api_key,
            settings.openai_base_url
        )
        self.model = settings.model_name
        logger.info("RiskAnalyzer initialized")

    def run(self, parsed_requirements: Dict[str, Any]) -> List[RequirementAnalysis]:
        """
        Analyze requirements and generate risk assessments.

        Args:
            parsed_requirements: Structured requirement data

        Returns:
            List of RequirementAnalysis objects with risk scores
        """
        logger.info("Analyzing requirement risks")
        
        try:
            analyses = self._analyze_requirements(parsed_requirements)
            logger.success(f"Risk analysis complete for {len(analyses)} requirements")
            return analyses
        except Exception as e:
            logger.error(f"Error analyzing risks: {e}")
            raise

    def _analyze_requirements(
        self, 
        parsed_requirements: Dict[str, Any]
    ) -> List[RequirementAnalysis]:
        """
        Analyze each requirement for risk factors.

        Args:
            parsed_requirements: Parsed requirement data

        Returns:
            List of RequirementAnalysis objects
        """
        analyses = []
        
        func_reqs = parsed_requirements.get('functional_requirements', [])
        non_func_reqs = parsed_requirements.get('non_functional_requirements', [])
        edge_cases = parsed_requirements.get('edge_cases', [])
        all_reqs = func_reqs + non_func_reqs + edge_cases
        
        for idx, req_text in enumerate(all_reqs):
            try:
                analysis = self._analyze_single_requirement(
                    req_text, 
                    idx,
                    parsed_requirements
                )
                analyses.append(analysis)
            except Exception as e:
                logger.warning(f"Failed to analyze requirement {idx}: {e}")
                # Create fallback analysis
                analyses.append(self._create_fallback_analysis(req_text, idx))
        
        return analyses

    def _analyze_single_requirement(
        self,
        req_text: str,
        index: int,
        context: Dict[str, Any]
    ) -> RequirementAnalysis:
        """
        Analyze a single requirement using LLM.

        Args:
            req_text: Requirement text
            index: Requirement index
            context: Additional context

        Returns:
            RequirementAnalysis object
        """
        prompt = self._build_risk_analysis_prompt(req_text, context)
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert risk analyst for software requirements. Analyze requirements and assess risk, priority, impact, and complexity. Return valid JSON only."
                    },
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,
                max_tokens=1000
            )
            
            result = response.choices[0].message.content
            return self._parse_risk_analysis(result, req_text, index)
            
        except Exception as e:
            logger.error(f"LLM risk analysis failed: {e}")
            return self._create_fallback_analysis(req_text, index)

    def _build_risk_analysis_prompt(
        self, 
        req_text: str, 
        context: Dict[str, Any]
    ) -> str:
        """Build prompt for risk analysis."""
        return f"""Analyze the following requirement and assess its risk profile.

Requirement: {req_text}

Consider these factors:
1. Business Impact (how critical is this to business operations?)
2. Technical Complexity (how difficult to implement/test?)
3. Security Sensitivity (does it involve sensitive data/operations?)
4. Frequency of Use (how often will users interact with this?)
5. Dependencies (does it depend on other systems/components?)

Return ONLY valid JSON (no markdown, no code blocks, no explanations) with this structure:

{{
  "risk_level": "high|medium|low",
  "priority": "p0|p1|p2|p3",
  "impact": "critical|high|medium|low",
  "complexity": "high|medium|low",
  "risk_score": 0-100,
  "risk_factors": [
    "List of factors contributing to risk"
  ],
  "recommended_test_count": 1-10,
  "estimated_effort_hours": 0.5-20,
  "security_sensitive": true/false,
  "frequency_of_use": "daily|weekly|monthly|rare"
}}

Guidelines:
- P0 = Critical must-have (e.g., authentication, payment)
- P1 = High priority should-have (e.g., core features)
- P2 = Medium priority could-have (e.g., nice-to-have features)
- P3 = Low priority won't-have-now (e.g., cosmetic improvements)

Return JSON only:"""

    def _parse_risk_analysis(
        self,
        llm_output: str,
        req_text: str,
        index: int
    ) -> RequirementAnalysis:
        """Parse LLM response into RequirementAnalysis."""
        try:
            # Clean and parse JSON
            cleaned = re.sub(r'```json\s*|\s*```', '', llm_output, flags=re.IGNORECASE)
            cleaned = re.sub(r'```\s*|\s*```', '', cleaned).strip()
            
            json_match = re.search(r'\{.*\}', cleaned, re.DOTALL)
            if json_match:
                parsed = json.loads(json_match.group())
                
                # Create Requirement object with string values
                requirement = Requirement(
                    requirement_id=f"REQ_{index+1:03d}",
                    title=req_text[:100],
                    description=req_text,
                    risk_level=parsed.get('risk_level', 'medium'),
                    priority=parsed.get('priority', 'p2'),
                    impact=parsed.get('impact', 'medium'),
                    complexity=parsed.get('complexity', 'medium'),
                    security_sensitive=parsed.get('security_sensitive', False),
                    frequency_of_use=parsed.get('frequency_of_use', 'medium')
                )
                
                # Create analysis
                analysis = RequirementAnalysis(
                    requirement=requirement,
                    risk_score=float(parsed.get('risk_score', 50.0)),
                    risk_factors=parsed.get('risk_factors', []),
                    recommended_test_count=int(parsed.get('recommended_test_count', 3)),
                    estimated_effort_hours=float(parsed.get('estimated_effort_hours', 2.0))
                )
                
                logger.debug(f"Parsed risk analysis for REQ_{index+1:03d}")
                return analysis
            else:
                logger.warning("No JSON found in risk analysis response")
                return self._create_fallback_analysis(req_text, index)
                
        except (json.JSONDecodeError, ValueError) as e:
            logger.error(f"Failed to parse risk analysis: {e}")
            return self._create_fallback_analysis(req_text, index)

    def _create_fallback_analysis(
        self, 
        req_text: str, 
        index: int
    ) -> RequirementAnalysis:
        """
        Create fallback analysis using heuristics.

        Args:
            req_text: Requirement text
            index: Requirement index

        Returns:
            RequirementAnalysis object
        """
        logger.warning(f"Using fallback risk analysis for requirement {index}")
        
        # Simple heuristic-based risk assessment
        risk_keywords = {
            'high': ['payment', 'security', 'authentication', 'authorization', 
                    'login', 'password', 'credit card', 'personal data', 'critical',
                    'financial', 'transaction', 'user data', 'encryption'],
            'medium': ['user', 'data', 'process', 'validation', 'notification',
                      'email', 'report', 'search', 'filter'],
            'low': ['display', 'ui', 'cosmetic', 'tooltip', 'color', 'theme',
                   'icon', 'layout', 'style']
        }
        
        req_lower = req_text.lower()
        risk_level = "medium"
        priority = "p2"
        impact = "medium"
        risk_score = 50.0
        recommended_tests = 3
        effort_hours = 2.0
        risk_factors = ["Heuristic-based analysis"]
        
        # Check for high-risk keywords
        if any(keyword in req_lower for keyword in risk_keywords['high']):
            risk_level = "high"
            priority = "p0"
            impact = "critical"
            risk_score = 80.0
            recommended_tests = 5
            effort_hours = 4.0
            risk_factors.append("Contains high-risk keywords")
        elif any(keyword in req_lower for keyword in risk_keywords['low']):
            risk_level = "low"
            priority = "p3"
            impact = "low"
            risk_score = 20.0
            recommended_tests = 2
            effort_hours = 1.0
            risk_factors.append("Contains low-risk keywords")
        else:
            risk_factors.append("No specific risk indicators found")
        
        # Check for security indicators
        security_sensitive = any(
            word in req_lower 
            for word in ['security', 'password', 'encryption', 'auth', 'token', 'private']
        )
        
        if security_sensitive:
            risk_factors.append("Security-sensitive requirement")
            if risk_level != "high":
                risk_level = "high"
                risk_score = max(risk_score, 70.0)
                recommended_tests = max(recommended_tests, 4)
        
        requirement = Requirement(
            requirement_id=f"REQ_{index+1:03d}",
            title=req_text[:100] if len(req_text) > 100 else req_text,
            description=req_text,
            risk_level=risk_level,
            priority=priority,
            impact=impact,
            complexity="medium",
            security_sensitive=security_sensitive,
            frequency_of_use="medium"
        )
        
        return RequirementAnalysis(
            requirement=requirement,
            risk_score=risk_score,
            risk_factors=risk_factors,
            recommended_test_count=recommended_tests,
            estimated_effort_hours=effort_hours
        )
