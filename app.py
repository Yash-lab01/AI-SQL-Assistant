"""
AI SQL Assistant — Main Streamlit Application.
Natural Language to SQL with safety guardrails.
"""

import streamlit as st
from core.database import DatabaseManager
from core.agent import SQLAssistant
from ui.sidebar import render_sidebar
from ui.chat import render_chat, add_user_message, add_assistant_message, render_confirmation_dialog


# ── Page Config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AI SQL Assistant",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
    /* Main header */
    .main-header {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem 2rem;
        border-radius: 12px;
        margin-bottom: 1.5rem;
        color: white;
    }
    .main-header h1 {
        margin: 0;
        font-size: 1.8rem;
        font-weight: 700;
    }
    .main-header p {
        margin: 0.3rem 0 0 0;
        opacity: 0.85;
        font-size: 0.95rem;
    }

    /* Chat input styling */
    .stChatInput {
        border-radius: 12px;
    }

    /* Safety badges */
    .safety-allow { color: #22c55e; font-weight: bold; }
    .safety-confirm { color: #f59e0b; font-weight: bold; }
    .safety-block { color: #ef4444; font-weight: bold; }

    /* Sidebar tweaks */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%);
    }

    /* Code block styling */
    .stCodeBlock {
        border-radius: 8px;
    }
</style>
""", unsafe_allow_html=True)


# ── Session State Init ───────────────────────────────────────────────────────
if "db_manager" not in st.session_state:
    st.session_state.db_manager = DatabaseManager()

if "messages" not in st.session_state:
    st.session_state.messages = []

if "pending_confirmation" not in st.session_state:
    st.session_state.pending_confirmation = None

if "assistant" not in st.session_state:
    st.session_state.assistant = None

db_manager = st.session_state.db_manager


# ── Sidebar ──────────────────────────────────────────────────────────────────
sidebar_state = render_sidebar(db_manager)


# ── Main Content ─────────────────────────────────────────────────────────────
st.markdown("""
<div class="main-header">
    <h1>🤖 AI SQL Assistant</h1>
    <p>Ask questions in natural language — I'll generate and execute safe SQL queries.</p>
</div>
""", unsafe_allow_html=True)


# ── Initialize assistant when connected ──────────────────────────────────────
if db_manager.is_connected and st.session_state.assistant is None:
    try:
        st.session_state.assistant = SQLAssistant(
            db_manager=db_manager,
            read_only=sidebar_state["read_only"],
            row_limit=sidebar_state["row_limit"],
        )
    except Exception as e:
        st.error(f"Failed to initialize assistant: {e}")

# Update assistant settings if they changed
if st.session_state.assistant:
    st.session_state.assistant.guard.read_only = sidebar_state["read_only"]
    st.session_state.assistant.guard.row_limit = sidebar_state["row_limit"]


# ── Render chat history ──────────────────────────────────────────────────────
render_chat()


# ── Handle pending confirmation ──────────────────────────────────────────────
if st.session_state.pending_confirmation:
    pending = st.session_state.pending_confirmation
    confirmed = render_confirmation_dialog(pending)

    if confirmed is True:
        # User confirmed — execute the query
        assistant = st.session_state.assistant
        exec_result = assistant.execute_confirmed(
            sql=pending["sql"],
            user_input=pending.get("user_input"),
        )
        if exec_result["success"]:
            pending["result"] = exec_result["result"]
            pending["success"] = True
            pending["safety_decision"] = "ALLOW"
            pending["safety_reason"] = "User confirmed execution."
            pending["error"] = None
        else:
            pending["error"] = exec_result["error"]

        add_assistant_message(pending)
        st.session_state.pending_confirmation = None
        st.rerun()

    elif confirmed is False:
        # User declined
        pending["error"] = "❌ Query cancelled by user."
        pending["safety_decision"] = "BLOCK"
        pending["safety_reason"] = "User declined execution."
        add_assistant_message(pending)
        st.session_state.pending_confirmation = None
        st.rerun()


# ── Chat Input ───────────────────────────────────────────────────────────────
if not db_manager.is_connected:
    st.info("👈 Please connect to a MySQL database using the sidebar to get started.")
else:
    user_input = st.chat_input("Ask a question about your database...", key="chat_input")

    if user_input:
        # Add user message to chat
        add_user_message(user_input)

        assistant = st.session_state.assistant
        if assistant is None:
            st.error("Assistant not initialized. Please reconnect to the database.")
        else:
            # Process the question
            with st.spinner("🔄 Generating SQL..."):
                response = assistant.process_question(user_input)

            if response.get("needs_confirmation"):
                # Store pending and show confirmation dialog
                st.session_state.pending_confirmation = response
                st.rerun()
            else:
                # Add response to chat
                add_assistant_message(response)
                st.rerun()
