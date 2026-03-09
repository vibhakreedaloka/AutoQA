"""Test environment configuration and credentials."""

import os
from typing import Dict, Any
from dotenv import load_dotenv
from loguru import logger

load_dotenv()


class TestConfig:
    """Test environment configuration."""
    
    def __init__(self) -> None:
        """Initialize test configuration."""
        # OrangeHRM Demo Site
        self.base_url = os.getenv(
            'TEST_BASE_URL', 
            'https://opensource-demo.orangehrmlive.com/web/index.php/auth/login'
        )
        
        # Default OrangeHRM demo credentials
        self.username = os.getenv('TEST_USERNAME', 'Admin')
        self.password = os.getenv('TEST_PASSWORD', 'admin123')
        
        # Test configuration
        self.timeout = int(os.getenv('PLAYWRIGHT_TIMEOUT', '30000'))  # 30 seconds
        self.headless = os.getenv('PLAYWRIGHT_HEADLESS', 'true').lower() == 'true'
        self.slow_mo = int(os.getenv('PLAYWRIGHT_SLOW_MO', '0'))
        
        # Screenshot settings
        self.screenshot_on_failure = True
        self.video_on_failure = True
        
        self._validate()
    
    def _validate(self) -> None:
        """Validate required credentials are present."""
        if not self.username or not self.password:
            logger.warning("Test credentials not configured. Using defaults for OrangeHRM demo.")
        else:
            logger.info(f"Test environment configured: {self.base_url}")
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert config to dictionary."""
        return {
            'base_url': self.base_url,
            'username': self.username,
            'timeout': self.timeout,
            'headless': self.headless,
            'slow_mo': self.slow_mo
        }


test_config = TestConfig()
