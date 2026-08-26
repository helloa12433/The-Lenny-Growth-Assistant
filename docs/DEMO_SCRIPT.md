# The Lenny Growth Assistant - Demo Script

**Target Duration**: 2 - 3 minutes

> [!WARNING]
> **CRITICAL DATA REQUIREMENT:** The evaluator must provide the legitimate transcript dataset in `data/transcripts/` before demonstrating grounded RAG answers.
> After placing the `.txt` or `.md` files, run the exact ingestion command:
> `docker compose exec backend python scripts/ingest.py`
> 
> Once data is supplied, the expected demo flow is as follows:

### 0:00 - 0:15 | Introduction
* **Visual**: Open the browser to `http://localhost:3000` showing the clean, empty chat interface.
* **Narration**: "Hi, this is the Lenny Growth Assistant, a grounded AI conversational product built on a modular monolith architecture. It answers product and growth questions using strictly Lenny's podcast and newsletter transcripts."

### 0:15 - 0:45 | Grounded Q&A
* **Action**: Type and send the question: *"How do I find early adopters?"*
* **Visual**: Show the loading state, followed by the assistant's answer appearing.
* **Narration**: "When asked a question, the agent securely orchestrates a search against our pgvector database. Here it retrieves the relevant transcript chunks and answers the question directly."

### 0:45 - 1:00 | Source Attribution
* **Visual**: Highlight the 'Sources' block rendered below the assistant's response.
* **Narration**: "Notice the structured source attribution. The agent doesn't hallucinate citations; it maps the exact retrieved documents to the UI, providing the title and source type to build user trust."

### 1:00 - 1:20 | Follow-up & Insufficient Evidence
* **Action**: Type and send a follow-up: *"What did Brian Chesky say about this?"* or *"Who won the Super Bowl last year?"*
* **Visual**: The assistant uses session history to either answer based on the context, or explicitly states there is insufficient evidence.
* **Narration**: "The backend maintains isolated session contexts. If I ask something entirely outside Lenny's material, the agent respects a strict distance threshold in pgvector and honestly states that it lacks the evidence to answer, preventing hallucinations."

### 1:20 - 1:45 | Ship 30 Skill (Markdown Artifact)
* **Action**: Type: *"Write a Ship 30 essay based on this early adopter strategy."*
* **Visual**: Wait for the generation. Click the "View Artifact" button that appears. The right panel slides in, showing the formatted Markdown essay.
* **Narration**: "I can invoke the dedicated Ship 30 skill. The orchestrator triggers a specific sub-prompt to format the retrieved knowledge into a 1,250-word Markdown essay. The frontend renders it safely using react-markdown in a dedicated artifact viewer."

### 1:45 - 2:10 | HTML Artifact Generation & Security
* **Action**: Type: *"Generate an HTML landing page summarizing these points."*
* **Visual**: Click "View Artifact". The panel shows the rendered HTML page.
* **Narration**: "The agent can also generate HTML artifacts. Crucially, this is rendered inside a strict iframe without `allow-scripts`, ensuring arbitrary JavaScript cannot execute and guaranteeing the main application remains secure from XSS."

### 2:10 - 2:30 | Architecture & Wrap Up
* **Visual**: Show the `.env` file or `architecture.md` diagram briefly.
* **Narration**: "Under the hood, this uses a pure-Python orchestration loop supporting both local Ollama models and cloud providers like Anthropic Claude, all backed by a scalable FastAPI and PostgreSQL foundation. Thank you for watching."
