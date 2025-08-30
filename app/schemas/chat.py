from pydantic import BaseModel
from typing import Optional
import uuid

class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[uuid.UUID] = None

class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    assistant_message: str
    usage: dict
    
class ChatStreamResponse(BaseModel):
    conversation_id: uuid.UUID
    message_part: str
    finished: bool = False
