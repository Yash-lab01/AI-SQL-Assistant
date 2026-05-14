"""
Results display component for AI SQL Assistant.
Renders query results as tables with CSV export.
"""

import streamlit as st
import pandas as pd
import io


def render_results(result: dict):
    """
    Render query execution results.

    Args:
        result: dict with keys:
            - 'columns': list of column names
            - 'rows': list of tuples
            - 'row_count': number of rows
            - 'is_select': whether this was a SELECT query
    """
    if result.get("is_select"):
        _render_select_results(result)
    else:
        _render_write_results(result)


def _render_select_results(result: dict):
    """Render SELECT query results as a DataFrame table."""
    columns = result.get("columns", [])
    rows = result.get("rows", [])
    row_count = result.get("row_count", 0)

    if not rows:
        st.info("Query returned 0 rows.")
        return

    # Create DataFrame
    df = pd.DataFrame(rows, columns=columns)

    # Show row count
    st.caption(f"📋 **{row_count} row(s)** returned")

    # Display as interactive table
    st.dataframe(df, use_container_width=True, hide_index=True)

    # CSV Export button
    csv_buffer = io.StringIO()
    df.to_csv(csv_buffer, index=False)
    csv_data = csv_buffer.getvalue()

    st.download_button(
        label="📥 Download CSV",
        data=csv_data,
        file_name="query_results.csv",
        mime="text/csv",
        key=f"csv_download_{id(result)}",
    )


def _render_write_results(result: dict):
    """Render write operation results (INSERT, UPDATE, DELETE)."""
    row_count = result.get("row_count", 0)
    st.success(f"✅ Query executed successfully. **{row_count} row(s)** affected.")
