"""
Chat interface component for AI SQL Assistant.
Renders the chat-style conversation with message bubbles,
SQL display, safety warnings, and confirmation dialogs.
"""

import streamlit as st


def render_chat():
    """Render the chat message history from session state."""
    if "messages" not in st.session_state:
        st.session_state.messages = []

    for msg in st.session_state.messages:
        render_message(msg)


def render_message(msg: dict):
    """
    Render a single chat message.

    Message types:
        - user: User's natural language question
        - assistant: Full response (SQL + explanation + results)
        - warning: Safety warning
        - error: Error message
        - info: Informational message
    """
    role = msg.get("role", "assistant")
    content = msg.get("content", "")

    if role == "user":
        with st.chat_message("user", avatar="👤"):
            st.markdown(content)

    elif role == "assistant":
        with st.chat_message("assistant", avatar="🤖"):
            # SQL display
            if msg.get("sql"):
                st.markdown("**Generated SQL:**")
                st.code(msg["sql"], language="sql")

            # Explanation
            if msg.get("explanation"):
                st.markdown(f"💡 *{msg['explanation']}*")

            # Safety decision
            if msg.get("safety_decision"):
                decision = msg["safety_decision"]
                if decision == "BLOCK":
                    st.error(f"🛑 **Blocked:** {msg.get('safety_reason', '')}")
                elif decision == "CONFIRM":
                    st.warning(f"⚠️ **Requires Confirmation:** {msg.get('safety_reason', '')}")
                elif decision == "ALLOW":
                    st.success(f"✅ {msg.get('query_type', 'READ')} query — safe to execute.")

            # Warnings
            if msg.get("warnings"):
                for w in msg["warnings"]:
                    st.warning(w)

            # Results (rendered by results module)
            if msg.get("result"):
                from ui.results import render_results
                render_results(msg["result"])

            # Error
            if msg.get("error") and msg.get("safety_decision") != "BLOCK":
                st.error(msg["error"])

    elif role == "warning":
        with st.chat_message("assistant", avatar="⚠️"):
            st.warning(content)

    elif role == "error":
        with st.chat_message("assistant", avatar="❌"):
            st.error(content)

    elif role == "info":
        with st.chat_message("assistant", avatar="ℹ️"):
            st.info(content)


def add_user_message(content: str):
    """Add a user message to the chat history."""
    st.session_state.messages.append({"role": "user", "content": content})


def add_assistant_message(response: dict):
    """
    Add an assistant response to the chat history.

    Args:
        response: dict from SQLAssistant.process_question()
    """
    msg = {
        "role": "assistant",
        "content": "",
        "sql": response.get("sql"),
        "explanation": response.get("explanation"),
        "safety_decision": response.get("safety_decision"),
        "safety_reason": response.get("safety_reason"),
        "query_type": response.get("query_type"),
        "warnings": response.get("warnings"),
        "result": response.get("result"),
        "error": response.get("error"),
    }
    st.session_state.messages.append(msg)


def render_confirmation_dialog(response: dict) -> bool:
    """
    Render a confirmation dialog for write/DDL operations.

    Args:
        response: dict from SQLAssistant.process_question()

    Returns:
        True if user confirmed, False if declined, None if pending.
    """
    st.warning(f"⚠️ **{response.get('safety_reason', 'This operation will modify data.')}**")

    if response.get("sql"):
        st.code(response["sql"], language="sql")

    if response.get("affected_row_count") is not None:
        st.info(f"📊 This will affect **{response['affected_row_count']}** row(s).")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅ Confirm & Execute", type="primary", key="confirm_btn", use_container_width=True):
            return True
    with col2:
        if st.button("❌ Cancel", key="cancel_btn", use_container_width=True):
            return False

    return None
