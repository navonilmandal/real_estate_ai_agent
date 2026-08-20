from fastapi import APIRouter, HTTPException
from app.schemas.chat import ChatRequest, ChatResponse
from app.agent.agent import orchestrator

router = APIRouter(prefix="/api", tags=["Chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    if not request.message or not request.message.strip():
        raise HTTPException(status_code=400, detail="Message content cannot be empty.")
    
    result = orchestrator.process_message(
        session_id=request.session_id,
        user_message=request.message
    )
    
    return ChatResponse(
        session_id=result["session_id"],
        message=result["message"],
        lead_id=result.get("lead_id"),
        actions=result.get("actions", [])
    )
