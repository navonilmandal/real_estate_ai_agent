# Northstar AI — Complete System Architecture & Engineering Documentation

**Project:** Northstar AI — Real Estate AI Sales Assistant  
**Flagship Property Domain:** Northstar One by Northstar Homes (Sector 79, Gurugram)  
**Repository:** `https://github.com/navonilmandal/real_estate_ai_agent`  
**Version Documented:** Current codebase (`FastAPI 1.0.0`, ML Stages 1–4)

---

## Table of Contents

- [PART A — PROJECT OVERVIEW](#part-a--project-overview)
  - [1. Introduction](#1-introduction)
  - [2. Problem Definition](#2-problem-definition)
  - [3. Proposed Solution](#3-proposed-solution)
  - [4. Objectives and Scope](#4-objectives-and-scope)
- [PART B — COMPLETE SYSTEM ARCHITECTURE](#part-b--complete-system-architecture)
  - [5. High-Level System Architecture](#5-high-level-system-architecture)
  - [6. Component Architecture Inventory](#6-component-architecture-inventory)
  - [7. Complete End-to-End System Workflow](#7-complete-end-to-end-system-workflow)
- [PART C — DETAILED FEATURE DOCUMENTATION](#part-c--detailed-feature-documentation)
  - [8. Conversational AI System](#8-conversational-ai-system)
  - [9. RAG — Retrieval-Augmented Generation](#9-rag--retrieval-augmented-generation)
  - [10. AI Agent and Tool Calling](#10-ai-agent-and-tool-calling)
  - [11. Lead Management and Qualification](#11-lead-management-and-qualification)
  - [12. Site-Visit Scheduling and Booking](#12-site-visit-scheduling-and-booking)
  - [13. Human Escalation, Callback and Follow-up](#13-human-escalation-callback-and-follow-up)
  - [14. Voice AI Architecture](#14-voice-ai-architecture)
  - [15. Admin Dashboard and Lead Intelligence](#15-admin-dashboard-and-lead-intelligence)
- [PART D — MACHINE LEARNING SYSTEM](#part-d--machine-learning-system)
  - [16. ML Architecture Overview](#16-ml-architecture-overview)
  - [17. Stage 1 — XGBoost Automotive CRM Prototype](#17-stage-1--xgboost-automotive-crm-prototype)
  - [18. Stage 2 — Live ML Integration](#18-stage-2--live-ml-integration)
  - [19. Stage 3 — Lead Intelligence UI](#19-stage-3--lead-intelligence-ui)
  - [20. Stage 4 — Real-Estate-Specific ML Foundation](#20-stage-4--real-estate-specific-ml-foundation)
  - [21. ML Limitations and Future Roadmap](#21-ml-limitations-and-future-roadmap)
- [PART E — DATABASE AND API DESIGN](#part-e--database-and-api-design)
  - [22. Database Architecture](#22-database-architecture)
  - [23. API Documentation](#23-api-documentation)
  - [24. Data Flow and Persistence](#24-data-flow-and-persistence)
- [PART F — FRONTEND, SECURITY AND DEPLOYMENT](#part-f--frontend-security-and-deployment)
  - [25. Frontend Architecture](#25-frontend-architecture)
  - [26. Security and Privacy](#26-security-and-privacy)
  - [27. Deployment and Configuration](#27-deployment-and-configuration)
  - [28. Testing and Quality Assurance](#28-testing-and-quality-assurance)
- [PART G — FINAL TECHNICAL EXPLANATION](#part-g--final-technical-explanation)
  - [29. Complete System Walkthrough](#29-complete-system-walkthrough)
  - [30. Technology Stack](#30-technology-stack)
  - [31. Current System Status](#31-current-system-status)
  - [32. Limitations and Future Enhancements](#32-limitations-and-future-enhancements)

---

## PART A — PROJECT OVERVIEW

### 1. Introduction

**Northstar AI** is a full-stack, multi-modal, agentic Retrieval-Augmented Generation (RAG) sales assistant and operations platform built for **Northstar Homes**, supporting buyer inquiries and site-visit coordination for its residential project **Northstar One** in **Sector 79, Gurugram**.

Software-wise, it combines five tightly integrated subsystems behind a FastAPI REST API (`app/main.py`) and a responsive web workspace (`frontend/`):

1. **Tool-Calling Conversational AI (`app/agent/`)**: A LangChain-orchestrated OpenRouter LLM loop bound to 13 modular business tools, with an intent-driven rule fallback engine if external LLM quota or connectivity fails.
2. **Multilingual Domain RAG (`app/rag/`)**: Google Gemini dense embeddings (`gemini-embedding-001`) indexed in Qdrant (`northstar_knowledge_base`) over 9 curated domain Markdown knowledge documents (`data/knowledge_base/*.md`) supporting English, Hindi, and Hinglish.
3. **Multimodal Voice Interaction (`app/voice/`)**: Push-to-talk browser audio recording sent to Groq Whisper STT (`whisper-large-v3-turbo`), routed through the exact same LangChain agent session, synthesized via OpenRouter HeyGen TTS (`heygen/heygen-voice-1-turbo:free`), and backed by browser Web Speech API fallback (`window.speechSynthesis`).
4. **Transactional Scheduling & Lead Operations (`app/scheduling/`, `app/tools/`, `app/db/`)**: Persistent SQLite/SQLAlchemy CRM tracking, serialized multi-worker 60-minute Experience Centre slot assignment (`BEGIN IMMEDIATE`), leave management, SMTP/`.ics` calendar dispatch, 10-minute SLA human callbacks, and scheduled follow-ups.
5. **Lead Conversion Intelligence (`app/ml/`, `app/ml/real_estate/`)**: A four-stage ML progression pairing an experimental cross-domain XGBoost prototype (Stages 1–3, labeled transparently in the admin dashboard with on-demand SHAP explanations) with a leakage-safe real-estate outcome auditing and dataset-readiness pipeline (Stage 4).

**Intended Users:**
- **Prospective Property Buyers:** Interact via web chat, push-to-talk voice, and direct interactive booking modals in English, Hindi, or Hinglish.
- **Sales Administrators / Team Leads:** Sign into the JWT-protected **Team & Scheduling** panel to manage executives, leaves, bookings, workload distribution, experimental ML propensity scores, and audited sales outcomes.

**Why Northstar AI Differs from Conventional Chatbots:**
Traditional rule-based or FAQ chatbots rely on static decision trees, fail on code-mixed Hinglish queries, hallucinate unverified amenities or discounts when pushed, cannot execute real backend transactions safely, and capture flat chat logs with no team scheduling or structured funnel memory. Northstar AI separates *factual grounding* (Qdrant RAG + strict no-hallucination policy), *business state execution* (typed Python tools backed by ACID SQLite transactions), and *cross-session analytical intelligence* (`lead_predictions`, `lead_outcomes`, `lead_interaction_events`).

---

### 2. Problem Definition

| Problem Area | Operational Challenge | Business Impact |
| :--- | :--- | :--- |
| **Manual enquiry handling** | Sales staff manually answer first-touch messages across disparate channels. | High response latency, high labor cost per inquiry, and lost after-hours traffic. |
| **Delayed buyer responses** | Prospective residential buyers researching pricing or location expect immediate answers. | Prospective buyers drop off to competing Gurugram developments. |
| **Difficulty qualifying leads** | Early chats often omit structured capture of BHK preference, budget, contact info, or urgency. | Sales executives waste call time on unqualified leads without context. |
| **Repetitive property questions** | Constant repeated questions on 2 BHK / 3 BHK starting prices, Sector 79 connectivity, and visit rules. | Executive bandwidth is drained by tier-1 informational queries. |
| **Inconsistent agent answers** | Ad-hoc human responses risk quoting unverified discounts, carpet areas, or unlisted amenities. | Brand distrust, compliance issues, and disputed buyer expectations. |
| **Fragmented interaction history** | Unstructured chat logs lose continuity between pricing inquiries, bookings, and callbacks. | Buyers must repeat requirements when escalated to human sales representatives. |
| **Manual site-visit scheduling** | Spreadsheet/phone coordination risks overlapping time slots, uneven executive workload, and missed leave conflicts. | Double-booked visits, executive burnout, and missed on-site walk-ins. |
| **Missed follow-ups & escalations** | Callback requests and follow-up dates slip without formal tickets, SLAs, or reminders. | Warm buyers go cold between initial chat and Experience Centre visit. |
| **Lack of centralized lead intelligence** | Admins lack a unified view showing lead status, follow-up need, predictive scoring, and feature attributions. | Blind prioritization of follow-up queues. |
| **Conventional chatbot limitations** | Scripted bots break on Hinglish (*"3 BHK kitne ka hai?"*), ignore opt-outs, and cannot attach `.ics` calendar invites or execute DB locks. | Poor buyer UX and zero end-to-end operational automation. |

---

### 3. Proposed Solution

| Problem | Northstar AI Solution | Relevant System Component | Expected Benefit (Distinguishing Measured vs. Projected) |
| :--- | :--- | :--- | :--- |
| **Manual & delayed property enquiries** | 24/7 FastAPI web + voice assistant with persistent session memory and intent fallback engine. | `app/api/chat.py`, `app/agent/agent.py`, `frontend/app.js` | Immediate automated first-response capability (71.43% pass rate across 35 evaluated benchmark scenarios). |
| **Repetitive & inconsistent Q&A** | Semantic RAG retrieval over 9 curated Markdown files with strict no-hallucination prompt rules. | `app/rag/ingestion.py`, `app/rag/retriever.py`, `prompts/sales_agent_system.md` | Verified retrieval metrics in `RAG_EVALUATION.md`: **80.00% Precision@1**, **0.8250 MRR**, **84.44% Avg Cosine Similarity**. |
| **Unstructured lead qualification** | Automatic SQLite lead record creation and incremental extraction of `configuration`, `budget`, contact details, and intent. | `app/tools/lead.py`, `app/db/repositories.py`, `app/agent/state.py` | Expected: cleaner pre-visit executive briefings *(not yet A/B measured on live sales)*. |
| **Fragmented interaction history** | Persistent `chat_messages` plus privacy-safe non-PII structured event logging (`lead_interaction_events`). | `app/db/models.py`, `app/db/interaction_repository.py` | Expected: unified session continuity and clean future ML features *(audit active; historical interactive volume = 10 sessions)*. |
| **Manual site-visit scheduling** | Serialized `BEGIN IMMEDIATE` multi-worker slot allocation (10 executives, 09:00–18:00 IST start slots, leave checks, least-loaded fair tie-breaking) + `.ics` emails. | `app/scheduling/scheduler.py`, `app/scheduling/availability.py`, `app/scheduling/assignment.py`, `app/tools/email.py` | Verified conflict prevention and balanced rotation across 20 scheduling tests (`tests/test_scheduling_system.py`). |
| **Missed follow-ups & escalations** | Explicit `NS-HC-XXXXX` callback tickets (`HUMAN_CALLBACK_SLA_MINUTES=10`), `NS-FU-XXXXX` follow-ups, opt-out blocking, and sales alerts. | `app/tools/escalation.py`, `app/tools/followup.py`, `app/tools/sales.py` | Verified ticket creation & opt-out blocking in unit and API tests. |
| **Lack of lead intelligence** | Admin-only **Lead Intelligence** dashboard with Stage 1–3 prototype propensity scores + on-demand SHAP + Stage 4 outcome tracking & readiness gates. | `app/ml/`, `app/ml/real_estate/`, `app/api/lead_prediction.py`, `app/api/outcomes.py`, `frontend/lead_intelligence.js` | Prototype metrics verified on Quillon automotive data; real-estate sales prioritization awaits genuine verified outcome accumulation. |

---

### 4. Objectives and Scope

#### Primary Project Objectives
- **Functional Objectives:** Deliver multilingual text and voice buyer assistance (English, Hindi, Hinglish), grounded Q&A, interactive & conversational site-visit booking, team workload/leave management, callback escalation, and opt-out enforcement.
- **Technical Objectives:** Enforce modular boundaries across FastAPI routers, LangChain orchestration, Qdrant vector storage, ACID SQLite scheduling transactions, JWT admin authorization, and isolated ML packages.
- **AI / ML Objectives:** Prevent LLM fabrication on missing property facts; build an honest cross-domain ML prototype (`app/ml/`) followed by a leakage-safe, chronologically valid, outcome-audited real-estate ML foundation (`app/ml/real_estate/`) that refuses to train on unverified or fabricated labels.
- **Business Objectives:** Reduce lead-to-visit friction for **Northstar One (Sector 79, Gurugram)** while preserving executive utilization and auditable sales outcomes.

#### Current Operational Scope & Explicit Exclusions
- **Geographic & Project Scope:** Strictly scoped to **Northstar Homes** and its flagship residential development **Northstar One** in **Sector 79, Gurugram** (`2 BHK` from `₹1.35 crore onwards`, `3 BHK` from `₹1.75 crore onwards` per `data/knowledge_base/Project Overview — Northstar One.md`).
- **Explicit Exclusions / Unimplemented Scope:**
  - *No Multi-Project Dynamic Catalog:* Knowledge base chunks and metadata default to `"Northstar One"`; external MLS/RERA feeds do not exist.
  - *No Automated Real-Estate Outcome Inference:* Booking a site visit is **not** treated as a property purchase conversion.
  - *No Validated Real-Estate ML Conversion Scoring Yet:* Current live scores in Stage 2/3 are **experimental automotive-CRM prototype scores** (`0` verified sales exist in `northstar_sales.db` today).
  - *Frontend Role Scope:* Interactive outcome recording APIs (`app/api/outcomes.py`) exist in backend REST routes; an admin UI modal specifically for manual outcome entry is not yet added to `frontend/`.

---

## PART B — COMPLETE SYSTEM ARCHITECTURE

### 5. High-Level System Architecture

```mermaid
flowchart LR
    Buyer["End User / Buyer"]
    AdminUser["Admin / Sales Manager"]

    subgraph ClientLayer["Client Layer (frontend/)"]
        ChatUI["Chat UI + Lead Sidebar (index.html, app.js)"]
        VoiceCapture["Push-to-Talk Recorder + Audio Player (MediaRecorder / speechSynthesis)"]
        BookingUI["Interactive Booking Modal (index.html, app.js)"]
        AdminUI["Team & Scheduling + Lead Intelligence UI (index.html, app.js, lead_intelligence.js)"]
    end

    subgraph APILayer["Backend API Layer (FastAPI — app/main.py, app/api/)"]
        ChatAPI["/api/chat (chat.py)"]
        VoiceAPI["/api/voice/* (voice.py)"]
        BookingAPI["/api/booking/* (booking.py)"]
        LeadAPI["/api/lead/* & /api/analytics (leads.py, analytics.py)"]
        AdminAuth["/api/admin/login & /me (auth.py JWT)"]
        AdminSchedAPI["/api/admin/workers,leaves,bookings,overview,workload (admin.py)"]
        AdminMLAPI["/api/admin/ml/* & /leads/predictions (lead_prediction.py)"]
        AdminOutcomeAPI["/api/admin/leads/*/outcomes & /readiness (outcomes.py)"]
    end

    subgraph AIOrchestration["AI Orchestration Layer (app/agent/)"]
        Orchestrator["SalesAgentOrchestrator (agent.py, up to 5 tool turns)"]
        RuleFallback["Intent Rule Fallback Engine (intent.py, agent.py)"]
        LeadState["StructuredLeadState (state.py)"]
        VoiceCtrl["VoiceController (voice_controller.py, stt_service.py, tts_service.py)"]
    end

    subgraph RAGLayer["RAG & Knowledge Layer (app/rag/, data/)"]
        KB["9 Knowledge Markdown Files (data/knowledge_base/)"]
        Ingest["Ingestion & Chunking (ingestion.py)"]
        Retriever["Similarity Retriever (retriever.py, vectorstore.py)"]
        Embedder["GeminiEmbeddings (embeddings.py)"]
        QdrantDB[("Qdrant Vector DB (./qdrant_db)")]
    end

    subgraph BusinessLayer["Business Logic & Tool Layer (app/tools/, app/scheduling/)"]
        Tools["13 LangChain Tools (knowledge, lead, booking, email, sales, escalation, followup, analytics)"]
        Scheduler["SchedulingService (scheduler.py — BEGIN IMMEDIATE)"]
        AvailAssign["Availability & Least-Loaded Assigner (availability.py, assignment.py, validation.py)"]
        EmailDispatch["Email & iCalendar Generator (email.py, sales.py)"]
    end

    subgraph PersistenceLayer["Persistence Layer (app/db/)"]
        Repos["Repositories (repositories.py, prediction_repository.py, outcome_repository.py, interaction_repository.py)"]
        SQLiteDB[("SQLite DB (northstar_sales.db — 11 tables)")]
    end

    subgraph MLLayer["ML Intelligence Layer (app/ml/ & app/ml/real_estate/)"]
        LiveFeat["Live Feature Extractor (live_feature_extractor.py — 6/17 mapped)"]
        PredSvc["LeadPredictionService + SHAP Explainer (prediction_service.py, predict.py, explain.py)"]
        Stage1Art[("Stage 1 Artifacts (models/lead_scoring/v_20261126_134059/)")]
        Stage4RE["Stage 4 Real-Estate Pipeline (train.py, data_validation.py, label_builder.py)"]
        Stage4Art[("Stage 4 Candidate Registry (models/real_estate_lead_scoring/ — Empty/Gated)")]
    end

    subgraph ExternalServices["External Services & Local Artifacts"]
        OpenRouterLLM["OpenRouter Chat API (LLM)"]
        GeminiAPI["Google Gemini Embedding API"]
        GroqAPI["Groq Whisper STT API"]
        HeyGenAPI["OpenRouter HeyGen TTS API"]
        SMTPServer["SMTP Server / logs/emails/ Mock"]
    end

    Buyer --> ChatUI
    Buyer --> VoiceCapture
    Buyer --> BookingUI
    AdminUser --> AdminUI

    ChatUI -->|"POST /api/chat"| ChatAPI
    VoiceCapture -->|"POST /api/voice/conversation"| VoiceAPI
    BookingUI -->|"GET slots / POST create"| BookingAPI
    ChatUI -->|"GET lead / POST email"| LeadAPI
    AdminUI -->|"POST login"| AdminAuth
    AdminUI -->|"Bearer JWT"| AdminSchedAPI
    AdminUI -->|"Bearer JWT"| AdminMLAPI
    AdminUI -->|"API (No UI form yet)"| AdminOutcomeAPI

    ChatAPI --> Orchestrator
    VoiceAPI --> VoiceCtrl
    VoiceCtrl -->|"Audio"| GroqAPI
    VoiceCtrl -->|"Transcript"| Orchestrator
    VoiceCtrl -->|"Agent text"| HeyGenAPI

    Orchestrator --> LeadState
    Orchestrator -->|"On LLM error"| RuleFallback
    Orchestrator <-->|"Tool calls"| Tools
    Orchestrator <-->|"Inference"| OpenRouterLLM

    KB --> Ingest --> Embedder --> QdrantDB
    Tools --> Retriever --> Embedder --> GeminiAPI
    Retriever <--> QdrantDB

    BookingAPI --> Scheduler
    Tools --> Scheduler
    Scheduler --> AvailAssign
    Scheduler --> EmailDispatch --> SMTPServer

    Orchestrator --> Repos
    Tools --> Repos
    Scheduler --> Repos
    AdminSchedAPI --> Repos
    AdminOutcomeAPI --> Repos
    Repos <--> SQLiteDB

    Repos -->|"Post-commit safe trigger"| PredSvc
    PredSvc --> LiveFeat
    PredSvc --> Stage1Art
    PredSvc --> Repos
    AdminMLAPI --> PredSvc
    AdminOutcomeAPI --> Stage4RE
    Stage4RE --> SQLiteDB
    Stage4RE -->|"When gate passes"| Stage4Art
```

#### Layer-by-Layer Explanation
1. **Client Layer (`frontend/`)**: Single-page web app served by FastAPI `StaticFiles` at `/`. Supports text chat, lead overview sidebar, quick developer scenario chips, direct site-visit booking modal with calendar picker, push-to-talk audio recording, and a JWT-gated Admin panel with 7 sub-tabs (`Overview`, `Executives`, `Calendar`, `Leaves`, `Bookings`, `Workload Analytics`, `Lead Intelligence`).
2. **Backend / API Layer (`app/main.py`, `app/api/`)**: Exposes REST endpoints across 9 router modules, CORS middleware (`allow_origins=["*"]`), request/response validation via Pydantic v2 schemas, `/health`, and JWT bearer authentication (`HS256` via `PyJWT`, passwords hashed via `bcrypt`).
3. **AI Orchestration Layer (`app/agent/`, `app/voice/`)**: Manages turn-by-turn message persistence, constructs prompt context injecting `StructuredLeadState`, binds all 13 LangChain tools to `ChatOpenAI` (configured for OpenRouter), executes up to 5 tool-calling iterations, and gracefully degrades to `detect_user_intents` rule handling on LLM failure. `VoiceController` chains STT -> Orchestrator -> TTS cleanly per session.
4. **RAG & Knowledge Layer (`app/rag/`, `data/knowledge_base/`)**: Loads 9 domain Markdown files, chunks text (`600` chars / `100` overlap), embeds via Google Gemini (`gemini-embedding-001`), and performs cosine similarity lookup against local or remote Qdrant collections.
5. **Business Logic & Scheduling Layer (`app/tools/`, `app/scheduling/`)**: Encapsulates all side-effecting CRM, notification, calendar `.ics`, and transactional booking operations. Enforces Asia/Kolkata business hours (`09:00–18:00` hourly starts), approved leaves, conflict checks, and least-loaded deterministic worker selection.
6. **Persistence Layer (`app/db/`)**: SQLAlchemy ORM over `sqlite:///./northstar_sales.db` (configurable via `DATABASE_URL`) managing 11 tables across operational CRM records, stage 2 predictions, and stage 4 outcome/interaction audit records.
7. **ML Intelligence Layer (`app/ml/`, `app/ml/real_estate/`)**: Completely decoupled from chat latency. Stage 1–3 scores new/updated leads synchronously inside non-blocking `try/except` hooks using offline Quillon automotive XGBoost + isotonic calibration + SHAP; Stage 4 provides real-estate point-in-time feature extraction, audited target labels, readiness gates, and candidate training isolated under `models/real_estate_lead_scoring/`.
8. **External Services**: OpenRouter (`/chat/completions` & `/audio/speech`), Google Gemini Embeddings, Groq Whisper (`/audio/transcriptions`), and SMTP (`smtp.gmail.com:587` or local `.txt` file logger in `EMAIL_MODE=mock`).

---

### 6. Component Architecture Inventory

| Component | File / Directory | Primary Responsibility | Key Inputs | Key Outputs | Key Dependencies | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **App Server** | `app/main.py` | FastAPI initialization, lifespan `init_db()`, router registration, static mount | HTTP requests | JSON REST responses & frontend HTML | FastAPI, routers, `app/db/database.py` | **Implemented** |
| **Configuration** | `app/config.py` | Pydantic `Settings` loading `.env` keys, email/booking/voice/JWT defaults | `.env`, OS env vars | Typed `settings` singleton | `pydantic-settings`, `python-dotenv` | **Implemented** |
| **Agent Orchestrator** | `app/agent/agent.py`, `state.py`, `intent.py` | LangChain tool-calling loop, opt-out guard, context assembly, rule fallback | `session_id`, `user_message` | Reply text, `lead_id`, executed `actions[]` | `langchain-openai`, `app/tools/`, `app/db/` | **Implemented** |
| **RAG Subsystem** | `app/rag/*.py` | Markdown chunking, Gemini embeddings, Qdrant collection indexing & search | `.md` files / query string | Ranked content chunks + similarity scores | `qdrant-client`, `langchain-qdrant`, Gemini SDKs | **Implemented** |
| **Agent Tool Suite** | `app/tools/*.py` | 13 `@tool` functions (KB, lead, booking, email, sales, escalation, followup, summary) | Typed tool args | JSON tool outputs / side effects | `langchain-core`, `SchedulingService`, `smtplib` | **Implemented** |
| **Scheduling Engine** | `app/scheduling/*.py` | Slot validation (`Asia/Kolkata`), leave/overlap checks, `BEGIN IMMEDIATE` worker assignment | `visit_date`, `visit_time`, customer info | Booking ID, `NS-TK-XXXXXXXX`, assigned worker, `.ics` | SQLAlchemy (`text("BEGIN IMMEDIATE")`), `zoneinfo` | **Implemented** |
| **Voice Pipeline** | `app/voice/*.py` | Audio validation, Groq STT transcription, HeyGen TTS synthesis + WAV wrap | Uploaded audio / text | Transcript JSON, base64 RIFF WAV audio | `httpx`, `wave`, Groq API, OpenRouter TTS API | **Implemented** (TTS rate-limit mitigated via JS fallback) |
| **Database & Migration** | `app/db/database.py`, `models.py`, `migrate.py` | 11 SQLAlchemy ORM tables, idempotent column migration, 10 worker seeds, admin seed | `DATABASE_URL`, `settings` | Persisted SQLite tables & records | `sqlalchemy`, `bcrypt` | **Implemented** |
| **Repositories** | `app/db/repositories.py`, `prediction_repository.py`, `outcome_repository.py`, `interaction_repository.py` | Data access, prediction history/pagination, controlled outcome audit, deduped interaction events | `Session`, domain filters | ORM objects / paginated dicts | `app/db/models.py`, Stage 2 `prediction_service` | **Implemented** |
| **Stage 1–3 ML** | `app/ml/*.py`, `models/lead_scoring/` | Offline Quillon XGBoost + Isotonic + live 6/17 feature mapping + SHAP APIs | `LeadModel` attributes | Score `[0,1]`, `XX.X / 100`, SHAP log-odds | `xgboost`, `scikit-learn`, `shap`, `joblib` | **Experimental** (Automotive CRM prototype) |
| **Stage 4 Real-Estate ML** | `app/ml/real_estate/*.py`, `app/api/outcomes.py` | Audited outcomes, non-PII events, point-in-time (`+24h`) features, readiness gates, gated training | Northstar SQLite tables | Readiness JSON/MD reports; unpromoted candidates when ready | `pandas`, `scikit-learn`, `xgboost`, `shap` | **Implemented** (Data infra ready; training gated at 0 outcomes) |
| **Frontend UI** | `frontend/index.html`, `app.js`, `lead_intelligence.js`, `style.css` | Chat UX, audio recorder, browser TTS fallback, booking modal, admin + Lead Intelligence tabs | DOM events, REST JSON | Interactive web workspace | Vanilla ES6+, Google Fonts | **Implemented** |

---

### 7. Complete End-to-End System Workflow

Every buyer message or voice turn traverses a concrete, deterministic pipeline across FastAPI, SQLite, LangChain, Qdrant, and post-commit ML hooks:

1. **Frontend Initialization:** `frontend/app.js` loads `northstar_session_id` from `localStorage` (generating `session-<random>` if absent), updates `#session-id-val`, and awaits text or microphone input.
2. **Input Submission:**
   - **Text path:** User submits `#chat-form`, sending `POST /api/chat` (`app/api/chat.py`).
   - **Voice path:** Clicking `#btn-mic` starts `MediaRecorder`, stops on second click, posts audio `FormData` to `POST /api/voice/conversation` (`app/api/voice.py`), transcribes via Groq `whisper-large-v3-turbo`, and passes `transcript` into `orchestrator.process_message(...)`.
3. **Session & Opt-Out Resolution:** `SalesAgentOrchestrator.process_message` (`app/agent/agent.py`) calls `LeadRepository.get_or_create(db, session_id)`.
   - *Branch A (New lead):* Creates `leads` row (`NS-L-XXXXXX`), logs `initial_enquiry` interaction event, triggers safe Stage 2 prototype ML scoring (`lead_created`).
   - *Branch B (`lead.opted_out == True`):* Records user/agent messages and short-circuits immediately with `{actions: [{"tool": "opted_out_check", "status": "blocked"}]}` — bypassing LLM calls and tools.
4. **History & State Context Construction:** Fetches up to `20` recent turns (`ChatHistoryRepository.get_history`), builds `StructuredLeadState.to_summary_string()`, injects it alongside `prompts/sales_agent_system.md`, and checks API keys (`OPENROUTER_API_KEY`, `GEMINI_API_KEY`).
5. **LLM Reasoning & Tool Loop (`<= 5` turns):** `ChatOpenAI.bind_tools(ALL_TOOLS).invoke(messages)` iterates until the model emits a plain-text reply with no `tool_calls` (or hits `turn_count == 5`). Each requested tool executes and appends a `ToolMessage` with raw tool output back to the model.
   - *Fallback Branch (Exception during LLM call):* Activates `detect_user_intents(user_message)` (`app/agent/intent.py`) handling opt-out, human callback escalation, site-visit extraction/booking, config/budget updates, or RAG search rules deterministically.
6. **Side-Effect Execution & Persistence:** Tools update `leads`, create `site_visit_bookings`, `human_callbacks`, or `follow_ups`, record privacy-safe events in `lead_interaction_events`, and refresh `lead_predictions` post-commit when meaningful ML fields change.
7. **Response Delivery & Post-Processing:** Final agent reply is saved in `chat_messages`, returned to the browser, rendered with Markdown + action badges (booking token, escalation ticket, email badge), auto-spoken via HeyGen WAV (or Web Speech fallback) on voice turns, and sidebar cards sync via `GET /api/lead/{lead_id}`. If the assistant explicitly asks for site visit Name/Email without an already-completed booking action, `frontend/app.js` highlights an inline button and auto-opens `#modal-booking` after `450ms`.

#### Sequence Diagram 1 — Typical Text-Based Property Enquiry (`3 BHK` Price & Lead Qualification)

```mermaid
sequenceDiagram
    actor Buyer
    participant UI as Frontend (app.js)
    participant API as FastAPI (/api/chat)
    participant Orch as SalesAgentOrchestrator
    participant DB as SQLite Repositories
    participant LLM as OpenRouter LLM
    participant RAG as search_knowledge_base -> Qdrant

    Buyer->>UI: Sends "I am looking for a 3 BHK, what is the price?"
    UI->>API: POST /api/chat {session_id, message}
    API->>Orch: process_message(session_id, message)
    Orch->>DB: LeadRepository.get_or_create(session_id)
    DB-->>Orch: LeadModel (NS-L-XXXXXX)
    Orch->>DB: ChatHistoryRepository.add_message("user", msg)
    DB->>DB: Hook -> record customer_replied + price_enquiry + prop_details events
    Orch->>DB: ChatHistoryRepository.get_history(limit=20)
    Orch->>LLM: SystemMessage(prompt + lead state) + history + ALL_TOOLS
    LLM-->>Orch: tool_calls: update_lead(config="3 BHK"), search_knowledge_base("3 BHK price")
    Orch->>DB: update_lead -> commits config + triggers ML score ("lead_updated")
    Orch->>RAG: similarity_search_with_score("3 BHK price", k=2)
    RAG-->>Orch: Chunks from Floor Plans / Project Overview (₹1.75 Cr onwards)
    Orch->>LLM: Append ToolMessages
    LLM-->>Orch: Grounded response mentioning 3 BHK ₹1.75 Cr onwards & inviting site visit
    Orch->>DB: ChatHistoryRepository.add_message("agent", final_response)
    Orch-->>API: {session_id, lead_id, message, actions}
    API-->>UI: 200 OK JSON
    UI->>API: GET /api/lead/{lead_id} (sidebar refresh)
    UI-->>Buyer: Displays response & updates Lead Overview ("3 BHK")
```

#### Sequence Diagram 2 — Site-Visit Booking (Direct Modal / Tool Flow)

```mermaid
sequenceDiagram
    actor Buyer
    participant Modal as Booking Modal (app.js)
    participant BAPI as FastAPI (/api/booking/create)
    participant Sched as SchedulingService.book_site_visit
    participant DB as SQLite (BEGIN IMMEDIATE)
    participant Mail as Email / .ics Dispatcher
    participant ML as Prediction & Event Hooks

    Buyer->>Modal: Selects date & 60-min slot, submits Name/Email/Phone
    Modal->>BAPI: POST /api/booking/create
    BAPI->>Sched: Validate name, email, phone, date, Asia/Kolkata slot (09:00-18:00)
    Sched->>DB: Check idempotency (phone + visit_date + start_time + confirmed)
    Sched->>DB: Execute BEGIN IMMEDIATE (serialize concurrent writes)
    Sched->>DB: get_available_workers() (active, no overlap, no approved leave)
    Sched->>DB: assign_worker() (fewest day bookings, oldest last assignment, id)
    Sched->>DB: Re-check worker availability, update LeadModel, insert SiteVisitBookingModel (NS-SV-XXXXXX, NS-TK-XXXXXXXX)
    DB-->>Sched: COMMIT transaction & close session
    Sched->>ML: Record "site_visit_booked" interaction + non-blocking ML score refresh
    Sched->>Mail: dispatch_booking_emails_for_worker(.ics attached)
    Mail-->>Sched: Customer + Sales Team email status (SMTP or logs/emails/)
    Sched-->>BAPI: {success: true, booking_id, booking_token, assigned_agent, ...}
    BAPI-->>Modal: BookingResponse JSON
    Modal-->>Buyer: Displays confirmation badge, booking token & executive name
```

---

## PART C — DETAILED FEATURE DOCUMENTATION

### 8. Conversational AI System

- **Orchestrator Core (`app/agent/agent.py`):** `SalesAgentOrchestrator` reads `prompts/sales_agent_system.md` at instantiation and configures `ChatOpenAI` with `openai_api_base="https://openrouter.ai/api/v1"`, `model=settings.OPENROUTER_MODEL`, `temperature=0.2`, `max_tokens=600`.
- **Session & Context Continuity:** Sessions are keyed by `session_id` (persisted browser-side in `localStorage`). On each turn, `ChatHistoryRepository.get_history(db, session_id, limit=20)` loads the last 20 messages chronologically into LangChain `HumanMessage` / `AIMessage` objects, paired with a fresh `StructuredLeadState` summary (`app/agent/state.py`).
- **Opt-Out Enforcement:** Checked *before* any LLM or RAG call (`if lead.opted_out:`). Also supported inside the fallback engine (`intents["opt_out"]`).
- **Anti-Hallucination Design:**
  - `prompts/sales_agent_system.md` instructs the model never to invent amenities (swimming pool, gym), discounts, or carpet areas not found in `search_knowledge_base`, defaulting to: *"I don't have verified information about that right now."*
  - Low temperature (`0.2`) and explicit instruction: *"Business Rule Supremacy — never output chain of thought; report assigned executive from tool response."*
- **Error Handling & Resilience:**
  - Missing `OPENROUTER_API_KEY` or `GEMINI_API_KEY` returns a safe configuration notice without crashing FastAPI.
  - Individual tool exceptions are caught per tool call and returned as `ToolMessage(content="Error executing ...")` so the model can inform the customer or recover.
  - Full LLM outage / HTTP quota exhaustion triggers the regex + keyword rule engine (`app/agent/intent.py` + lines 195–317 of `app/agent/agent.py`), handling opt-out, callback escalation, site visit capture, BHK/budget tracking, and curated KB fallback responses cleanly.

---

### 9. RAG — Retrieval-Augmented Generation

```mermaid
flowchart TD
    Files["9 Knowledge Base Markdowns (data/knowledge_base/*.md)"]
    Cat["Category Classifier (get_category_from_filename)"]
    Split["RecursiveCharacterTextSplitter (chunk_size=600, overlap=100)"]
    Docs["LangChain Documents + Metadata (source, category, project='Northstar One', chunk_id)"]
    Embed["GeminiEmbeddings (gemini-embedding-001 via google.generativeai / google.genai fallback)"]
    Qdrant[("Qdrant Collection 'northstar_knowledge_base' (COSINE distance)")]

    Query["User / Tool Query (English, Hindi, Hinglish)"]
    QEmbed["Embed Query -> Dense Vector"]
    Search["similarity_search_with_score(query, k=4 / tool k=2)"]
    ToolOut["Formatted Chunks + Source + Category -> LLM Context"]

    Files --> Cat --> Split --> Docs --> Embed --> Qdrant
    Query --> QEmbed --> Search <--> Qdrant
    Search --> ToolOut
```

- **Knowledge Base Structure (`data/knowledge_base/`):** 9 Markdown documents covering `Amenities — Northstar One.md`, `Company Overview — Northstar Homes.md`, `Floor Plans — Northstar One.md`, `Frequently Asked Questions — Northstar One.md`, `Location and Connectivity — Northstar One.md`, `Objection Handling — Northstar Homes.md`, `Project Overview — Northstar One.md`, `Sales Policy — Northstar Homes.md`, and `Site Visit Policy — Northstar Homes.md`.
- **Chunking & Ingestion (`app/rag/ingestion.py`):**
  - `load_and_chunk_documents` uses `RecursiveCharacterTextSplitter` with `chunk_size=600`, `chunk_overlap=100`, separators `["\n## ", "\n### ", "\n---", "\n\n", "\n", " "]`.
  - Metadata attached per chunk: `source`, `category` (mapped across 10 domain categories + `"general"`), `project="Northstar One"`, `chunk_id`.
  - `run_ingestion()` performs pre-flight `verify_embeddings_ready()`, recreates Qdrant collection `northstar_knowledge_base` dynamically sized to `len(sample_embedding)` using `rest.Distance.COSINE`, and uploads via `QdrantVectorStore.add_documents`.
- **Embedding Model (`app/rag/embeddings.py`):** Custom `GeminiEmbeddings(Embeddings)` defaulting to `gemini-embedding-001`. Calls `google.generativeai.embed_content` (`task_type="retrieval_document"`) and falls back to the newer `google.genai.Client.models.embed_content` if needed.
- **Vector Store & Retrieval (`app/rag/vectorstore.py`, `retriever.py`):** Supports local persistent disk storage (`./qdrant_db`), `:memory:`, or HTTP Qdrant (`http://localhost:6333`). `search_knowledge_base(query, top_k=4)` in `retriever.py` returns content, metadata, and float score (wrapped to `top_k=2` inside the `@tool` to keep LLM context compact). Evaluated in `RAG_EVALUATION.md` at **80.00% Precision@1**, **0.8250 MRR**, and **84.44% Avg Cosine Similarity**.

---

### 10. AI Agent and Tool Calling

```mermaid
flowchart TD
    InMsg["User Message + StructuredLeadState + Last 20 Turns"] --> LLM["OpenRouter LLM (bound to ALL_TOOLS, max 5 turns)"]
    LLM -->|"No tool_calls"| FinalReply["Persist Agent Reply & Return JSON"]
    LLM -->|"Calls 1..N tools"| Router{"Dispatch Tool by TOOL_MAP"}

    Router -->|"Property Question"| T1["search_knowledge_base"]
    Router -->|"User Shares Profile / Opt-out"| T2["get_lead / update_lead"]
    Router -->|"Visit Action"| T3["book_site_visit / get_booking_status / cancel_site_visit / reschedule_site_visit"]
    Router -->|"Human Call Request"| T4["create_human_callback"]
    Router -->|"Outreach / Alerts / Analytics"| T5["send_email / send_sales_notification / schedule_follow_up / generate_*"]

    T1 & T2 & T3 & T4 & T5 --> ToolMsg["Append ToolMessage(result or error)"]
    ToolMsg --> LLM
```

#### Complete Verified Tool Inventory (`ALL_TOOLS` in `app/agent/agent.py`)

| Tool Name | Purpose | Inputs | Outputs (Serialized JSON / Text) | Relevant File |
| :--- | :--- | :--- | :--- | :--- |
| `search_knowledge_base` | Semantic KB lookup for property specs, pricing, policy, FAQs | `query: str` | Top-2 chunks formatted with source & category | `app/tools/knowledge.py` |
| `get_lead` | Inspect current customer lead profile | `session_id: str` | JSON lead profile (ID, contact, BHK, budget, status flags) | `app/tools/lead.py` |
| `update_lead` | Persist extracted customer preferences or opt-out flag | `session_id`, `name`, `phone`, `email`, `configuration`, `budget`, `interest_level`, `purchase_intent`, `language`, `opted_out` | `{status, lead_id, updated_fields, opted_out}` | `app/tools/lead.py` |
| `book_site_visit` | Transactionally assign worker & create confirmed booking | `session_id`, `name`, `email`, `phone`, `visit_date`, `visit_time`, `configuration?` | Booking ID, token, assigned agent, window, email status, or alternatives | `app/tools/booking.py` |
| `get_booking_status` | Look up booking by `NS-SV-...` ID or `NS-TK-...` token | `booking_id: str` | Full booking status, slot times, assigned agent | `app/tools/booking.py` |
| `cancel_site_visit` | Cancel existing booking & release worker availability | `booking_id: str` | `{success, booking_id, status: "cancelled"}` | `app/tools/booking.py` |
| `reschedule_site_visit` | Cancel prior booking & re-book new slot | `booking_id`, `new_date`, `new_time` | Re-booked confirmation payload or error | `app/tools/booking.py` |
| `send_email` | Send brochure/info email via SMTP or mock logger | `to_email`, `subject`, `body` | `{success, mode: "smtp"|"mock", ...}` | `app/tools/email.py` |
| `send_sales_notification` | Send formatted urgent lead alert to `SALES_TEAM_EMAIL` | `event_type`, `lead_id`, contact & requirement metadata | `{sent, target, event_type, lead_id, mode}` | `app/tools/sales.py` |
| `create_human_callback` | Register callback escalation ticket with configured SLA | `session_id`, `phone`, `name?`, `email?`, `reason?`, `summary?` | `{success, callback_id ("NS-HC-..."), sla_minutes}` | `app/tools/escalation.py` |
| `schedule_follow_up` | Create scheduled outreach reminder row in `follow_ups` | `session_id`, `scheduled_date`, `notes?` | `{success, followup_id ("NS-FU-..."), status}` | `app/tools/followup.py` |
| `generate_conversation_summary` | Summarize lead state + last 10 of 30 messages | `session_id: str` | Plain-text conversation summary | `app/tools/analytics.py` |
| `generate_lead_analytics` | Compute structured analytics & rule-based next step | `session_id: str` | JSON lead summary + `recommended_next_action` | `app/tools/analytics.py` |

**Concrete Tool-Decision Example:** When a customer says *"3 BHK kitne ka hai? Book a visit for 2026-12-20 at 11 AM. Name Rahul, rahul@example.com, 9876543210"*, the agent does not answer pricing from pretraining memory or invent confirmation numbers. On turn 1, it emits `search_knowledge_base`, `update_lead`, and `book_site_visit`. Only after receiving tool results containing verified `₹1.75 crore onwards`, `booking_token`, and `assigned_agent` does turn 2 synthesize the customer-facing confirmation.

---

### 11. Lead Management and Qualification

- **Creation & Identity (`app/db/repositories.py`):** Every browser `session_id` maps 1:1 via `LeadRepository.get_or_create` to a unique `lead_id` formatted `NS-L-XXXXXX`.
- **Captured Profile & Behavioral Fields (`LeadModel`):**
  - Contact/Identity: `name`, `phone`, `email`, `session_id`, `lead_id`
  - Qualification: `configuration` (e.g. `2 BHK`, `3 BHK`), `budget` (e.g. `₹2 crore`), `interest_level` (`low`/`medium`/`high`, default `medium`), `purchase_intent` (`exploring`, etc., default `exploring`), `language` (`english`, `hindi`, etc.)
  - Workflow Flags: `site_visit_requested` (`bool`), `site_visit_status` (`none`, `confirmed`, etc.), `human_requested` (`bool`), `opted_out` (`bool`)
- **Updates, Privacy, and Interaction Events:** Updating `LeadModel` via `LeadRepository.update_lead` commits changes, emits privacy-safe `lead_interaction_events` (`configuration_shared`, `budget_shared`, `purchase_timeline_shared`, `site_visit_requested`, `opted_out`), and triggers Stage 2 non-blocking ML propensity updates only when `MEANINGFUL_ML_FIELDS` change.

```mermaid
stateDiagram-v2
    [*] --> Created: "LeadRepository.get_or_create (NS-L-XXXXXX)"
    Created --> Qualified: "update_lead (configuration / budget / intent / email)"
    Qualified --> VisitBooked: "SchedulingService.book_site_visit (confirmed)"
    Created --> VisitBooked: "Direct modal / tool booking"
    VisitBooked --> Cancelled: "cancel_site_visit (slot released)"
    Cancelled --> VisitBooked: "reschedule_site_visit / new booking"
    Qualified --> HumanEscalated: "create_human_callback (NS-HC-XXXXX)"
    Created --> OptedOut: "opted_out = True (blocks future outreach)"
    Qualified --> OptedOut: "opted_out = True"

    note right of VisitBooked
      Stage 4 Audited Outcomes (lead_outcomes):
      site_visit_booked -> site_visit_completed -> negotiation -> converted (is_verified_sale=True) | lost | disqualified
    end note
```

---

### 12. Site-Visit Scheduling and Booking

Implemented in `app/scheduling/` (`validation.py`, `availability.py`, `assignment.py`, `scheduler.py`):

- **Business Hours & Slot Rules (`validation.py`):**
  - Timezone fixed to `Asia/Kolkata` (`KOLKATA_TZ`).
  - Operating hours `09:00` to `19:00`; **fixed 60-minute slots** with valid starts `09:00` through `18:00` (`VALID_SLOTS`). Non-hourly starts (e.g., `18:30`) and past dates/passed same-day hours are rejected (with explicit test preservation for legacy dates `2026-08-25` and `2026-09-01` inside `availability.py`).
- **Executive Roster & Seed (`app/db/migrate.py`):** Seeds **10 active executives** (`Garry` plus 9 team members: `Priya Sharma`, `Amit Patel`, `Sneha Rao`, `Vikram Malhotra`, `Ananya Gupta`, `Rohan Verma`, `Pooja Nair`, `Rajesh Kumar`, `Neha Singh`).
- **Availability Check (`availability.py`):** A worker is eligible for `(visit_date, start_time, end_time)` iff `worker.is_active == True`, has no overlapping booking (`status in ["confirmed", "pending", "rescheduled"]`), and has no overlapping `WorkerTimeOffModel` with `status == "approved"`.
- **Least-Loaded Deterministic Assignment (`assignment.py`):** Ranks eligible workers ascending by `(day_bookings_count, last_assigned_created_at, worker.id)` so daily load stays balanced and ties rotate deterministically.
- **Concurrency Safety & Transactional Proof (`scheduler.py`):**
  - Runs an idempotency pre-check on `(phone, visit_date, start_time, status="confirmed")`.
  - Acquires an explicit SQLite serialized write lock (`db.execute(text("BEGIN IMMEDIATE"))`) before running `get_available_workers`, `assign_worker`, and a final `is_worker_available` guard prior to `db.commit()`.
  - Verified against concurrent multi-thread double-booking tests in `tests/test_scheduling_system.py` (`test_19_concurrent_booking_safety`).
- **Booking Identifiers, Cancel, Reassign, Reschedule:**
  - Generates `booking_id` (`NS-SV-XXXXXX`) and `booking_token` (`NS-TK-XXXXXXXX`).
  - Post-commit side effects run strictly *outside* `BEGIN IMMEDIATE`: interaction event logging, Stage 2 ML refresh, and `.ics` MIME attachment emails to both buyer and `SALES_TEAM_EMAIL`.
  - Note on `"completed"` status: Admin workload analytics (`app/api/admin.py`) counts bookings as completed when `b.status == "completed"` or past confirmed (`visit_date < today_str`), though `site_visit_bookings` in the live DB currently shows `0` manually transitioned `"completed"` rows and no automated check-in endpoint marks physical attendance.

---

### 13. Human Escalation, Callback and Follow-up

- **Human Escalation (`app/tools/escalation.py`):** Triggered when customers ask to speak with a sales executive (`create_human_callback`). Validates at least 8 characters in phone number; updates `leads.human_requested=True`, creates `HumanCallbackModel` (`NS-HC-XXXXX`, `status="requested"`), emits `callback_requested` interaction event, and cites `settings.HUMAN_CALLBACK_SLA_MINUTES` (default `10` minutes). Note: Unlike `SchedulingService.book_site_visit`, `create_human_callback` records the ticket in DB and returns structured SLA confirmation; explicit email dispatch to `SALES_TEAM_EMAIL` requires the LLM to also call `send_sales_notification`.
- **Follow-Ups (`app/tools/followup.py`):** `schedule_follow_up` inserts `FollowUpModel` (`NS-FU-XXXXX`, `status="scheduled"`), logs `followup_scheduled` interaction event, and triggers Stage 2 ML propensity refresh.
- **Opt-Out Compliance:** `update_lead(..., opted_out=True)` sets `LeadModel.opted_out=True`; subsequent `orchestrator.process_message` calls immediately short-circuit all LLM processing and outreach.

---

### 14. Voice AI Architecture

```mermaid
flowchart LR
    Mic["Browser Microphone (frontend/app.js MediaRecorder)"] -->|"WebM/OGG/MP4/WAV Audio (<20MB)"| API["POST /api/voice/conversation (app/api/voice.py)"]
    API --> Val["Audio Validator (audio_utils.py)"]
    Val --> STT["Groq Whisper STT (whisper-large-v3-turbo)"]
    STT -->|"Silence/hallucination filtered + non-empty transcript"| Agent["SalesAgentOrchestrator (shared session_id)"]
    Agent -->|"Agent reply text (cleaned markdown)"| TTS["OpenRouter HeyGen TTS (heygen/heygen-voice-1-turbo:free)"]
    TTS -->|"Success: 16-bit 44.1kHz PCM -> RIFF WAV"| AudioOut["Audio Playback in Browser"]
    TTS -.->|"HTTP 429 / Auth / Timeout (Non-blocking)"| TextPreserved["Transcript & Text Reply Returned"]
    TextPreserved -->|"Browser Web Speech Fallback"| WebSpeech["window.speechSynthesis (en-IN)"]
```

- **Frontend Recorder & Playback (`frontend/app.js`):** Explicit user toggle via `#btn-mic` using `navigator.mediaDevices.getUserMedia` + `MediaRecorder` (`audio/webm;codecs=opus` fallback negotiation, `timeslice=250ms`, minimum byte/duration checks, and status bar controls `#btn-cancel-voice` / `#btn-stop-audio`).
- **Audio Validation & Conversion (`app/voice/audio_utils.py`):** Enforces non-empty payload, `<= VOICE_MAX_AUDIO_SIZE_MB` (`20` MB default), allowed extensions (`.webm`, `.wav`, `.mp3`, `.ogg`, `.m4a`, `.mp4`), and wraps raw 16-bit 44.1kHz mono PCM into RIFF WAV (`pcm_to_wav`).
- **STT Service (`app/voice/stt_service.py`):** Calls `https://api.groq.com/openai/v1/audio/transcriptions` with `whisper-large-v3-turbo`, `response_format="verbose_json"`, and a domain vocabulary bias prompt containing Gurugram / Northstar / Hinglish real-estate terms. Filters known Whisper silence hallucinations (e.g., `"Thank you."` when `no_speech_prob > 0.6` or suspicious short-duration full-window segments).
- **TTS Service & Browser Fallback (`app/voice/tts_service.py`, `frontend/app.js`):** Strips markdown links/symbols (`clean_text_for_speech`), calls OpenRouter `https://openrouter.ai/api/v1/audio/speech` (`heygen/heygen-voice-1-turbo:free`, default voice `gareth`, max `1000` chars). Because `VoiceController` treats TTS failure as non-blocking, `tts_success=False` still returns the transcript and text response with HTTP `200`, and `frontend/app.js` automatically triggers `speakBrowserFallback` (`window.speechSynthesis`, `lang='en-IN'`) when `audio_base64` is empty.

---

### 15. Admin Dashboard and Lead Intelligence

- **Authentication (`app/api/auth.py`):** JWT bearer (`HS256`, `ADMIN_TOKEN_EXPIRE_MINUTES=480`) backed by `AdminUserModel` (`bcrypt` rounds=12). On page access, **Team & Scheduling** prompts for credentials (`POST /api/admin/login`), stores token in memory/storage per `app.js`, and passes `Authorization: Bearer <token>` on all `/api/admin/*` requests via `adminFetch`.
- **Operations Tabs (`app/api/admin.py`, `frontend/index.html`):**
  1. `📊 Team Overview`: Active workers, workers currently on approved leave, available workers today, total bookings, and system rules checklist.
  2. `👥 Executives`: Filter active/inactive workers, create new executives (`POST /api/admin/workers`), toggle active status or edit details (`PATCH /api/admin/workers/{id}`).
  3. `🗓️ Team Calendar`: Date-scoped executive schedule inspection.
  4. `🏖️ Leave Management`: List leaves and approve/reject time-off requests (`PATCH /api/admin/leave/{leave_id}`).
  5. `🎟️ Booking Management`: Filter by date/worker/status, reassign executive (`PATCH /api/admin/bookings/{id}/reassign`), or cancel (`PATCH /api/admin/bookings/{id}/cancel`).
  6. `📈 Workload Analytics`: Per-worker confirmed/upcoming/completed/cancelled booking breakdown.
- **Stage 3 Lead Intelligence Tab (`frontend/lead_intelligence.js`, `app/api/lead_prediction.py`):**
  - Displays prominent prototype disclaimer banner explaining synthetic automotive CRM training origin.
  - Supports debounced search (lead name / `NS-L-...`), status filtering (`all`, `available`, `unavailable`, `followup`), sorting (`updated_desc`, `updated_asc`, `score_desc`, `score_asc`), and pagination (`limit`/`offset`).
  - **Details Modal:** Shows Prototype Score (`XX.X / 100`), model version, source, on-demand cached SHAP attributions formatted with human-readable labels (`HUMAN_FEATURE_LABELS`) + causal disclaimer, and chronological prediction history.
  - **Model Information Panel:** Displays Stage 1 automotive test metrics (`ROC-AUC`, `PR-AUC`, `Precision`, `Recall`, `F1 Score`, `Brier Score`) alongside Northstar feature mapping coverage (`6 / 17`).
  - **Gap Between Stage 3 & Stage 4:** Stage 4 real-estate readiness & outcome endpoints (`app/api/outcomes.py`) are live in FastAPI, but not yet wired into UI buttons/tables inside `lead_intelligence.js`.

---

## PART D — MACHINE LEARNING SYSTEM

### 16. ML Architecture Overview

Northstar AI intentionally separates its ML work into two isolated packages:
- **`app/ml/` (Stages 1–3 Prototype):** Trained offline on Quillon Auto Group (`Lead.parquet`) synthetic automotive CRM leads, integrated non-blockingly into live Northstar lead events (`prediction_service.py`), and surfaced strictly as an **experimental prototype score** with honest domain-mismatch disclosures.
- **`app/ml/real_estate/` (Stage 4 Foundation):** Designed natively for Northstar Gurugram real-estate leads, enforcing audited verified-sale targets (`lead_outcomes`), non-PII behavioral event logging (`lead_interaction_events`), point-in-time feature cutoffs (`+24h`), strict data-volume readiness gates, and isolated candidate registration (`models/real_estate_lead_scoring/`) so the automotive prototype is only replaced after validated real-estate performance.

```mermaid
flowchart LR
    subgraph Stage1["Stage 1: Offline Automotive Prototype (app/ml/)"]
        QData["Quillon Auto Lead.parquet (500K rows)"] --> QVal["Data Validation & Leak Removal (14 cols excluded)"]
        QVal --> QSplit["Chronological Split (Train <2026-01, Val <2026-05, Test <2026-08)"]
        QSplit --> QTrain["XGBoost + Isotonic Calibration (models/lead_scoring/v_20261126_134059/)"]
    end

    subgraph Stage2_3["Stages 2 & 3: Live Adapter & Dashboard"]
        LiveLead["Northstar LeadModel"] --> Extractor["live_feature_extractor (6/17 mapped, 11 Missing, Zero PII)"]
        Extractor --> PredSvc["LeadPredictionService -> lead_predictions + Lazy SHAP"]
        QTrain --> PredSvc
        PredSvc --> LIUI["Admin Lead Intelligence Tab (Prototype Labels & Disclaimers)"]
    end

    subgraph Stage4["Stage 4: Real-Estate ML Foundation (app/ml/real_estate/)"]
        SQLiteRE[("Northstar SQLite: leads + lead_outcomes + lead_interaction_events + bookings")]
        SQLiteRE --> Readiness{"Readiness Gate (40 Research / 200 Val / 500 Prod)"}
        Readiness -->|"0 labelled outcomes today"| Blocked["Skip Training + Write Readiness Report"]
        Readiness -.->|"Future >=40 / >=200 labelled"| RETrain["Point-in-Time Features (+24h) + Dummy/LR/XGBoost + RealEstateExplainer"]
        RETrain -.-> REArt[("models/real_estate_lead_scoring/ (approved_for_production: false)")]
    end
```

---

### 17. Stage 1 — XGBoost Automotive CRM Prototype

- **Dataset (`data/raw/quillon_crm/data/Lead.parquet`):** `500,000` synthetic automotive dealership CRM rows, `32` columns, `0` duplicates, binary target `IsConverted` (`38.00%` positive rate overall; `2023-01-01` to `2026-10-01`).
- **Leakage & PII Audit (`reports/ml/dataset_analysis_report.md`, `app/ml/config.py`):**
  - Strictly allowed `17` prediction-time columns (`LeadSource`, `Rating`, `City`, `State`, `PostalCode`, `Showroom__c`, `Vehicle_Interest__c`, `Condition_Interest__c`, `Purchase_Timeline__c`, `Budget_Range__c`, `Trade_In__c`, `Payment_Preference__c`, `Prequalified__c`, `Preferred_Contact_Method__c`, `Distance_Miles__c`, `HasOptedOutOfEmail`, `CreatedDate`).
  - Explicitly excluded `14` columns for PII or post-outcome leakage (`Id`, `FirstName`, `LastName`, `Email`, `MobilePhone`, `Status`, `ConvertedDate`, `ConvertedAccountId`, `ConvertedContactId`, `ConvertedOpportunityId`, `Lost_Reason__c`, `LastModifiedDate`, `LastActivityDate`, and `OwnerId` where 411 owners had 100% conversion and 174 had 0%).
- **Right-Censoring & Chronological Split (`app/ml/train.py`):** Cut off right-censored recent leads (`>= 2026-08-01`, 7,262 Open/Working) leaving `465,937` matured records split strictly by `CreatedDate`:
  - `train` (`< 2026-01-01`): `373,376` rows (`38.14%` positive)
  - `val` (`2026-01-01` to `< 2026-05-01`): `50,322` rows (`38.25%` positive)
  - `test` (`2026-05-01` to `< 2026-08-01`): `42,239` rows (`38.50%` positive)
- **Feature Engineering & Preprocessing (`app/ml/feature_engineering.py`, `preprocessing.py`):** Generates `19` numeric + `13` categorical engineered features; numeric median imputation + categorical constant `"Missing"` + frequency-thresholded `OneHotEncoder(min_frequency=0.002)`.
- **Model & Calibration (`reports/ml/evaluation_metrics.json`):** Tuned 5 hyperparameter configs on validation split, selecting `depth5_lr0.05_reg3` (`n_estimators=450`, `max_depth=5`, `learning_rate=0.05`, `min_child_weight=15`, `subsample=0.85`, `colsample_bytree=0.85`, `reg_lambda=3.0`, best iteration `334`), followed by validation-only **Isotonic Regression** probability calibration.
- **Verified Stage 1 Test Set Metrics (`v_20261126_134059`, threshold `0.50`, `n=42,239`):**
  - **Accuracy:** `78.58%` (`0.785838`)
  - **Precision:** `83.80%` (`0.837985`)
  - **Recall:** `55.02%` (`0.550172`)
  - **F1-Score:** `66.42%` (`0.664242`)
  - **ROC-AUC:** `0.8401` (`0.840099`)
  - **PR-AUC:** `0.8133` (`0.813288`)
  - **Log Loss:** `0.4431` (`0.443142`)
  - **Brier Score:** `0.1466` (`0.146635`)
  - **ECE (10 bins):** `0.0042` (`0.004182`)
- **Saved Artifacts (`models/lead_scoring/v_20261126_134059/`):** `xgb_model.json`, `preprocessing_pipeline.joblib`, `calibrator.joblib`, `feature_schema.json`, `evaluation_metrics.json`, `training_config.json`, `model_metadata.json`, indexed by `registry.json` & `latest_manifest.json`.
- **Critical Limitation:** Because these metrics reflect synthetic US automotive CRM data, they validate Stage 1 ML engineering correctness—not Gurugram real-estate buyer conversion predictive power.

---

### 18. Stage 2 — Live ML Integration

- **Live Feature Mapping (`app/ml/live_feature_extractor.py`):** Translates `LeadModel` into the Stage 1 schema without sending PII (`lead_id`, `session_id`, `name`, `email`, `phone` stripped):
  - **6 Semantically Compatible Inputs (`6 / 17` = `35.29%` coverage):** `CreatedDate` (`LeadModel.created_at`), `Rating` (`interest_level` -> `Hot`/`Warm`/`Cold`), `Purchase_Timeline__c` (`purchase_intent` + site-visit urgency), `HasOptedOutOfEmail` (`opted_out`), `LeadSource` (fixed `"Website"`), `Preferred_Contact_Method__c` (`"Phone"` when `human_requested`, else `None`).
  - **11 Unavailable / Domain-Incompatible Inputs Left as `None` (`np.nan`):** `Vehicle_Interest__c`, `Condition_Interest__c`, `Showroom__c`, `Budget_Range__c` (INR Crore property budgets are incompatible with USD car buckets), `Trade_In__c`, `Payment_Preference__c`, `Prequalified__c`, `City`, `State`, `PostalCode`, `Distance_Miles__c`. (While `app/ml/predict.py` retains a legacy offline `NorthstarLeadAdapter` prototype helper, live Stage 2 strictly uses `extract_northstar_features`.)
- **Inference & Persistence (`app/ml/prediction_service.py`, `app/db/prediction_repository.py`):**
  - Thread-safe lazy artifact loading (`ensure_loaded`), schema verification, and in-memory monitoring counters (`_prediction_count`, `_prediction_failure_count`).
  - Non-blocking `safe_trigger_prediction` fires on `lead_created`, `lead_updated` (only on `MEANINGFUL_ML_FIELDS`), post-commit `site_visit_booked` / `site_visit_cancelled`, and `followup_scheduled`.
  - Persists to `lead_predictions` (`prediction_id="NS-LP-..."`, `score`, `score_percentage`, `model_status="prototype"`, `prediction_type="automotive_crm_derived_lead_propensity"`, SHA-256 `feature_hash` deduplication, non-PII `feature_snapshot`, lazy cached `explanation_summary`).
- **On-Demand SHAP (`LeadPredictionService.explain_lead_prediction`):** Initializes `shap.TreeExplainer` lazily only when `GET /api/admin/leads/{lead_id}/prediction/explain` is requested, caches result per `(model_version, feature_hash)`, and tags `explanation_validity="limited_cross_domain"`.

---

### 19. Stage 3 — Lead Intelligence UI

Integrated directly into **Team & Scheduling** (`#pane-lead-intelligence` in `frontend/index.html`, controlled by `frontend/lead_intelligence.js`):
- **Controls:** Live debounced search (`300ms`+) on name / `NS-L-...`, filter dropdown (`all`, `available`, `unavailable`, `followup`), sort selector (`updated_desc`, `score_desc`, `score_asc`, `updated_asc`), pagination (`20` rows/page).
- **Privacy Safeguards:** Prediction list & detail endpoints omit internal raw `feature_snapshot` JSON unless explicitly audited, omit customer email/phone/raw chat transcripts from prediction rows (`_serialize_prediction` in `app/api/lead_prediction.py`), and clearly flag experimental scores (`Experimental: Low/Medium/High`) plus `"Needs Follow-up"` pills derived from open callbacks/requests without confirmed visits.

---

### 20. Stage 4 — Real-Estate-Specific ML Foundation

- **Outcome Tracking (`app/db/models.py`, `app/db/outcome_repository.py`, `app/api/outcomes.py`):**
  - Controlled `CONTROLLED_OUTCOME_TYPES`: `qualified`, `site_visit_requested`, `site_visit_booked`, `site_visit_completed`, `negotiation`, `converted` (`is_verified_sale=True` enforced), `lost`, `disqualified`.
  - Controlled sources: `admin_manual`, `crm_sync`, `scheduling_workflow`, `sales_executive`, `system_audit`.
  - Corrections (`OutcomeRepository.correct_outcome`) never overwrite rows silently; they mark old entries `outcome_status="superseded"` and insert active replacements linked via `supersedes_outcome_id`.
- **Privacy-Safe Interaction Events (`app/db/interaction_repository.py`):** `CONTROLLED_EVENT_TYPES` (`18` behavioral event codes such as `initial_enquiry`, `price_enquiry`, `property_details_requested`, `customer_replied`, `site_visit_booked`, `site_visit_cancelled`, `callback_requested`, `followup_scheduled`, `opted_out`) deduplicated via SHA-256 `dedupe_key` with **zero raw text or PII**.
- **Point-in-Time Features & Labels (`app/ml/real_estate/`):**
  - `feature_engineering.py` computes `24` numeric + `4` categorical real-estate-native features (INR budget parsed to Crores, BHK group, recency & window counts) anchored strictly at `observation_time = created_at + 24h`, dropping all post-observation activity.
  - `label_builder.py` sets `is_converted=1` only on verified `converted` within `90` days after `observation_time`, `0` on `lost`/`disqualified`, and `None` on right-censored or booking-only leads.
- **Empirical Live Database Readiness (`reports/ml/stage4_readiness_report.md`, `reports/ml/real_estate/readiness_metrics.json`):**
  - **Full `northstar_sales.db` (`exclude_test_sessions=False`):** `376` total leads (`10` interactive `session-*`, `366` test/eval-prefixed), `90` bookings (`81` confirmed, `9` cancelled), `0` verified `converted`/`lost`/`disqualified` outcomes (`376` unlabelled).
  - **Interactive-Only (`exclude_test_sessions=True`):** `10` leads (`3` from `2026-08`, `7` from `2026-11`), `9` confirmed bookings (`0` cancelled), `0` labelled outcomes.
  - **Readiness Gate Verdict:**
    - `data_collection_ready`: `True`
    - `research_baseline_ready` (`>= 40` labelled, `>= 10`/class): `False`
    - `model_validation_ready` (`>= 200` labelled, `>= 30`/class): `False`
    - `production_deployment_ready` (`>= 500` non-test labelled, `>= 75`/class): `False`
  - **Why Training Was Skipped:** `python -m app.ml.real_estate.train --exclude-test-sessions` refused training (`training skipped: insufficient_verified_real_estate_outcomes`) and logged [model_evaluation.md](file:///d:/real_estate_agent/reports/ml/real_estate/model_evaluation.md) because Stage 4 strictly forbids synthetic outcome fabrication or equating site visits with sales.
- **Candidate Registry Governance (`app/ml/real_estate/model_manager.py`):** Future real-estate candidates train Dummy Prior vs. Logistic Regression vs. XGBoost (`chronological_grouped_split` by `lead_id`), store under isolated `models/real_estate_lead_scoring/` with `approved_for_production: False`, and never alter Stage 1 `models/lead_scoring/`.

---

### 21. ML Limitations and Future Roadmap

1. **Domain Mismatch (`Stage 1 -> Northstar`):** US automotive buyers financing `$20k–$55k` vehicles behave fundamentally differently from Gurugram luxury real-estate buyers evaluating `₹1.35 Cr+` residences over multi-month family cycles.
2. **Site Visit != Closed Sale:** Out of `90` total historical bookings (`9` interactive), `0` have verified property sale closures. Equating a scheduled tour with purchase conversion would train a booking detector, not a revenue propensity model.
3. **Chronological & Leakage Hygiene:** Point-in-time slicing (`<= created_at + 24h`), `lead_id`-grouped chronological splits, and excluding mutable lead columns prevent optimistic leakage that fails in production.
4. **Promotion Roadmap:** Accumulate `>= 40` verified outcomes for initial research benchmarking, `>= 200` for validation comparisons (XGBoost must beat Logistic Regression & Dummy Prior on `PR-AUC`, `ROC-AUC`, and `Brier Score`), and `>= 500` genuine non-test matured leads before human sign-off replaces the Stage 1 model.

---

## PART E — DATABASE AND API DESIGN

### 22. Database Architecture

- **Engine & Connection (`app/db/database.py`):** SQLAlchemy 2.0 ORM backed by `sqlite:///./northstar_sales.db` (`check_same_thread=False`), initialized via `init_db()` on module load and FastAPI lifespan (`Base.metadata.create_all` + idempotent `migrate_db()`).
- **11 Verified Tables (`app/db/models.py`):**

| Table Name | Model Class | Primary Key | Foreign Keys & Indexes | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `workers` | `WorkerModel` | `id` (Int AI) | `email` (unique, index) | Sales executives roster (`is_active`) |
| `worker_time_off` | `WorkerTimeOffModel` | `id` (Int AI) | FK `worker_id -> workers.id` (index) | Approved/pending/rejected executive leave windows |
| `admin_users` | `AdminUserModel` | `id` (Int AI) | `username` (unique, index) | Dashboard admins (`bcrypt` hash, `role`) |
| `leads` | `LeadModel` | `lead_id` (`NS-L-...`) | `session_id` (index) | Customer profile, preferences, intent & consent flags |
| `site_visit_bookings` | `SiteVisitBookingModel` | `booking_id` (`NS-SV-...`) | FK `lead_id -> leads.lead_id`, FK `worker_id -> workers.id` (idx), `booking_token` (unique idx), `visit_date` (idx), `status` (idx) | Scheduled 60-min Experience Centre appointments |
| `human_callbacks` | `HumanCallbackModel` | `callback_id` (`NS-HC-...`) | FK `lead_id -> leads.lead_id` | 10-min SLA human callback escalation requests |
| `follow_ups` | `FollowUpModel` | `followup_id` (`NS-FU-...`) | FK `lead_id -> leads.lead_id` | Scheduled sales follow-up reminders |
| `chat_messages` | `ChatMessageModel` | `id` (Int AI) | `session_id` (index) | Chronological turn history (`user` / `agent`) |
| `lead_predictions` | `LeadPredictionModel` | `id` (Int AI), `prediction_id` (unique idx) | FK `lead_id -> leads.lead_id` (idx), `model_version` (idx), `feature_hash` (idx) | Prototype ML propensity history, snapshots & SHAP cache |
| `lead_outcomes` | `LeadOutcomeModel` | `id` (Int AI), `outcome_id` (unique idx) | FK `lead_id -> leads.lead_id` (idx), `outcome_type` (idx), `outcome_status` (idx) | Immutable/supersedable audited real-estate outcomes |
| `lead_interaction_events` | `LeadInteractionEventModel` | `id` (Int AI), `event_id` (unique idx) | FK `lead_id -> leads.lead_id` (idx), `event_type` (idx), `event_timestamp` (idx), `dedupe_key` (idx) | Privacy-safe non-PII behavioral event log |

```mermaid
erDiagram
    WORKERS ||--o{ SITE_VISIT_BOOKINGS : "assigned_to"
    WORKERS ||--o{ WORKER_TIME_OFF : "requests_leave"
    LEADS ||--o{ SITE_VISIT_BOOKINGS : "schedules"
    LEADS ||--o{ HUMAN_CALLBACKS : "requests"
    LEADS ||--o{ FOLLOW_UPS : "scheduled_for"
    LEADS ||--o{ LEAD_PREDICTIONS : "scored_in"
    LEADS ||--o{ LEAD_OUTCOMES : "tracks_lifecycle"
    LEADS ||--o{ LEAD_INTERACTION_EVENTS : "emits_events"
    LEADS ||--o{ CHAT_MESSAGES : "associated_via_session_id"

    WORKERS {
        int id PK
        string name
        string email UK
        string phone
        bool is_active
    }
    WORKER_TIME_OFF {
        int id PK
        int worker_id FK
        datetime start_at
        datetime end_at
        string status
    }
    ADMIN_USERS {
        int id PK
        string username UK
        string password_hash
        string role
    }
    LEADS {
        string lead_id PK
        string session_id
        string configuration
        string budget
        string interest_level
        string purchase_intent
        string site_visit_status
        bool opted_out
    }
    SITE_VISIT_BOOKINGS {
        string booking_id PK
        string lead_id FK
        int worker_id FK
        string booking_token UK
        string visit_date
        string start_time
        string end_time
        string status
    }
    HUMAN_CALLBACKS {
        string callback_id PK
        string lead_id FK
        string session_id
        string status
    }
    FOLLOW_UPS {
        string followup_id PK
        string lead_id FK
        string scheduled_date
        string status
    }
    CHAT_MESSAGES {
        int id PK
        string session_id
        string sender
        text content
        datetime timestamp
    }
    LEAD_PREDICTIONS {
        string prediction_id UK
        string lead_id FK
        float score
        string model_version
        string feature_hash
    }
    LEAD_OUTCOMES {
        string outcome_id UK
        string lead_id FK
        string outcome_type
        string outcome_status
        bool is_verified_sale
        string supersedes_outcome_id
    }
    LEAD_INTERACTION_EVENTS {
        string event_id UK
        string lead_id FK
        string event_type
        datetime event_timestamp
        string dedupe_key
    }
```

---

### 23. API Documentation

#### Public & Customer-Facing Endpoints

| Method | Endpoint | Auth | Purpose | Request Schema / Query | Response & Status Codes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health` | Public | Service liveness check | None | `200`: `{status: "healthy", service, version}` |
| `POST` | `/api/chat` | Public | Send buyer chat turn to agent | `ChatRequest`: `{session_id, message}` | `200`: `ChatResponse`; `400` if blank message |
| `GET` | `/api/lead/{lead_id}` | Public | Fetch lead sidebar state | Path: `lead_id` | `200`: `LeadResponse`; `404` if missing |
| `POST` | `/api/lead/email` | Public | Save verified buyer email | `{session_id, email}` | `200`: `{success, email, lead_id, message}`; `400` invalid RFC email |
| `GET` | `/api/booking/available-slots` | Public | Query hourly slot availability (`09:00–18:00`) | Query: `date` (`YYYY-MM-DD`) | `200`: `List[AvailableSlotInfo]`; `400` invalid date |
| `POST` | `/api/booking/create` | Public | Create transactional booking + `.ics` emails | `BookingCreateRequest`: `{session_id, phone, visit_date, visit_time, name?, email?, configuration?}` | `200`: `BookingResponse` (`success=False` + `reason`/`alternative_slots` on failure) |
| `POST` | `/api/booking` | Public | Legacy alias of `/api/booking/create` | `BookingCreateRequest` | `200`: `BookingResponse` |
| `GET` | `/api/booking/{booking_id}` | Public | Lookup booking by ID or `NS-TK-...` token | Path: `booking_id` | `200`: JSON booking details; `404` if unknown |
| `POST` | `/api/analytics` | Public | Generate session summary & next action | `AnalyticsRequest`: `{session_id}` | `200`: `AnalyticsResponse`; `404` unknown session |
| `POST` | `/api/voice/transcribe` | Public | Audio -> text via Groq STT | Multipart `file` or `audio` | `200`: `{success, text}`; `400`/`403`/`503` |
| `POST` | `/api/voice/synthesize` | Public | Text -> WAV base64 via HeyGen TTS | `{text, voice?}` | `200`: `{success, audio_base64, content_type}` |
| `POST` | `/api/voice/conversation` | Public | Audio -> STT -> Agent -> TTS WAV | Form: `file`/`audio`, `session_id`, `skip_tts?`, `voice?` | `200`: `VoiceConversationResponse` (non-blocking `tts_success=False` if TTS fails) |

#### Admin Scheduling & Auth Endpoints (`/api/admin/*`)

| Method | Endpoint | Auth | Purpose | Request / Query | Response & Status Codes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/admin/login` | Public | Authenticate admin & issue JWT | `{username, password}` | `200`: `AdminLoginResponse`; `401` invalid creds |
| `GET` | `/api/admin/me` | JWT Bearer | Return signed-in admin profile | Header: `Bearer <token>` | `200`: `{id, username, role, created_at}` |
| `GET` | `/api/admin/overview` | JWT Bearer | Team counts & daily availability | None | `200`: `TeamOverviewStats`; `401` unauth |
| `GET` | `/api/admin/workload` | JWT Bearer | Per-executive booking stats breakdown | None | `200`: `{summary, workers[]}` |
| `GET` | `/api/admin/workers` | JWT Bearer | List sales executives | Query: `active_only` | `200`: `List[WorkerResponse]` |
| `POST` | `/api/admin/workers` | JWT Bearer | Add executive | `WorkerCreateRequest` | `201`: `WorkerResponse`; `400` duplicate email |
| `PATCH` | `/api/admin/workers/{worker_id}` | JWT Bearer | Update executive details/status | `WorkerUpdateRequest` | `200`: `WorkerResponse`; `404`/`400` |
| `GET` | `/api/admin/workers/{worker_id}/schedule` | JWT Bearer | View executive schedule | Query: `visit_date?` | `200`: `{worker, bookings_count, schedule[]}` |
| `POST` | `/api/admin/workers/{worker_id}/leave` | JWT Bearer | Submit executive leave window | `LeaveCreateRequest` | `201`: `LeaveResponse`; `400` invalid range |
| `GET` | `/api/admin/workers/{worker_id}/leave` | JWT Bearer | List leaves for one executive | Path: `worker_id` | `200`: `List[LeaveResponse]` |
| `GET` | `/api/admin/leaves` | JWT Bearer | List all leaves | Query: `status?` | `200`: `List[LeaveResponse]` |
| `PATCH` | `/api/admin/leave/{leave_id}` | JWT Bearer | Approve/reject leave | `{status}` | `200`: `LeaveResponse`; `400`/`404` |
| `GET` | `/api/admin/bookings` | JWT Bearer | List bookings with filters | Query: `visit_date`, `worker_id`, `status`, `limit`, `offset` | `200`: `List[BookingAdminResponse]` |
| `PATCH` | `/api/admin/bookings/{booking_id}/reassign` | JWT Bearer | Reassign booking to another available executive | `{new_worker_id?}` | `200`: `{success, worker_id, assigned_agent}`; `400` |
| `PATCH` | `/api/admin/bookings/{booking_id}/cancel` | JWT Bearer | Cancel booking & release availability | `{reason?}` | `200`: `{success, booking_id, status}`; `400` |

#### Admin ML & Real-Estate Outcome Endpoints (`/api/admin/*`)

| Method | Endpoint | Auth | Purpose | Request / Query | Response & Status Codes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/admin/ml/status` | JWT Bearer | Stage 1 model load status, counters, limitations | None | `200`: ML status & coverage report |
| `GET` | `/api/admin/ml/feature-mapping` | JWT Bearer | 6/17 Stage 1 <-> Northstar mapping spec | None | `200`: Mapped & unavailable feature list |
| `GET` | `/api/admin/ml/metrics` | JWT Bearer | Saved Quillon test metrics | None | `200`: JSON metrics; `503` if artifacts missing |
| `GET` | `/api/admin/leads/predictions` | JWT Bearer | Paginated, filtered, sorted lead propensity list | Query: `latest_only`, `search`, `status_filter`, `sort_by`, `limit`, `offset` | `200`: `{total, limit, offset, items[]}`; `400` invalid filter/sort |
| `GET` | `/api/admin/leads/{lead_id}/prediction` | JWT Bearer | Latest score (auto-scores once if absent) | Path: `lead_id` | `200`: Prediction payload; `404`/`503` |
| `GET` | `/api/admin/leads/{lead_id}/prediction/history` | JWT Bearer | Chronological score history for lead | Query: `limit`, `offset` | `200`: `{lead_id, total, history[]}` |
| `POST` | `/api/admin/leads/{lead_id}/prediction/refresh` | JWT Bearer | Force fresh non-deduped prediction | Path: `lead_id` | `200`: Prediction payload |
| `GET` | `/api/admin/leads/{lead_id}/prediction/explain` | JWT Bearer | On-demand cached SHAP attributions | Query: `top_k` (`1..15`) | `200`: SHAP contributors + causal disclaimer |
| `POST` | `/api/admin/leads/{lead_id}/outcomes` | JWT Bearer | Record controlled real-estate funnel outcome | `{outcome_type, outcome_date?, source?, notes?}` | `201`: Outcome JSON; `400`/`404` |
| `GET` | `/api/admin/leads/{lead_id}/outcomes` | JWT Bearer | Full outcome audit history | Query: `active_only` | `200`: `{lead_id, total, outcomes[]}` |
| `PATCH` | `/api/admin/outcomes/{outcome_id}/correct` | JWT Bearer | Supersede outcome with audited correction | `{new_outcome_type, new_outcome_date?, notes?}` | `200`: Replacement outcome JSON; `400`/`404` |
| `GET` | `/api/admin/ml/real-estate/readiness` | JWT Bearer | Live DB readiness tiers & label counts | Query: `exclude_test_sessions` (`true` default) | `200`: Full readiness metrics dict |

---

### 24. Data Flow and Persistence

```mermaid
flowchart TD
    Sess["Browser Session (session_id)"] -->|"LeadRepository.get_or_create"| LeadTbl["leads (NS-L-XXXXXX)"]
    Sess -->|"ChatHistoryRepository.add_message"| MsgTbl["chat_messages (raw turns)"]
    MsgTbl -->|"Non-PII keyword flags"| EvtTbl["lead_interaction_events (price_enquiry, customer_replied, etc.)"]
    LeadTbl -->|"Profile updates"| EvtTbl

    LeadTbl -->|"SchedulingService (BEGIN IMMEDIATE)"| BookTbl["site_visit_bookings (NS-SV-..., NS-TK-...)"]
    BookTbl -->|"Post-commit hook"| EvtTbl
    LeadTbl -->|"EscalationRepository"| CbTbl["human_callbacks (NS-HC-...)"]
    CbTbl --> EvtTbl
    LeadTbl -->|"FollowUpRepository"| FuTbl["follow_ups (NS-FU-...)"]
    FuTbl --> EvtTbl

    LeadTbl -->|"Lifecycle hooks (non-blocking)"| Stage2["LeadPredictionService -> lead_predictions (Stage 1/2 Prototype)"]
    LeadTbl -->|"Admin Outcome APIs (app/api/outcomes.py)"| OutTbl["lead_outcomes (active/superseded)"]

    LeadTbl & EvtTbl & BookTbl & CbTbl & FuTbl & OutTbl -->|"Stage 4 Point-in-Time Pipeline (<= created_at + 24h)"| Stage4["data_validation.py / train.py"]
```

---

## PART F — FRONTEND, SECURITY AND DEPLOYMENT

### 25. Frontend Architecture

- **Structure (`frontend/index.html`, `style.css`, `app.js`, `lead_intelligence.js`):** Light minimalist theme (`#FAFAF9` canvas, `#FFFFFF` surface, `#315E9E` navy accent, `Plus Jakarta Sans`). Responsive CSS media queries handle tablets/mobile viewports at `@media (max-width: 900px)`, `@media (max-width: 768px)`, and `@media (max-width: 600px)`.
- **Customer View (`app.js`):**
  - Renders Markdown chat messages with safe HTML escaping (`escapeHtml` before `renderMarkdown`), action confirmation badges, Copy buttons, and a contextual `"Open Site Visit Form"` button + 450ms auto-modal trigger whenever the assistant asks for site visit details.
  - Manages `#modal-email-dialog`, `#modal-booking` (interactive month calendar + dynamic slot availability from `GET /api/booking/available-slots`), and push-to-talk audio recording/playback.
  - **UI Copy Note:** The static `<select id="book-config">` options in `frontend/index.html` (lines 622–623) display `"3 BHK Luxury Residence (₹2.95 Cr onwards)"` and `"2 BHK Premium Residence (₹1.75 Cr onwards)"`, whereas the verified Markdown knowledge base (`Project Overview — Northstar One.md`) specifies `2 BHK` from `₹1.35 crore onwards` and `3 BHK` from `₹1.75 crore onwards`.
- **Admin & Lead Intelligence View (`app.js` + `lead_intelligence.js`):** Modular IIFE controller (`NorthstarLeadIntelligence`) decoupled from `app.js` via dependency injection (`adminFetch`, `escapeHtml`, `showToast`, `doc`), enabling standalone Node DOM unit verification (`tests/test_ml_stage3.py`).

---

### 26. Security and Privacy

#### Implemented Safeguards
- **Password Hashing & JWT Auth:** Admin passwords hashed with `bcrypt` (`gensalt(rounds=12)`); session tokens signed via `PyJWT` (`HS256`) with configurable expiry (`ADMIN_TOKEN_EXPIRE_MINUTES=480`), verified on every `/api/admin/*` route via `get_current_admin`.
- **Secrets Hygiene:** `.gitignore` ignores `.env`, `*.db`, `*.sqlite3`, `qdrant_db/`, `logs/`, `data/raw/`, `data/processed/`, `models/`, `reports/ml/*.png`, and `reports/ml/real_estate/*.png`.
- **ML PII Exclusion:** `app/ml/config.py`, `app/ml/live_feature_extractor.py`, `app/ml/real_estate/config.py`, and `app/db/interaction_repository.py` strictly exclude `name`, `email`, `phone`, `lead_id`, `session_id`, and raw message text from ML feature vectors, `feature_snapshot`, and `lead_interaction_events`. Admin ML list endpoints never return customer email/phone.
- **SQL Safety & Opt-Out:** Database access uses parameterized SQLAlchemy ORM queries (plus static `BEGIN IMMEDIATE` / `PRAGMA` statements); opted-out leads are blocked before LLM invocation.
- **Input Validation:** Strict Pydantic models, RFC email regex validation (`app/api/leads.py`), audio MIME/size bounds (`20MB`), and HTML escaping (`escapeHtml`) in `frontend/app.js` and `lead_intelligence.js`.

#### Recommended Hardening for Production
1. Replace default fallback values in `app/config.py` (`ADMIN_PASSWORD`, `ADMIN_SECRET_KEY`) with fail-closed startup validation when running outside local dev.
2. Restrict CORS `allow_origins=["*"]` in `app/main.py` to explicit production origins.
3. Add rate limiting on `/api/chat`, `/api/voice/*`, and `/api/admin/login`, and rotate logs/audit events carefully.

---

### 27. Deployment and Configuration

#### Verified Environment Variables (Use Placeholders Only)

| Variable | Example / Placeholder Value | Purpose |
| :--- | :--- | :--- |
| `OPENROUTER_API_KEY` | `<OPENROUTER_API_KEY>` | LLM chat & HeyGen TTS auth |
| `OPENROUTER_MODEL` | `nvidia/nemotron-3.5-super-vl:free` | OpenRouter chat model ID |
| `GEMINI_API_KEY` | `<GEMINI_API_KEY>` | Google Gemini embedding API auth |
| `GEMINI_EMBEDDING_MODEL` | `gemini-embedding-001` | Embedding model name |
| `QDRANT_URL` | `./qdrant_db` or `http://localhost:6333` | Local path or Qdrant HTTP server |
| `QDRANT_API_KEY` | `<OPTIONAL_QDRANT_KEY>` | Qdrant Cloud/authenticated key |
| `EMAIL_MODE` | `mock` or `smtp` | Dispatch mode (`logs/emails/` vs SMTP) |
| `SMTP_HOST` / `SMTP_PORT` | `smtp.gmail.com` / `587` | Outbound SMTP relay |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | `<SMTP_USER>` / `<SMTP_APP_PASSWORD>` | SMTP credentials |
| `FROM_EMAIL` / `SALES_TEAM_EMAIL` | `sales@northstarhomes.com` | Sender & internal sales alerts |
| `DATABASE_URL` | `sqlite:///./northstar_sales.db` | SQLAlchemy connection string |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | `<ADMIN_USERNAME>` / `<ADMIN_PASSWORD>` | Seeded admin credentials |
| `ADMIN_SECRET_KEY` | `<32+_BYTE_SECRET_KEY>` | JWT HS256 signing secret |
| `GROQ_API_KEY` / `GROQ_STT_MODEL` | `<GROQ_API_KEY>` / `whisper-large-v3-turbo` | Voice STT transcription |
| `OPENROUTER_TTS_MODEL` / `OPENROUTER_TTS_VOICE` | `heygen/heygen-voice-1-turbo:free` / `gareth` | Voice TTS model & speaker |
| `VOICE_ENABLED` | `true` | Toggle voice endpoints |

#### Local Setup & Operational Commands (Verified)
```bash
# 1. Create and activate Python 3.12+ virtual environment
python -m venv .venv
.venv\Scripts\activate   # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Optional external Qdrant container (otherwise ./qdrant_db disk mode is used automatically)
docker-compose up -d

# 4. Run database migration/seeding manually (also auto-runs on FastAPI import/startup)
python -m app.db.migrate

# 5. Index markdown knowledge base into Qdrant
python -m app.rag.ingestion

# 6. Start FastAPI + Frontend server
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 7. Check Stage 4 real-estate dataset readiness & guarded training
python -m app.ml.real_estate.data_validation --exclude-test-sessions
python -m app.ml.real_estate.train --exclude-test-sessions
```

---

### 28. Testing and Quality Assurance

| Test File | Case Count | Scope Covered | External Deps |
| :--- | :---: | :--- | :--- |
| `tests/test_agent.py` | 2 | Keyword intent detection, opt-out blocking | Isolated SQLite |
| `tests/test_api.py` | 6 | `/health`, `/api/chat` validation, `/api/booking/*`, `/api/lead/email` | Isolated / Mocked |
| `tests/test_booking.py` | 4 | Missing name/email/phone rejection, booking + token generation | Isolated SQLite |
| `tests/test_scheduling_system.py` | 20 | Working hours (`09:00–18:00`), past rejection, multi-worker overlap, leave exclusion, fair tie-breaking, concurrent `BEGIN IMMEDIATE` safety | Isolated SQLite |
| `tests/test_tools.py` | 4 | Lead update, human callback (`NS-HC-...`), follow-up, mock email logging | Isolated SQLite |
| `tests/test_rag.py` | 2 | KB filename categorization & Markdown chunking | Local files |
| `tests/test_rag_eval.py` | 1 | Live Qdrant + Gemini Precision@1 (`80.00%`), MRR (`0.8250`), Cosine (`84.44%`) | Requires `GEMINI_API_KEY` + `./qdrant_db` |
| `tests/test_agent_eval.py` | 1 *(35 cases)* | End-to-end 35-conversation LLM + LLM-as-a-Judge benchmark (`71.43%` pass, `6.72 / 10`) | Requires live `OPENROUTER_API_KEY` |
| `tests/test_voice_system.py` | 18 | Speech cleanup, STT validation/hallucination filter, HeyGen PCM->WAV TTS, non-blocking controller fallback, `/api/voice/*` | Mocked HTTP clients |
| `tests/test_ml_stage1.py` | 7 | Synthetic Parquet validation, leakage guard, OHE missing handling, chronological split, Stage 1 train/SHAP | Synthetic fixture |
| `tests/test_ml_stage2.py` | 7 | Registry loading, 6/17 feature mapping, DB prediction dedup/history, non-blocking triggers, JWT admin ML APIs | Isolated SQLite + Stage 1 artifacts |
| `tests/test_ml_stage3.py` | 4 | Stage 3 search/filter/sort/pagination, HTML banner checks, Node DOM behavior for `lead_intelligence.js` | Isolated SQLite + Node.js |
| `tests/test_ml_stage4.py` | 7 | Outcome lifecycle & `superseded` corrections, censoring/booking-not-sale labels, zero-PII event hooks, `+24h` leakage guard, readiness gate block + isolated synthetic training, admin outcome APIs | Isolated SQLite (`tmp_path`) |

**Verified Latest Test Execution:** Running `python -m pytest tests/ --ignore=tests/test_agent_eval.py -v --tb=short` passed **82 / 82 tests** in `73.01s`. (`tests/test_agent_eval.py` was excluded to avoid live OpenRouter LLM/judge charges during regression runs; its latest recorded scorecard in [35_CONVERSATION_EVALUATION_REPORT.md](file:///d:/real_estate_agent/35_CONVERSATION_EVALUATION_REPORT.md) reports `25 / 35` passing scenarios.)

---

## PART G — FINAL TECHNICAL EXPLANATION

### 29. Complete System Walkthrough

Tracing one realistic buyer journey from website landing to future real-estate ML training:

1. **Buyer Opens Web App:** `app/main.py` serves `frontend/index.html`; `frontend/app.js` initializes a persistent `session_id` (`session-...`).
2. **Buyer Enquires About Northstar One:** User types *"I want a 3 BHK in Sector 79 Gurugram, budget 2.95 crore. What is the price?"*. `POST /api/chat` (`app/api/chat.py`) delegates to `SalesAgentOrchestrator.process_message` (`app/agent/agent.py`).
3. **Lead Initialization & Event Logging:** `LeadRepository.get_or_create` creates `LeadModel` (`NS-L-XXXXXX`), logs `initial_enquiry`, triggers initial Stage 2 prototype score (`prediction_service.py`), and `ChatHistoryRepository.add_message` logs `customer_replied`, `price_enquiry`, `property_details_requested`, and `location_preference_shared` (`app/db/interaction_repository.py`).
4. **RAG Retrieval & Lead Qualification:** LLM invokes `search_knowledge_base` (`app/tools/knowledge.py` -> `app/rag/retriever.py` -> Qdrant + `GeminiEmbeddings`) retrieving `3 BHK` pricing (`₹1.75 crore onwards`) and calls `update_lead` (`app/tools/lead.py`) to save `configuration="3 BHK"` and `budget="2.95 crore"`, triggering `configuration_shared`, `budget_shared`, and a non-blocking Stage 2 score refresh.
5. **Site-Visit Request & Slot Selection:** Buyer clicks **Book a Visit** (or triggers the contextual form modal), `GET /api/booking/available-slots` (`app/api/booking.py` -> `app/scheduling/availability.py`) returns open hourly IST slots across the `10` workers.
6. **Booking Confirmation & Assignment:** Buyer submits Name, Email, Phone, Date, and Slot to `POST /api/booking/create`. `SchedulingService.book_site_visit` (`app/scheduling/scheduler.py`) locks SQLite (`BEGIN IMMEDIATE`), runs `assign_worker` (`app/scheduling/assignment.py`), verifies non-overlap/leave rules, commits `SiteVisitBookingModel` (`NS-SV-...`, `NS-TK-...`), emits `site_visit_booked` event + Stage 2 refresh, and sends `.ics` emails via `dispatch_booking_emails_for_worker` (`app/tools/email.py`).
7. **Admin Review & Outcome Recording:** Admin logs into **Team & Scheduling**, inspects the confirmed visit and prototype propensity score in **Lead Intelligence** (`frontend/lead_intelligence.js`), and—once the buyer visits and purchases or walks away—calls `POST /api/admin/leads/{lead_id}/outcomes` (`app/api/outcomes.py` -> `OutcomeRepository`) to record `site_visit_completed` and later `converted` (`is_verified_sale=True`) or `lost`.
8. **Future Real-Estate Model Training *(Conditional / Future Gate)*:** Once `>= 40` (research baseline) / `>= 200` (validation) genuine labelled buyer journeys accumulate, running `python -m app.ml.real_estate.train --exclude-test-sessions` extracts point-in-time (`created_at + 24h`) features, trains Dummy/LogisticRegression/XGBoost chronologically, evaluates offline metrics, and registers an unpromoted candidate under `models/real_estate_lead_scoring/` for human validation before replacing the Stage 1 automotive prototype.

---

### 30. Technology Stack

| Layer | Technology | Purpose | Verified Actual Usage in Repository |
| :--- | :--- | :--- | :--- |
| **Language** | Python 3.12+ | Core backend & ML runtime | All `app/`, `tests/`, scripts |
| **Web Framework** | FastAPI + Uvicorn + Pydantic v2 | Async REST API, schemas, static hosting | `app/main.py`, `app/api/*.py`, `app/schemas/*.py` |
| **LLM Orchestration** | LangChain (`langchain-openai`, `langchain-core`) | System prompt + 13 `@tool` bindings + 5-turn agent loop | `app/agent/agent.py`, `app/tools/*.py` |
| **LLM Provider** | OpenRouter Chat Completions API | Reasoning & multilingual tool-calling inference | `ChatOpenAI(openai_api_base="https://openrouter.ai/api/v1")` |
| **Embeddings** | Google Gemini (`gemini-embedding-001`) | Multilingual dense embeddings for English & Hinglish RAG | `app/rag/embeddings.py` (`google.generativeai` + `google.genai`) |
| **Vector Store** | Qdrant (`qdrant-client`, `langchain-qdrant`, `docker-compose.yml`) | Cosine similarity vector indexing & lookup | `./qdrant_db` local disk store & optional Docker `v1.8.4` |
| **Relational DB** | SQLite + SQLAlchemy 2.0 | ACID transactional bookings (`BEGIN IMMEDIATE`), CRM & ML tables | `northstar_sales.db`, `app/db/*.py` |
| **Auth / Security** | `bcrypt` + `PyJWT` | Admin password hashing & HS256 Bearer tokens | `app/api/auth.py` |
| **Voice AI** | Groq Whisper (`whisper-large-v3-turbo`), OpenRouter HeyGen TTS, Web Speech API | STT audio transcription, PCM->WAV TTS, browser fallback | `app/voice/*.py`, `frontend/app.js` |
| **Email / Calendar** | `smtplib` + MIME / iCalendar `.ics` | Buyer & sales-team booking emails (or file mock) | `app/tools/email.py`, `app/tools/sales.py` |
| **Machine Learning** | Pandas, NumPy, PyArrow, Scikit-learn, XGBoost, SHAP, Joblib, Matplotlib | Offline training, isotonic calibration, OHE pipelines, TreeExplainer, ROC/calibration plots | `app/ml/*.py`, `app/ml/real_estate/*.py` |
| **Frontend** | Vanilla HTML5, CSS3, ES6+ JavaScript | Responsive chat, voice controls, modal calendar & Admin tabs | `frontend/index.html`, `style.css`, `app.js`, `lead_intelligence.js` |
| **Testing** | Pytest + FastAPI `TestClient` + Node.js | Unit, concurrency, API, RAG, Stage 1–4 ML, & JS DOM tests | `tests/*.py` |

---

### 31. Current System Status

| Feature / Subsystem | Status | Code Evidence | Known Limitations |
| :--- | :--- | :--- | :--- |
| **Multilingual Text Chat Agent + Rule Fallback** | **Implemented** | `app/agent/agent.py`, `intent.py`, `state.py` | Relies on external OpenRouter LLM availability; fallback engine handles fixed regex/keyword intents. |
| **Qdrant + Gemini RAG Retrieval** | **Implemented** | `app/rag/*.py`, `data/knowledge_base/*.md` | `google.generativeai` package emits deprecation `FutureWarning` (`google.genai` fallback present). |
| **Multi-Worker Transactional Scheduling** | **Implemented** | `app/scheduling/*.py`, `app/api/booking.py` | Tested against concurrency in SQLite (`BEGIN IMMEDIATE`); relies on single-node SQLite lock semantics. |
| **Email & `.ics` Calendar Invites** | **Implemented** | `app/tools/email.py`, `app/tools/sales.py` | Defaults to `EMAIL_MODE=mock` (`logs/emails/`) unless valid SMTP credentials are set in `.env`. |
| **Human Callbacks, Follow-Ups, Opt-Out** | **Implemented** | `app/tools/escalation.py`, `followup.py`, `agent.py` | Callback alerts require tool selection of `send_sales_notification`; no external telephony dialer. |
| **Voice STT + TTS + Browser Fallback** | **Implemented** | `app/voice/*.py`, `frontend/app.js` | HeyGen free-tier OpenRouter TTS (`heygen-voice-1-turbo:free`) can hit rate limits; handled via client `speechSynthesis`. |
| **Admin Team & Scheduling Dashboard** | **Implemented** | `app/api/admin.py`, `frontend/app.js` | Uses `allow_origins=["*"]` CORS middleware; fallback dev admin defaults in `app/config.py`. |
| **Lead Conversion ML Scoring (Stages 1–3)** | **Experimental** | `app/ml/*.py`, `frontend/lead_intelligence.js` | Trained on Quillon automotive CRM (`6 / 17` features mapped); scores do **not** measure real-estate conversion likelihood. |
| **Real-Estate Outcome & Interaction Tracking (Stage 4)** | **Implemented** | `app/db/outcome_repository.py`, `interaction_repository.py`, `app/api/outcomes.py` | Admin REST APIs implemented; Admin UI modal for manual outcome entry not yet built in `frontend/`. |
| **Validated Real-Estate ML Model** | **Not Implemented / Gated** | `app/ml/real_estate/train.py`, `stage4_readiness_report.md` | `0` verified sales/lost labels in `northstar_sales.db` (`research_baseline_ready=False`); training cleanly refuses until real labels accrue. |

---

### 32. Limitations and Future Enhancements

#### Verified Current Limitations
1. **Insufficient Genuine Real-Estate Outcomes:** `northstar_sales.db` contains `376` leads (`366` test/eval-prefixed, `10` interactive) and `0` confirmed property purchases or closed-lost outcomes.
2. **Cross-Domain Prototype Scores:** Active `lead_predictions` scores derive from Quillon Auto CRM priors and leave `11 / 17` inputs unmapped.
3. **Minor Static UI Pricing Discrepancy:** Static dropdown labels in `frontend/index.html` (`₹1.75 Cr` 2 BHK / `₹2.95 Cr` 3 BHK) differ from the canonical Markdown KB (`₹1.35 Cr` 2 BHK / `₹1.75 Cr` 3 BHK).
4. **No Admin Frontend Controls for Stage 4 Outcomes Yet:** Recording/correcting `lead_outcomes` and checking `/api/admin/ml/real-estate/readiness` currently uses REST/CLI rather than dashboard buttons.
5. **Single-Node SQLite & Permissive CORS:** `DATABASE_URL` defaults to local file SQLite and `app/main.py` allows all CORS origins.

#### Realistic Future Enhancements
1. **Sales Executive Check-In & Outcome UI:** Add an Admin UI drawer in **Team & Scheduling** allowing executives to mark bookings `completed`, record `converted`/`lost`/`disqualified` outcomes (`POST /api/admin/leads/{id}/outcomes`), and monitor readiness metrics live.
2. **Real-Estate ML Training & Shadow Rollout:** Once `>= 200` (`model_validation_ready`) and `>= 500` (`production_deployment_ready`) genuine buyer outcomes mature over 90-day windows, train `app/ml/real_estate/train.py`, shadow-compare against Logistic Regression & Dummy Prior, and promote after human approval.
3. **Database & Deployment Scaling:** Migrate `DATABASE_URL` to PostgreSQL (replacing SQLite `BEGIN IMMEDIATE` with `SELECT ... FOR UPDATE` row locking), host managed Qdrant, tighten CORS, and remove dev fallback secrets in `app/config.py`.
4. **Telemetry & Deprecated SDK Cleanup:** Remove legacy `google.generativeai` import warnings in favor of pure `google.genai`, replace `datetime.datetime.utcnow()` with `datetime.datetime.now(datetime.timezone.utc)`, and unify UI dropdown pricing copy with `data/knowledge_base/`.
