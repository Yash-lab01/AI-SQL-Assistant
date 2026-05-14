"""
LangChain SQL Agent for AI SQL Assistant.
Uses Ollama (local LLM) to convert natural language to SQL
and execute queries with safety checks.
"""

from langchain_ollama import ChatOllama
from langchain_community.agent_toolkits import create_sql_agent
from langchain_community.utilities import SQLDatabase
from langchain.agents import AgentType

from utils.config import Config
from safety.classifier import classify_query, QueryType
from safety.guard import SafetyGuard, Decision
from safety.sanitizer import sanitize_input
from safety.audit import AuditLogger
from core.schema import SchemaIntrospector


# System prompt template optimized for 7B models — short, structured, directive
SYSTEM_PROMPT = """You are a MySQL SQL expert. Given a natural language question, generate ONLY the SQL query.

RULES:
1. Generate MySQL-compatible SQL only.
2. Use backticks for table/column names with spaces or reserved words.
3. NEVER generate DROP, TRUNCATE, or ALTER DROP statements.
4. Always include a WHERE clause for DELETE and UPDATE statements.
5. For SELECT queries, be specific — avoid SELECT * when possible.
6. Return ONLY the SQL query, no explanations or markdown.

DATABASE SCHEMA:
{schema}
"""


class SQLAssistant:
    """
    Main agent class that orchestrates NL → SQL → Safety → Execute pipeline.
    """

    def __init__(
        self,
        db_manager,
        read_only: bool = None,
        row_limit: int = None,
        model: str = None,
    ):
        """
        Initialize the SQL Assistant.

        Args:
            db_manager: DatabaseManager instance (must be connected).
            read_only: Override read-only mode from config.
            row_limit: Override default row limit from config.
            model: Override Ollama model name from config.
        """
        self.db_manager = db_manager
        self.model_name = model or Config.OLLAMA_MODEL
        self.guard = SafetyGuard(read_only=read_only, row_limit=row_limit)
        self.audit = AuditLogger()
        self.schema_introspector = SchemaIntrospector(db_manager.engine)

        # Initialize Ollama LLM
        self.llm = ChatOllama(
            model=self.model_name,
            base_url=Config.OLLAMA_BASE_URL,
            temperature=0,  # Deterministic SQL generation
        )

        # Get schema for prompt context
        self._schema_summary = self.schema_introspector.get_schema_summary()

    def process_question(self, user_input: str, max_retries: int = 2) -> dict:
        """
        Full pipeline: NL input → sanitize → generate SQL → safety check → execute.

        Args:
            user_input: Natural language question from the user.
            max_retries: Max number of LLM retries on SQL errors.

        Returns:
            dict with keys:
                - 'success': bool
                - 'user_input': original input
                - 'sql': generated SQL (or None)
                - 'query_type': QueryType string
                - 'safety_decision': Decision string
                - 'safety_reason': explanation of safety decision
                - 'explanation': plain-English explanation of the SQL
                - 'result': query result dict (if executed)
                - 'error': error message (if any)
                - 'warnings': list of sanitization warnings
                - 'needs_confirmation': bool (if CONFIRM decision)
                - 'affected_rows_sql': SQL to preview affected rows (if applicable)
        """
        response = {
            "success": False,
            "user_input": user_input,
            "sql": None,
            "query_type": None,
            "safety_decision": None,
            "safety_reason": None,
            "explanation": None,
            "result": None,
            "error": None,
            "warnings": [],
            "needs_confirmation": False,
            "affected_rows_sql": None,
        }

        # Step 1: Sanitize input
        sanitized = sanitize_input(user_input)
        response["warnings"] = sanitized["warnings"]

        if not sanitized["is_safe"]:
            # Log but still proceed — warnings are informational
            pass

        clean_input = sanitized["clean"]
        if not clean_input:
            response["error"] = "Input is empty after sanitization."
            return response

        # Step 2: Generate SQL with retries
        sql = None
        last_error = None

        for attempt in range(max_retries + 1):
            try:
                if attempt == 0:
                    sql = self._generate_sql(clean_input)
                else:
                    # Retry with error context
                    sql = self._generate_sql_with_error(clean_input, sql, last_error)

                if sql:
                    break

            except Exception as e:
                last_error = str(e)
                if attempt == max_retries:
                    response["error"] = f"Failed to generate SQL after {max_retries + 1} attempts: {last_error}"
                    self.audit.log(
                        user_input=user_input,
                        generated_sql=sql,
                        query_type="UNKNOWN",
                        decision="ERROR",
                        result_status="error",
                        error_message=response["error"],
                    )
                    return response

        if not sql:
            response["error"] = "LLM returned empty response."
            return response

        response["sql"] = sql

        # Step 3: Classify and safety check
        safety_result = self.guard.check(sql)
        response["query_type"] = safety_result.query_type.value
        response["safety_decision"] = safety_result.decision.value
        response["safety_reason"] = safety_result.reason
        response["sql"] = safety_result.modified_sql  # May have LIMIT appended

        # Step 4: Generate explanation
        response["explanation"] = self._explain_sql(sql)

        # Log the attempt
        log_id = self.audit.log(
            user_input=user_input,
            generated_sql=response["sql"],
            query_type=response["query_type"],
            decision=response["safety_decision"],
            result_status="pending",
        )

        # Step 5: Act on safety decision
        if safety_result.decision == Decision.BLOCK:
            self.audit.update_status(log_id, "blocked")
            response["error"] = safety_result.reason
            return response

        if safety_result.decision == Decision.CONFIRM:
            response["needs_confirmation"] = True
            response["affected_rows_sql"] = safety_result.affected_rows_sql

            # Preview affected rows if possible
            if safety_result.affected_rows_sql:
                try:
                    preview = self.db_manager.execute_query(safety_result.affected_rows_sql)
                    if preview["rows"]:
                        response["affected_row_count"] = preview["rows"][0][0]
                except Exception:
                    pass

            self.audit.update_status(log_id, "awaiting_confirmation")
            return response

        # Decision is ALLOW — execute
        try:
            result = self.db_manager.execute_query(response["sql"])
            response["result"] = result
            response["success"] = True
            self.audit.update_status(log_id, "success", row_count=result["row_count"])
        except Exception as e:
            error_msg = str(e)
            response["error"] = f"Query execution failed: {error_msg}"
            self.audit.update_status(log_id, "error", error_message=error_msg)

            # Auto-retry on execution error
            if max_retries > 0:
                retry_result = self._retry_on_error(clean_input, response["sql"], error_msg, max_retries - 1)
                if retry_result:
                    return retry_result

        return response

    def execute_confirmed(self, sql: str, user_input: str = None) -> dict:
        """
        Execute a query that was previously confirmed by the user.

        Args:
            sql: The SQL query to execute.
            user_input: Original user input (for audit logging).

        Returns:
            dict with execution results.
        """
        log_id = self.audit.log(
            user_input=user_input,
            generated_sql=sql,
            query_type=classify_query(sql).value,
            decision="CONFIRMED",
            result_status="pending",
        )

        try:
            result = self.db_manager.execute_query(sql)
            self.audit.update_status(log_id, "success", row_count=result["row_count"])
            return {
                "success": True,
                "result": result,
                "error": None,
            }
        except Exception as e:
            error_msg = str(e)
            self.audit.update_status(log_id, "error", error_message=error_msg)
            return {
                "success": False,
                "result": None,
                "error": f"Execution failed: {error_msg}",
            }

    def _generate_sql(self, question: str) -> str:
        """Generate SQL from natural language using Ollama."""
        prompt = SYSTEM_PROMPT.format(schema=self._schema_summary)

        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"Generate SQL for: {question}"},
        ]

        response = self.llm.invoke(messages)
        sql = self._extract_sql(response.content)
        return sql

    def _generate_sql_with_error(self, question: str, failed_sql: str, error: str) -> str:
        """Retry SQL generation with error context for self-correction."""
        prompt = SYSTEM_PROMPT.format(schema=self._schema_summary)

        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"Generate SQL for: {question}"},
            {"role": "assistant", "content": failed_sql or ""},
            {
                "role": "user",
                "content": (
                    f"The previous SQL had an error: {error}\n"
                    "Please fix the SQL and return ONLY the corrected query."
                ),
            },
        ]

        response = self.llm.invoke(messages)
        sql = self._extract_sql(response.content)
        return sql

    def _retry_on_error(self, question: str, failed_sql: str, error: str, retries_left: int) -> dict:
        """Attempt to fix and re-execute a failed query."""
        try:
            fixed_sql = self._generate_sql_with_error(question, failed_sql, error)
            if fixed_sql and fixed_sql != failed_sql:
                safety_result = self.guard.check(fixed_sql)
                if safety_result.decision == Decision.ALLOW:
                    result = self.db_manager.execute_query(safety_result.modified_sql)
                    log_id = self.audit.log(
                        user_input=question,
                        generated_sql=safety_result.modified_sql,
                        query_type=safety_result.query_type.value,
                        decision="ALLOW",
                        result_status="success",
                        row_count=result["row_count"],
                    )
                    return {
                        "success": True,
                        "user_input": question,
                        "sql": safety_result.modified_sql,
                        "query_type": safety_result.query_type.value,
                        "safety_decision": "ALLOW",
                        "safety_reason": "Auto-corrected after error.",
                        "explanation": self._explain_sql(safety_result.modified_sql),
                        "result": result,
                        "error": None,
                        "warnings": [f"⚠️ Original query failed. Auto-corrected on retry."],
                        "needs_confirmation": False,
                        "affected_rows_sql": None,
                    }
        except Exception:
            pass
        return None

    def _explain_sql(self, sql: str) -> str:
        """Generate a plain-English explanation of the SQL query."""
        try:
            messages = [
                {
                    "role": "system",
                    "content": "Explain the following SQL query in one short sentence. Be concise.",
                },
                {"role": "user", "content": sql},
            ]
            response = self.llm.invoke(messages)
            return response.content.strip()
        except Exception:
            return "Unable to generate explanation."

    def _extract_sql(self, llm_output: str) -> str:
        """
        Extract clean SQL from LLM output.
        Handles markdown code blocks, extra text, etc.
        """
        if not llm_output:
            return None

        text = llm_output.strip()

        # Extract from markdown code block
        import re

        code_block = re.search(r"```(?:sql)?\s*\n?(.*?)```", text, re.DOTALL | re.IGNORECASE)
        if code_block:
            return code_block.group(1).strip()

        # If it starts with SELECT/INSERT/UPDATE/DELETE/CREATE/ALTER/SHOW/DESCRIBE
        # then it's likely raw SQL
        first_word = text.split()[0].upper() if text.split() else ""
        sql_keywords = {"SELECT", "INSERT", "UPDATE", "DELETE", "CREATE", "ALTER", "SHOW", "DESCRIBE", "EXPLAIN", "WITH"}
        if first_word in sql_keywords:
            # Take everything up to the first line that doesn't look like SQL
            lines = text.split("\n")
            sql_lines = []
            for line in lines:
                stripped = line.strip()
                if stripped and not stripped.startswith("--") and not stripped.startswith("#"):
                    sql_lines.append(line)
                elif stripped.startswith("--"):
                    continue  # Skip SQL comments
                elif not stripped:
                    sql_lines.append(line)  # Keep blank lines within query
                else:
                    break  # Stop at non-SQL text

            return "\n".join(sql_lines).strip().rstrip(";") + ""

        return text.strip()
