from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import uuid

class JournalCreate(BaseModel):
    title: Optional[str] = None
    content: str
    mood: Optional[int] = None  # 1-10 scale

class JournalResponse(BaseModel):
    id: uuid.UUID
    title: Optional[str]
    content: str
    mood: Optional[int]
    created_at: datetime
    
    class Config:
        from_attributes = True
