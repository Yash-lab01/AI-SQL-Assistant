"""
Query Explainer for AI SQL Assistant.
Generates plain-English explanations of SQL queries.
"""

from langchain_ollama import ChatOllama
from utils.config import Config


class QueryExplainer:
    """Generates human-readable explanations of SQL queries using the local LLM."""

    def __init__(self, model: str = None):
        self.llm = ChatOllama(
            model=model or Config.OLLAMA_MODEL,
            base_url=Config.OLLAMA_BASE_URL,
            temperature=0,
        )

    def explain(self, sql: str) -> str:
        """
        Generate a plain-English explanation of a SQL query.

        Args:
            sql: SQL query string.

        Returns:
            Human-readable explanation string.
        """
        if not sql or not sql.strip():
            return "No SQL to explain."

        try:
            messages = [
                {
                    "role": "system",
                    "content": (
                        "You are a SQL tutor. Explain the following SQL query in simple, "
                        "non-technical English. Keep it to 1-2 sentences. "
                        "Start with 'This query...'"
                    ),
                },
                {"role": "user", "content": sql},
            ]

            response = self.llm.invoke(messages)
            return response.content.strip()

        except Exception as e:
            return f"Unable to generate explanation: {str(e)}"
