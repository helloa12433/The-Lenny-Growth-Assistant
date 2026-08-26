import pytest
from app.agent.types import AgentMessage, ToolCall
from app.agent.orchestrator import AgentOrchestrator
from app.agent.providers import ModelProvider
from typing import List, Dict, Any

class MockProvider(ModelProvider):
    def generate(self, messages: List[AgentMessage], system: str, tools: List[Dict[str, Any]]) -> AgentMessage:
        # If last message is user query "what is growth", return a tool call
        last_msg = messages[-1]
        if last_msg.role == "user" and "growth" in last_msg.content.lower():
            return AgentMessage(
                role="assistant",
                content="",
                tool_calls=[ToolCall(id="call_1", name="search_knowledge", arguments={"query": "growth"})]
            )
        # If last message is tool result, return final answer
        elif last_msg.role == "tool" and last_msg.name == "search_knowledge":
            return AgentMessage(
                role="assistant",
                content=f"Based on the context: {last_msg.content}"
            )
        
        return AgentMessage(role="assistant", content="Generic response")

def test_agent_orchestrator(mocker):
    mock_retrieval = mocker.MagicMock()
    mock_retrieval.retrieve.return_value = {
        "status": "success",
        "context": [
            {"text": "Growth is good.", "title": "Podcast 1", "source_type": "podcast", "url": None}
        ]
    }
    
    mocker.patch("app.agent.orchestrator.RetrievalService", return_value=mock_retrieval)
    mocker.patch("app.agent.orchestrator.get_provider", return_value=MockProvider())
    
    orchestrator = AgentOrchestrator(db=None, session_id="test")
    
    history = [AgentMessage(role="user", content="what is growth?")]
    final_message, sources = orchestrator.run(history)
    
    assert "Based on the context" in final_message.content
    assert "Growth is good." in final_message.content
    assert len(sources) == 1
    assert sources[0]["title"] == "Podcast 1"

def test_agent_insufficient_evidence(mocker):
    mock_retrieval = mocker.MagicMock()
    mock_retrieval.retrieve.return_value = {
        "status": "insufficient_evidence",
        "context": []
    }
    
    mocker.patch("app.agent.orchestrator.RetrievalService", return_value=mock_retrieval)
    mocker.patch("app.agent.orchestrator.get_provider", return_value=MockProvider())
    
    orchestrator = AgentOrchestrator(db=None, session_id="test")
    history = [AgentMessage(role="user", content="what is growth?")]
    final_message, sources = orchestrator.run(history)
    
    assert "insufficient_evidence" in final_message.content
    assert len(sources) == 0
