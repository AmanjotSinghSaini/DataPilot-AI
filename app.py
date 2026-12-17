from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
import time

import pandas as pd
import streamlit as st

from database.connection import DB_PATH
from database.schema import get_allowed_tables, get_database_schema
from database.workspace import create_database, table_profile
from rag.vector_store import COLLECTION_NAME, get_collection_count
from rag.workspace import index_uploads
from graph.workflow import run_workflow, resume_workflow, get_pending_approval
from utils.chart_tools import auto_chart, build_chart, safe_csv

st.set_page_config(page_title="DataPilot AI", page_icon="◈", layout="wide", initial_sidebar_state="expanded")
st.markdown("""
<style>
.block-container {max-width: 1250px; padding-top: 2.5rem; padding-bottom: 3rem;}
[data-testid="stSidebar"] {background: #121D2D; border-right: 1px solid #29364A;}
[data-testid="stSidebar"] h1 {font-size: 1.6rem; font-weight:750; letter-spacing:-.06em;}
[data-testid="stMetric"] {background: #192437; border: 1px solid #2B3A50; border-radius: 12px; padding: 18px;}
[data-testid="stMetricValue"] {font-size: 1.75rem;}
[data-testid="stChatMessage"] {border: 1px solid #29364A; border-radius: 12px;}
[data-testid="stExpander"] {border-color: #34445C; border-radius: 10px;}
div.stButton > button, div.stDownloadButton > button {border-radius: 8px; min-height: 42px;}
.dp-kicker {color:#42CDBB; font-size:.83rem; font-weight:700; letter-spacing:.15em; text-transform:uppercase;}
.dp-hero {font-size: 2.45rem; font-weight: 750; letter-spacing: -.055em; margin: .2rem 0 .3rem;}
.dp-muted {color:#AAB9CD; max-width:700px; margin-bottom:1.1rem;}
h1,h2,h3 {letter-spacing:-.035em;}
</style>
""", unsafe_allow_html=True)

def init():
    defaults = {
        "mode": "Demo", "active_mode": "Demo", "thread_id": uuid4().hex,
        "chat": [], "audit": [], "custom_db": None, "custom_collection": None,
        "custom_tables": [], "custom_docs": [], "custom_chunks": 0,
        "approval_enabled": True, "active_time": None, "request_error": "",
        "consent": False, "latest_result": None, "upload_revision": 0,
        "page": "Overview",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

init()
s = st.session_state

def reset_chat():
    s.thread_id = uuid4().hex
    s.chat = []
    s.latest_result = None
    s.active_time = None
    s.request_error = ""

def result_frame(result):
    return pd.DataFrame(result.get("data", []),
                        columns=result.get("sql_result", {}).get("columns") or None)

def current_sources():
    if s.mode == "Demo":
        return str(DB_PATH.resolve()) if DB_PATH.is_file() else None, COLLECTION_NAME
    return s.custom_db, s.custom_collection

def source_status():
    db, collection = current_sources()
    try:
        tables = sorted(get_allowed_tables(db)) if db else []
    except Exception:
        tables = []
    try:
        chunks = get_collection_count(collection) if collection else 0
        document_error = ""
    except Exception as exc:
        chunks = 0
        document_error = f"Document store unavailable: {exc}"
    return db, collection, tables, chunks, document_error

def pending_request():
    try:
        return get_pending_approval(s.thread_id)
    except Exception as exc:
        st.error(f"Could not read workflow state: {exc}")
        return None

pending = pending_request()

with st.sidebar:
    st.markdown("# ◈ DataPilot")
    st.caption("AI business intelligence")
    st.divider()
    st.radio("Workspace", ["Demo", "Custom"], key="mode", disabled=bool(pending))
    if s.mode != s.active_mode:
        s.active_mode = s.mode
        reset_chat()
        st.rerun()
    st.radio("Navigation", ["Overview", "AI Copilot", "Data sources", "Analytics", "Audit log"],
             key="page", label_visibility="collapsed")
    st.divider()
    st.toggle("Require SQL approval", key="approval_enabled", disabled=bool(pending))
    st.caption("SQL is validated and read-only in both modes.")
    if pending:
        st.warning("A SQL query is waiting for review.")
        st.caption("Open AI Copilot to resolve it.")
    if st.button("New conversation", use_container_width=True, disabled=bool(pending)):
        reset_chat()
        st.rerun()
    st.divider()
    st.caption("Local workspace · Groq inference")
    st.caption("LLM: configured in your .env file")

# PHASE6_DEMO_BOOTSTRAP
if s.mode == "Demo":
    from utils.demo_bootstrap import prepare_demo
    with st.spinner("Preparing demo sources if needed..."):
        for warning in prepare_demo():
            st.warning(warning)

db_path, collection_name, table_names, chunk_count, doc_error = source_status()
if doc_error:
    st.warning(doc_error)

def section(title, subtitle=None):
    st.title(title)
    if subtitle:
        st.caption(subtitle)

def source_metrics():
    a, b, c = st.columns(3)
    a.metric("Data tables", len(table_names))
    b.metric("Document chunks", f"{chunk_count:,}")
    c.metric("SQL governance", "Approval" if s.approval_enabled else "Automatic")

def select_source():
    if not table_names:
        st.info("No dataset available in this workspace.")
        return None
    choice = st.selectbox("Table", table_names, key=f"profile_{s.mode}_{s.upload_revision}")
    try:
        profile = table_profile(db_path, choice)
    except Exception as exc:
        st.error(str(exc))
        return None
    a, b = st.columns(2)
    a.metric("Records", f'{profile["rows"]:,}')
    b.metric("Columns", profile["columns"])
    st.dataframe(profile["preview"], use_container_width=True, hide_index=True)
    with st.expander("Column schema"):
        st.dataframe(pd.DataFrame(profile["types"]), use_container_width=True, hide_index=True)
    return choice, profile

def finish_result(result):
    # Finalize a completed graph exactly once. Approval pauses do not become assistant messages.
    elapsed = round(time.perf_counter() - s.active_time, 2) if s.active_time is not None else None
    message_id = uuid4().hex
    s.chat = [*s.chat, {"role":"assistant", "id":message_id, "result":result, "elapsed":elapsed}]
    if result.get("sql_result", {}).get("success"):
        s.latest_result = result
    for entry in result.get("approval_history", []):
        s.audit = [*s.audit, {"workspace": s.mode, "thread_id": s.thread_id,
                            "question": result.get("question"),
                            "route": result.get("route"),
                            **entry}]
    s.active_time = None
    s.request_error = ""

def submit_question(question):
    s.chat = [*s.chat, {"role":"user", "id":uuid4().hex, "content":question}]
    s.active_time = time.perf_counter()
    s.request_error = ""
    try:
        with st.spinner("DataPilot is planning your analysis..."):
            result = run_workflow(question=question, thread_id=s.thread_id,
                                  require_approval=s.approval_enabled, database_path=db_path,
                                  collection_name=collection_name)
            if get_pending_approval(s.thread_id) is None:
                finish_result(result)
    except Exception as exc:
        s.request_error = str(exc)
    st.rerun()

def resume(decision):
    s.request_error = ""
    try:
        with st.spinner("Resuming the approved workflow..."):
            result = resume_workflow(decision, thread_id=s.thread_id)
            if get_pending_approval(s.thread_id) is None:
                finish_result(result)
    except Exception as exc:
        s.request_error = str(exc)
    st.rerun()

def display_result(result, message_id, elapsed):
    route = result.get("route", "unknown").upper()
    path = " › ".join(x.replace("_"," ").title() for x in result.get("execution_path", []))
    time_text = f" · {elapsed:.1f}s elapsed (including review)" if elapsed is not None else ""
    st.caption(f"{route} · {path}{time_text}")
    status = result.get("approval_status")
    if status in {"approved", "edited", "skipped", "rejected", "failed"} and route in {"SQL","HYBRID"}:
        st.caption(f"SQL approval: {status}")
    st.markdown(result.get("final_answer") or "No answer was produced.")
    # PHASE6_PDF_EXPORT
    if result.get("success"):
        try:
            from utils.phase6_report import build_report
            st.download_button("Download analysis PDF", build_report(result),
                               f"datapilot_{message_id[:8]}.pdf", mime="application/pdf",
                               key=f"pdf_{message_id}")
        except Exception as exc:
            st.caption(f"PDF export unavailable: {exc}")
    if not result.get("success"):
        st.warning("This request was cancelled, incomplete or failed.")
    sql = result.get("sql_result", {})
    if sql.get("success"):
        df = result_frame(result)
        if len(df) == 1:
            metrics = df.select_dtypes(include="number").columns[:3]
            if len(metrics):
                cols = st.columns(len(metrics))
                for col, metric in zip(cols, metrics):
                    value = df.iloc[0][metric]
                    display = "Unavailable" if pd.isna(value) else f"{value:,.2f}".rstrip("0").rstrip(".") if not isinstance(value, int) else f"{value:,}"
                    col.metric(str(metric).replace("_", " ").title(), display)
        fig = auto_chart(df)
        if fig is not None:
            st.plotly_chart(fig, use_container_width=True, key=f"fig_{message_id}")
        with st.expander(f"Result table ({len(df):,} rows)", expanded=fig is None):
            if sql.get("truncated"):
                st.caption("Preview limit reached. The full query may return more rows.")
            st.dataframe(df, use_container_width=True, hide_index=True)
            st.download_button("Export CSV", safe_csv(df), f"datapilot_{message_id[:8]}.csv",
                               mime="text/csv", key=f"csv_{message_id}")
        with st.expander("Executed SQL"):
            st.code(sql.get("sql_query", ""), language="sql")
            st.caption(f"Database execution: {sql.get('execution_time', 0)} seconds")
    docs = result.get("rag_result", {}).get("retrieved_documents", [])
    if docs:
        cited = {source.get("citation_id") for source in result.get("sources", [])}
        with st.expander("Document evidence", expanded=True):
            for i, doc in enumerate(docs, 1):
                st.markdown(f"**[{i}] {doc.get('source', 'Unknown')}**")
                st.caption(f"Page {doc.get('page', 1)} · Similarity {doc.get('score', 0):.3f}"
                           + (" · Cited" if i in cited else " · Retrieved"))
                # PHASE6_RETRIEVAL_METRICS
                if "retrieval_method" in doc:
                    st.caption(f"Retrieval: {doc['retrieval_method']} · BM25: {doc.get('bm25_score',0):.3f} · Rank fusion: {doc.get('fusion_score',0):.4f}")
                st.write(doc.get("content",""))
    if result.get("errors"):
        with st.expander("Execution warnings"):
            for error in result["errors"]:
                st.write(error)

def show_pending(p):
    st.warning("Human approval required — this proposed query has not been executed.")
    st.caption(f"SQL subtask: {p.get('sql_question') or p.get('question')}")
    st.code(p["proposed_sql"], language="sql")
    key = f"edit_{s.thread_id}_{p.get('attempt',1)}"
    edited = st.text_area("Modify the query (optional)", value=p["proposed_sql"], height=135, key=key)
    reason = st.text_input("Rejection reason (optional)", key=f"reason_{key}")
    a,b,c = st.columns(3)
    if a.button("Approve original", type="primary", use_container_width=True, key=f"a_{key}"):
        resume({"action":"approve"})
    if b.button("Approve edited SQL", use_container_width=True,
                disabled=(not edited.strip() or edited.strip() == p["proposed_sql"].strip()), key=f"e_{key}"):
        resume({"action":"edit","sql":edited})
    if c.button("Reject query", use_container_width=True, key=f"r_{key}"):
        resume({"action":"reject","reason":reason})

if s.page == "Overview":
    st.markdown('<div class="dp-kicker">Workspace overview</div>', unsafe_allow_html=True)
    st.markdown('<div class="dp-hero">Intelligence, from your data.</div>', unsafe_allow_html=True)
    st.markdown('<div class="dp-muted">Ask analytical questions, retrieve supporting business evidence, and review generated SQL before running it.</div>', unsafe_allow_html=True)
    source_metrics()
    st.divider()
    left, right = st.columns([3,2])
    with left:
        st.subheader("Dataset preview")
        select_source()
    with right:
        st.subheader("Workspace sources")
        st.write("Mode:", s.mode)
        if table_names:
            for name in table_names:
                st.write("•", name)
        else:
            st.caption("Upload a spreadsheet on Data sources.")
        st.markdown("**Document index**")
        if s.mode == "Custom":
            for doc in s.custom_docs:
                st.write("•", doc["file"])
        elif chunk_count:
            st.write("Sample company policies and strategy documents")
        else:
            st.caption("No indexed documents available.")
        st.divider()
        st.subheader("Quick start")
        st.write("Open **AI Copilot** to ask a question. For your own data, select **Custom** and load sources first.")
        if s.mode == "Demo" and not db_path:
            st.code("python -m database.ingestion", language="bash")
        if s.mode == "Demo" and not chunk_count:
            st.code("python index_documents.py", language="bash")

elif s.page == "Data sources":
    section("Data sources", "Manage the structured and unstructured data used by your workspace.")
    if s.mode == "Demo":
        st.info("Demo sources are read-only. Select Custom in the sidebar to upload your own data.")
        select_source()
        st.caption(f"{chunk_count} indexed document chunks.")
    else:
        tab1, tab2 = st.tabs(["Spreadsheets", "Documents"])
        with tab1:
            st.subheader("Upload structured data")
            st.caption("CSV or XLSX, up to 8 files per batch. The first sheet of each Excel file is imported. New uploads replace the active dataset set.")
            uploads = st.file_uploader("Select spreadsheets", type=["csv","xlsx"],
                                      accept_multiple_files=True, disabled=bool(pending), key="spreadsheet_files")
            if st.button("Load datasets", type="primary", disabled=not uploads or bool(pending)):
                try:
                    with st.spinner("Preparing database..."):
                        path, info = create_database((f.name, f.getvalue()) for f in uploads)
                    s.custom_db, s.custom_tables = path, info
                    s.upload_revision += 1
                    reset_chat()
                    st.rerun()
                except Exception as exc:
                    st.error(f"Upload failed: {exc}")
            if s.custom_tables:
                st.subheader("Active tables")
                st.dataframe(pd.DataFrame(s.custom_tables), use_container_width=True, hide_index=True)
            select_source()
        with tab2:
            st.subheader("Index business documents")
            st.caption("PDF or TXT, up to 8 files per batch. Scanned PDFs need OCR. New indexing replaces the active document set.")
            files = st.file_uploader("Select documents", type=["pdf","txt"],
                                    accept_multiple_files=True, disabled=bool(pending), key="document_files")
            if st.button("Index documents", type="primary", disabled=not files or bool(pending)):
                try:
                    with st.spinner("Chunking text and generating local embeddings..."):
                        collection, info, count = index_uploads((f.name,f.getvalue()) for f in files)
                    s.custom_collection, s.custom_docs, s.custom_chunks = collection, info, count
                    s.upload_revision += 1
                    reset_chat()
                    st.rerun()
                except Exception as exc:
                    st.error(f"Indexing failed: {exc}")
            if s.custom_docs:
                st.metric("Indexed chunks", s.custom_chunks)
                st.dataframe(pd.DataFrame(s.custom_docs), use_container_width=True, hide_index=True)
        st.divider()
        st.caption("Changing active sources starts a new conversation. Old database snapshots and indexed collections remain on local disk until manually removed.")
        if st.button("Clear active custom sources", disabled=bool(pending)):
            s.custom_db, s.custom_collection = None, None
            s.custom_tables, s.custom_docs, s.custom_chunks = [], [], 0
            s.upload_revision += 1
            reset_chat()
            st.rerun()

elif s.page == "AI Copilot":
    section("AI Copilot", "Query your data, discover evidence, and turn results into decisions.")
    if s.mode == "Custom":
        st.info("Relevant questions, schema, SQL results and retrieved document text are sent to Groq for inference. Use non-sensitive or authorized data only.")
        st.checkbox("I authorize processing selected workspace excerpts using Groq.", key="consent", disabled=bool(pending))
    can_chat = bool(table_names or chunk_count) and (s.mode == "Demo" or s.consent)
    if not table_names and not chunk_count:
        st.info("Load at least one dataset or document collection in Data sources.")
    if not s.chat and can_chat:
        st.subheader("What would you like to discover?")
        if s.mode == "Demo":
            suggestions = []
            if table_names:
                suggestions.append("Compare total sales and profit across regions.")
            if chunk_count:
                suggestions.append("What is the company refund policy?")
            if table_names and chunk_count:
                suggestions.append("Which categories have the lowest profit margins, and what does our business strategy recommend?")
        else:
            suggestions = []
            if table_names:
                suggestions.append("Summarize the data in my uploaded tables and identify useful metrics.")
            if chunk_count:
                suggestions.append("Summarize the main points of my uploaded documents.")
        for i, suggestion in enumerate(suggestions):
            if st.button(suggestion, key=f"suggest_{i}", use_container_width=True, disabled=bool(pending)):
                submit_question(suggestion)
    for message in s.chat:
        with st.chat_message(message["role"]):
            if message["role"] == "user":
                st.write(message["content"])
            else:
                display_result(message["result"], message["id"], message.get("elapsed"))
    if s.request_error:
        st.error(s.request_error)
    if pending:
        with st.chat_message("assistant"):
            show_pending(pending)
    question = st.chat_input("Ask a question about your active workspace", disabled=bool(pending) or not can_chat, max_chars=1500)
    if question and not pending and can_chat:
        submit_question(question.strip())

elif s.page == "Analytics":
    section("Analytics", "Explore the most recent successful SQL result without additional LLM calls.")
    result = s.latest_result
    if not result:
        st.info("Run a database question in AI Copilot to populate this view.")
    else:
        df = result_frame(result)
        st.caption(result.get("question", "Latest query"))
        if result.get("sql_result", {}).get("truncated"):
            st.warning("This visualization uses a limited result preview.")
        if df.empty:
            st.info("The query returned no rows.")
        else:
            numeric = list(df.select_dtypes(include="number").columns)
            if numeric and len(df) >= 2:
                a,b,c = st.columns(3)
                kind = a.selectbox("Chart type", ["Bar","Line","Scatter"])
                x = b.selectbox("X axis", list(df.columns))
                y = c.selectbox("Y axis", numeric)
                st.plotly_chart(build_chart(df,kind,x,y), use_container_width=True)
            else:
                st.caption("Select a larger query result with numeric values to create a chart.")
            st.dataframe(df, use_container_width=True, hide_index=True)
            st.download_button("Export results as CSV", safe_csv(df), "datapilot_results.csv", mime="text/csv")
        with st.expander("Executed SQL"):
            st.code(result.get("sql_result", {}).get("sql_query", ""), language="sql")

else:
    section("Approval audit log", "Review human and automatic SQL decisions made in this browser session.")
    records = s.audit
    if not records:
        st.info("Approval decisions will appear here after a SQL workflow finishes.")
    else:
        a,b,c = st.columns(3)
        a.metric("Decisions", len(records))
        b.metric("Human approvals", sum(x["action"] in {"approved","edited"} for x in records))
        c.metric("Rejected / invalid", sum(x["action"] in {"rejected","validation_failed"} for x in records))
        audit = pd.DataFrame(records)
        st.dataframe(audit, use_container_width=True, hide_index=True)
        st.download_button("Export audit CSV", safe_csv(audit), "datapilot_audit.csv", mime="text/csv")
    st.caption("Session-level audit trail only; not a durable compliance ledger.")
