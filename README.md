# Northstar AI --- Real Estate AI Sales Assistant

**A multilingual, voice-enabled, RAG-powered real-estate sales assistant
with lead management, transactional site-visit scheduling, and
experimental ML-based lead intelligence.**

**Repository:** https://github.com/navonilmandal/real_estate_ai_agent\
**Current property domain:** Northstar One by Northstar Homes, Sector
79, Gurugram

------------------------------------------------------------------------

## Table of Contents

1.  [Overview](#1-overview)
2.  [Problem Statement](#2-problem-statement)
3.  [Objectives](#3-objectives)
4.  [Features](#4-features)
5.  [Architecture](#5-architecture)
6.  [End-to-End Workflows](#6-end-to-end-workflows)
7.  [Technology Stack](#7-technology-stack)
8.  [Repository Structure](#8-repository-structure)
9.  [Conversational Agent](#9-conversational-agent)
10. [RAG Knowledge System](#10-rag-knowledge-system)
11. [Voice Pipeline](#11-voice-pipeline)
12. [Lead and Sales Operations](#12-lead-and-sales-operations)
13. [Site-Visit Scheduling](#13-site-visit-scheduling)
14. [XGBoost Lead Intelligence](#14-xgboost-lead-intelligence)
15. [Real-Estate ML Foundation](#15-real-estate-ml-foundation)
16. [Database Design](#16-database-design)
17. [API Reference Overview](#17-api-reference-overview)
18. [Frontend and Admin Dashboard](#18-frontend-and-admin-dashboard)
19. [Installation](#19-installation)
20. [Environment Variables](#20-environment-variables)
21. [Run the Application](#21-run-the-application)
22. [Knowledge-Base Ingestion](#22-knowledge-base-ingestion)
23. [ML Commands](#23-ml-commands)
24. [Testing](#24-testing)
25. [Evaluation Results](#25-evaluation-results)
26. [Security and Privacy](#26-security-and-privacy)
27. [Known Limitations](#27-known-limitations)
28. [Future Work](#28-future-work)
29. [Troubleshooting](#29-troubleshooting)
30. [Contributing](#30-contributing)
31. [License](#31-license)

------------------------------------------------------------------------

## 1. Overview

**Northstar AI** is a full-stack, multimodal, agentic AI sales assistant
and operations platform developed for **Northstar Homes**. Its current
property knowledge domain is **Northstar One, Sector 79, Gurugram**.

It combines conversational AI, Retrieval-Augmented Generation (RAG), LLM
tool-calling, speech recognition, speech synthesis, customer
relationship management (CRM), site-visit scheduling, human escalation,
and machine-learning-based lead intelligence.

### Intended users

-   **Prospective buyers** can ask property questions, share
    requirements, interact by text or voice, and request a site visit.
-   **Sales administrators and team leads** can manage executives,
    leaves, bookings, workloads, callbacks, follow-ups, and lead
    intelligence.

### Core design

The system separates three responsibilities:

1.  **Knowledge grounding:** Retrieve relevant facts from curated
    property documents before generating factual answers.
2.  **Business execution:** Use controlled backend tools to update
    leads, check availability, create bookings, and record follow-ups or
    escalations.
3.  **Sales intelligence:** Persist structured interactions and
    outcomes, expose an experimental XGBoost prototype transparently,
    and maintain a separate real-estate-specific ML data pipeline.

The backend uses FastAPI, LangChain, OpenRouter, Gemini embeddings,
Qdrant, SQLite, and SQLAlchemy.

> **Scope note:** The current knowledge base is configured for Northstar
> One in Sector 79, Gurugram. This is not yet a dynamic multi-project
> property marketplace.

## 2. Problem Statement

Real-estate sales teams handle repetitive enquiries and operational
tasks through manual communication, spreadsheets, and disconnected
systems.

  -----------------------------------------------------------------------
  Challenge                           Business impact
  ----------------------------------- -----------------------------------
  Repetitive buyer enquiries          Sales staff repeatedly answer
                                      questions about pricing,
                                      configuration, and location.

  Delayed responses                   Potential buyers may lose interest
                                      while waiting.

  Incomplete lead profiles            Budget, BHK preference, contact
                                      information, and purchase intent
                                      remain unstructured.

  Inconsistent property information   Unsupported claims can damage buyer
                                      trust.

  Fragmented conversation history     Buyers repeat requirements when
                                      transferred to a sales executive.

  Manual visit coordination           Overlapping bookings, leave
                                      conflicts, and uneven workloads can
                                      occur.

  Missed callbacks                    Human assistance requests may not
                                      be handled consistently.

  Limited lead prioritisation         Sales teams lack a unified view of
                                      lead activity and follow-up
                                      priority.
  -----------------------------------------------------------------------

Northstar AI brings customer interaction and routine sales operations
into one application.

## 3. Objectives

### Functional objectives

-   Provide a conversational assistant for property enquiries.
-   Support English, Hindi, and Hinglish.
-   Retrieve property information from a curated knowledge base.
-   Capture and update customer requirements.
-   Maintain conversation history and lead context.
-   Support site-visit booking and availability checks.
-   Assign visits to available sales executives.
-   Manage executive leave and booking workloads.
-   Create callback and follow-up records.
-   Provide voice input and spoken responses.
-   Provide an administrator dashboard.

### Technical objectives

-   Build a modular REST backend with FastAPI.
-   Orchestrate LLM responses and tool calls with LangChain.
-   Ground factual answers through RAG.
-   Persist business data using SQLAlchemy and SQLite.
-   Protect administrative routes using JWT authentication.
-   Make booking allocation transactional and conflict-aware.
-   Isolate experimental cross-domain ML from the real-estate ML
    pipeline.
-   Exclude personally identifiable information (PII) from ML feature
    vectors and privacy-safe interaction snapshots.

## 4. Features

### Conversational AI

-   Web-based chat interface.
-   English, Hindi, and Hinglish query handling.
-   Persistent browser session identifier.
-   Conversation history and structured lead context.
-   Rule-based intent fallback if the external LLM fails.
-   Opt-out checks before normal agent processing.

### RAG-based property Q&A

-   Curated Markdown knowledge documents.
-   Document loading and chunking.
-   Gemini dense embeddings.
-   Qdrant vector indexing and similarity search.
-   Retrieved context supplied to the LLM.
-   Prompt-level restrictions against inventing unsupported property
    facts.

### Agent tool-calling

The LangChain agent is connected to 13 modular business tools covering
knowledge retrieval, lead updates, booking workflows, email, sales
notifications, escalation, follow-ups, and related operations.

### Lead management

-   Create a lead for a new browser session.
-   Generate a lead reference.
-   Store requirements such as configuration, budget, and purchase
    intent.
-   Persist chat messages and structured interaction events.
-   Respect opt-out status.

### Site visits

-   Interactive booking modal.
-   Date and available-slot selection.
-   Availability and leave validation.
-   Ten sales-executive records in the current configuration.
-   One-hour appointment slots.
-   Transactional allocation using SQLite `BEGIN IMMEDIATE`.
-   Booking reference/token generation.
-   Email and `.ics` calendar invitation support.

### Callback and follow-up

-   Create callback tickets for human assistance.
-   Generate callback references.
-   Apply a configured 10-minute callback SLA.
-   Store follow-up requests.
-   Support sales-team notifications.
-   Respect opt-out status.

### Voice

-   Browser push-to-talk recording.
-   Groq Whisper speech-to-text.
-   Transcript passed to the same agent session as text chat.
-   OpenRouter HeyGen text-to-speech.
-   Browser `speechSynthesis` fallback if remote TTS is unavailable or
    rate-limited.

### Admin and Lead Intelligence

-   Team overview, executive management, calendar, leave management,
    booking management, and workload analytics.
-   Lead search, filtering, sorting, and pagination.
-   Experimental prototype score display.
-   Prediction history and on-demand SHAP explanations.
-   Model status and evaluation metrics with a cross-domain disclaimer.

## 5. Architecture

``` mermaid
flowchart TD
    U["Buyer / Sales Admin"]
    UI["Web Frontend<br/>Chat · Voice · Booking · Dashboard"]
    API["FastAPI Backend"]
    AGENT["LangChain Sales Agent"]
    RAG["RAG System<br/>Gemini Embeddings + Qdrant"]
    TOOLS["Business Tools<br/>Lead · Booking · Callback · Follow-up"]
    DB[("SQLite<br/>Leads · Messages · Bookings · Outcomes")]
    VOICE["Voice Services<br/>Groq STT · TTS"]
    ML["Lead Intelligence<br/>XGBoost Prototype + SHAP"]
    RE["Real-Estate ML Foundation<br/>Outcome Tracking · Readiness Gates"]
    LLM["OpenRouter LLM"]

    U --> UI
    UI --> API
    API --> AGENT
    AGENT <--> LLM
    AGENT <--> RAG
    AGENT --> TOOLS
    TOOLS <--> DB
    API <--> DB
    UI <--> VOICE
    VOICE --> AGENT
    DB --> ML
    DB --> RE
    ML --> UI
```

  -----------------------------------------------------------------------
  Layer                               Responsibility
  ----------------------------------- -----------------------------------
  Client                              Chat, voice, booking, and
                                      administrative UI

  API                                 Request validation, routing,
                                      authentication, responses

  AI orchestration                    Conversation context, intent
                                      handling, LLM calls, tool execution

  RAG                                 Document ingestion, embeddings,
                                      vector search, grounded context

  Business logic                      Lead updates, scheduling,
                                      callbacks, notifications,
                                      follow-ups

  Persistence                         Leads, messages, bookings,
                                      predictions, and outcomes

  ML                                  Experimental prediction,
                                      explanations, outcome tracking,
                                      readiness checks

  External services                   OpenRouter, Gemini, Groq, TTS
                                      provider, SMTP
  -----------------------------------------------------------------------

## 6. End-to-End Workflows

### Text conversation

1.  The buyer opens the frontend; the browser loads or creates a session
    identifier.
2.  The frontend sends the message to `POST /api/chat`.
3.  FastAPI calls the sales-agent orchestrator.
4.  The orchestrator finds or creates the lead and checks opt-out
    status.
5.  Conversation history and structured lead state are assembled.
6.  LangChain invokes the configured OpenRouter model.
7.  The model may request RAG retrieval or a business tool.
8.  Tool output is returned to the agent, which generates the response.
9.  Messages and relevant structured events are persisted.
10. The frontend displays the response.

### Voice conversation

1.  The buyer explicitly starts recording.
2.  The browser captures audio using `MediaRecorder`.
3.  Audio is submitted to the voice API.
4.  Groq Whisper transcribes it.
5.  The transcript is passed to the same agent/session context as text
    chat.
6.  The agent retrieves information or executes tools.
7.  The response is synthesized and played in the browser.
8.  Browser speech synthesis is available as a fallback.

### Booking

1.  The buyer opens the booking interface.
2.  The frontend requests available slots.
3.  The backend checks business hours, bookings, and executive leave.
4.  The buyer submits the date, time, and contact details.
5.  The scheduling service starts a serialized database transaction.
6.  An eligible executive is selected.
7.  Conflicts and leave are checked before commit.
8.  The booking and reference/token are created.
9.  Post-commit event and prediction hooks may run.
10. Email/calendar dispatch is attempted according to the configured
    email mode.

### Lead intelligence

1.  A lead or relevant interaction is stored.
2.  A non-blocking hook may request a prototype prediction.
3.  Northstar fields are mapped to the automotive model schema.
4.  The prediction service loads the registered model.
5.  Score and model metadata are stored.
6.  An administrator can inspect the score and request SHAP
    explanations.
7.  The UI labels the result as experimental.

## 7. Technology Stack

  Category         Technology                              Purpose
  ---------------- --------------------------------------- ---------------------------------
  Language         Python 3.12+                            Backend and ML runtime
  API              FastAPI, Uvicorn, Pydantic v2           REST API and validation
  Agent            LangChain                               LLM orchestration and tools
  LLM              OpenRouter                              Chat-completion inference
  Embeddings       Google Gemini `gemini-embedding-001`    Dense embeddings
  Vector store     Qdrant                                  Semantic retrieval
  Database         SQLite, SQLAlchemy 2.0                  CRM and operational persistence
  Auth             PyJWT, bcrypt                           JWT and password hashing
  STT              Groq Whisper `whisper-large-v3-turbo`   Audio transcription
  TTS              OpenRouter HeyGen TTS                   Spoken responses
  Browser voice    Web Speech API                          TTS fallback
  Email            `smtplib`                               SMTP notifications
  Calendar         iCalendar `.ics`                        Calendar invitations
  Data             Pandas, NumPy, PyArrow                  Dataset processing
  ML               Scikit-learn, XGBoost                   Classification and evaluation
  Explainability   SHAP                                    Feature attribution
  Frontend         HTML, CSS, vanilla JavaScript           Responsive workspace
  Tests            Pytest, FastAPI TestClient, Node.js     Automated tests

## 8. Repository Structure

``` text
real_estate_ai_agent/
├── app/
│   ├── main.py
│   ├── config.py
│   ├── agent/          # agent.py, intent.py, state.py
│   ├── api/            # chat, voice, booking, leads, admin, ML, outcomes
│   ├── rag/            # ingestion, embeddings, retriever, vectorstore
│   ├── tools/          # knowledge, lead, booking, email, escalation, follow-up
│   ├── scheduling/    # scheduler, availability, assignment
│   ├── voice/          # controller, STT, TTS
│   ├── db/             # models, database, repositories, migrations
│   └── ml/
│       └── real_estate/ # labels, features, validation, training, evaluation
├── data/
│   ├── knowledge_base/
│   ├── raw/            # local datasets; do not commit
│   └── processed/      # generated datasets; do not commit
├── frontend/
│   ├── index.html
│   ├── style.css
│   ├── app.js
│   └── lead_intelligence.js
├── models/             # local model artifacts; do not commit
├── prompts/
├── reports/
├── tests/
├── logs/               # runtime logs; do not commit
├── qdrant_db/          # local vector index; do not commit
├── requirements.txt
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

This is a high-level directory guide; consult the repository for the
exact current file inventory.

## 9. Conversational Agent

The conversational system uses a LangChain sales-agent orchestrator.

Its responsibilities include: - Receive the message and session
identifier. - Resolve the associated lead. - Load recent conversation
history. - Construct structured lead context. - Apply opt-out
restrictions. - Invoke the configured LLM. - Bind and execute business
tools. - Process tool results and continue the conversation. - Use
rule-based intent handling when appropriate. - Persist messages and
relevant interaction events.

The documented agent loop supports up to five tool-calling turns per
request.

``` mermaid
sequenceDiagram
    participant User
    participant API as FastAPI
    participant Agent as LangChain Agent
    participant LLM as OpenRouter
    participant Tool as Business Tool
    participant DB as SQLite

    User->>API: Enquiry
    API->>Agent: Message + session
    Agent->>DB: Load lead and history
    Agent->>LLM: Prompt + context
    LLM-->>Agent: Answer or tool request
    opt Tool required
        Agent->>Tool: Execute
        Tool->>DB: Read/write
        DB-->>Tool: Result
        Tool-->>Agent: Tool result
        Agent->>LLM: Continue
        LLM-->>Agent: Final answer
    end
    Agent-->>API: Response
    API-->>User: Display response
```

The rule-based fallback supports known intent patterns. It improves
graceful degradation but is not equivalent to full LLM reasoning.

## 10. RAG Knowledge System

RAG grounds property responses in curated project documents.

### Ingestion

1.  Read Markdown files from `data/knowledge_base/`.
2.  Split documents into chunks.
3.  Generate embeddings with Gemini.
4.  Store vectors and metadata in Qdrant.
5.  Retrieve semantically similar chunks at query time.
6.  Supply retrieved context to the LLM.

``` mermaid
flowchart TD
    Q["Buyer Question"] --> E["Gemini Query Embedding"]
    E --> S["Qdrant Similarity Search"]
    S --> C["Relevant Knowledge Chunks"]
    C --> P["Agent Prompt + Context"]
    P --> L["OpenRouter LLM"]
    L --> A["Grounded Response"]
```

**Current configuration:** `gemini-embedding-001`, Qdrant collection
`northstar_knowledge_base`, and nine curated Markdown documents in the
documented snapshot.

The system prompt instructs the assistant not to invent missing property
facts, discounts, amenities, or availability. Retrieval similarity does
not independently prove factual correctness; source documents must
remain accurate and current.

## 11. Voice Pipeline

### Speech-to-text

-   Browser push-to-talk captures audio through `MediaRecorder`.
-   Audio is uploaded to the backend.
-   Groq Whisper (`whisper-large-v3-turbo`) transcribes it.
-   The transcript is passed into the existing agent session.

### Text-to-speech

-   The agent generates response text.
-   The backend requests speech synthesis from the configured OpenRouter
    HeyGen TTS model.
-   The browser plays the returned audio.
-   Browser `speechSynthesis` provides a fallback.

``` mermaid
sequenceDiagram
    participant Browser
    participant VoiceAPI
    participant Whisper as Groq Whisper
    participant Agent
    participant TTS as TTS Provider

    Browser->>VoiceAPI: Recorded audio
    VoiceAPI->>Whisper: Transcribe
    Whisper-->>VoiceAPI: Transcript
    VoiceAPI->>Agent: Transcript + session
    Agent-->>VoiceAPI: Response text
    VoiceAPI->>TTS: Synthesize
    TTS-->>VoiceAPI: Audio
    VoiceAPI-->>Browser: Transcript + response + audio
```

A formal Word Error Rate (WER) or language-specific recognition score is
not reported in the documented evaluation. Accuracy can vary with
accent, noise, microphone, and language. Remote TTS may be rate-limited.

## 12. Lead and Sales Operations

A lead is associated with the browser session and receives a generated
reference such as `NS-L-XXXXXX`.

As the conversation progresses, the system can store: -
Configuration/BHK preference. - Budget. - Purchase intent or timeline. -
Contact details provided for sales coordination. - Lead status and
timestamps.

Chat messages are stored separately from privacy-safe structured
interaction events. Direct identifiers such as name, email, phone, lead
ID, and session ID are excluded from ML feature vectors and safe event
snapshots, as described in the engineering documentation.

### Human escalation

A callback ticket can be created when human assistance is required.
Callback references and a configured 10-minute SLA are recorded. The
application creates a ticket; it does not itself place a telephone call
through an external telephony dialer.

### Follow-ups

Follow-up records provide a structured way to record future contact
actions. Opt-out status must be respected.

## 13. Site-Visit Scheduling

  Rule                      Current documented behaviour
  ------------------------- --------------------------------------------------
  Time zone                 `Asia/Kolkata`
  Seeded sales executives   10
  Appointment duration      60 minutes
  Business window           09:00--19:00
  Slot start times          09:00 through 18:00
  Availability              Conflicting bookings and approved leave excluded
  Assignment                Availability-aware, least-loaded selection
  Concurrency               SQLite `BEGIN IMMEDIATE` transaction
  Cancellation              Releases the slot for future availability
  Calendar                  Email and `.ics` invitation support

``` mermaid
flowchart TD
    R["Buyer Requests Visit"] --> A["Fetch Available Slots"]
    A --> V["Validate Date, Time, Leave and Conflicts"]
    V --> T["Begin Serialized Transaction"]
    T --> W["Select Available Executive"]
    W --> C["Create Booking and Commit"]
    C --> N["Email / Calendar Dispatch"]
    N --> X["Return Confirmation"]
```

The booking service validates requested times and prevents overlapping
assignments. Generated booking references/tokens are documented with
prefixes such as `NS-SV-` and `NS-TK-`.

**A site-visit booking is an intermediate funnel event, not proof of a
property purchase.**

## 14. XGBoost Lead Intelligence

The ML work is separated into an automotive prototype (Stages 1--3) and
a real-estate-specific foundation (Stage 4).

### Stage 1 --- Automotive CRM prototype

The initial model was trained on a synthetic Quillon Auto Group CRM
dataset.

-   Approximately 500,000 records.
-   Target: `IsConverted`.
-   Chronological train/validation/test split.
-   Leakage checks and exclusion of unsuitable fields.
-   XGBoost classification with isotonic calibration.
-   Versioned model artifacts and evaluation reports.

  Metric                         Test result
  ---------------------------- -------------
  Accuracy                            78.58%
  Precision                           83.80%
  Recall                              55.02%
  F1-score                            66.42%
  ROC-AUC                             0.8401
  PR-AUC                              0.8133
  Log loss                            0.4431
  Brier score                         0.1466
  Expected Calibration Error          0.0042

These are **automotive CRM test metrics only**.

### Stage 2 --- Live integration

-   Live feature extractor.
-   Prediction service and repository.
-   Model-version and prediction metadata.
-   Non-blocking prediction hooks.
-   Protected admin endpoints.

Only **6 of 17** original model inputs were semantically mapped to
Northstar fields. The other eleven are unavailable or unsuitable because
of the domain mismatch.

### Stage 3 --- Lead Intelligence UI

-   Search, filters, sorting, and pagination.
-   Experimental score and model metadata.
-   Prediction history.
-   On-demand SHAP explanations.
-   Explicit automotive-data disclaimer.

SHAP values describe model feature contributions; they are not proof of
causation.

> **Critical disclaimer:** The live XGBoost output is an experimental
> cross-domain prototype score. It is **not a validated probability that
> a real-estate lead will purchase a property** and must not be used as
> a guaranteed conversion probability or the sole basis for sales
> decisions.

## 15. Real-Estate ML Foundation

Stage 4 creates a separate Northstar-specific outcome and data pipeline.
It does not assume that an automotive model generalizes to property
sales.

### Implemented foundation

-   Controlled lead outcome records.
-   Audited outcome corrections using supersession history.
-   Privacy-safe interaction-event logging.
-   Point-in-time feature construction.
-   Data validation and readiness reporting.
-   Training gates and a separate candidate-artifact location.
-   No automatic production promotion.

### Outcome definitions

Intermediate funnel events include `qualified`, `site_visit_requested`,
`site_visit_booked`, `site_visit_completed`, and `negotiation`.

Terminal outcomes include: - `converted` --- must represent a verified
sale. - `lost` - `disqualified`

A booking or completed visit is not automatically a sale.

### Label policy

The documented policy uses a provisional 90-day conversion horizon: -
Positive labels require a verified conversion within the horizon. -
Negative labels require a valid `lost` or `disqualified` outcome. -
Unresolved and right-censored examples remain unlabelled. - Booking-only
events do not become positive labels. - Corrections are audited rather
than silently overwriting prior records.

### Point-in-time features

The current feature pipeline uses `lead.created_at + 24 hours` as the
observation time. Events after that cutoff must not leak into the
feature vector. This is a 24-hour post-enquiry prediction design, not a
prediction at the exact first-enquiry instant.

### Readiness and current status

The pipeline distinguishes research, validation, and production
readiness. The documented database snapshot had zero verified
real-estate conversion labels, so model training is gated. A skipped
training run is intentional and prevents misleading model creation.

## 16. Database Design

SQLite and SQLAlchemy ORM models are used for persistence. The
documented snapshot contains 11 SQLAlchemy tables.

  -----------------------------------------------------------------------
  Logical entity                      Purpose
  ----------------------------------- -----------------------------------
  Leads                               Customer/session-level lead
                                      profiles

  Chat messages                       Persisted user and assistant turns

  Site-visit bookings                 Visit requests, assignments,
                                      statuses, references

  Sales workers                       Executive records and active status

  Worker leaves                       Leave periods and approval status

  Human callbacks                     Escalation tickets and SLA tracking

  Follow-ups                          Future contact tasks

  Lead predictions                    Versioned prototype scores and safe
                                      metadata

  Lead outcomes                       Audited funnel and verified
                                      terminal outcomes

  Lead interaction events             Deduplicated privacy-safe
                                      behavioural events

  Admin users                         Administrative login identities
  -----------------------------------------------------------------------

Exact fields and relationships are defined in `app/db/models.py`.
Repository modules separate persistence logic from API routes, agent
orchestration, scheduling, and ML services.

## 17. API Reference Overview

FastAPI interactive documentation is available at `/docs` while the
server is running.

### Public/customer routes

  Method   Endpoint                         Purpose
  -------- -------------------------------- --------------------------------------
  `GET`    `/health`                        Health check
  `POST`   `/api/chat`                      Send a chat message
  `POST`   `/api/voice/conversation`        Process an audio conversation
  `GET`    `/api/booking/available-slots`   Retrieve available slots
  `POST`   `/api/booking/create`            Create a site-visit booking
  `GET`    `/api/lead/{lead_id}`            Retrieve supported lead information
  `POST`   `/api/lead/email`                Submit email/contact-related request

### Admin authentication and operations

  ---------------------------------------------------------------------------------------------
  Method                  Endpoint                                      Purpose
  ----------------------- --------------------------------------------- -----------------------
  `POST`                  `/api/admin/login`                            Authenticate and issue
                                                                        JWT

  `GET`                   `/api/admin/me`                               Current admin profile

  `GET`                   `/api/admin/overview`                         Team overview

  `GET`                   `/api/admin/workload`                         Workload analytics

  `GET/POST`              `/api/admin/workers`                          List/create executives

  `PATCH`                 `/api/admin/workers/{worker_id}`              Update executive

  `GET`                   `/api/admin/workers/{worker_id}/schedule`     Executive schedule

  `POST`                  `/api/admin/workers/{worker_id}/leave`        Create leave

  `GET`                   `/api/admin/leaves`                           List leaves

  `PATCH`                 `/api/admin/leave/{leave_id}`                 Approve/reject leave

  `GET`                   `/api/admin/bookings`                         List/filter bookings

  `PATCH`                 `/api/admin/bookings/{booking_id}/reassign`   Reassign booking

  `PATCH`                 `/api/admin/bookings/{booking_id}/cancel`     Cancel booking
  ---------------------------------------------------------------------------------------------

### Lead Intelligence (admin JWT required)

  -------------------------------------------------------------------------------------------------
  Method                  Endpoint                                          Purpose
  ----------------------- ------------------------------------------------- -----------------------
  `GET`                   `/api/admin/ml/status`                            Model status

  `GET`                   `/api/admin/ml/feature-mapping`                   Feature mapping

  `GET`                   `/api/admin/ml/metrics`                           Prototype metrics

  `GET`                   `/api/admin/leads/predictions`                    Search/filter/sort
                                                                            predictions

  `GET`                   `/api/admin/leads/{lead_id}/prediction`           Latest prediction

  `GET`                   `/api/admin/leads/{lead_id}/prediction/history`   Prediction history

  `POST`                  `/api/admin/leads/{lead_id}/prediction/refresh`   Refresh prediction

  `GET`                   `/api/admin/leads/{lead_id}/prediction/explain`   SHAP explanation
  -------------------------------------------------------------------------------------------------

### Real-estate outcomes (admin JWT required)

  --------------------------------------------------------------------------------------------
  Method                  Endpoint                                     Purpose
  ----------------------- -------------------------------------------- -----------------------
  `POST`                  `/api/admin/leads/{lead_id}/outcomes`        Record outcome

  `GET`                   `/api/admin/leads/{lead_id}/outcomes`        Outcome history

  `PATCH`                 `/api/admin/outcomes/{outcome_id}/correct`   Correct outcome with
                                                                       audit history

  `GET`                   `/api/admin/ml/real-estate/readiness`        Dataset readiness
  --------------------------------------------------------------------------------------------

The Stage 4 outcome APIs exist in the backend, but the documented
frontend does not yet have a dedicated manual outcome-entry UI. Check
the current FastAPI route definitions and Pydantic schemas for exact
request bodies and optional parameters.

## 18. Frontend and Admin Dashboard

The responsive single-page workspace uses HTML, CSS, and vanilla
JavaScript.

### Customer view

-   Chat and lead sidebar.
-   Quick scenario prompts.
-   Voice recording and audio playback.
-   Site-visit booking modal.
-   Calendar and available-slot selection.
-   Email/contact modal.
-   Action confirmations and status feedback.

### Admin view

1.  **Team Overview:** Worker counts, availability, and booking
    summaries.
2.  **Executives:** List, add, update, activate, or deactivate sales
    executives.
3.  **Team Calendar:** Inspect date-scoped schedules.
4.  **Leave Management:** Review, approve, and reject leave.
5.  **Booking Management:** Filter, reassign, and cancel bookings.
6.  **Workload Analytics:** Review booking distribution by executive.
7.  **Lead Intelligence:** Review prototype scores, metrics, feature
    mapping, histories, and SHAP explanations.

## 19. Installation

### Prerequisites

-   Python 3.12+ (confirm the current project runtime).
-   Git.
-   API credentials for external services used by enabled features.
-   Docker is optional if using the configured Qdrant server rather than
    local disk mode.

### Clone the repository

``` bash
git clone https://github.com/navonilmandal/real_estate_ai_agent.git
cd real_estate_ai_agent
```

### Create a virtual environment

**Windows PowerShell**

``` powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Windows Command Prompt**

``` bat
python -m venv .venv
.venv\Scripts\activate.bat
```

**macOS / Linux**

``` bash
python3 -m venv .venv
source .venv/bin/activate
```

### Install dependencies

``` bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Configure environment

Create a local `.env` file using `.env.example` if present. Do not
commit `.env` or put real credentials in source code.

### Initialize database

``` bash
python -m app.db.migrate
```

The application also performs database initialization/migration during
startup according to the documented implementation.

### Start Qdrant (optional)

``` bash
docker-compose up -d
```

The project can also use a local Qdrant disk path such as `./qdrant_db`,
depending on configuration.

## 20. Environment Variables

  Variable                           Purpose
  ---------------------------------- ----------------------------------------
  `OPENROUTER_API_KEY`               OpenRouter chat and TTS authentication
  `OPENROUTER_MODEL`                 Chat model identifier
  `GEMINI_API_KEY`                   Gemini embedding authentication
  `GEMINI_EMBEDDING_MODEL`           Embedding model name
  `QDRANT_URL`                       Local Qdrant path or server URL
  `QDRANT_API_KEY`                   Optional Qdrant key
  `DATABASE_URL`                     SQLAlchemy connection string
  `EMAIL_MODE`                       `mock` or `smtp`
  `SMTP_HOST`, `SMTP_PORT`           SMTP server settings
  `SMTP_USERNAME`, `SMTP_PASSWORD`   SMTP credentials
  `FROM_EMAIL`                       Sender address
  `SALES_TEAM_EMAIL`                 Sales notification address
  `ADMIN_USERNAME`                   Seeded admin username
  `ADMIN_PASSWORD`                   Seeded admin password
  `ADMIN_SECRET_KEY`                 JWT signing secret
  `ADMIN_TOKEN_EXPIRE_MINUTES`       JWT expiry
  `GROQ_API_KEY`                     Groq STT authentication
  `GROQ_STT_MODEL`                   Whisper model identifier
  `OPENROUTER_TTS_MODEL`             TTS model identifier
  `OPENROUTER_TTS_VOICE`             TTS voice selection
  `VOICE_ENABLED`                    Enable/disable voice routes

Illustrative `.env` template:

``` dotenv
OPENROUTER_API_KEY=<YOUR_OPENROUTER_API_KEY>
OPENROUTER_MODEL=<YOUR_CHAT_MODEL>
GEMINI_API_KEY=<YOUR_GEMINI_API_KEY>
GEMINI_EMBEDDING_MODEL=gemini-embedding-001
QDRANT_URL=./qdrant_db
DATABASE_URL=sqlite:///./northstar_sales.db

EMAIL_MODE=mock

GROQ_API_KEY=<YOUR_GROQ_API_KEY>
GROQ_STT_MODEL=whisper-large-v3-turbo
OPENROUTER_TTS_MODEL=<YOUR_TTS_MODEL>
OPENROUTER_TTS_VOICE=<YOUR_TTS_VOICE>
VOICE_ENABLED=true

ADMIN_USERNAME=<YOUR_ADMIN_USERNAME>
ADMIN_PASSWORD=<A_STRONG_UNIQUE_PASSWORD>
ADMIN_SECRET_KEY=<A_LONG_RANDOM_SECRET>
ADMIN_TOKEN_EXPIRE_MINUTES=480
```

This is a template, not a guarantee of defaults. Confirm accepted
settings in `app/config.py`.

## 21. Run the Application

From the repository root:

``` bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open: - Frontend: http://127.0.0.1:8000 - Health check:
http://127.0.0.1:8000/health - API docs: http://127.0.0.1:8000/docs

Binding to `0.0.0.0` may be useful for local-network development, but do
not expose a development server publicly without production security
controls.

## 22. Knowledge-Base Ingestion

After configuring Gemini and Qdrant:

``` bash
python -m app.rag.ingestion
```

Run ingestion after updating knowledge documents, according to the
repository's indexing behaviour.

Recommendations: - Use approved and current property information. - Keep
prices and configuration labels consistent. - Do not add unverified
amenities, discounts, legal claims, or availability. - Review retrieved
chunks after material document updates. - Re-run retrieval evaluation
after changes to chunking, embeddings, or source documents.

## 23. ML Commands

### Stage 4 readiness check

``` bash
python -m app.ml.real_estate.data_validation --exclude-test-sessions
```

### Stage 4 guarded training

``` bash
python -m app.ml.real_estate.train --exclude-test-sessions
```

The training command should skip safely when verified data requirements
are not met. This is intentional; do not bypass the gate or create
synthetic labels to force a model.

### Artifact separation

-   Automotive prototype: `models/lead_scoring/`
-   Real-estate candidate registry: `models/real_estate_lead_scoring/`
-   Real-estate candidates are not automatically promoted to production.
-   Do not replace the prototype until a domain-specific model passes
    validation and approval.

## 24. Testing

Run the regular regression suite:

``` bash
python -m pytest tests/ --ignore=tests/test_agent_eval.py -v --tb=short
```

The live agent benchmark is excluded because it requires external
OpenRouter calls and may incur usage charges. Run separately when
appropriate:

``` bash
python -m pytest tests/test_agent_eval.py -v
```

### Coverage

-   Agent intent handling and opt-out behaviour.
-   API validation and health routes.
-   Booking validation and token generation.
-   Scheduling conflict prevention and concurrency.
-   Executive leave and workload assignment.
-   Lead update, callback, follow-up, and mock email workflows.
-   RAG document categorisation and chunking.
-   Voice validation, transcription handling, TTS, and fallback
    behaviour.
-   Stage 1 model training and leakage checks.
-   Stage 2 live prediction integration.
-   Stage 3 Lead Intelligence UI.
-   Stage 4 outcome lifecycle, censoring, event privacy, point-in-time
    leakage guards, and readiness gates.

The engineering documentation records **82 passing tests** for the suite
excluding the live LLM benchmark at that time. Re-run tests against the
current checkout before reporting a new result.

## 25. Evaluation Results

### Conversation benchmark

  Measure                     Recorded result
  ------------------------- -----------------
  Scenarios                                35
  Passed                                   25
  Not passed                               10
  Pass rate                            71.43%
  Average benchmark score           6.72 / 10

This is a benchmark snapshot; results depend on prompts, judge rubric,
model version, and provider configuration.

### RAG evaluation

  Metric                        Recorded result
  --------------------------- -----------------
  Precision@1                            80.00%
  Mean Reciprocal Rank                   0.8250
  Average cosine similarity              84.44%
  Query set size                             10

Cosine similarity measures semantic similarity and is not, by itself, a
factual-accuracy score.

### XGBoost evaluation

See Section 14. Those metrics belong to the automotive CRM dataset, not
a real-estate conversion dataset.

### Voice evaluation

Voice workflows are implemented, but the documented snapshot does not
report a verified WER or language-specific accuracy score. Do not claim
a numerical speech-recognition accuracy without a suitable evaluation.

## 26. Security and Privacy

### Implemented safeguards documented

-   Admin passwords hashed with bcrypt.
-   JWT bearer authentication for administrative routes.
-   Pydantic request/response validation.
-   SQLAlchemy parameterized database operations.
-   Opted-out leads blocked before normal LLM processing.
-   Audio MIME and size validation.
-   HTML escaping before frontend rendering.
-   PII excluded from ML feature vectors and safe interaction-event
    snapshots.
-   `.gitignore` excludes local environment files, databases, vector
    data, logs, raw datasets, and local model artifacts.

### Production hardening required

1.  Replace development fallback admin credentials and JWT secrets with
    strong environment-provided values.
2.  Fail closed if required production secrets are missing.
3.  Restrict CORS to explicit frontend origins rather than `*`.
4.  Add rate limits to chat, voice, and admin login.
5.  Use HTTPS and secure deployment settings.
6.  Define log retention and audit policies.
7.  Review administrative access control.
8.  Plan database backups and migration before scaling.

**Never commit API keys, passwords, JWT secrets, customer exports,
private datasets, or local model artifacts.**

## 27. Known Limitations

### Product scope

-   Current knowledge domain is Northstar One, Sector 79, Gurugram.
-   Dynamic multi-project catalog is not implemented.
-   External MLS/RERA feeds are not integrated.
-   Knowledge accuracy depends on maintaining the curated documents.

### Conversational and voice

-   LLM availability and quality depend on the external provider.
-   Rule fallback supports known intent patterns only.
-   Remote TTS may be rate-limited.
-   Formal speech WER evaluation is not documented.

### Operations

-   SQLite transaction locking suits the current single-node design, not
    a distributed high-scale deployment.
-   Callback tickets do not mean an external phone call was placed.
-   Email defaults to mock mode unless SMTP is configured.
-   Some alerts depend on the agent selecting the notification tool.

### ML

-   The XGBoost prototype was trained on synthetic automotive CRM data.
-   Only 6 of 17 original model features are mapped to Northstar.
-   Its live score is not a validated real-estate purchase probability.
-   The documented database snapshot contained 376 leads: 366
    test/evaluation-prefixed and 10 interactive.
-   That snapshot had zero verified property-sale or closed-lost
    outcomes.
-   Real-estate model training is therefore gated.
-   Stage 4 outcome APIs exist, but the admin frontend does not yet have
    a dedicated manual outcome-entry UI.

### UI/data consistency

The engineering documentation notes a discrepancy between static booking
dropdown price labels and the canonical Markdown knowledge base. Treat
the reviewed knowledge base as the factual source and reconcile the UI
labels before presenting prices externally.

## 28. Future Work

1.  Add an admin workflow for completed visits, negotiations, verified
    sales, lost leads, and disqualified leads.
2.  Collect enough mature real-estate outcomes to train a
    domain-specific model.
3.  Shadow-compare a real-estate model with baseline models before
    production promotion.
4.  Evaluate WER across English, Hindi, and Hinglish, including noisy
    environments.
5.  Expand RAG evaluation, improve ranking, and add knowledge freshness
    checks.
6.  Add project-aware knowledge metadata for multi-project support.
7.  Consider PostgreSQL and row-level locking for larger deployments.
8.  Tighten CORS, add rate limiting, remove development defaults, and
    improve audit logging.
9.  Add tracing, latency metrics, tool success rates, and provider
    monitoring.
10. Build Stage 4 outcome controls in the admin UI and reconcile static
    property labels.
11. Improve provider fallback and monitor API model availability.
12. Add automated data-quality checks before model training.

## 29. Troubleshooting

**Application does not start** - Confirm the virtual environment is
active. - Install dependencies from `requirements.txt`. - Check `.env`
formatting and required settings. - Review the terminal traceback and
port availability.

**LLM responses fail** - Verify `OPENROUTER_API_KEY` and model
identifier. - Check provider quota, rate limits, and connectivity. -
Confirm fallback behaviour for supported intents.

**RAG returns poor results** - Verify `GEMINI_API_KEY`. - Run
ingestion. - Check Qdrant path/server configuration. - Confirm knowledge
files exist and contain the required facts. - Review chunking and
retrieval evaluation.

**Voice interaction fails** - Check browser microphone permission. -
Verify `VOICE_ENABLED` and `GROQ_API_KEY`. - Check audio MIME type and
upload-size restrictions. - Review Groq quota and browser playback
permissions. - Test browser speech synthesis fallback.

**Email is not delivered** - Check `EMAIL_MODE`. - In mock mode, inspect
`logs/emails/`. - In SMTP mode, verify host, port, credentials, sender,
and provider requirements.

**Booking slot is unavailable** - Confirm date is not in the past. -
Check business hours, existing bookings, and approved leave. - Refresh
available slots before retrying.

**Real-estate ML training skips** This is expected when readiness gates
detect insufficient verified outcomes. Run the readiness command and
collect genuine outcomes. Do not bypass the gate.

## 30. Contributing

1.  Create a feature branch.
2.  Preserve boundaries between API routes, agent orchestration,
    business services, repositories, and ML modules.
3.  Add or update tests for changed behaviour.
4.  Run relevant tests and the regression suite.
5.  Update documentation when APIs, environment variables, model
    assumptions, or workflows change.
6.  Never commit secrets, customer data, private datasets, or local
    model artifacts.
7.  Do not promote an ML candidate without documented validation and
    approval.

## 31. License

No license terms are asserted here. Add a `LICENSE` file and update this
section before distributing the project or accepting external
contributions under an open-source license.

------------------------------------------------------------------------

## References

1.  P. Lewis et al., "Retrieval-Augmented Generation for
    Knowledge-Intensive NLP Tasks," *Advances in Neural Information
    Processing Systems*, vol. 33, 2020.
2.  T. Chen and C. Guestrin, "XGBoost: A Scalable Tree Boosting System,"
    in *Proceedings of the 22nd ACM SIGKDD International Conference on
    Knowledge Discovery and Data Mining*, 2016, pp. 785--794.
3.  V. Karpukhin et al., "Dense Passage Retrieval for Open-Domain
    Question Answering," in *Proceedings of EMNLP*, 2020,
    pp. 6769--6781.
4.  LangChain Documentation: https://docs.langchain.com/
5.  Qdrant Documentation: https://qdrant.tech/documentation/
6.  Google Gemini API Documentation:
    https://ai.google.dev/gemini-api/docs
7.  FastAPI Documentation: https://fastapi.tiangolo.com/
8.  SQLite Documentation: https://www.sqlite.org/docs.html

------------------------------------------------------------------------

```{=html}
<p align="center">
```
`<strong>`{=html}Northstar AI --- Intelligent conversations. Grounded
property information. Structured sales operations.`</strong>`{=html}
```{=html}
</p>
```