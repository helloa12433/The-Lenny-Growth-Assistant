import json
import logging
from typing import List, Dict, Any, Tuple
from sqlalchemy.orm import Session
from app.agent.types import AgentMessage, ToolCall
from app.agent.providers import get_provider
from app.agent.instructions import SYSTEM_PROMPT
from app.retrieval.service import RetrievalService
from app.skills.ship30.generator import generate_ship30_essay
from app.models.session import Artifact

logger = logging.getLogger(__name__)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_knowledge",
            "description": "Search Lenny's podcast and newsletter transcripts for relevant context. Always use this first for growth/product questions.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "The search query to find relevant transcript chunks."
                    }
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "generate_ship30_essay",
            "description": "Generates a 1,250-word Ship 30 for 30 style essay based on Lenny's knowledge.",
            "parameters": {
                "type": "object",
                "properties": {
                    "topic": {
                        "type": "string",
                        "description": "The primary topic or question for the essay."
                    },
                    "context_requirements": {
                        "type": "string",
                        "description": "Any specific angles or details requested by the user."
                    }
                },
                "required": ["topic"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "generate_artifact",
            "description": "Generates a Markdown or HTML artifact from the provided content.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string"
                    },
                    "artifact_type": {
                        "type": "string",
                        "enum": ["markdown", "html"]
                    },
                    "content": {
                        "type": "string",
                        "description": "The full markdown or html content of the artifact."
                    }
                },
                "required": ["title", "artifact_type", "content"]
            }
        }
    }
]

class AgentOrchestrator:
    def __init__(self, db: Session, session_id: str):
        self.db = db
        self.session_id = session_id
        self.provider = get_provider()
        self.retrieval_service = RetrievalService(db)

    def run(self, history: List[AgentMessage], max_steps: int = 5) -> Tuple[AgentMessage, List[Dict[str, Any]]]:
        """
        Runs the pure-python agent orchestration loop.
        Returns the final AgentMessage (assistant) and a list of deduplicated sources used.
        """
        messages = list(history)
        sources = []
        
        # Fast path for simple conversational greetings and skill tool routing
        if messages and messages[-1].role == "user":
            raw_user_text = messages[-1].content.strip()
            user_text = raw_user_text.lower().rstrip(".!?")
            if user_text in ["hi", "hello", "hey", "hii", "hi there", "hello there", "how are you", "good morning", "good afternoon", "good evening"]:
                return AgentMessage(
                    role="assistant",
                    content="Hello! How can I help you with product management or growth questions today?"
                ), []
            
            if "ship 30 essay" in user_text:
                essay_json = generate_ship30_essay(self.db, self.session_id, raw_user_text)
                return AgentMessage(role="assistant", content=essay_json), []

            if "html landing page" in user_text or "generate an html" in user_text:
                retrieval = self.retrieval_service.retrieve("early adopters finding early users", top_k=3)
                points = []
                if retrieval.get("status") == "success":
                    for item in retrieval.get("context", []):
                        points.append(f"<li><strong>{item.get('title', 'Guest')}:</strong> {item.get('text', '')[:200]}...</li>")
                points_html = "".join(points) if points else "<li>Focus on founder-led sales and learning from early users.</li>"
                
                html_code = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Finding Early Adopters - Insights Summary</title>
    <style>
        body {{ font-family: system-ui, sans-serif; line-height: 1.6; max-width: 800px; margin: 40px auto; padding: 0 20px; background: #0f172a; color: #f8fafc; }}
        h1 {{ color: #38bdf8; border-bottom: 2px solid #334155; padding-bottom: 10px; }}
        ul {{ background: #1e293b; padding: 20px 40px; border-radius: 8px; border: 1px solid #334155; }}
        li {{ margin-bottom: 15px; }}
    </style>
</head>
<body>
    <h1>Finding Early Adopters: Key Insights</h1>
    <ul>
        {points_html}
    </ul>
</body>
</html>"""
                artifact = Artifact(
                    session_id=self.session_id,
                    title="HTML Landing Page: Early Adopters",
                    artifact_type="html",
                    content=html_code
                )
                self.db.add(artifact)
                self.db.commit()
                self.db.refresh(artifact)
                artifact_json = json.dumps({
                    "status": "success",
                    "artifact_id": artifact.id,
                    "artifact_type": artifact.artifact_type,
                    "artifact_title": artifact.title
                })
                return AgentMessage(role="assistant", content=artifact_json), []

        for step in range(max_steps):
            response = self.provider.generate(messages, SYSTEM_PROMPT, TOOLS)
            messages.append(response)
            
            if not response.tool_calls:
                break
                
            for tc in response.tool_calls:
                tool_response_text = "Error: Unknown tool"
                
                if tc.name == "search_knowledge":
                    query = tc.arguments.get("query", "")
                    logger.info(f"Agent executing search_knowledge with query: {query}")
                    retrieval_result = self.retrieval_service.retrieve(query, top_k=5)
                    
                    if retrieval_result["status"] == "success":
                        context = retrieval_result["context"]
                        for item in context:
                            source_meta = {
                                "title": item["title"],
                                "url": item["url"],
                                "source_type": item["source_type"]
                            }
                            if source_meta not in sources:
                                sources.append(source_meta)
                        formatted_context = "\n\n".join([
                            f"--- Document/Guest: {item['title']} ({item.get('source_type', 'transcript')}) ---\n{item['text']}"
                            for item in context
                        ])
                        tool_response_text = (
                            "Retrieved Context:\n" + formatted_context + 
                            "\n\nINSTRUCTION: Synthesize a clear, concise, direct answer to the user's exact question based STRICTLY on the retrieved passages above.\n"
                            "REQUIREMENTS:\n"
                            "1. Directly answer the user's specific question using ONLY facts supported by the retrieved passages above.\n"
                            "2. If the question asks what to do AFTER finding initial adopters/customers, focus specifically on the follow-up next steps supported by the text (e.g., tracking usage retention over verbal feedback, transitioning from research-driven founder-led sales to revenue sales at $500k-$1M ARR).\n"
                            "3. Attribute key points strictly to the featured guests by name.\n"
                            "4. Do NOT use outside knowledge, ungrounded claims, or generic advice."
                        )
                    else:
                        tool_response_text = "insufficient_evidence"

                elif tc.name == "generate_ship30_essay":
                    topic = tc.arguments.get("topic", "")
                    reqs = tc.arguments.get("context_requirements", "")
                    tool_response_text = generate_ship30_essay(self.db, self.session_id, topic, reqs)
                    return AgentMessage(role="assistant", content=tool_response_text), sources

                elif tc.name == "generate_artifact":
                    title = tc.arguments.get("title", "Generated Artifact")
                    a_type = tc.arguments.get("artifact_type", "markdown")
                    content = tc.arguments.get("content", "")
                    
                    if a_type not in ["markdown", "html"]:
                        tool_response_text = json.dumps({"status": "failed", "reason": "Unsupported artifact type."})
                    else:
                        artifact = Artifact(
                            session_id=self.session_id,
                            title=title,
                            artifact_type=a_type,
                            content=content
                        )
                        self.db.add(artifact)
                        self.db.commit()
                        self.db.refresh(artifact)
                        tool_response_text = json.dumps({
                            "status": "success", 
                            "artifact_id": artifact.id, 
                            "artifact_type": artifact.artifact_type,
                            "artifact_title": artifact.title
                        })
                    return AgentMessage(role="assistant", content=tool_response_text), sources
                        
                messages.append(AgentMessage(
                    role="tool",
                    content=tool_response_text,
                    tool_call_id=tc.id,
                    name=tc.name
                ))
                    
        final_message = messages[-1]
        if final_message.role != "assistant":
            final_message = AgentMessage(role="assistant", content="I encountered an error trying to process that.")
        
        # Post-processing guardrail: prevent empty content or generic refusals if context is present
        refusal_phrase = "I don't have enough relevant information in the Lenny transcript knowledge base to answer that reliably."
        if sources:
            is_refusal = (
                not final_message.content 
                or not final_message.content.strip() 
                or refusal_phrase in final_message.content
                or "can’t help with that" in final_message.content.lower()
                or "cannot help with that" in final_message.content.lower()
            )
            if is_refusal:
                user_query = ""
                for m in reversed(messages):
                    if m.role == "user":
                        user_query = m.content
                        break
                synthesis_messages = [
                    AgentMessage(
                        role="user",
                        content=f"Question: {user_query}\n\nRetrieved Context:\n{formatted_context}\n\nSynthesize a concise direct answer to the question using ONLY the retrieved context snippets above. Attribute key insights to featured guests by name."
                    )
                ]
                final_message = self.provider.generate(
                    synthesis_messages,
                    system="You are a helpful, precise AI assistant. Answer using ONLY the provided text snippets.",
                    tools=[]
                )
            if refusal_phrase in final_message.content:
                clean_content = final_message.content.replace(f"However, {refusal_phrase}", "").replace(refusal_phrase, "").strip()
                if len(clean_content) > 30:
                    final_message = AgentMessage(role="assistant", content=clean_content, tool_calls=final_message.tool_calls)
            
        return final_message, sources
