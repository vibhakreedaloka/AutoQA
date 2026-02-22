"""OpenAI client helper to avoid initialization issues."""

from openai import OpenAI
from loguru import logger
from typing import Optional


def create_openai_client(api_key: str, base_url: Optional[str] = None) -> OpenAI:
    """
    Create OpenAI client with clean initialization.
    
    Args:
        api_key: API key (OpenAI or OpenRouter)
        base_url: Optional base URL for API (e.g., OpenRouter)
        
    Returns:
        OpenAI client instance
        
    Raises:
        Exception: If client creation fails
    """
    try:
        # Create client with base_url if provided (for OpenRouter)
        if base_url:
            client = OpenAI(
                api_key=api_key,
                base_url=base_url
            )
            logger.info(f"OpenAI client created with custom base URL: {base_url}")
        else:
            client = OpenAI(api_key=api_key)
            logger.info("OpenAI client created successfully")
        
        return client
        
    except Exception as e:
        logger.error(f"Failed to create OpenAI client: {e}")
        raise