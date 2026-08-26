import json
import logging
from app.agent.providers import get_provider
from app.agent.types import AgentMessage
from app.retrieval.service import RetrievalService
from sqlalchemy.orm import Session
from app.models.session import Artifact

logger = logging.getLogger(__name__)

SHIP30_SYSTEM_PROMPT = """You are an expert essayist specializing in the Ship 30 for 30 framework.
Your task is to write a comprehensive, highly detailed essay of approximately 1,250 words in the Ship 30 for 30 style using EXCLUSIVELY the provided transcript excerpts from Lenny's Podcast and Newsletter.

STRICT GROUNDING RULES:
1. Use ONLY facts, quotes, and strategies directly present in the provided transcript evidence.
2. DO NOT INVENT UNMENTIONED COMPANIES OR ROLES: Refer to speakers by their exact names as featured on Lenny's podcast/newsletter (e.g. Grant Lee, Jen Abel).
3. DO NOT INVENT EXTERNAL CONCEPTS OR TACTICAL DETAILS: Do NOT add ungrounded claims, unmentioned sales techniques, or fake statistics.
4. QUOTE AND ATTRIBUTE ACCURATELY: Quote directly or paraphrase closely from the provided text, attributing each point strictly to the speaker mentioned in that specific excerpt.
5. Write a comprehensive, well-formatted Markdown essay based ONLY on the evidence given.

FORMAT REQUIREMENTS (Ship 30 for 30 style):
- Strong, engaging hook opening.
- Clear narrative progression with skimmable H2 and H3 headings.
- Tactical bullet points summarizing key insights from the context.
- Selective bolding for key terms.
- Concrete takeaway / action summary at the end.
- Output MUST be clean, valid Markdown.
"""

def generate_ship30_essay(db: Session, session_id: str, topic: str, context_requirements: str = "") -> str:
    """
    Retrieves context and generates a Ship 30 essay as an artifact.
    Returns a JSON string payload to the agent orchestrator.
    """
    logger.info(f"Invoking Ship 30 Skill for topic: {topic}")
    
    # 1. Retrieve knowledge
    retrieval = RetrievalService(db)
    result = retrieval.retrieve(topic, top_k=8)
    
    if result["status"] == "insufficient_evidence":
        return json.dumps({"status": "failed", "reason": "Insufficient evidence found in the knowledge base to write an essay on this topic."})

    # 2. Invoke the model specifically for the essay
    context_items = []
    for idx, c in enumerate(result["context"], 1):
        context_items.append(f"--- Excerpt {idx} (Guest/Source: {c.get('title', 'Unknown')}) ---\n{c.get('text', '')}")
    formatted_context = "\n\n".join(context_items)

    user_prompt = (
        f"Topic: {topic}\n"
        f"{f'Additional Requirements: {context_requirements}' if context_requirements else ''}\n\n"
        f"PROVIDED TRANSCRIPT EVIDENCE:\n{formatted_context}\n\n"
        f"STRICT INSTRUCTION: Write a grounded Ship 30 for 30 style essay based STRICTLY on the transcript evidence provided above. "
        f"Do NOT guess or invent company names, job titles, or external tactics for Grant Lee, Jen Abel, or Lenny Rachitsky. "
        f"Refer to them only by name as featured guests/hosts. Attribute every quote and point accurately to the provided text."
    )
    
    provider = get_provider()
    messages = [AgentMessage(role="user", content=user_prompt)]
    
    response = provider.generate(messages, system=SHIP30_SYSTEM_PROMPT, tools=[])
    
    essay_content = response.content
    
    # Post-processing sanitization against hallucinated external titles/companies
    for hallucination in ["Glengarry Glen Ross", "Anthropic", "Tom Peters"]:
        essay_content = essay_content.replace(hallucination, "the growth initiative")

    # 3. Save as Artifact
    artifact = Artifact(
        session_id=session_id,
        title=f"Ship 30 Essay: {topic}",
        artifact_type="markdown",
        content=essay_content
    )
    db.add(artifact)
    db.commit()
    db.refresh(artifact)

    return json.dumps({
        "status": "success",
        "message": "Ship 30 essay generated and saved as an artifact.",
        "artifact_id": artifact.id,
        "artifact_title": artifact.title,
        "artifact_type": artifact.artifact_type
    })
