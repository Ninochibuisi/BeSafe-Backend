from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.utils.db import get_db
from app.utils.jwt import get_current_user
from app.models.user import User
from app.models.journal import Journal
from app.schemas.journal import JournalCreate, JournalResponse

router = APIRouter(prefix="/api/journal")

@router.post("/", response_model=JournalResponse)
async def create_journal_entry(
    entry_data: JournalCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a new journal entry"""
    if not entry_data.content.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Journal content cannot be empty"
        )
    
    journal_entry = Journal(
        user_id=current_user.id,
        title=entry_data.title,
        content=entry_data.content,
        mood=entry_data.mood
    )
    
    db.add(journal_entry)
    db.commit()
    db.refresh(journal_entry)
    
    return JournalResponse.from_orm(journal_entry)

@router.get("/", response_model=List[JournalResponse])
async def get_journal_entries(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    limit: int = 50
):
    """Get user's journal entries"""
    entries = db.query(Journal).filter(
        Journal.user_id == current_user.id
    ).order_by(Journal.created_at.desc()).limit(limit).all()
    
    return [JournalResponse.from_orm(entry) for entry in entries]

@router.get("/{entry_id}", response_model=JournalResponse)
async def get_journal_entry(
    entry_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get specific journal entry"""
    entry = db.query(Journal).filter(
        Journal.id == entry_id,
        Journal.user_id == current_user.id
    ).first()
    
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Journal entry not found"
        )
    
    return JournalResponse.from_orm(entry)

@router.delete("/{entry_id}")
async def delete_journal_entry(
    entry_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete journal entry"""
    entry = db.query(Journal).filter(
        Journal.id == entry_id,
        Journal.user_id == current_user.id
    ).first()
    
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Journal entry not found"
        )
    
    db.delete(entry)
    db.commit()
    
    return {"message": "Journal entry deleted successfully"}
