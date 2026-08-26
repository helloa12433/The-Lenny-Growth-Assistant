from typing import List, Dict, Any, Optional
from pydantic import BaseModel

class ToolCall(BaseModel):
    id: str
    name: str
    arguments: Dict[str, Any]

class AgentMessage(BaseModel):
    role: str # 'user', 'assistant', 'tool'
    content: str
    tool_calls: Optional[List[ToolCall]] = None
    tool_call_id: Optional[str] = None # ID of the tool call this message is responding to
    name: Optional[str] = None # Name of the tool, used when role='tool'
