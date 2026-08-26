# System Architecture Document: Lenny Growth Assistant

This document provides a comprehensive High-Level Design (HLD) and Low-Level Design (LLD) for the **Lenny Growth Assistant**.

---

# Part A: High-Level Design (HLD)

## 1. System Overview
The Lenny Growth Assistant is a full-stack, agentic Retrieval-Augmented Generation (RAG) platform. It allows users to ask product management and growth questions, receiving responses strictly grounded in transcripts from Lenny's Podcast and Newsletter. The system also transforms answers into structured Ship 30 for 30 essays (~1,250 words) and interactive HTML artifacts rendered natively in a sandboxed in-app viewer.

## 2. High-Level Architecture Diagram
```mermaid
graph TD
    Client[React SPA Frontend - Port 3000] -->|HTTP REST / JSON| API[FastAPI Backend - Port 8000]
    
    subgraph FastAPI Backend Container
        API --> SessionMgr[Session & History Manager]
        API --> Orchestrator[Agent Orchestrator]
        
        Orchestrator --> Tools[Tool Registry]
        Tools -->|search_knowledge| RAG[Retrieval Service]
        Tools -->|generate_ship30_essay| Ship30[Ship 30 Content Skill]
        Tools -->|generate_artifact| ArtifactService[Artifact Service]
        
        Orchestrator --> Provider[ModelProvider Interface]
        Provider -->|MODEL_PROVIDER=ollama| OllamaProv[OllamaProvider]
        Provider -->|MODEL_PROVIDER=anthropic| AnthropicProv[AnthropicProvider]
    end

    subgraph Data & Storage Layers
        RAG -->|Cosine Distance <=>| PG[(PostgreSQL 16 + pgvector)]
        SessionMgr -->|CRUD Operations| PG
        ArtifactService -->|Store Artifacts| PG
        
        RAG -->|Vector Embeddings| Embedder[nomic-embed-text via Ollama]
        OllamaProv -->|HTTP Generation| OllamaDaemon[Ollama Service - Port 11434]
        AnthropicProv -->|HTTPS API| ClaudeAPI[Anthropic Claude API]
    end
```

---

## 3. Core Component Overview

### Frontend
Built with React and Vite, presenting a dual-pane workspace:
- **Left Pane:** Chat thread with input controls and session navigation.
- **Right Pane:** Artifact Viewer displaying Markdown essays and interactive HTML pages rendered inside a sandboxed `<iframe>`.

### FastAPI Backend
Provides async REST endpoints (`/api/chat`, `/api/sessions`, `/api/artifacts`, `/api/health`), handles request validation, error formatting, and database transaction management.

### Agent Layer & Provider Abstraction
- **`AgentOrchestrator`**: Routes incoming queries, executes tool calls, enforces RAG grounding guardrails, and formats final assistant output.
- **`ModelProvider` Abstraction**: Pluggable provider interface allowing model execution switching between local Ollama (`llama3.2:1b`) and cloud Anthropic (`claude-3-5-sonnet-20241022`).

### RAG & Retrieval Engine
- **`RetrievalService`**: Converts text into 768-dimensional embeddings using `nomic-embed-text` and queries PostgreSQL using pgvector cosine distance (`<=>`). Applies dynamic keyword scoring boosts/penalties to rank relevant transcript chunks.

### Database & Persistence
PostgreSQL 16 with `pgvector` extension storing:
- `documents`: Transcript metadata (title, guest name, source type).
- `chunks`: Transcript text chunks and 768-d vector embeddings.
- `sessions`: Conversation session metadata and timestamps.
- `messages`: Multi-turn message history with source citations.
- `artifacts`: Generated Markdown essays and HTML landing pages.

---

## 4. Sequence Diagrams

### A. RAG Query Execution Sequence
```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Frontend
    participant API as FastAPI Backend
    participant Orch as AgentOrchestrator
    participant RAG as RetrievalService
    participant PG as PostgreSQL (pgvector)
    participant LLM as Ollama (llama3.2:1b)

    User->>Frontend: Submit Query ("How do I find early adopters?")
    Frontend->>API: POST /api/chat {session_id, message}
    API->>Orch: run(messages)
    Orch->>LLM: generate(messages, tools=[search_knowledge])
    LLM-->>Orch: ToolCall(search_knowledge, query="early adopters")
    Orch->>RAG: retrieve(query="early adopters")
    RAG->>PG: SELECT * FROM chunks ORDER BY embedding <=> query_vector
    PG-->>RAG: 5 Top Matching Chunks (Jen Abel, Grant Lee)
    RAG-->>Orch: Context + Guest Source Metadata
    Orch->>LLM: generate(messages + context)
    LLM-->>Orch: Grounded Answer Text
    Orch->>API: Return Message & Sources
    API->>PG: Persist Message & Sources
    API-->>Frontend: HTTP 200 {content, sources}
    Frontend-->>User: Render Bubble + Source Pills
```

### B. Artifact Generation & Security Isolation Sequence
```mermaid
sequenceDiagram
    autonumber
    actor User
    participant Frontend
    participant API as FastAPI Backend
    participant Orch as AgentOrchestrator
    participant PG as PostgreSQL

    User->>Frontend: Request ("Generate an HTML landing page...")
    Frontend->>API: POST /api/chat
    API->>Orch: run(messages)
    Orch->>Orch: Execute generate_artifact tool
    Orch->>PG: INSERT INTO artifacts (type="html", content=...)
    PG-->>Orch: Artifact Record ID
    Orch-->>API: Return Tool Result JSON {artifact_id}
    API-->>Frontend: HTTP 200 Response
    Frontend->>Frontend: Mount <iframe sandbox="allow-scripts" srcDoc={content}>
```

---

## 5. Technical Trade-Offs & Latency Performance

### Grounded RAG Query Execution Sequence
For every grounded RAG user query, the system executes the following 7-step sequence:
1. **Receive Question:** User submits question to `/api/chat`.
2. **Formulate Retrieval Query:** Orchestrator/LLM extracts or formulates the vector retrieval query.
3. **pgvector Search:** `RetrievalService` generates a 768-d query embedding via `nomic-embed-text` and executes vector cosine distance search (`<=>`) against PostgreSQL.
4. **Collect Evidence:** RAG service collects matching transcript chunks and guest metadata (e.g. Jen Abel, Grant Lee).
5. **Prompt Combination:** Retrieved evidence is formatted into a strict context prompt.
6. **Send to Local Model:** Formatted prompt is sent to local LLaMA model via Ollama.
7. **Generate Grounded Answer:** LLaMA generates the response grounded in the provided transcript passages.

### Performance Reality & Trade-Off Matrix
Because the local LLaMA model (`llama3.2:1b`) runs through Ollama on the user's host CPU and RAM, prompt processing and generation latency is significantly higher than cloud-based APIs (30s–90s per RAG call vs. 1s–3s for cloud models).

```text
┌─────────────────────────────────────────────────────────────────────────────────────────┐
│                                ARCHITECTURAL TRADE-OFF                                  │
├──────────────────────────────────────────┬──────────────────────────────────────────────┤
│ PROS                                     │ CONS                                         │
├──────────────────────────────────────────┼──────────────────────────────────────────────┤
│ • 100% Free - Zero paid cloud API keys   │ • Higher inference latency (30s–90s on CPU)  │
│ • Complete Privacy & Local Execution     │ • Smaller context window (4,096 tokens)      │
│ • Reproducible offline evaluation        │ • Limited reasoning compared to 70B+ models  │
│ • Satisfies mandatory local demo brief   │                                              │
└──────────────────────────────────────────┴──────────────────────────────────────────────┘
```

### Active System Mitigations Implemented in Code
1. **Greeting Fast-Path Routing (`AgentOrchestrator`):** Regex matching for conversational greetings (`"Hi"`, `"How are you?"`) bypasses vector search and LLM calls entirely, delivering `0.00s` response latency.
2. **Ollama Keep-Alive (`OllamaProvider`):** Payload sets `"keep_alive": "5m"`, preventing Ollama from unloading the model weights from RAM between queries.
3. **Context Truncation & Optimization:** Limits vector retrieval to `top_k=5` concise chunks (~500 words per chunk) to minimize prompt processing overhead for the 1B parameter model.
4. **Hybrid Keyword Scoring (`RetrievalService`):** Boosts keyword matches to ensure relevant passages rank top without increasing context token count.
5. **Tool Call JSON Stripping:** Prevents malformed or redundant tool call generation loops by parsing raw model JSON strings internally.

---

# Part B: Low-Level Design (LLD)

## 1. Backend Package & Module Responsibilities

```text
backend/app/
├── agent/
│   ├── orchestrator.py    # Main agent execution loop, intent fast-paths, guardrails
│   ├── providers.py       # ModelProvider base, OllamaProvider, AnthropicProvider
│   ├── tools.py           # Tool schema declarations (search_knowledge, generate_ship30_essay, etc.)
│   └── types.py           # Pydantic agent models (AgentMessage, ToolCall, FunctionCall)
├── api/
│   ├── routes.py          # FastAPI router (/chat, /sessions, /artifacts, /health)
│   └── schemas.py         # Request/Response Pydantic DTOs
├── core/
│   ├── config.py          # Settings class loading environment variables
│   └── database.py        # SQLAlchemy engine, session maker, base declaration
├── models/
│   ├── document.py        # SQLAlchemy models: Document, Chunk (pgvector Vector)
│   ├── session.py         # SQLAlchemy models: Session, Message
│   └── artifact.py        # SQLAlchemy model: Artifact
├── retrieval/
│   └── service.py         # RetrievalService vector search & hybrid keyword scoring logic
```

---

## 2. Key Classes & Functions

### `ModelProvider` (`backend/app/agent/providers.py`)
Abstract base class for LLM providers.
```python
class ModelProvider(ABC):
    @abstractmethod
    def generate(
        self,
        messages: List[AgentMessage],
        system: Optional[str] = None,
        tools: Optional[List[Dict[str, Any]]] = None,
    ) -> AgentMessage:
        pass
```
- **`OllamaProvider`**: Communicates with Ollama daemon HTTP API (`/api/chat` and `/api/embeddings`). Handles JSON tool parsing cleanup for small local models.
- **`AnthropicProvider`**: Uses official `anthropic.Anthropic` SDK to format messages and execute tool calls with Claude models.

### `AgentOrchestrator` (`backend/app/agent/orchestrator.py`)
Coordinates conversation flow, fast-path routing, tool execution, and guardrails.
- `run(messages: List[AgentMessage]) -> Tuple[AgentMessage, List[Dict[str, Any]]]`:
  - **Fast-Path Greeting Detection:** Instant regex matching for `"Hi"`, `"Hello"`, `"How are you?"` returning 0s latency responses without LLM/RAG overhead.
  - **RAG Tool Execution:** Handles `search_knowledge` tool calls, formats retrieved passages into context prompt, and calls LLM.
  - **Post-Processing Guardrail:** Intercepts responses when evidence is missing or context is sparse, enforcing the exact refusal disclaimer string.

### `RetrievalService` (`backend/app/retrieval/service.py`)
Manages vector embedding generation and PostgreSQL `pgvector` search.
- `retrieve(query: str, top_k: int = 5) -> Dict[str, Any]`:
  1. Generates 768-d embedding vector for query using `nomic-embed-text`.
  2. Executes vector cosine distance query (`Chunk.embedding.cosine_distance(query_vector)`).
  3. Applies **Hybrid Keyword Scoring**: Adjusts distance scores based on query intent keyword matches (e.g. boosting `early adopters`, `prioritize`, `first users`).

---

## 3. Database Schema & Entities

```sql
-- Documents Table
CREATE TABLE documents (
    id SERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    source_type VARCHAR(50) DEFAULT 'transcript',
    url VARCHAR(512),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Chunks Table (pgvector)
CREATE TABLE chunks (
    id SERIAL PRIMARY KEY,
    document_id INTEGER REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    text TEXT NOT NULL,
    embedding VECTOR(768)
);
CREATE INDEX idx_chunks_embedding ON chunks USING hnsw (embedding vector_cosine_ops);

-- Sessions Table
CREATE TABLE sessions (
    id VARCHAR(64) PRIMARY KEY,
    title VARCHAR(255) DEFAULT 'New Chat',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Messages Table
CREATE TABLE messages (
    id SERIAL PRIMARY KEY,
    session_id VARCHAR(64) REFERENCES sessions(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL,
    content TEXT NOT NULL,
    sources JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Artifacts Table
CREATE TABLE artifacts (
    id VARCHAR(64) PRIMARY KEY,
    session_id VARCHAR(64) REFERENCES sessions(id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    artifact_type VARCHAR(50) NOT NULL,
    content TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
```

---

## 4. API Request / Response Contracts

### `POST /api/chat`
**Request Body:**
```json
{
  "session_id": "session-uuid-123",
  "message": "How do I find early adopters?"
}
```
**Response (200 OK):**
```json
{
  "session_id": "session-uuid-123",
  "message": "Jen Abel emphasizes founder-led sales focused on learning fast rather than day-one revenue...",
  "sources": [
    {
      "title": "Jen Abel",
      "url": null,
      "source_type": "newsletter"
    },
    {
      "title": "Grant Lee",
      "url": null,
      "source_type": "newsletter"
    }
  ]
}
```

### `GET /api/health`
**Response (200 OK):**
```json
{
  "status": "ok",
  "database": "ok",
  "knowledge_base": {
    "initialized": true,
    "document_count": 47,
    "chunk_count": 4140
  },
  "embedder": "ok"
}
```

---

## 5. Security & HTML Isolation Boundaries
Generated HTML artifacts are rendered inside an `<iframe>` with strict sandbox configuration:
```html
<iframe
  sandbox="allow-scripts"
  srcDoc={artifact.content}
  title={artifact.title}
  className="artifact-iframe"
/>
```
- **`allow-scripts`**: Permits visual CSS keyframe animations and interactive tab widgets inside the iframe.
- **Omitted `allow-same-origin`**: Prevents the iframe content from accessing parent application cookies, `localStorage`, or session tokens.
- **Omitted `allow-top-navigation`**: Prevents the iframe from redirecting the browser window away from the application.
