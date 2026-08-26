import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.session import Session as SessionModel, Message as MessageModel, Artifact as ArtifactModel
from app.models.retrieval import Document as DocumentModel
from app.api.schemas import SessionResponse, MessageCreate, MessageResponse, ArtifactResponse
from app.agent.orchestrator import AgentOrchestrator
from app.agent.types import AgentMessage

router = APIRouter()
logger = logging.getLogger(__name__)

@router.post("/sessions", response_model=SessionResponse)
def create_session(db: Session = Depends(get_db)):
    try:
        new_session = SessionModel()
        db.add(new_session)
        db.commit()
        db.refresh(new_session)
        return new_session
    except Exception as e:
        logger.error(f"Error creating session: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail="Internal server error")

@router.post("/sessions/{session_id}/messages", response_model=MessageResponse)
def send_message(session_id: str, payload: MessageCreate, db: Session = Depends(get_db)):
    if not payload.content.strip():
        raise HTTPException(status_code=400, detail="Message content cannot be empty")
        
    db_session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not db_session:
        raise HTTPException(status_code=404, detail="Session not found")

    try:
        # Check for simple greetings
        import re
        user_msg_clean = re.sub(r'[^\w\s]', '', payload.content.strip().lower())
        GREETINGS = {"hi", "hello", "hii", "hey", "how are you", "good morning", "good evening"}
        
        if user_msg_clean in GREETINGS:
            final_content = "Hello! How can I help you with a product or growth question?"
            sources = []
        else:
            doc_count = db.query(DocumentModel).count()
            if doc_count == 0:
                final_content = "The knowledge base does not contain enough source material to answer this question."
                sources = []
            else:
                # Load history (pruned to last 4 messages to prevent context bloat)
                history = []
                for msg in db_session.messages:
                    history.append(AgentMessage(role=msg.role, content=msg.content))
                history = history[-4:] # Last 2 conversational turns
                    
                user_agent_message = AgentMessage(role="user", content=payload.content)
                history.append(user_agent_message)

                # Run agent
                orchestrator = AgentOrchestrator(db, session_id)
                final_message, sources = orchestrator.run(history)
                final_content = final_message.content
        
        # Persist ONLY after successful handling
        user_message_record = MessageModel(
            session_id=session_id,
            role="user",
            content=payload.content
        )
        db.add(user_message_record)
        
        assistant_message_record = MessageModel(
            session_id=session_id,
            role="assistant",
            content=final_content,
            sources=sources if sources else None
        )
        db.add(assistant_message_record)
        
        db.commit()
        db.refresh(assistant_message_record)
        
        return assistant_message_record

    except Exception as e:
        logger.error(f"Error processing message: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail="Error generating response")

@router.get("/sessions/{session_id}/artifacts/{artifact_id}", response_model=ArtifactResponse)
def get_artifact(session_id: str, artifact_id: str, db: Session = Depends(get_db)):
    artifact = db.query(ArtifactModel).filter(
        ArtifactModel.id == artifact_id, 
        ArtifactModel.session_id == session_id
    ).first()
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found")
    return artifact
