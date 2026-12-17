# DataPilot AI

**Agentic Business Intelligence & Analytics Copilot**

DataPilot AI transforms structured business data and unstructured documents into actionable, evidence-backed insights through natural-language conversations. It combines **Text-to-SQL, Hybrid Retrieval-Augmented Generation (RAG), LangGraph agent orchestration, and Human-in-the-Loop (HITL)** in a single interactive analytics platform.

Instead of writing SQL manually or searching through lengthy business reports, users can upload their own data, ask questions, review generated queries, retrieve relevant document evidence, visualize results, and export analytical reports.

## Table of contents

- [Key features](#key-features)
- [System architecture](#system-architecture)
- [Agentic workflow](#agentic-workflow)
- [Advanced RAG pipeline](#advanced-rag-pipeline)
- [Human-in-the-loop and safety](#human-in-the-loop-and-safety)
- [Evaluation results](#evaluation-results)
- [Technology stack](#technology-stack)
- [Getting started](#getting-started)
- [Example use cases](#example-use-cases)
- [Project structure](#project-structure)
- [Deployment and limitations](#deployment-and-limitations)

## Key features

| Feature | Description |
|---|---|
| Natural-language Text-to-SQL | Converts business questions into SQLite queries using the active database schema. |
| Dynamic data ingestion | Accepts CSV and Excel (XLSX) uploads, normalizes column names and creates tables automatically. |
| Document intelligence | Processes text-based PDFs and TXT files, preserving source and page metadata for citations. |
| Agentic workflow | LangGraph routes each question to SQL, RAG, hybrid analysis or general conversation. |
| Advanced hybrid retrieval | Combines dense semantic retrieval with BM25 keyword ranking, Reciprocal Rank Fusion (RRF) and lightweight query-term coverage reranking. |
| Hybrid SQL + RAG analysis | Combines numerical results with policy or report evidence to answer questions that require both sources. |
| Human-in-the-Loop | Pauses SQL execution for user approval, editing or rejection; corrections are revalidated before execution. |
| SQL safety | Provides read-only SQLite access, SQLGlot validation, authorized table checks, an execution deadline and a result-size limit. |
| Self-correction | Retries failed AI-generated SQL within a bounded retry budget; modified queries require fresh approval when approval mode is enabled. |
| Conversational memory | Uses LangGraph checkpoints and recent conversation history to resolve follow-up questions. |
| Interactive visualizations | Creates Plotly charts from SQL results and offers configurable chart types and axes. |
| Data profiling | Displays available tables, column types, record counts and dataset previews. |
| Source citations | Displays retrieved passages, filenames, page numbers, similarity scores and retrieval method. |
| PDF and CSV exports | Downloads analytical reports with findings, SQL, result previews and document evidence, as well as CSV query results and audit records. |
| Workspaces and audit trail | Includes a preloaded demo mode, custom data sources and session-level approval/execution logs. |
| Evaluation | Benchmarks dense versus hybrid retrieval and validates generated SQL against reference-query results. |

## System architecture

![DataPilot AI end-to-end system architecture](docs/architecture/system_architecture.png)

The application separates the user interface, ingestion layer, storage, agent orchestration and output layer. Structured files become SQLite tables, while unstructured documents become embeddings in Qdrant. Both are accessible through the active workspace, and the agents use Groq-hosted GPT-OSS-20B for language understanding and answer generation.

### Application modules

| Module | Responsibility |
|---|---|
| **Overview** | Workspace information, dataset profiles and document index status |
| **AI Copilot** | Natural-language chat, agent routing, query approval, evidence and answers |
| **Data Sources** | CSV/XLSX database ingestion and PDF/TXT indexing |
| **Analytics** | Interactive chart exploration and CSV export of the latest successful SQL result |
| **Audit Log** | Query approvals, edits, rejections, execution outcomes and downloadable records |

## Agentic workflow

![LangGraph orchestration, SQL approval, retry and synthesis workflow](docs/architecture/agent_workflow.png)

The supervisor uses structured LLM output to classify a question, rewrite follow-ups where relevant and decompose hybrid questions into sub-questions. LangGraph executes the corresponding route:

| Route | Example question | Execution path |
|---|---|---|
| **SQL** | Which region generated the highest profit? | Supervisor → SQL preparation → approval/automatic validation → execution → synthesis |
| **RAG** | What is the company's refund policy? | Supervisor → document retrieval and answer → synthesis |
| **Hybrid** | Which categories have low profit margins, and what does management recommend? | Supervisor → SQL preparation and execution → RAG → combined synthesis |
| **General** | What can this application do? | Supervisor → general response → synthesis |

For a hybrid question, SQL results and retrieved passages are supplied separately to a final synthesis step. The goal is to distinguish actual numerical findings from document statements and recommendations rather than inventing causal explanations.

The workflow uses typed shared state and in-memory checkpoints keyed by conversation thread. Changing sources starts a new conversation so prior context and pending approvals are not applied to a different dataset.

## Advanced RAG pipeline

![Document indexing and hybrid retrieval architecture](docs/architecture/hybrid_rag_pipeline.png)

### Document indexing

1. Extract text from PDF or TXT documents.
2. Split text into overlapping chunks (800 characters with 150-character overlap by default).
3. Generate 384-dimensional embeddings with `sentence-transformers/all-MiniLM-L6-v2`.
4. Store vectors, text, filename and page metadata in a workspace-specific Qdrant collection.

### Retrieval and generation

| Stage | Technique |
|---|---|
| Dense retrieval | Embed the question locally and compute cosine similarity using Qdrant. |
| Lexical retrieval | Apply BM25 to rank chunks by keyword relevance over a bounded corpus. |
| Rank fusion | Use Reciprocal Rank Fusion to combine dense and lexical ranks without treating their raw scores as comparable. |
| Lightweight reranking | Apply a query-term coverage adjustment to fused candidates, then remove duplicate passages. |
| Context selection | Pass the top four retrieved chunks by default to the RAG agent. |
| Grounded response | Use GPT-OSS-20B to generate a response using retrieved evidence and numbered citations. |

The implemented fusion score is:

```text
RRF(d) = sum(1 / (60 + rank_i(d)))
Rerank(d) = RRF(d) × (1 + 0.2 × keyword_coverage(d))
```

A candidate contributes to fusion only in rankings in which it appears. BM25 and reranking run locally without another LLM call. The implementation is designed for small document collections (up to 3,000 chunks in the current hybrid retrieval path), not a large-scale indexed sparse-search service.

## Human-in-the-loop and safety

A generated SQL query is prepared and parsed before execution. With approval mode enabled, LangGraph interrupts the workflow and presents the proposed SQL in the UI.

| User action | Outcome |
|---|---|
| **Approve** | Revalidate and execute the proposed read-only SQL. |
| **Edit** | Revalidate and execute the user-modified SQL if safe. |
| **Reject** | Cancel the proposed query without executing it. |
| **Automatic mode** | Skip manual review but retain SQL validation and read-only restrictions. |

Approval is not an authorization bypass. The SQL execution layer restricts access to the active database, rejects disallowed operations and applies an execution deadline and row cap. SQL retries are bounded, and a corrected generated query passes through approval again when enabled. Decision history and execution outcomes are visible in the session's audit log.

## Evaluation results

A custom controlled benchmark was run on the demo corpus with **10 retrieval questions and 5 Text-to-SQL questions**.

| Metric | Dense baseline | Hybrid retrieval |
|---|---:|---:|
| Source Hit@4 | 100.0% | **100.0%** |
| MRR@4 | 0.933 | **1.000** |
| Relative MRR improvement | — | **7.18%** |
| Expected source ranked first across the benchmark | Not all questions | **All 10 questions** |

| SQL metric | Result |
|---|---:|
| Correct reference-query result matches | 5 / 5 |
| SQL execution accuracy | **100.0%** |

**Interpretation:** Both retrieval methods found the expected source within the top four chunks for every test question. The hybrid pipeline placed the expected source first for every question, improving ranking quality over the dense baseline. The SQL benchmark compared generated read-only query outputs with manually authored reference SQL results.

The observed mean retrieval latencies were 1.40 s for dense and 0.02 s for hybrid. Dense ran first and may include model initialization, so these figures are **not a fair warm-start speed comparison**. The benchmark is small and source-level; the results do not establish universal accuracy, answer faithfulness, or hallucination rates.

To reproduce the benchmark, stop the app and run:

```bash
python evaluate_phase6.py --rag
python evaluate_phase6.py --rag --sql
```

The second command also makes live Groq calls for the five SQL test questions. Results are written to `outputs/phase6_evaluation.json`.

## Technology stack

| Layer | Technologies |
|---|---|
| Language | Python |
| LLM | Groq API, OpenAI GPT-OSS-20B |
| LLM framework | LangChain, Pydantic |
| Agent orchestration | LangGraph, StateGraph, conditional edges, interrupt/resume, InMemorySaver |
| Structured data | SQLite, Pandas, OpenPyXL |
| SQL guardrails | SQLGlot, SQLite read-only mode and authorizer |
| Embeddings | Sentence Transformers, Hugging Face, all-MiniLM-L6-v2 |
| Vector database | Qdrant (local mode), cosine similarity |
| Hybrid search | Local BM25, Reciprocal Rank Fusion, query-term coverage reranking |
| Document processing | PyMuPDF, LangChain text splitters |
| Frontend | Streamlit |
| Visualization and reporting | Plotly, ReportLab, CSV exports |
| Validation | Python unittest, retrieval and SQL reference-result benchmarks |
| Deployment target | GitHub and Streamlit Community Cloud |

## Getting started

### Prerequisites

- Python 3.11 or 3.12 recommended (use the version that matches your tested environment).
- A Groq API key from the [Groq Console](https://console.groq.com/keys).
- Internet access for the initial Hugging Face embedding model download.

### 1. Clone and install

```bash
git clone https://github.com/AmanjotSinghSaini/DataPilot-AI.git
cd DataPilot-AI
python -m venv venv
```

Activate the environment:

```powershell
# Windows PowerShell
.\venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
source venv/bin/activate
```

```bash
python -m pip install -r requirements.txt
```

### 2. Configure environment variables

Create a local `.env` file in the project root:

```dotenv
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
```

Never commit API keys. This version uses a configured backend key; per-visitor Bring Your Own Key (BYOK) is not implemented.

### 3. Initialize optional demo sources

Place the authorized sample Superstore CSV at `data/raw/superstore.csv` and the synthetic demo policies in `data/documents/`. Phase 6 can initialize missing demo assets automatically. To initialize them manually:

```bash
python -m database.ingestion
python index_documents.py
```

The custom workspace can be used with uploaded CSV/XLSX and PDF/TXT files without the demo dataset.

### 4. Run the application

```bash
python -m streamlit run app.py
```

Open the local URL displayed in your terminal, typically [http://localhost:8501](http://localhost:8501).

### 5. Test the implementation

```bash
python -m unittest discover -s tests -p "test_phase5*.py" -v
python -m unittest discover -s tests -p "test_phase6*.py" -v
```

Stop Streamlit before running scripts that open the same local Qdrant storage.

## Example use cases

DataPilot AI is designed for different domains as long as the uploaded data supports the question.

| Domain | Uploaded sources | Example question |
|---|---|---|
| Retail | Sales CSV + strategy and refund policies | Compare profitability by category and recommend improvements based on strategy. |
| HR analytics | IBM HR Attrition dataset + synthetic HR policy | Compare attrition rates across departments and evaluate policy-based retention recommendations. |
| Supply chain | Shipments CSV + shipping guidelines | Find the regions with the highest delivery delays and retrieve relevant operational guidelines. |
| Finance | Transactions spreadsheet + internal spending policy | Summarize expenditure trends and compare them with documented spending guidelines. |
| Marketing | Campaign metrics + campaign strategy | Compare campaign performance and retrieve relevant optimization recommendations. |

The HR demonstration uses the fictional IBM HR Analytics Employee Attrition dataset and a separately authored synthetic policy. That PDF is not an IBM document. The data alone cannot prove why an employee left; policy recommendations and observed associations must be distinguished.

### Try a hybrid question

> Analyze employee attrition by department, compare attrition rates among employees who work overtime and those who do not, and recommend retention strategies based on the uploaded HR policy. Support your findings with numerical evidence and document citations.

## Project structure

Key modules in the Phase 6 implementation:

```text
DataPilot-AI/
├── .streamlit/
│   └── config.toml
├── agents/
│   ├── supervisor.py
│   ├── sql_agent.py
│   └── rag_agent.py
├── database/
│   ├── ingestion.py
│   ├── workspace.py
│   ├── connection.py
│   ├── schema.py
│   └── query_validator.py
├── graph/
│   ├── state.py
│   ├── nodes.py
│   ├── routing.py
│   ├── workflow.py
│   └── hitl.py
├── rag/
│   ├── document_loader.py
│   ├── chunking.py
│   ├── embeddings.py
│   ├── vector_store.py
│   ├── workspace.py
│   ├── retriever.py
│   └── hybrid_search.py
├── tools/
│   └── sql_tools.py
├── utils/
│   ├── config.py
│   ├── chart_tools.py
│   ├── demo_bootstrap.py
│   └── phase6_report.py
├── tests/
├── data/
│   ├── raw/
│   └── documents/
├── docs/
│   └── architecture/
├── app.py
├── index_documents.py
├── evaluate_phase6.py
├── prepare_cloud_requirements.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

Generated SQLite databases, private workspace files, Qdrant storage, local secrets and virtual environments should not be committed.

## Deployment and limitations

The app is designed to run locally or on Streamlit Community Cloud. Generate the deployment dependency list from a working virtual environment using `python prepare_cloud_requirements.py`, then review `requirements.txt` and deploy with `app.py` as the entry point. Set the API key and model in the host's secret configuration instead of uploading `.env`.

- **Prototype scope:** The application provides local workspace separation, not authenticated production-grade tenant isolation.
- **API usage:** If a shared Groq key is configured on a public deployment, every visitor's LLM requests count toward its quota. Implement authentication, rate limits or BYOK before unrestricted public usage.
- **Data privacy:** Questions, relevant SQL result previews, database schemas and retrieved document excerpts may be sent to Groq. Use only authorized or non-confidential data.
- **Persistence:** Hosted storage and in-memory conversation checkpoints/audit records can reset. Audit logs are not a durable compliance ledger.
- **Data quality:** XLSX ingestion uses the first sheet. Scanned PDFs require OCR, which is not part of this version.
- **Scale:** Hybrid BM25 retrieval is designed for bounded local collections. A production deployment should use scalable retrieval, persistent stores and access controls.
- **Reliability:** SQL guardrails, human review and citation checks mitigate errors, but do not guarantee that every query or answer is correct.

---

**Developed by [Amanjot Singh Saini](https://github.com/AmanjotSinghSaini)**

B.Tech Computer Science Engineering (Data Science) | Applied AI, GenAI and Data Engineering
