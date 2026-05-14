"""
Database connection management for AI SQL Assistant.
Handles MySQL connection via SQLAlchemy with connection pooling.
"""

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from langchain_community.utilities import SQLDatabase

from utils.config import Config


class DatabaseManager:
    """Manages MySQL database connections and provides LangChain SQLDatabase wrapper."""

    def __init__(self):
        self._engine: Engine = None
        self._sql_database: SQLDatabase = None

    def connect(
        self,
        host: str = None,
        port: int = None,
        user: str = None,
        password: str = None,
        database: str = None,
    ) -> bool:
        """
        Establish connection to MySQL database.

        Args:
            host, port, user, password, database: Override Config defaults if provided.

        Returns:
            True if connection successful, False otherwise.

        Raises:
            ConnectionError: If connection fails with details.
        """
        # Update config if overrides provided
        Config.update_from_ui(
            host=host, port=port, user=user, password=password, database=database
        )

        url = Config.get_mysql_url()

        try:
            self._engine = create_engine(
                url,
                pool_size=5,
                max_overflow=10,
                pool_pre_ping=True,  # Auto-reconnect stale connections
                pool_recycle=3600,  # Recycle connections after 1 hour
            )

            # Test the connection
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1"))

            # Create LangChain SQLDatabase wrapper
            self._sql_database = SQLDatabase(engine=self._engine)

            return True

        except Exception as e:
            self._engine = None
            self._sql_database = None
            raise ConnectionError(f"Failed to connect to MySQL: {str(e)}")

    def disconnect(self):
        """Close database connection and dispose engine."""
        if self._engine:
            self._engine.dispose()
            self._engine = None
            self._sql_database = None

    @property
    def engine(self) -> Engine:
        """Get SQLAlchemy engine. Raises if not connected."""
        if self._engine is None:
            raise ConnectionError("Not connected to database. Call connect() first.")
        return self._engine

    @property
    def sql_database(self) -> SQLDatabase:
        """Get LangChain SQLDatabase wrapper. Raises if not connected."""
        if self._sql_database is None:
            raise ConnectionError("Not connected to database. Call connect() first.")
        return self._sql_database

    @property
    def is_connected(self) -> bool:
        """Check if database connection is active."""
        if self._engine is None:
            return False
        try:
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    def execute_query(self, sql: str) -> dict:
        """
        Execute a SQL query and return results.

        Args:
            sql: SQL query string to execute.

        Returns:
            dict with keys:
                - 'columns': list of column names
                - 'rows': list of tuples (row data)
                - 'row_count': number of rows returned/affected
                - 'is_select': whether this was a SELECT query
        """
        with self._engine.connect() as conn:
            result = conn.execute(text(sql))

            if result.returns_rows:
                columns = list(result.keys())
                rows = result.fetchall()
                return {
                    "columns": columns,
                    "rows": [tuple(row) for row in rows],
                    "row_count": len(rows),
                    "is_select": True,
                }
            else:
                conn.commit()
                return {
                    "columns": [],
                    "rows": [],
                    "row_count": result.rowcount,
                    "is_select": False,
                }
