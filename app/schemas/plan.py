from pydantic import BaseModel
from typing import List, Dict, Any
from datetime import datetime

class PlanResponse(BaseModel):
    id: int
    slug: str
    name: str
    currency: str
    amount: int  # cents or kobo
    features: List[str]
    popular: bool
    created_at: datetime
    
    class Config:
        from_attributes = True
