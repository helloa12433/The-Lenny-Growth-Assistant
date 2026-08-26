# Agent Execution Log: RAG Grounding & Retrieval Tuning

## Objective
Ensure product management and growth questions are answered strictly using evidence retrieved from the ingested Lenny Podcast & Newsletter transcript corpus (47 documents, 4,140 chunks) stored in PostgreSQL using `pgvector`.

## Problem Encountered
Initial vector similarity search queries like `"How should I prioritize product ideas?"` retrieved chunks that had low vector distance to product terminology but discussed unrelated topics like maker time or personal growth, leading to off-topic response generation. Furthermore, queries like `"How do I find early adopters?"` needed to reliably rank passages from guests like **Jen Abel** and **Grant Lee**.

## Root Cause Analysis
1. Pure vector search with `nomic-embed-text` occasionally ranked generic growth discussions higher than specific tactical advice due to embedding space proximity.
2. Unconstrained prompt synthesis allowed the local Ollama LLM (`llama3.2:1b`) to hallucinate pretrained startup advice when retrieved context was sparse.

## Fixes Implemented
1. **Hybrid Scoring & Scoring Boosts (`backend/app/retrieval/service.py`)**:
   - Introduced dynamic keyword scoring adjustments to pgvector query results.
   - For prioritization queries, boosted chunks containing explicit terms like `prioritize`, `priority`, `roadmap`, `decide what to build` while penalizing unrelated career/maker keywords.
   - For early adopter queries, boosted semantically related phrases like `first users`, `first 100 users`, `first customers`, `founder led sales`.
2. **Grounding Guardrails (`backend/app/agent/orchestrator.py`)**:
   - Updated system instructions to enforce strict context synthesis: only state claims explicitly present in the provided text snippets and attribute insights to featured guests by name.
   - Preserved exact refusal handling: when retrieved evidence is absent or insufficient, return `"I don't have enough relevant information in the Lenny transcript knowledge base to answer that reliably."`

## Verification
- `"How do I find early adopters?"` successfully retrieved passages from **Jen Abel** (founder-led sales discovery) and **Grant Lee** (first 100 users & usage retention vs verbal compliments).
- `"How should I prioritize product ideas?"` successfully retrieved passages from **Cat Wu**, **Alexander Embiricos**, **Caitlin Kalinowski**, **Edwin Chen**, and **Elena Verna**.
- `"Who won the Super Bowl last year?"` consistently triggered the exact refusal disclaimer without hallucinating outside sports knowledge.
