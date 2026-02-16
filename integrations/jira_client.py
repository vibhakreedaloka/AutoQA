"""JIRA integration client for ticket management."""

from typing import Dict, Any, List, Optional
import requests
from loguru import logger
from config import settings
from models.test_case_schema import TestCase


class JiraClient:
    """Client for interacting with JIRA API."""

    def __init__(self) -> None:
        """Initialize JIRA client with configuration."""
        self.base_url = settings.jira_base_url
        self.email = settings.jira_email
        self.api_token = settings.jira_api_token
        self.session = requests.Session()
        
        if self.api_token and self.email:
            self.session.auth = (self.email, self.api_token)
            logger.info("JiraClient initialized with authentication")
        else:
            logger.warning("JiraClient initialized without authentication")

    def fetch_ticket(self, ticket_id: str) -> Optional[Dict[str, Any]]:
        """
        Fetch JIRA ticket details by ID.

        Args:
            ticket_id: JIRA ticket identifier (e.g., PROJ-123)

        Returns:
            Dictionary containing ticket data or None if not found
        """
        logger.info(f"Fetching JIRA ticket: {ticket_id}")
        
        if not self._is_configured():
            logger.error("JIRA client not properly configured")
            return None
        
        try:
            url = f"{self.base_url}/rest/api/3/issue/{ticket_id}"
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            
            ticket_data = response.json()
            logger.success(f"Successfully fetched ticket: {ticket_id}")
            return ticket_data
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to fetch JIRA ticket {ticket_id}: {e}")
            return None

    def push_test_cases(
        self, 
        test_cases: List[TestCase], 
        parent_ticket_id: Optional[str] = None
    ) -> bool:
        """
        Push test cases to JIRA as sub-tasks or test items.

        Args:
            test_cases: List of test cases to push
            parent_ticket_id: Optional parent ticket ID to link test cases

        Returns:
            True if successful, False otherwise
        """
        logger.info(f"Pushing {len(test_cases)} test cases to JIRA")
        
        if not self._is_configured():
            logger.error("JIRA client not properly configured")
            return False
        
        try:
            for test_case in test_cases:
                payload = self._build_test_case_payload(test_case, parent_ticket_id)
                success = self._create_jira_issue(payload)
                
                if not success:
                    logger.warning(f"Failed to create JIRA issue for {test_case.test_id}")
            
            logger.success("Test cases pushed to JIRA successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error pushing test cases to JIRA: {e}")
            return False

    def _is_configured(self) -> bool:
        """Check if JIRA client is properly configured."""
        return bool(self.base_url and self.email and self.api_token)

    def _build_test_case_payload(
        self, 
        test_case: TestCase, 
        parent_id: Optional[str]
    ) -> Dict[str, Any]:
        """
        Build JIRA issue payload from test case.

        Args:
            test_case: TestCase to convert
            parent_id: Optional parent ticket ID

        Returns:
            JIRA API payload dictionary
        """
        description = f"""
        *Preconditions:* {test_case.preconditions}
        
        *Test Steps:*
        {self._format_steps(test_case.test_steps)}
        
        *Expected Result:* {test_case.expected_result}
        
        *Acceptance Criteria:* {test_case.acceptance_criteria}
        """
        
        payload = {
            "fields": {
                "project": {"key": "PROJ"},
                "summary": f"Test Case: {test_case.test_id}",
                "description": description,
                "issuetype": {"name": "Test"},
                "priority": {"name": test_case.priority.capitalize()}
            }
        }
        
        if parent_id:
            payload["fields"]["parent"] = {"key": parent_id}
        
        return payload

    def _format_steps(self, steps: List[str]) -> str:
        """Format test steps for JIRA description."""
        return "\n".join([f"{i+1}. {step}" for i, step in enumerate(steps)])

    def _create_jira_issue(self, payload: Dict[str, Any]) -> bool:
        """
        Create JIRA issue via API.

        Args:
            payload: JIRA API payload

        Returns:
            True if successful, False otherwise
        """
        try:
            url = f"{self.base_url}/rest/api/3/issue"
            response = self.session.post(url, json=payload, timeout=30)
            response.raise_for_status()
            return True
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to create JIRA issue: {e}")
            return False
