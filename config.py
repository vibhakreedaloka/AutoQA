"""Configuration management for AI Test Case Generator."""

import os
from typing import Optional
from dotenv import load_dotenv
from loguru import logger

load_dotenv()


class Settings:
    """Application settings loaded from environment variables."""

    def __init__(self) -> None:
        """Initialize settings and validate required variables."""
        self.openai_api_key: str = self._get_required_env("OPENAI_API_KEY")
        self.model_name: str = os.getenv("MODEL_NAME", "gpt-4o-mini")
        
        self.jira_base_url: Optional[str] = os.getenv("JIRA_BASE_URL")
        self.jira_email: Optional[str] = os.getenv("JIRA_EMAIL")
        self.jira_api_token: Optional[str] = os.getenv("JIRA_API_TOKEN")
        
        self._validate_settings()
        logger.info("Configuration loaded successfully")

    def _get_required_env(self, key: str) -> str:
        """Get required environment variable or raise error."""
        value = os.getenv(key)
        if not value:
            raise ValueError(f"Required environment variable {key} is not set")
        return value

    def _validate_settings(self) -> None:
        """Validate configuration settings."""
        if not self.openai_api_key.startswith("sk-"):
            logger.warning("OpenAI API key format may be invalid")
        
        if self.jira_base_url and not self.jira_base_url.startswith("https://"):
            logger.warning("JIRA base URL should start with https://")


settings = Settings()
