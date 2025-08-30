from sqlalchemy import Column, Integer, String, Boolean, DateTime, JSON
from sqlalchemy.sql import func
from app.utils.db import Base

class Plan(Base):
    __tablename__ = "plans"
    
    id = Column(Integer, primary_key=True, index=True)
    slug = Column(String, unique=True, nullable=False)
    name = Column(String, nullable=False)
    currency = Column(String, nullable=False)  # USD, NGN
    amount = Column(Integer, nullable=False)  # cents or kobo
    features = Column(JSON, nullable=True)
    popular = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    def __repr__(self):
        return f"<Plan {self.name} - {self.currency}{self.amount/100}>"
