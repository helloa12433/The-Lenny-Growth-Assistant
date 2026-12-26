# Lenny Growth Assistant

An AI-powered conversational web application that turns Lenny's Podcast and Newsletter transcripts into grounded answers, Ship 30 for 30 essays (~1,250 words), and interactive visual HTML artifacts. Built with a FastAPI backend, PostgreSQL with `pgvector`, a React frontend, and a flexible agent architecture supporting both local Ollama and cloud LLM providers.

Architecture of Lenny Growth Assistant

<img width="1024" height="1024" alt="image" src="https://github.com/user-attachments/assets/f47c7a64-a707-4440-973f-56c011b14566" />

Live Project working video: https://youtu.be/jjMiBdyibs0?si=IVSef8db0Mr24qZr

---

## 1. Project Overview
The **Lenny Growth Assistant** is an agentic RAG solution designed to provide product managers, growth leaders, and startup founders with evidence-backed insights derived from the transcript knowledge base of Lenny's Podcast. Rather than relying on generic LLM pretraining, every substantive answer is grounded in retrieved transcript passages, with explicit guest source attribution.

---

## 2. Problem Being Solved
Product teams and founders often need tactical advice on early user acquisition, product prioritization, and product-market fit. Generic AI tools provide ungrounded, hallucinated startup advice. The Lenny Growth Assistant solves this by providing:
- **Strict Grounding:** Answers derived solely from transcript evidence.
- **Source Attribution:** Guest names and document titles cited directly in responses.
- **Reusable Artifacts:** Automated conversion of insights into Ship 30 for 30 essays and rendered HTML landing pages.
- **Privacy & Local Execution:** 100% offline local demo capability using Ollama and PostgreSQL `pgvector`.

---

## 3. Architecture Overview
- **Frontend:** React + Vite single-page application with split-pane layout for chat history and in-app Artifact Viewer.
- **Backend:** FastAPI (Python 3.11) managing REST endpoints, session state, agent orchestration, and tool execution.
- **Agent Orchestrator:** `AgentOrchestrator` managing intent detection, RAG retrieval tool calls, Ship 30 essay synthesis, and artifact entity creation.
- **Provider Abstraction:** `ModelProvider` interface supporting local `OllamaProvider` (`llama3.2:1b`) and cloud `AnthropicProvider` (`claude-3-5-sonnet-20241022`).
- **Database & Vector Store:** PostgreSQL with `pgvector` for document metadata, vector embeddings (`nomic-embed-text`, 768 dimensions), session history, and artifacts.

---

## 4. Repository Structure
```text
/
├── backend/
│   ├── app/
│   │   ├── agent/           # Orchestrator, providers (Ollama/Anthropic), tools, types
│   │   ├── api/             # FastAPI routes (chat, sessions, artifacts, health) & schemas
│   │   ├── core/            # Database connection, settings, configuration
│   │   ├── models/          # SQLAlchemy DB models (Document, Chunk, Session, Message, Artifact)
│   │   ├── retrieval/       # Service layer for pgvector search & hybrid keyword scoring
│   │   └── services/        # Auxiliary background services
│   ├── scripts/
│   │   └── ingest.py        # Pipeline for chunking and embedding transcript Markdown files
│   ├── tests/               # Pytest suite (agent, retrieval, artifacts, health, sessions)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/      # ChatBox, ArtifactViewer, MessageItem, Sidebar
│   │   ├── api.js           # REST API client
│   │   └── App.jsx          # Main application layout
│   ├── Dockerfile
│   └── package.json
├── data/
│   └── transcripts/         # Original podcast & newsletter Markdown transcripts
├── agent_transcripts/       # Engineering execution logs & failure recovery notes
├── docs/
│   ├── PRD.md               # Product Requirements Document & Brief
│   ├── design.md            # UI/UX design principles and layout specification
│   └── architecture.md      # High Level & Low Level Architecture (with Mermaid diagrams)
├── .env.example             # Safe environment template
├── docker-compose.yml       # One-command orchestration
└── README.md
```

---

## 5. Prerequisites
- **Docker & Docker Compose** (v2.20+)
- **Ollama** installed locally on the host machine (if running local model)
- **Node.js** (v18+) & **Python** (3.11+) (only if running without Docker)

---

## 6. Docker Setup
To build and start the application stack using Docker Compose:
```bash
docker compose up --build -d
```
This launches:
- `backend`: FastAPI API server on port `8000`
- `frontend`: React SPA web app on port `3000`
- `db`: PostgreSQL 16 database with `pgvector` on port `5432`

---

## 7. Local Ollama Setup
1. Download and install Ollama from [ollama.com](https://ollama.com).
2. Pull the required models:
   ```bash
   ollama pull llama3.2:1b
   ollama pull nomic-embed-text
   ```
3. Ensure Ollama is running and accessible on host port `11434`.

---

## 8. Required Ollama Models
- **LLM Generation Model:** `llama3.2:1b` (Lightweight 1B parameter model optimized for CPU inference)
- **Embedding Model:** `nomic-embed-text` (768-dimensional text embeddings)

---

## 9. PostgreSQL & pgvector Setup
The PostgreSQL container automatically enables the `vector` extension upon startup:
```sql
CREATE EXTENSION IF NOT EXISTS vector;
```
Database tables (`documents`, `chunks`, `sessions`, `messages`, `artifacts`) are automatically created by SQLAlchemy on backend startup.

---

## 10. Environment Variables
Configurations are loaded via `.env` (derived from `.env.example`):

| Variable | Default Value | Description |
|---|---|---|
| `POSTGRES_USER` | `postgres` | Database username |
| `POSTGRES_PASSWORD` | `postgres` | Database password |
| `POSTGRES_DB` | `lenny_assistant` | Database name |
| `POSTGRES_HOST` | `db` | Database host (container service name) |
| `POSTGRES_PORT` | `5432` | Database port |
| `MODEL_PROVIDER` | `ollama` | Provider toggle (`ollama` or `anthropic`) |
| `OLLAMA_BASE_URL` | `http://host.docker.internal:11434` | Ollama API endpoint |
| `OLLAMA_MODEL` | `llama3.2:1b` | Local generation model |
| `EMBEDDING_MODEL` | `nomic-embed-text` | Local embedding model |
| `ANTHROPIC_API_KEY` | `""` | Optional cloud API key (blank for local demo) |

---

## 11. `.env.example` Explanation
The `.env.example` file contains safe defaults configured for immediate local evaluation without requiring any paid third-party API keys or external secrets.

---

## 12. How to Start the Application
1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Start the Docker containers:
   ```bash
   docker compose up -d
   ```
3. Ingest transcript knowledge base (if not already populated):
   ```bash
   docker compose exec backend python scripts/ingest.py
   ```

---

## 13. Service URLs & Endpoints
- **Frontend App:** `http://localhost:3000`
- **Backend API:** `http://localhost:8000`
- **API Health Check:** `http://localhost:8000/api/health`
- **Swagger Docs:** `http://localhost:8000/docs`

---

## 14. Knowledge-Base Ingestion Process
The ingestion pipeline (`backend/scripts/ingest.py`):
1. **Reads Markdown Transcripts:** Parses files under `data/transcripts/`.
2. **Document Extraction:** Extracts episode title, guest name, and metadata.
3. **Chunking Strategy:** Splits text into semantic chunks of ~500 words with 50-word overlap.
4. **Vector Embedding:** Generates 768-dimensional embeddings via `nomic-embed-text`.
5. **Database Indexing:** Inserts documents and chunks into PostgreSQL with pgvector `HNSW` vector index for cosine distance searching (`<=>`).

---

## 15. RAG & Retrieval Explanation
When a user submits a query:
1. `RetrievalService` converts query into a 768-d vector embedding using `nomic-embed-text`.
2. Searches `chunks` table using pgvector cosine distance (`<=>`).
3. Applies **Hybrid Keyword Scoring**: Boosts relevant chunks matching specific intent keywords (e.g. `early adopters`, `prioritize`) and penalizes off-topic career/maker terms.
4. Returns top matching chunks (`top_k=5`) with guest metadata.

---

## 16. Source Attribution & Citation Behavior
- Every response generated from retrieved context includes explicit guest source metadata.
- Sources are structured as clickable pills in the UI displaying guest title and document type.
- Example: `[Jen Abel (newsletter)]`, `[Grant Lee (newsletter)]`.

---

## 17. Agent Architecture & Tool Execution
The `AgentOrchestrator` implements an autonomous loop:
- **Intent Classifier / Fast-Path:** Instant greetings (`"Hi"`, `"How are you?"`) bypass RAG and execute in `0.00s`.
- **RAG Tool (`search_knowledge`)**: Triggered for product management and growth questions.
- **Ship 30 Skill (`generate_ship30_essay`)**: Synthesizes a 1,250-word structured markdown essay.
- **Artifact Generator (`generate_artifact`)**: Formats and saves HTML/Markdown artifacts.

---

## 18. LLM Provider Configuration
The application supports dual provider routing defined in `backend/app/agent/providers.py`:
- `OllamaProvider`: Default local provider communicating with local Ollama daemon.
- `AnthropicProvider`: Cloud provider utilizing official `anthropic` Python SDK (`claude-3-5-sonnet-20241022`).

---

## 19. Local Ollama vs Cloud Provider Setup
- **Local Ollama (Default):** Set `MODEL_PROVIDER=ollama`. Zero API keys required.
- **Cloud Anthropic:** Set `MODEL_PROVIDER=anthropic` and provide `ANTHROPIC_API_KEY=sk-ant-...`.

---

## 20. Provider Fallback & Error Behavior
- If Ollama daemon is unreachable, backend catches network exceptions gracefully and returns structured HTTP 503 error JSON.
- If retrieval context is empty or unrelated, assistant returns the exact refusal string:
  > *"I don't have enough relevant information in the Lenny transcript knowledge base to answer that reliably."*

---

## 21. Session & Multi-Turn Persistence
- Conversations are assigned a unique UUID `session_id`.
- Messages and user metadata are stored in PostgreSQL (`sessions` and `messages` tables).
- Context window retains prior conversation history across user turns.

---

## 22. Ship 30 for 30 Skill
- Triggered by requests such as `"Write a Ship 30 essay based on..."`.
- Generates a ~1,250-word article structured into:
  1. Strong Hook & Headline
  2. The Core Problem
  3. Actionable Framework (grounded in Lenny transcripts)
  4. Tactical Execution Steps
  5. Specific Takeaway
- Saved directly to the database as a `markdown` artifact and opened in the Artifact Viewer.

---

## 23. In-App Artifact Viewer
The frontend features a side-by-side layout:
- Left Pane: Interactive Chat interface.
- Right Pane: Artifact Viewer displaying active Markdown essays or HTML landing pages with tab navigation.

---

## 24. HTML Security & Isolation Strategy
Generated HTML artifacts are treated as untrusted third-party content.
- **Isolation:** Rendered inside an `<iframe>` with strict HTML `sandbox` attributes:
  ```html
  <iframe sandbox="allow-scripts" srcDoc={artifact.content} />
  ```
- **Permitted:** `allow-scripts` enables CSS keyframe animations and interactive UI widgets within the frame.
- **Blocked:**
  - `allow-same-origin` is omitted, isolating the frame from parent cookies and `localStorage`.
  - `allow-top-navigation` is omitted, preventing the iframe from redirecting the parent app window.
  - `allow-forms` and popups are blocked.

---

## 25. Testing Commands
Run automated Pytest suite inside backend container:
```bash
docker compose exec backend sh -c "PYTHONPATH=. pytest tests/"
```
Test backend health:
```bash
curl.exe -s http://localhost:8000/api/health
```

---

## 26. Short Manual UI Test Plan
1. Open `http://localhost:3000` in browser.
2. Type `"Hi"` -> Expect immediate instant greeting (`< 1s`).
3. Type `"How do I find early adopters?"` -> Expect grounded answer citing Jen Abel and Grant Lee.
4. Type `"Who won the Super Bowl last year?"` -> Expect refusal disclaimer string without hallucinations.
5. Type `"Write a Ship 30 essay based on finding early adopters."` -> Expect essay artifact to open in right-hand Artifact Viewer pane.
6. Type `"Generate an HTML landing page summarizing these points."` -> Expect interactive HTML page rendered safely in sandbox iframe.

---

## 27. Troubleshooting
- **Ollama Connection Refused:** Verify Ollama is running (`ollama serve`) and `OLLAMA_BASE_URL` uses `host.docker.internal:11434`.
- **Database Connection Error:** Ensure PostgreSQL container is running (`docker compose ps`).
- **Slow Generation:** CPU inference with `llama3.2:1b` takes 30s-90s per response. Keep context chunks concise.

---

## 28. Known Trade-offs & Local Model Latency
- **CPU Inference Latency:** Running local LLM inference on CPU introduces a latency of 30–90 seconds per generation call. Fast-paths are implemented for greetings to provide instant UX feedback.
- **1B Parameter Model Reasoning:** `llama3.2:1b` requires strict system prompts and hybrid keyword retrieval scoring to avoid hallucinating pretrained knowledge.

---

## 29. How Another Engineer Can Extend the System
- **Adding New Tools:** Define tool schema in `backend/app/agent/tools.py` and register handler in `AgentOrchestrator.run()`.
- **Adding Cloud Providers:** Implement `ModelProvider` subclass in `backend/app/agent/providers.py` (e.g., `OpenAIProvider`).
- **New Data Sources:** Drop new `.md` transcript files into `data/transcripts/` and re-run `python backend/scripts/ingest.py`.
