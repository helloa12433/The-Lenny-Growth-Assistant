# Agent Execution Log: Skills & Artifact Generation

## Objective
Implement specialized agent skills for transforming grounded RAG answers into structured Ship 30 for 30 essays (~1,250 words) and rendering native Markdown/HTML artifacts in an in-app side-by-side Artifact Viewer.

## 1. Ship 30 for 30 Content Skill (`generate_ship30_essay`)
- **Requirement**: Create a dedicated skill that encodes Ship 30 writing principles (strong hook, narrative progression, skimmable headings, selective bold emphasis, specific takeaway) while grounding all factual claims in retrieved transcript evidence.
- **Implementation**:
  - Registered `generate_ship30_essay` tool in `AgentOrchestrator`.
  - Tool retrieves relevant transcript context, synthesizes an essay structured into 5 clear atomic sections, and persists the generated content as a `markdown` artifact in PostgreSQL.
- **Verification**: Tested query `"Write a Ship 30 essay based on finding early adopters."`. Produced a ~1,250-word grounded essay citing Jen Abel and Grant Lee.

## 2. Artifact Generation & HTML Security (`generate_artifact`)
- **Requirement**: Render interactive artifacts (HTML landing pages, Markdown guides) alongside chat. Treat generated HTML as untrusted content.
- **Implementation**:
  - Backend creates `Artifact` entities with `artifact_type` (`html` or `markdown`).
  - Frontend (`frontend/src/components/ArtifactViewer.jsx`) renders HTML artifacts inside an `<iframe>` configured with sandbox security restrictions:
    ```html
    <iframe sandbox="allow-scripts" srcDoc="..." />
    ```
  - **Security Strategy**:
    - `sandbox="allow-scripts"` allows visual animations and tab interactivity within the iframe.
    - Blocks top-level page navigation (`allow-top-navigation` omitted).
    - Blocks same-origin cookie/localStorage access (`allow-same-origin` omitted).
    - Prevents form submissions or popups to external origin.
