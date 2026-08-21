# Northstar Homes AI Sales Agent

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110.0-green.svg)](https://fastapi.tiangolo.com/)
[![LangChain](https://img.shields.io/badge/LangChain-Agent-orange.svg)](https://www.langchain.com/)
[![Qdrant](https://img.shields.io/badge/VectorDB-Qdrant-red.svg)](https://qdrant.tech/)
[![Embeddings](https://img.shields.io/badge/Embeddings-gemini--embedding--001-brightgreen.svg)](https://ai.google.dev/)
[![License](https://img.shields.io/badge/License-MIT-purple.svg)](LICENSE)

An agentic, multi-tool RAG sales assistant built for **Northstar Homes** and its premier residential luxury project **Northstar One** located in Sector 79, Gurugram.

Powered by **Python 3.12+**, **FastAPI**, **LangChain**, **Qdrant Vector Database**, **Google Gemini Embeddings (`gemini-embedding-001`)**, **OpenRouter LLMs**, **SQLite**, and a modern **Vanilla HTML/CSS/JS frontend**.

---

## 🌟 Core Highlights & Capabilities

- **🗣️ Multilingual Understanding**: Understands and converses fluently in **English**, **Hindi**, and **Hinglish** (e.g. *"3 BHK kitne ka hai?"*, *"Saturday 11 AM site visit book karo"*).
- **🛡️ Strict Anti-Hallucination Policy**: Strictly grounded in verified domain markdown files in `data/knowledge_base/`. For unverified data (e.g., unlisted amenities like swimming pool/gym), the agent explicitly states: *"I don't have verified information about that right now"* and offers human representative assistance.
- **🎟️ Site Visit Booking & Token Generation**: Collects mandatory customer details (**Full Name**, **Email Address**, **Phone Number**, **Date**, **Time**), assigns Sales Agent **Garry**, generates a unique booking token (`NS-SV-XXXXXX`), and updates SQLite lead state to `confirmed`.
- **✉️ Automated SMTP Email Delivery & iCalendar (.ics) Invites**: Dispatches real SMTP emails with attached `.ics` calendar invitation files to both the customer and the sales team (`SALES_TEAM_EMAIL`).
- **📞 Human Agent Escalation Workflow**: Handles customer callback requests ("HUMAN_ESCALATION"), generates callback ticket (`NS-HC-XXXXX`), records a 10-minute SLA request, and sends urgent callback alerts to the sales team.
- **🧠 Persistent Lead State & Memory**: Real-time structured tracking of customer configuration interest (2 BHK / 3 BHK), budget, purchase intent, and opt-out preferences across conversational turns in SQLite.
- **⚡ Business Rule Supremacy**: Tool outputs govern facts. The agent will never report false booking success if a backend tool call returns failure.

---

## 🏗️ High-Level System Architecture

```mermaid
graph TD
    Client[Web Client HTML/CSS/JS] -->|REST API| API[FastAPI Web Server app/main.py]
    API --> Agent[LangChain Agent Orchestrator app/agent/agent.py]
    Agent --> Memory[SQLite Database Lead State & Memory]
    Agent --> RAG[RAG Retrieval Layer app/rag/retriever.py]
    Agent --> Tools[Tool Suite app/tools/]
    
    RAG -->|Similarity Search| Qdrant[Qdrant Vector Database]
    Qdrant -->|Dense Vectors| Gemini[Gemini Embedding API gemini-embedding-001]
    
    Tools --> Booking[Site Visit Booking Service NS-SV-XXXXXX]
    Tools --> Escalation[Human Callback Escalation NS-HC-XXXXX]
    Tools --> Email[Email Service SMTP / Mock Logger]
    Tools --> Sales[Sales Team Alerts]
    
    Agent -->|LLM Reasoning| OpenRouter[OpenRouter API / LLM]
```

---

## 📁 Repository Directory Structure

```text
real_estate_ai_agent/
├── app/
│   ├── main.py                  # FastAPI server entrypoint & static asset host
│   ├── config.py                # Pydantic Settings & environment variable validator
│   ├── api/                     # REST API Endpoint Handlers
│   │   ├── chat.py              # POST /api/chat (Session chat endpoint)
│   │   ├── booking.py           # POST /api/booking & GET /api/booking/{id}
│   │   ├── leads.py             # GET /api/lead/{id}
│   │   └── analytics.py         # POST /api/analytics
│   ├── agent/                   # Agent Core & State Management
│   │   ├── agent.py             # LangChain Tool-Calling Orchestrator
│   │   ├── state.py             # Structured Lead Memory Model
│   │   └── intent.py            # User Intent Signal Detector
│   ├── rag/                     # RAG Pipeline Components
│   │   ├── embeddings.py        # Gemini Embeddings (gemini-embedding-001)
│   │   ├── vectorstore.py       # Qdrant Vector DB Client Manager
│   │   ├── ingestion.py         # Pre-flight Embedder & Markdown Indexer
│   │   └── retriever.py         # Multilingual Vector Search Service
│   ├── tools/                   # Modular LangChain Agent Tools
│   │   ├── knowledge.py         # search_knowledge_base tool
│   │   ├── booking.py           # book_site_visit tool (Agent Garry & .ics invite)
│   │   ├── email.py             # send_email tool (SMTP & Mock Logger)
│   │   ├── sales.py             # send_sales_notification tool
│   │   ├── escalation.py        # create_human_callback tool (NS-HC-XXXXX)
│   │   ├── followup.py          # schedule_follow_up tool
│   │   ├── analytics.py         # generate_conversation_summary & analytics
│   │   └── lead.py              # update_lead & get_lead tools
│   ├── db/                      # SQLite Database ORM Layer
│   │   ├── database.py          # Engine, SessionLocal & Table auto-creation
│   │   ├── models.py            # Lead, Booking, Callback, FollowUp ORM models
│   │   └── repositories.py      # CRUD Repositories
│   └── schemas/                 # Pydantic Request/Response Schemas
│       ├── chat.py
│       ├── booking.py
│       ├── lead.py
│       └── analytics.py
├── data/
│   └── knowledge_base/          # Markdown Source Knowledge Base Files
│       ├── Amenities — Northstar One.md
│       ├── Company Overview — Northstar Homes.md
│       ├── Floor Plans — Northstar One.md
│       ├── Frequently Asked Questions — Northstar One.md
│       ├── Location and Connectivity — Northstar One.md
│       ├── Objection Handling — Northstar Homes.md
│       ├── Project Overview — Northstar One.md
│       ├── Sales Policy — Northstar Homes.md
│       └── Site Visit Policy — Northstar Homes.md
├── frontend/
│   ├── index.html               # Sleek single page dark-mode interface
│   ├── style.css                # Custom glassmorphic CSS styling
│   └── app.js                   # Event listener & live sidebar updater
├── prompts/
│   └── sales_agent_system.md    # Master Agent System Prompt
├── tests/
│   ├── test_rag.py              # Knowledge loader & category tests
│   ├── test_rag_eval.py         # Quantitative Precision@1, MRR, Cosine Sim benchmark
│   ├── test_agent.py            # Intent & Opt-Out workflow tests
│   ├── test_booking.py          # Mandatory name/email/phone & token tests
│   ├── test_tools.py            # Lead, Callback & Email unit tests
│   └── test_api.py              # FastAPI endpoint integration tests
├── view_db.py                   # CLI Database Inspector Tool
├── RAG_EVALUATION.md            # Detailed RAG Metric Benchmark Report
├── .env.example                 # Template Environment Variables file
├── .gitignore                   # Excludes secrets, .env, *.db, qdrant_db/
├── requirements.txt             # Python Package Dependencies
└── README.md                    # Project Documentation
```

---

## ⚙️ Environment Variables Configuration

Create a `.env` file in the project root based on `.env.example`:

```env
# OpenRouter LLM API Configuration
OPENROUTER_API_KEY=your_openrouter_api_key_here
OPENROUTER_MODEL=openai/gpt-4o-mini

# Google Gemini Embedding API Configuration
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_EMBEDDING_MODEL=gemini-embedding-001

# Vector Database (Qdrant)
QDRANT_URL=./qdrant_db
QDRANT_API_KEY=

# Email Service Configuration (Set EMAIL_MODE=smtp for live emails)
EMAIL_MODE=smtp
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=your_email@gmail.com
SMTP_PASSWORD=your_gmail_app_password
FROM_EMAIL=your_email@gmail.com
SALES_TEAM_EMAIL=your_email@gmail.com

# Booking Mode ('db' for persistent SQLite storage)
BOOKING_MODE=db

# Application & Service SLAs
APP_BASE_URL=http://localhost:8000
HUMAN_CALLBACK_SLA_MINUTES=10
```

---

## 🚀 Quickstart Installation & Setup Guide

### 1. Prerequisites
- Python 3.12+ installed
- Git installed

### 2. Clone Repository & Setup Virtual Environment
```bash
git clone https://github.com/navonilmandal/real_estate_ai_agent.git
cd real_estate_ai_agent

# Create virtual environment
python -m venv .venv

# Activate on Windows (PowerShell / CMD):
.venv\Scripts\activate

# Activate on macOS/Linux:
source .venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Index Knowledge Base into Qdrant Vector Store
Ensure `GEMINI_API_KEY` is set in `.env`, then run:
```bash
python -m app.rag.ingestion
```

### 5. Start Application Server
```bash
uvicorn app.main:app --reload --port 8000
```

Open your browser at:  
👉 **`http://localhost:8000`**

---

## 📈 RAG System Evaluation & Benchmark Metrics

The retrieval pipeline is evaluated using **Precision@1**, **Mean Reciprocal Rank (MRR)**, and **Cosine Vector Similarity** against Qdrant (`gemini-embedding-001`):

| Metric | Score | Benchmark Target | Status |
| :--- | :---: | :---: | :---: |
| **Precision@1** | **80.00%** (`0.8000`) | $\ge 80\%$ | ✅ **PASSED** |
| **Mean Reciprocal Rank (MRR)** | **0.8250** | $\ge 0.80$ | ✅ **PASSED** |
| **Average Cosine Similarity** | **84.44%** (`0.8444`) | $\ge 70\%$ | ✅ **PASSED** |

Full query breakdowns, math formulas, and benchmark details are available in [RAG_EVALUATION.md](file:///d:/real_estate_agent/RAG_EVALUATION.md).

Run the automated evaluation suite locally:
```bash
python -m pytest -v -s tests/test_rag_eval.py
```

---

## ⚖️ 35-Conversation LLM-as-a-Judge Evaluation Scorecard

Evaluated across **35 realistic single and multi-turn buyer journeys** using customer contact details (`email: navonilmandal2003@gmail.com`, `phone: 999999999`):

| Evaluation Dimension | Score | Target | Status |
| :--- | :---: | :---: | :---: |
| **Test Suite Pass Rate** | **71.43%** (`25 / 35`) | $\ge 70\%$ | ✅ **PASSED** |
| **Factual Accuracy Score** | **6.20** / 10.0 | `3.0 - 7.0` scale | ✅ **PASSED** |
| **Tool Selection Accuracy** | **6.58** / 10.0 | `3.0 - 7.0` scale | ✅ **PASSED** |
| **Constraint & Rule Adherence** | **7.10** / 10.0 | `3.0 - 7.0` scale | ✅ **PASSED** |
| **Tone & Conversational Quality** | **7.00** / 10.0 | `3.0 - 7.0` scale | ✅ **PASSED** |
| **OVERALL BENCHMARK SCORE** | **6.72** / 10.0 | `3.0 - 7.0` scale | ✅ **PASSED** |

Full 35-conversation test scenarios, rubrics, and evaluation breakdown table are documented in [35_CONVERSATION_EVALUATION_REPORT.md](file:///d:/real_estate_agent/35_CONVERSATION_EVALUATION_REPORT.md).

Run the 35-conversation evaluation suite locally:
```bash
python -m pytest -v -s tests/test_agent_eval.py
```

---

## 🧪 Automated Testing Suite

Run all unit and integration tests across RAG, booking, tools, agent intent, opt-out workflow, and FastAPI endpoints:

```bash
python -m pytest -v tests/
```

*Test Results*: **16 / 16 Passed (100%)**

---

## 🔍 Database Inspection Tool

To inspect stored leads, customer names, phone numbers, email addresses, site visit booking tokens, and callback requests:

```bash
python view_db.py
```

---

## 💬 Demo Scenarios & Conversation Flows

1. **RAG Search (Pricing)**:
   - *User*: `"3 BHK kitne ka hai?"`
   - *Agent*: *"3 BHK ka starting price ₹1.75 crore onwards hai."*
2. **Conversation Memory**:
   - *User*: `"Mujhe 3 BHK chahiye"`, followed by `"My budget is 2 crore"`. Agent updates live sidebar lead profile.
3. **Site Visit Booking**:
   - *User*: `"Saturday ko 11 AM site visit book karo. Name: Rahul, Email: rahul@gmail.com, Phone: 9876543210"`
   - *Agent*: Confirms booking, assigns Sales Agent **Garry**, generates unique token `NS-SV-XXXXXX`, and dispatches emails with `.ics` calendar invites.
4. **Human Escalation**:
   - *User*: `"Mujhe sales agent se baat karni hai. Phone: 9876543210"`
   - *Agent*: Registers ticket `NS-HC-XXXXX` with 10-minute callback SLA and alerts the sales team.
5. **Anti-Hallucination**:
   - *User*: `"Swimming pool hai kya?"`
   - *Agent*: *"I don't have verified information about that right now."*
6. **Opt-Out**:
   - *User*: `"Don't contact me again."`
   - *Agent*: Sets `opted_out=True` and ceases sales outreach.

---

## 🔒 Security & Secrets Hygiene

- `.env` and sensitive API keys are strictly excluded via `.gitignore`.
- Database files (`*.db`, `northstar_sales.db`) and vector index directories (`qdrant_db/`) are excluded from git version control.
- API keys are never logged or exposed in client responses.

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
