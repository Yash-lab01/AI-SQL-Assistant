"""
Configuration management for AI SQL Assistant.
Loads settings from .env file and provides defaults.
"""

import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Central configuration class."""

    # MySQL
    MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "")

    # Ollama
    OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral:7b")

    # Safety
    READ_ONLY_MODE = os.getenv("READ_ONLY_MODE", "false").lower() == "true"
    DEFAULT_ROW_LIMIT = int(os.getenv("DEFAULT_ROW_LIMIT", "100"))

    # Audit
    AUDIT_DB_PATH = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "data",
        "audit.db",
    )

    @classmethod
    def get_mysql_url(cls) -> str:
        """Build MySQL connection URL for SQLAlchemy."""
        return (
            f"mysql+pymysql://{cls.MYSQL_USER}:{cls.MYSQL_PASSWORD}"
            f"@{cls.MYSQL_HOST}:{cls.MYSQL_PORT}/{cls.MYSQL_DATABASE}"
        )

    @classmethod
    def update_from_ui(
        cls,
        host: str = None,
        port: int = None,
        user: str = None,
        password: str = None,
        database: str = None,
        read_only: bool = None,
        row_limit: int = None,
        model: str = None,
    ):
        """Update config from Streamlit UI inputs."""
        if host is not None:
            cls.MYSQL_HOST = host
        if port is not None:
            cls.MYSQL_PORT = port
        if user is not None:
            cls.MYSQL_USER = user
        if password is not None:
            cls.MYSQL_PASSWORD = password
        if database is not None:
            cls.MYSQL_DATABASE = database
        if read_only is not None:
            cls.READ_ONLY_MODE = read_only
        if row_limit is not None:
            cls.DEFAULT_ROW_LIMIT = row_limit
        if model is not None:
            cls.OLLAMA_MODEL = model
