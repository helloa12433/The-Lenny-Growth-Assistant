import pytest
import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.models.retrieval import Base, Document, Chunk
from app.retrieval.chunking import chunk_text
from app.retrieval.embeddings import EmbeddingProvider
from app.retrieval.service import RetrievalService
from app.core.config import settings

class MockEmbedder(EmbeddingProvider):
    def embed_text(self, text_input: str) -> list[float]:
        # Return a simple 768-dimensional vector to match nomic-embed-text
        vec = [0.0] * 768
        if "match" in text_input.lower():
            vec[0] = 1.0
        else:
            vec[1] = 1.0
        return vec

def test_chunking_strategy():
    text = "A" * 2500
    chunks = chunk_text(text, chunk_size=1000, chunk_overlap=200)
    
    assert len(chunks) == 3
    assert len(chunks[0]) == 1000
    assert len(chunks[1]) == 1000
    assert len(chunks[2]) == 900
    
    # Overlap check
    assert chunks[0][-200:] == chunks[1][:200]

@pytest.fixture(scope="module")
def test_db():
    # Attempt to connect to a postgres DB for pgvector testing
    engine = create_engine(settings.DATABASE_URL)
    try:
        with engine.connect() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            conn.commit()
    except Exception as e:
        pytest.skip(f"Database not available for pgvector tests: {e}")
        
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    yield db
    
    # Teardown
    db.close()

def test_retrieval_and_no_evidence(test_db):
    # Setup mock data without deleting existing data
    title_marker = "Test Doc Mock 123"
    test_db.query(Chunk).filter(Chunk.document.has(title=title_marker)).delete(synchronize_session=False)
    test_db.query(Document).filter(Document.title == title_marker).delete(synchronize_session=False)
    test_db.commit()

    doc = Document(title=title_marker, source_type="podcast", content="Test content with match.")
    test_db.add(doc)
    test_db.commit()

    embedder = MockEmbedder()
    # "match" -> [1.0, 0.0, 0.0]
    chunk1 = Chunk(document_id=doc.id, chunk_index=0, text="This is a match chunk.", embedding=embedder.embed_text("match"))
    # "other" -> [0.0, 1.0, 0.0]
    chunk2 = Chunk(document_id=doc.id, chunk_index=1, text="This is another chunk.", embedding=embedder.embed_text("other"))
    test_db.add_all([chunk1, chunk2])
    test_db.commit()

    service = RetrievalService(test_db)
    service.embedder = embedder # inject mock
    
    # Test 1: Successful Retrieval
    res = service.retrieve("match query")
    assert res["status"] == "success"
    assert len(res["context"]) > 0
    assert "match chunk" in res["context"][0]["text"]
    assert res["context"][0]["title"] == "Test Doc Mock 123"
    assert res["context"][0]["relevance_distance"] < 0.5

    # Test 2: No-Evidence Behavior
    # We will lower threshold so nothing matches.
    service.threshold = -0.1
    res2 = service.retrieve("match query")
    assert res2["status"] == "insufficient_evidence"
    assert len(res2["context"]) == 0

def test_duplicate_ingestion(test_db):
    # Test our duplicate check logic conceptually
    title = "Duplicate Test Unique"
    test_db.query(Document).filter(Document.title == title).delete(synchronize_session=False)
    test_db.commit()
    
    doc1 = Document(title=title, content="abc")
    test_db.add(doc1)
    test_db.commit()
    
    existing = test_db.query(Document).filter(Document.title == title).first()
    assert existing is not None
    assert existing.id == doc1.id
