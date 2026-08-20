from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    session_id: str = Field(..., description="Unique session identifier for conversation memory")
    message: str = Field(..., description="User text input in English, Hindi, or Hinglish")


class ActionMetadata(BaseModel):
    tool: str
    args: Dict[str, Any]
    result: Optional[Any] = None
    error: Optional[str] = None


class ChatResponse(BaseModel):
    session_id: str
    message: str
    lead_id: Optional[str] = None
    actions: List[Dict[str, Any]] = []
