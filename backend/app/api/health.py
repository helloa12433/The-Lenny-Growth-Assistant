from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.core.database import get_db
from app.models.retrieval import Document, Chunk
from app.retrieval.embeddings import get_embedder

router = APIRouter()

@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    db_status = "ok"
    doc_count = 0
    chunk_count = 0
    embedder_status = "ok"
    
    try:
        db.execute(text("SELECT 1"))
        doc_count = db.query(Document).count()
        chunk_count = db.query(Chunk).count()
    except Exception as e:
        db_status = f"error: {str(e)}"
        
    try:
        embedder = get_embedder()
        # Just check if we can instantiate it, hitting Ollama for a test embedding might be too slow for a healthcheck
        if not embedder:
            embedder_status = "error: no embedder"
    except Exception as e:
        embedder_status = f"error: {str(e)}"
        
    kb_initialized = doc_count > 0
        
    return {
        "status": "ok",
        "database": db_status,
        "knowledge_base": {
            "initialized": kb_initialized,
            "document_count": doc_count,
            "chunk_count": chunk_count
        },
        "embedder": embedder_status
    }
