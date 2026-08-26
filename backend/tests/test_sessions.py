import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.core.database import get_db, Base
from app.models.session import Session, Message

# Setup test DB (SQLite is sufficient for session tests as it doesn't use pgvector directly here)
SQLALCHEMY_DATABASE_URL = "sqlite:///./test_sessions.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)

def test_create_session():
    response = client.post("/api/sessions")
    assert response.status_code == 200
    data = response.json()
    assert "id" in data
    assert "created_at" in data
    
def test_send_message_invalid_session():
    response = client.post("/api/sessions/invalid-id/messages", json={"content": "hello"})
    assert response.status_code == 404

def test_send_message_empty():
    response = client.post("/api/sessions/invalid-id/messages", json={"content": "   "})
    assert response.status_code == 400

def test_send_message_valid(mocker):
    create_resp = client.post("/api/sessions")
    session_id = create_resp.json()["id"]

    mock_run = mocker.patch("app.api.sessions.AgentOrchestrator.run")
    from app.agent.types import AgentMessage
    mock_run.return_value = (AgentMessage(role="assistant", content="Mocked answer"), [{"title": "Source 1"}])
    
    # Insert a dummy document so doc_count > 0
    from app.models.retrieval import Document
    db = TestingSessionLocal()
    if db.query(Document).count() == 0:
        db.add(Document(title="Test", source_type="podcast", content="Test"))
        db.commit()
    db.close()
    
    response = client.post(f"/api/sessions/{session_id}/messages", json={"content": "Test query"})
    assert response.status_code == 200
    data = response.json()
    assert data["role"] == "assistant"
    assert data["content"] == "Mocked answer"
    assert data["sources"] == [{"title": "Source 1"}]
