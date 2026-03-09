"""Pytest configuration and shared fixtures for Playwright tests."""

import pytest
from playwright.sync_api import Page
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


@pytest.fixture(scope="function")
def orangehrm_login(page: Page):
    """
    Login to OrangeHRM before each test.
    
    This fixture:
    1. Navigates to OrangeHRM login page
    2. Logs in with credentials from .env
    3. Waits for dashboard to load
    4. Returns authenticated page object
    """
    username = os.getenv('TEST_USERNAME', 'Admin')
    password = os.getenv('TEST_PASSWORD', 'admin123')
    base_url = os.getenv('TEST_BASE_URL', 'https://opensource-demo.orangehrmlive.com/web/index.php/auth/login')
    
    # Navigate to login page
    page.goto(base_url)
    page.wait_for_load_state('networkidle')
    
    # Fill login credentials
    page.fill('input[name="username"]', username)
    page.fill('input[name="password"]', password)
    
    # Click login button
    page.click('button[type="submit"]')
    
    # Wait for dashboard
    page.wait_for_url('**/dashboard/**', timeout=30000)
    
    yield page
    
    # Cleanup (optional - logout after test)
    # Uncomment if you want to logout after each test
    # try:
    #     page.click('.oxd-userdropdown-tab')
    #     page.click('a:has-text("Logout")')
    # except:
    #     pass


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    """Configure browser context with custom settings."""
    return {
        **browser_context_args,
        "viewport": {
            "width": 1920,
            "height": 1080,
        },
        "ignore_https_errors": True,
    }