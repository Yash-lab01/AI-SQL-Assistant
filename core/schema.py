"""
Schema introspection for AI SQL Assistant.
Extracts table/column metadata from MySQL to provide context to the LLM.
"""

from sqlalchemy import inspect
from sqlalchemy.engine import Engine
from typing import Optional


class SchemaIntrospector:
    """Introspects MySQL database schema for LLM context."""

    def __init__(self, engine: Engine):
        self._engine = engine
        self._inspector = inspect(engine)

    def get_table_names(self) -> list[str]:
        """Return list of all table names in the database."""
        return self._inspector.get_table_names()

    def get_table_info(self, table_name: str) -> dict:
        """
        Get detailed info for a specific table.

        Returns:
            dict with keys: name, columns, primary_keys, foreign_keys
        """
        columns = []
        for col in self._inspector.get_columns(table_name):
            columns.append(
                {
                    "name": col["name"],
                    "type": str(col["type"]),
                    "nullable": col.get("nullable", True),
                    "default": str(col.get("default", "")) if col.get("default") else None,
                }
            )

        pk = self._inspector.get_pk_constraint(table_name)
        primary_keys = pk.get("constrained_columns", []) if pk else []

        foreign_keys = []
        for fk in self._inspector.get_foreign_keys(table_name):
            foreign_keys.append(
                {
                    "columns": fk["constrained_columns"],
                    "referred_table": fk["referred_table"],
                    "referred_columns": fk["referred_columns"],
                }
            )

        return {
            "name": table_name,
            "columns": columns,
            "primary_keys": primary_keys,
            "foreign_keys": foreign_keys,
        }

    def get_full_schema(self) -> list[dict]:
        """Get schema info for all tables in the database."""
        tables = []
        for table_name in self.get_table_names():
            tables.append(self.get_table_info(table_name))
        return tables

    def get_schema_summary(self) -> str:
        """
        Generate a concise schema summary string for the LLM prompt.
        Formatted to be token-efficient for small context windows.
        """
        lines = []
        for table in self.get_full_schema():
            col_strs = []
            for col in table["columns"]:
                col_str = f"{col['name']} ({col['type']})"
                if col["name"] in table["primary_keys"]:
                    col_str += " PK"
                if not col["nullable"]:
                    col_str += " NOT NULL"
                col_strs.append(col_str)

            lines.append(f"Table: {table['name']}")
            lines.append(f"  Columns: {', '.join(col_strs)}")

            if table["foreign_keys"]:
                fk_strs = []
                for fk in table["foreign_keys"]:
                    fk_strs.append(
                        f"{','.join(fk['columns'])} -> {fk['referred_table']}({','.join(fk['referred_columns'])})"
                    )
                lines.append(f"  Foreign Keys: {', '.join(fk_strs)}")

            lines.append("")

        return "\n".join(lines)

    def get_sample_rows(self, table_name: str, limit: int = 3) -> Optional[list[dict]]:
        """
        Get sample rows from a table to help LLM understand data format.

        Args:
            table_name: Name of the table.
            limit: Number of sample rows to fetch.

        Returns:
            List of dicts (column_name -> value), or None on error.
        """
        try:
            from sqlalchemy import text

            with self._engine.connect() as conn:
                result = conn.execute(
                    text(f"SELECT * FROM `{table_name}` LIMIT :limit"),
                    {"limit": limit},
                )
                columns = list(result.keys())
                rows = result.fetchall()
                return [dict(zip(columns, row)) for row in rows]
        except Exception:
            return None
