import pytest
from app.skills.ship30.generator import generate_ship30_essay
import json

def test_ship30_insufficient_evidence(mocker):
    # Mock retrieval service
    mock_retrieval = mocker.MagicMock()
    mock_retrieval.retrieve.return_value = {
        "status": "insufficient_evidence",
        "context": []
    }
    
    mocker.patch("app.skills.ship30.generator.RetrievalService", return_value=mock_retrieval)
    
    result_str = generate_ship30_essay(db=None, session_id="test_session", topic="growth")
    result = json.loads(result_str)
    
    assert result["status"] == "failed"
    assert "Insufficient evidence" in result["reason"]

def test_ship30_success(mocker):
    mock_retrieval = mocker.MagicMock()
    mock_retrieval.retrieve.return_value = {
        "status": "success",
        "context": [{"text": "growth strategy abc"}]
    }
    
    mocker.patch("app.skills.ship30.generator.RetrievalService", return_value=mock_retrieval)
    
    # Mock model provider
    mock_provider = mocker.MagicMock()
    mock_provider.generate.return_value.content = "# My Essay\n\nThis is a hook."
    mocker.patch("app.skills.ship30.generator.get_provider", return_value=mock_provider)
    
    # Mock DB
    mock_db = mocker.MagicMock()
    
    result_str = generate_ship30_essay(db=mock_db, session_id="session123", topic="growth strategy")
    result = json.loads(result_str)
    
    assert result["status"] == "success"
    assert "artifact_id" in result
    assert result["artifact_type"] == "markdown"
    
    # Verify DB was called to save the artifact
    assert mock_db.add.called
    assert mock_db.commit.called
