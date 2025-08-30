from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.utils.db import get_db
from app.utils.jwt import get_current_user
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.gpt_service import gpt_service
import json

router = APIRouter(prefix="/api/chat")

@router.post("/", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Handle chat message and return AI response"""
    if not request.message.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message cannot be empty"
        )
    
    result = await gpt_service.handle_user_message(
        user_id=current_user.id,
        conversation_id=request.conversation_id,
        user_text=request.message,
        db=db
    )
    
    if "error" in result:
        if "moderation" in result:
            # Return safe response for moderated content
            return ChatResponse(
                conversation_id=request.conversation_id or result.get("conversation_id"),
                assistant_message=result.get("safe_response", "I'm here to help in a safe and supportive way."),
                usage={"tokens": 0}
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=result["error"]
        )
    
    return ChatResponse(
        conversation_id=result["conversation_id"],
        assistant_message=result["assistant_message"],
        usage=result["usage"]
    )

@router.get("/stream")
async def chat_stream(
    message: str,
    conversation_id: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Stream chat response for real-time experience"""
    if not message.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message cannot be empty"
        )
    
    async def generate():
        async for chunk in gpt_service.stream_response(
            user_id=current_user.id,
            conversation_id=conversation_id,
            user_text=message,
            db=db
        ):
            yield f"data: {json.dumps(chunk)}\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )
