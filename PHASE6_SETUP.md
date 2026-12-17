# Phase 6: Hybrid retrieval, benchmarks, reports, and launch preparation

## Merge
Stop Streamlit and back up the working project. Extract the package's **contents** into the existing DataPilot-AI root; replace only rag/retriever.py when prompted. The archive does not replace app.py or any existing SQL/graph module. Run:

    python -m pip install -r requirements-phase6.txt
    python apply_phase6.py
    python -m unittest discover -s tests -p "test_phase6*.py" -v
    python -m streamlit run app.py

The UI installer is idempotent, saves app.py.phase5.bak, and refuses to change app.py if its expected anchors are missing. Existing custom uploads and Qdrant collections do not need reindexing.

## Benchmark
Stop Streamlit to release the local Qdrant storage lock. Ensure demo data and all four synthetic TXT policy files are available. Run:

    python evaluate_phase6.py --rag --sql

Use --rag alone for local retrieval-only evaluation. --sql uses five real Groq calls and executes generated read-only SQL against the demo DB; results are compared against manually written reference SQL. Record actual benchmark values from outputs/phase6_evaluation.json; do not claim unmeasured improvements. The source-level Hit@4 and MRR@4 tests are not claim-level faithfulness or RAGAS metrics. Column order and numerical matches are checked by the SQL evaluator, not all semantically equivalent outputs. Benchmark latency includes warmup effects.

## How it works
The existing cosine embedding search supplies a bounded local corpus (up to 3,000 chunks). BM25 independently ranks keyword matches; reciprocal-rank fusion combines dense and lexical ranks and a deterministic query-term-coverage adjustment reranks candidates. Only four chunks go to the existing RAG agent by default. No extra Groq call or additional model download. The raw cosine score remains the UI similarity value. For large enterprise corpora, use Qdrant indexed sparse search instead of this bounded in-process BM25 approach.

The UI adds PDF downloads based on existing results, shows retrieval metrics and prepares demo sources if they are missing on a fresh deployment. Reports contain the findings, SQL, limited result table preview and retrieved passages (charts remain in the UI); unsupported glyphs may be replaced by question marks. Built-in elapsed time includes human approval time. There is no automatic faithfulness judge or external tracing service by default.

## Streamlit Community Cloud
Append reportlab>=4.0 to the main requirements.txt (Cloud installs that, not requirements-phase6.txt). Also include all previously installed RAG and plotting dependencies, including streamlit, plotly, openpyxl, langchain-groq, langgraph, langchain-core, langchain-qdrant, langchain-huggingface, langchain-text-splitters, qdrant-client, sentence-transformers, pymupdf, pandas, python-dotenv, pydantic, sqlglot. Prefer tested package versions from your working venv. Use your working Python version, ideally 3.11 or 3.12.

Ensure .gitignore excludes .env, .streamlit/secrets.toml, venv/, .venv/, *.db, data/workspaces/, data/uploads/, data/qdrant_storage/, outputs/, __pycache__/, *.bak and .pytest_cache/. Never commit API keys or private user datasets. Only commit demo CSV if redistribution is permitted; commit synthetic demo text policy files. Fresh cloud demo bootstrap builds data/business.db and indexes documents if the corresponding source files exist. Custom mode always accepts uploads. Local database/collection changes are ephemeral on hosted infrastructure; restart may lose data and in-memory checkpoints. Demo is a public portfolio prototype, not a production multi-tenant platform.

Deploy from GitHub with app.py as the entrypoint. In the Streamlit app's Advanced settings / Secrets, add root-level TOML:

    GROQ_API_KEY = "your_key_here"
    GROQ_MODEL = "openai/gpt-oss-20b"

Root-level Streamlit secrets become environment variables. Do not enter secrets into GitHub source files. Hugging Face embeddings may need a first-start download. Community Cloud resource limits vary; use small sample files, and avoid unnecessary heavyweight dependencies. Monitor API quota and usage, especially with a publicly accessible app. Optional LangSmith tracing requires consent before sending analytics or document text to a tracing service.
