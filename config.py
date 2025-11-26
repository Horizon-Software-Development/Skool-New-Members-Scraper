"""
Centralized configuration for Skool Scraper.

All configuration values are loaded from environment variables.
Create a .env file based on .env.example to configure the application.
"""

import os
from dotenv import load_dotenv
from typing import List

# Load environment variables from .env file
load_dotenv()


class DatabaseConfig:
    """Database connection configuration."""
    
    HOST = os.getenv("DB_HOST", "")
    PORT = os.getenv("DB_PORT", "5432")
    NAME = os.getenv("DB_NAME", "postgres")
    USER = os.getenv("DB_USER", "")
    PASSWORD = os.getenv("DB_PASSWORD", "")
    
    @classmethod
    def get_connection_string(cls) -> str:
        """Get PostgreSQL connection string."""
        return f"host={cls.HOST} port={cls.PORT} dbname={cls.NAME} user={cls.USER} password={cls.PASSWORD}"
    
    @classmethod
    def get_connection_params(cls) -> dict:
        """Get connection parameters as dictionary."""
        return {
            "host": cls.HOST,
            "port": cls.PORT,
            "dbname": cls.NAME,
            "user": cls.USER,
            "password": cls.PASSWORD,
        }


class SkoolConfig:
    """Skool authentication and scraping configuration."""
    
    EMAIL = os.getenv("SKOOL_EMAIL", "")
    PASSWORD = os.getenv("SKOOL_PASSWORD", "")
    GROUP_NAME = os.getenv("SKOOL_GROUP_NAME", "automation-masters")
    BASE_URL = "https://www.skool.com"
    
    @classmethod
    def get_members_url(cls) -> str:
        """Get the members page URL for the configured group."""
        return f"{cls.BASE_URL}/{cls.GROUP_NAME}/-/members"
    
    @classmethod
    def get_profile_url(cls, username: str) -> str:
        """Get the profile URL for a username."""
        return f"{cls.BASE_URL}/@{username}"


class DiscordConfig:
    """Discord webhook configuration."""
    
    # Main webhook URLs (comma-separated string)
    _webhook_urls_str = os.getenv("DISCORD_WEBHOOK_URLS", "")
    DETAILED_WEBHOOK_URL = os.getenv("DISCORD_DETAILED_WEBHOOK_URL", "")
    
    @classmethod
    def get_webhook_urls(cls) -> List[str]:
        """
        Get list of Discord webhook URLs.
        Returns empty list if not configured.
        """
        if not cls._webhook_urls_str:
            return []
        # Split by comma and strip whitespace
        urls = [url.strip() for url in cls._webhook_urls_str.split(",")]
        # Filter out empty strings
        return [url for url in urls if url]
    
    @classmethod
    def is_enabled(cls) -> bool:
        """Check if Discord notifications are enabled."""
        return bool(cls.get_webhook_urls() or cls.DETAILED_WEBHOOK_URL)


class SeleniumConfig:
    """Selenium/WebDriver configuration."""
    
    USE_SELENIUM_GRID = os.getenv("USE_SELENIUM_GRID", "true").lower() == "true"
    SELENIUM_HUB_URL = os.getenv("SELENIUM_HUB_URL", "http://selenium:4444/wd/hub")
    USER_DATA_DIR = os.getenv("USER_DATA_DIR", "/app/data/chrome_profile")
    USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36"


class LoggingConfig:
    """Logging configuration."""
    
    LOG_DIR = os.getenv("LOG_DIR", "/app/logs")
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    
    @classmethod
    def get_log_file_path(cls, script_name: str) -> str:
        """Get the log file path for a script."""
        return os.path.join(cls.LOG_DIR, f"{script_name}.log")


class AppConfig:
    """Application-wide configuration."""
    
    # Timeouts
    SCRIPT_TIMEOUT = 3600  # 1 hour in seconds
    SELENIUM_GRID_WAIT_TIME = 30  # seconds to wait for Selenium Grid
    
    # Retry settings
    MAX_PAGE_RETRIES = 3
    MAX_CONSECUTIVE_ERRORS = 10
    
    # Rate limiting
    MIN_DELAY_BETWEEN_PAGES = 3  # seconds
    MAX_DELAY_BETWEEN_PAGES = 8  # seconds
    MIN_DELAY_BETWEEN_MEMBERS = 1  # seconds
    MAX_DELAY_BETWEEN_MEMBERS = 6  # seconds
    
    # Batch processing
    PAYMENT_CHECK_BATCH_SIZE = 10


# Convenience access to all configs
DB = DatabaseConfig
SKOOL = SkoolConfig
DISCORD = DiscordConfig
SELENIUM = SeleniumConfig
LOGGING = LoggingConfig
APP = AppConfig

