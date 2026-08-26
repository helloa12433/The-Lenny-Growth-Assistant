from typing import List, Optional, Any, Dict
from pydantic import BaseModel
import datetime

class MessageCreate(BaseModel):
    content: str

class MessageResponse(BaseModel):
    id: int
    session_id: str
    role: str
    content: str
    sources: Optional[List[Dict[str, Any]]] = None
    created_at: datetime.datetime

    class Config:
        from_attributes = True

class SessionResponse(BaseModel):
    id: str
    created_at: datetime.datetime

    class Config:
        from_attributes = True

class ArtifactCreate(BaseModel):
    title: str
    artifact_type: str
    content: str

class ArtifactResponse(BaseModel):
    id: str
    session_id: str
    title: str
    artifact_type: str
    content: str
    created_at: datetime.datetime

    class Config:
        from_attributes = True
