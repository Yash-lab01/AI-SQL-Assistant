"""
Sidebar component for AI SQL Assistant.
Handles MySQL connection form and safety settings.
"""

import streamlit as st
from core.database import DatabaseManager


def render_sidebar(db_manager: DatabaseManager) -> dict:
    """
    Render the sidebar with connection form and settings.

    Args:
        db_manager: DatabaseManager instance.

    Returns:
        dict with sidebar state:
            - 'connected': bool
            - 'read_only': bool
            - 'row_limit': int
    """
    with st.sidebar:
        st.markdown("## 🔌 Database Connection")

        # Connection status indicator
        if db_manager.is_connected:
            st.success("✅ Connected to MySQL")
        else:
            st.warning("⚠️ Not connected")

        # Connection form
        with st.expander("Connection Settings", expanded=not db_manager.is_connected):
            host = st.text_input("Host", value=st.session_state.get("db_host", "localhost"), key="input_host")
            port = st.number_input("Port", value=st.session_state.get("db_port", 3306), min_value=1, max_value=65535, key="input_port")
            user = st.text_input("Username", value=st.session_state.get("db_user", "root"), key="input_user")
            password = st.text_input("Password", type="password", value=st.session_state.get("db_password", ""), key="input_password")
            database = st.text_input("Database", value=st.session_state.get("db_database", ""), key="input_database")

            col1, col2 = st.columns(2)
            with col1:
                if st.button("🔗 Connect", use_container_width=True, type="primary"):
                    try:
                        db_manager.connect(
                            host=host,
                            port=int(port),
                            user=user,
                            password=password,
                            database=database,
                        )
                        # Save to session state
                        st.session_state.db_host = host
                        st.session_state.db_port = int(port)
                        st.session_state.db_user = user
                        st.session_state.db_password = password
                        st.session_state.db_database = database
                        st.success("Connected!")
                        st.rerun()
                    except ConnectionError as e:
                        st.error(f"Connection failed: {e}")
            with col2:
                if st.button("❌ Disconnect", use_container_width=True):
                    db_manager.disconnect()
                    st.rerun()

        # Safety settings
        st.markdown("---")
        st.markdown("## 🛡️ Safety Settings")

        read_only = st.toggle(
            "Read-Only Mode",
            value=st.session_state.get("read_only", False),
            help="When enabled, only SELECT queries are allowed.",
            key="toggle_read_only",
        )
        st.session_state.read_only = read_only

        row_limit = st.slider(
            "Row Limit",
            min_value=10,
            max_value=1000,
            value=st.session_state.get("row_limit", 100),
            step=10,
            help="Maximum rows returned by SELECT queries.",
            key="slider_row_limit",
        )
        st.session_state.row_limit = row_limit

        # Schema info
        if db_manager.is_connected:
            st.markdown("---")
            st.markdown("## 📊 Database Schema")

            try:
                from core.schema import SchemaIntrospector

                introspector = SchemaIntrospector(db_manager.engine)
                tables = introspector.get_table_names()

                if tables:
                    for table in tables:
                        with st.expander(f"📋 {table}"):
                            info = introspector.get_table_info(table)
                            for col in info["columns"]:
                                pk_badge = " 🔑" if col["name"] in info["primary_keys"] else ""
                                nullable = "" if col["nullable"] else " (NOT NULL)"
                                st.markdown(
                                    f"- `{col['name']}` *{col['type']}*{pk_badge}{nullable}"
                                )
                            if info["foreign_keys"]:
                                st.markdown("**Foreign Keys:**")
                                for fk in info["foreign_keys"]:
                                    st.markdown(
                                        f"- {', '.join(fk['columns'])} → "
                                        f"{fk['referred_table']}({', '.join(fk['referred_columns'])})"
                                    )
                else:
                    st.info("No tables found in the database.")
            except Exception as e:
                st.error(f"Error loading schema: {e}")

        # Audit stats
        st.markdown("---")
        st.markdown("## 📈 Session Stats")
        try:
            from safety.audit import AuditLogger

            audit = AuditLogger()
            stats = audit.get_stats()
            col1, col2 = st.columns(2)
            with col1:
                st.metric("Total Queries", stats["total_queries"])
            with col2:
                blocked = stats["by_decision"].get("BLOCK", 0)
                st.metric("Blocked", blocked)
        except Exception:
            st.caption("No audit data yet.")

    return {
        "connected": db_manager.is_connected,
        "read_only": read_only,
        "row_limit": row_limit,
    }
