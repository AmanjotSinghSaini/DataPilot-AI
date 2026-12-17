# DataPilot AI — Phase 5 upgrade

Merge these files into the **existing** DataPilot-AI project that already passed Phases 1–4.5. This is an upgrade, not a standalone project. It contains no secret, virtual environment, demo dataset, or generated database.

## Install on Windows

1. Exit any running terminal test scripts or Streamlit server (Ctrl+C). The local Qdrant database cannot be opened by two separate Python processes at the same time.
2. Back up your working project (or commit the non-secret source files to Git after verifying .env and local data are ignored).
3. Download/extract the upgrade ZIP into the project root, merging the folders and replacing the existing named Python modules. Copy any hidden .streamlit folder as well. Do NOT replace or remove your .env, venv, data/raw, data/documents or data/business.db.
4. From an activated venv in the project root:
   ```powershell
   python -m pip install -r requirements-phase5.txt
   python -m unittest discover -s tests -p "test_phase5*.py" -v
   python -m streamlit run app.py
   ```
5. Open the local URL printed by Streamlit, normally http://localhost:8501.

You may also append the requirements-phase5.txt entries to requirements.txt, preserving your existing dependency list. Keep GPT-OSS 20B and the existing Groq configuration unchanged.

## Source files changed

- app.py and .streamlit/config.toml: dashboard, chat, upload, charts, SQL approval and audit UI
- database/workspace.py: new dynamic CSV/XLSX ingestion and table profiling
- database/connection.py, schema.py, query_validator.py, tools/sql_tools.py: workspace-specific read-only SQL, dynamic allowlists and execution limits
- agents/sql_agent.py: dynamically inserts the active schema, preserving prior terminal interface
- graph/state.py, nodes.py, routing.py, hitl.py, workflow.py: explicit database/collection identifiers, checkpoint isolation, approval resumption and retries
- rag/workspace.py: new PDF/TXT indexing for user sources
- rag/vector_store.py, retriever.py: separate collections, local client serialization, no empty collection on retrieval
- utils/chart_tools.py: deterministic charts and CSV export
- tests/test_phase5_workspace.py and tests/test_phase5_graph.py: local integration tests (mocked LLM, no Groq calls)

Keep these **existing** files: utils/config.py, agents/supervisor.py, agents/rag_agent.py, rag/document_loader.py, rag/chunking.py, rag/embeddings.py, database/ingestion.py, index_documents.py, existing test scripts, data/raw/superstore.csv, and demo documents.

## Test the UI

1. Demo → Overview: confirm the orders table and document count.
2. AI Copilot (approval enabled): ask "Compare total sales and profit across regions." Review SQL and approve. Check the table, plot, and SQL expander.
3. Ask "What is the company refund policy?" No SQL approval should appear.
4. Ask "Which product categories have the lowest profit margins, and what does our strategy recommend?" Approve SQL, then inspect both data and supporting passages.
5. Reject another normal query. It must not execute. Edit another query to a valid SELECT and approve; an invalid DROP TABLE test must be blocked.
6. Switch to Custom, then Data sources. Upload a CSV and/or Excel file. The table names will be based on the filenames (e.g. employees.csv → data_employees). Upload PDF/TXT documents if desired.
7. In AI Copilot, authorize sending relevant excerpts to Groq and ask questions matching your data. Switch back to Demo to verify isolation.
8. Check Analytics and Audit log. Try downloading CSVs. Start a new conversation and test follow-up questions.

New uploads replace the active batch of the corresponding source type. Other active source type remains unchanged. Each source change resets the conversation. Uploads/mode switching are blocked while a query is pending approval. Review time is included in elapsed time. RAG-only retrieval does not require SQL approval.

## Add these lines to your existing .gitignore (do not overwrite it)

```gitignore
# Private workspace storage
data/workspaces/
data/uploads/
data/qdrant_storage/
.env
*.db
```

## Limits and privacy

- Spreadsheet importer supports CSV and first sheet of XLSX; it preserves duplicates, missing values and non-native-date strings. Use ISO dates for reliable date analytics. CSV type inference can strip leading zeros; use a different ingestion policy for identifier-sensitive datasets.
- Up to 8 spreadsheets per batch, 25 MB/file, 50 MB aggregate, 100,000 rows/file, 200 columns. Up to 8 PDF/TXT documents, 10 MB/file, 40 MB aggregate and 3,000 chunks. No OCR or complex document tables.
- Demo data is shared read-only, and custom sources use random per-upload database paths and collections. This is browser-session isolation for a local single-process app, not authentication or tenant authorization. No durable conversation memory or audit ledger. Clearing active sources doesn't delete older on-disk snapshots/collections. To clear all local custom data manually, stop every Python process using the app, remove the relevant folders from data/workspaces, and use Qdrant collection management to delete only the workspace_ collections. Never delete the demo collection unless you intend to reindex it.
- User questions, schema, selected query result values and retrieved document text may be transmitted to Groq. Do not load confidential/regulated data into this MVP without permission.
- SQL is read-only with syntax validation, allowlists, SQLite authorization, execution deadline and row caps. It is not a complete production security sandbox or data-access control system.
- Chart selection is deterministic, based on result shape; adjust the chart axis/type in Analytics. Results can be limited; the UI labels preview truncation. Similarity scores are not accuracy probabilities and citations require human review.
- No live Groq calls or full Streamlit/LangGraph/Qdrant launch were run in the packaging environment. Four spreadsheet/read-only tests passed locally; SQLGlot and graph tests need the existing project dependencies. Run them as instructed before deployment.
