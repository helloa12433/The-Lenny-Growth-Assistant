import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.core.database import get_db, Base
from app.models.session import Session, Message, Artifact
from app.agent.orchestrator import AgentOrchestrator
from app.agent.types import AgentMessage, ToolCall
import json

SQLALCHEMY_DATABASE_URL = "sqlite:///./test_artifacts.db"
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

def test_generate_artifact_valid_type():
    import uuid
    session_id = f"session_valid_{uuid.uuid4().hex}"
    db = TestingSessionLocal()
    session = Session(id=session_id)
    db.add(session)
    db.commit()

    orchestrator = AgentOrchestrator(db, session.id)
    
    # Mocking the model to return a generate_artifact tool call
    class MockValidProvider:
        def generate(self, messages, system, tools):
            if messages[-1].role == "user":
                return AgentMessage(
                    role="assistant",
                    content="",
                    tool_calls=[ToolCall(
                        id="tc_1",
                        name="generate_artifact",
                        arguments={"title": "Test MD", "artifact_type": "markdown", "content": "# Hello"}
                    )]
                )
            return AgentMessage(role="assistant", content="Done.")

    orchestrator.provider = MockValidProvider()
    
    final_msg, sources = orchestrator.run([AgentMessage(role="user", content="make artifact")])
    
    # Verify artifact was created in DB
    artifact = db.query(Artifact).filter(Artifact.session_id == session.id).first()
    assert artifact is not None
    assert artifact.artifact_type == "markdown"
    assert artifact.content == "# Hello"
    db.close()

def test_generate_artifact_invalid_type():
    import uuid
    session_id = f"session_invalid_{uuid.uuid4().hex}"
    db = TestingSessionLocal()
    session = Session(id=session_id)
    db.add(session)
    db.commit()

    orchestrator = AgentOrchestrator(db, session.id)
    
    class MockInvalidProvider:
        def generate(self, messages, system, tools):
            if messages[-1].role == "user":
                return AgentMessage(
                    role="assistant",
                    content="",
                    tool_calls=[ToolCall(
                        id="tc_1",
                        name="generate_artifact",
                        arguments={"title": "Bad", "artifact_type": "pdf", "content": "Bad"}
                    )]
                )
            # The tool response will be fed back in
            if messages[-1].role == "tool":
                assert "Unsupported artifact type" in messages[-1].content
                return AgentMessage(role="assistant", content="Failed.")
            return AgentMessage(role="assistant", content="Done.")

    orchestrator.provider = MockInvalidProvider()
    orchestrator.run([AgentMessage(role="user", content="make artifact")])
    
    # Verify artifact was NOT created in DB
    artifact = db.query(Artifact).filter(Artifact.session_id == session.id).first()
    assert artifact is None
    db.close()

def test_artifact_ownership():
    # Inject artifact manually for Session A
    db = TestingSessionLocal()
    import uuid
    session_a_id = f"session_a_{uuid.uuid4().hex}"
    session_b_id = f"session_b_{uuid.uuid4().hex}"
    
    session_a = Session(id=session_a_id)
    session_b = Session(id=session_b_id)
    artifact_id = f"test_artifact_{uuid.uuid4().hex}"
    artifact_a = Artifact(id=artifact_id, session_id=session_a_id, title="A", artifact_type="markdown", content="A")
    
    db.add(session_a)
    db.add(session_b)
    db.add(artifact_a)
    db.commit()

    # User B tries to access Artifact A
    artifact_b_query = db.query(Artifact).filter(Artifact.id == artifact_id, Artifact.session_id == session_b_id).first()
    assert artifact_b_query is None
    
    # User A tries to access Artifact A
    artifact_a_query = db.query(Artifact).filter(Artifact.id == artifact_id, Artifact.session_id == session_a_id).first()
    assert artifact_a_query is not None
    assert artifact_a_query.content == "A"
    
    db.close()
    
    db.close()
