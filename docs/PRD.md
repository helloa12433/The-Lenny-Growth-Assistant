# Product Requirements Document (PRD): Lenny Growth Assistant

## 1. User & Problem Discovery Brief

### Primary User
Product Managers, Growth Leads, and Early-Stage Startup Founders who require actionable, tactical advice on product management, customer acquisition, and growth frameworks.

### Job To Be Done (JTBD)
When making strategic product or growth decisions (e.g. acquiring first customers, prioritizing feature backlogs), users need reliable insights from proven industry experts without spending hours reading hundreds of transcript pages.

### Core Pain Point Solved
Generic AI chatbots provide superficial, ungrounded startup advice that often hallucinates tactics or quotes. The **Lenny Growth Assistant** provides grounded, evidence-backed answers directly derived from Lenny's Podcast and Newsletter transcript repository, complete with source citations, Ship 30 essays, and interactive HTML artifacts.

---

## 2. Measurable Success Metrics

### Product & Operational Metrics
1. **Grounding Accuracy (0% Hallucinated Claims):** 100% of substantive product management claims in generated responses must be explicitly supported by retrieved transcript passages.
2. **Refusal Precision:** 100% refusal rate for out-of-domain queries (e.g., sports, general trivia) returning the standardized insufficient-evidence disclaimer.
3. **Greeting Latency:** `< 1.0 second` response time for simple conversational greetings (e.g., `"Hi"`, `"How are you?"`).
4. **Local Evaluation Readiness:** 100% functionality on local Ollama stack without requiring paid cloud API keys.

---

## 3. Key Assumptions
- **Dataset Availability:** The application ingests Markdown transcripts from Lenny's Podcast & Newsletter corpus (47 documents, ~4,140 chunks).
- **Hardware Profile:** Evaluation environment supports local CPU execution with Ollama running `llama3.2:1b` and `nomic-embed-text`.
- **User Intent:** Users ask questions related to early customer acquisition, product prioritization, metrics, and growth frameworks.

---

## 4. Scope Choices

### In-Scope (Included)
- Full RAG search pipeline using PostgreSQL and `pgvector`.
- Dynamic keyword-boosted hybrid retrieval scoring.
- Dual provider configuration (`OllamaProvider` local default and `AnthropicProvider` cloud option).
- Multi-turn session persistence stored in PostgreSQL.
- Specialized Ship 30 for 30 essay generation skill (~1,250 words).
- Side-by-side in-app Artifact Viewer rendering Markdown and HTML inside a secure iframe sandbox.
- Automated Pytest test suite covering health, session, agent, artifact, and retrieval components.

### Out-of-Scope (Intentionally Excluded)
- User authentication & multi-tenant password management (simplified to session-based tracking for local evaluation).
- Real-time audio transcript streaming.
- Third-party web search integration (preserves domain grounding boundary).

---

## 5. Risks & Trade-Offs

| Risk / Trade-Off | Impact | Mitigation Strategy Implemented |
|---|---|---|
| **Local CPU Latency** | Inference with `llama3.2:1b` on CPU takes 30s-90s. | Implemented instant regex fast-path for greetings (0s latency); set `"keep_alive": "5m"` in Ollama payload. |
| **Model Hallucination** | Small 1B LLM may try to invent startup advice. | Strict orchestrator system prompt; post-processing guardrail enforcing exact refusal disclaimer when evidence is absent. |
| **Unsafe HTML Artifacts** | Rendered HTML could execute malicious scripts or steal storage. | Rendered inside `<iframe sandbox="allow-scripts">` omitting `allow-same-origin` and `allow-top-navigation`. |
| **Cross-Intent Contamination** | Prioritization queries matching general startup terms. | Implemented keyword scoring boosts/penalties in `RetrievalService`. |

---

## 6. Primary User Flows

### Flow A: Grounded Q&A
1. User submits product question (e.g. `"How do I find early adopters?"`).
2. Backend generates query embedding via `nomic-embed-text` and executes pgvector search.
3. Relevant passages from **Jen Abel** and **Grant Lee** are retrieved.
4. Assistant generates a grounded response with source citation pills.

### Flow B: Ship 30 Content Skill
1. User requests `"Write a Ship 30 essay based on finding early adopters."`.
2. Orchestrator executes `generate_ship30_essay` tool.
3. Synthesizes a structured ~1,250-word markdown essay.
4. Saves essay entity to PostgreSQL database.
5. Frontend automatically opens the essay in the right-hand Artifact Viewer.

### Flow C: HTML Landing Page Artifact
1. User requests `"Generate an HTML landing page summarizing these points."`.
2. Orchestrator executes `generate_artifact` tool formatted as `html`.
3. Frontend renders HTML natively inside the sandboxed iframe.

---

## 7. Acceptance Criteria

1. **API Contracts:** FastAPI `/api/chat`, `/api/sessions`, `/api/artifacts`, and `/api/health` return structured JSON contracts.
2. **Grounding:** Every claim cites a verified transcript source.
3. **Refusal:** Out-of-domain questions return `"I don't have enough relevant information in the Lenny transcript knowledge base to answer that reliably."`.
4. **Tool Isolation:** Tool execution is handled internally; raw function JSON is never leaked to the user interface.
5. **Docker Startup:** One-command startup via `docker compose up --build -d`.

---

## 8. Implementation Plan & Milestones

- **Phase 1:** PostgreSQL schema design, pgvector setup, and Markdown transcript ingestion pipeline.
- **Phase 2:** FastAPI backend, `RetrievalService` hybrid scoring, and session persistence.
- **Phase 3:** `ModelProvider` abstraction (`OllamaProvider` & `AnthropicProvider`) and `AgentOrchestrator`.
- **Phase 4:** Ship 30 content skill, HTML Artifact Viewer, iframe sandbox security, and React SPA frontend.
- **Phase 5:** Comprehensive 9-flow verification, Pytest integration, and evaluator documentation.

---

## 9. Key Product Decisions
- **Local-First Architecture:** Selected Ollama + PostgreSQL `pgvector` as default runtime to ensure the evaluator can run the submission locally without cloud API keys.
- **Side-by-Side Artifact UI:** Adopted a dual-pane UI pattern (Chat + Artifact Viewer) similar to Claude Artifacts to keep user context visible during reading.
