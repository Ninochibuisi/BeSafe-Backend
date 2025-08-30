from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_, func, desc
from typing import List, Optional
from datetime import datetime, timedelta
import os

from app.models.database import get_db
from app.models.user import User
from app.models.session import Therapist, TherapistAvailability, Session as SessionModel, TherapistSpecialty
from app.schemas.session import (
    TherapistCreate, TherapistUpdate, TherapistResponse,
    AvailabilityCreate, AvailabilityResponse,
    SessionWithDetails, TherapistDashboardStats
)
from app.api.auth import get_current_user, get_current_therapist

router = APIRouter(prefix="/therapists", tags=["therapists"])

@router.get("/", response_model=List[TherapistResponse])
async def get_available_therapists(
    specialty: Optional[TherapistSpecialty] = Query(None),
    video_call_only: bool = Query(False),
    in_person_only: bool = Query(False),
    city: Optional[str] = Query(None),
    limit: int = Query(20, le=100),
    offset: int = Query(0),
    db: Session = Depends(get_db)
):
    """Get list of available therapists with filters"""
    
    query = db.query(Therapist).filter(Therapist.is_available == True)
    
    if specialty:
        query = query.filter(Therapist.specialty == specialty)
    
    if video_call_only:
        query = query.filter(Therapist.video_call_enabled == True)
    
    if in_person_only:
        query = query.filter(Therapist.in_person_enabled == True)
    
    if city:
        query = query.filter(Therapist.location_city.ilike(f"%{city}%"))
    
    therapists = query.order_by(desc(Therapist.rating)).offset(offset).limit(limit).all()
    return therapists

@router.get("/{therapist_id}", response_model=TherapistResponse)
async def get_therapist(
    therapist_id: int,
    db: Session = Depends(get_db)
):
    """Get therapist details"""
    
    therapist = db.query(Therapist).filter(Therapist.id == therapist_id).first()
    if not therapist:
        raise HTTPException(status_code=404, detail="Therapist not found")
    
    return therapist

@router.get("/{therapist_id}/availability")
async def get_therapist_availability(
    therapist_id: int,
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    db: Session = Depends(get_db)
):
    """Get therapist availability for booking"""
    
    therapist = db.query(Therapist).filter(Therapist.id == therapist_id).first()
    if not therapist:
        raise HTTPException(status_code=404, detail="Therapist not found")
    
    # Get weekly availability
    availability = db.query(TherapistAvailability).filter(
        and_(
            TherapistAvailability.therapist_id == therapist_id,
            TherapistAvailability.is_active == True
        )
    ).all()
    
    # Get existing bookings to exclude
    if not date_from:
        date_from = datetime.now()
    if not date_to:
        date_to = date_from + timedelta(days=30)
    
    existing_sessions = db.query(SessionModel).filter(
        and_(
            SessionModel.therapist_id == therapist_id,
            SessionModel.scheduled_date >= date_from,
            SessionModel.scheduled_date <= date_to,
            SessionModel.status.in_(["pending", "confirmed", "in_progress"])
        )
    ).all()
    
    # Convert to available time slots
    available_slots = []
    current_date = date_from.date()
    end_date = date_to.date()
    
    while current_date <= end_date:
        day_of_week = current_date.weekday()
        
        # Find availability for this day
        day_availability = [a for a in availability if a.day_of_week == day_of_week]
        
        for avail in day_availability:
            # Generate hourly slots
            start_hour = int(avail.start_time.split(':')[0])
            end_hour = int(avail.end_time.split(':')[0])
            
            for hour in range(start_hour, end_hour):
                slot_datetime = datetime.combine(current_date, datetime.min.time().replace(hour=hour))
                
                # Check if slot is not booked
                is_booked = any(
                    session.scheduled_date.replace(minute=0, second=0, microsecond=0) == slot_datetime
                    for session in existing_sessions
                )
                
                if not is_booked and slot_datetime > datetime.now():
                    available_slots.append({
                        "datetime": slot_datetime.isoformat(),
                        "day_of_week": day_of_week,
                        "time": f"{hour:02d}:00"
                    })
        
        current_date += timedelta(days=1)
    
    return {
        "therapist_id": therapist_id,
        "availability": available_slots[:50]  # Limit to 50 slots
    }

# Therapist Profile Management
@router.post("/profile", response_model=TherapistResponse)
async def create_therapist_profile(
    therapist_data: TherapistCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create therapist profile"""
    
    # Check if user already has a therapist profile
    existing = db.query(Therapist).filter(Therapist.user_id == current_user.id).first()
    if existing:
        raise HTTPException(status_code=400, detail="Therapist profile already exists")
    
    # Validate license number uniqueness
    license_exists = db.query(Therapist).filter(Therapist.license_number == therapist_data.license_number).first()
    if license_exists:
        raise HTTPException(status_code=400, detail="License number already registered")
    
    new_therapist = Therapist(
        user_id=current_user.id,
        **therapist_data.dict()
    )
    
    db.add(new_therapist)
    db.commit()
    db.refresh(new_therapist)
    
    return new_therapist

@router.put("/profile", response_model=TherapistResponse)
async def update_therapist_profile(
    therapist_update: TherapistUpdate,
    therapist: Therapist = Depends(get_current_therapist),
    db: Session = Depends(get_db)
):
    """Update therapist profile"""
    
    for field, value in therapist_update.dict(exclude_unset=True).items():
        setattr(therapist, field, value)
    
    db.commit()
    db.refresh(therapist)
    
    return therapist

@router.post("/availability", response_model=AvailabilityResponse)
async def add_availability(
    availability: AvailabilityCreate,
    therapist: Therapist = Depends(get_current_therapist),
    db: Session = Depends(get_db)
):
    """Add availability slot"""
    
    # Check for overlapping availability
    existing = db.query(TherapistAvailability).filter(
        and_(
            TherapistAvailability.therapist_id == therapist.id,
            TherapistAvailability.day_of_week == availability.day_of_week,
            TherapistAvailability.is_active == True,
            or_(
                and_(
                    TherapistAvailability.start_time <= availability.start_time,
                    TherapistAvailability.end_time > availability.start_time
                ),
                and_(
                    TherapistAvailability.start_time < availability.end_time,
                    TherapistAvailability.end_time >= availability.end_time
                )
            )
        )
    ).first()
    
    if existing:
        raise HTTPException(status_code=400, detail="Overlapping availability exists")
    
    new_availability = TherapistAvailability(
        therapist_id=therapist.id,
        **availability.dict(exclude={'therapist_id'})
    )
    
    db.add(new_availability)
    db.commit()
    db.refresh(new_availability)
    
    return new_availability

@router.get("/availability", response_model=List[AvailabilityResponse])
async def get_my_availability(
    therapist: Therapist = Depends(get_current_therapist),
    db: Session = Depends(get_db)
):
    """Get therapist's availability schedule"""
    
    availability = db.query(TherapistAvailability).filter(
        TherapistAvailability.therapist_id == therapist.id
    ).order_by(TherapistAvailability.day_of_week, TherapistAvailability.start_time).all()
    
    return availability

@router.delete("/availability/{availability_id}")
async def delete_availability(
    availability_id: int,
    therapist: Therapist = Depends(get_current_therapist),
    db: Session = Depends(get_db)
):
    """Delete availability slot"""
    
    availability = db.query(TherapistAvailability).filter(
        and_(
            TherapistAvailability.id == availability_id,
            TherapistAvailability.therapist_id == therapist.id
        )
    ).first()
    
    if not availability:
        raise HTTPException(status_code=404, detail="Availability slot not found")
    
    db.delete(availability)
    db.commit()
    
    return {"message": "Availability slot deleted"}

@router.get("/dashboard/stats", response_model=TherapistDashboardStats)
async def get_dashboard_stats(
    therapist: Therapist = Depends(get_current_therapist),
    db: Session = Depends(get_db)
):
    """Get therapist dashboard statistics"""
    
    total_sessions = db.query(SessionModel).filter(SessionModel.therapist_id == therapist.id).count()
    
    completed_sessions = db.query(SessionModel).filter(
        and_(SessionModel.therapist_id == therapist.id, SessionModel.status == "completed")
    ).count()
    
    upcoming_sessions = db.query(SessionModel).filter(
        and_(
            SessionModel.therapist_id == therapist.id,
            SessionModel.scheduled_date > datetime.now(),
            SessionModel.status.in_(["pending", "confirmed"])
        )
    ).count()
    
    cancelled_sessions = db.query(SessionModel).filter(
        and_(SessionModel.therapist_id == therapist.id, SessionModel.status == "cancelled")
    ).count()
    
    # Calculate total earnings
    earnings_result = db.query(func.sum(SessionModel.cost)).filter(
        and_(SessionModel.therapist_id == therapist.id, SessionModel.status == "completed")
    ).scalar()
    total_earnings = earnings_result or 0
    
    return TherapistDashboardStats(
        total_sessions=total_sessions,
        completed_sessions=completed_sessions,
        upcoming_sessions=upcoming_sessions,
        cancelled_sessions=cancelled_sessions,
        total_earnings=total_earnings,
        average_rating=therapist.rating,
        total_reviews=therapist.total_reviews
    )

@router.get("/dashboard/sessions", response_model=List[SessionWithDetails])
async def get_therapist_sessions(
    status_filter: Optional[str] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    limit: int = Query(20, le=100),
    offset: int = Query(0),
    therapist: Therapist = Depends(get_current_therapist),
    db: Session = Depends(get_db)
):
    """Get therapist's sessions for dashboard"""
    
    query = db.query(SessionModel).filter(SessionModel.therapist_id == therapist.id)
    
    if status_filter:
        query = query.filter(SessionModel.status == status_filter)
    
    if date_from:
        query = query.filter(SessionModel.scheduled_date >= date_from)
    
    if date_to:
        query = query.filter(SessionModel.scheduled_date <= date_to)
    
    sessions = query.options(
        joinedload(SessionModel.client)
    ).order_by(desc(SessionModel.scheduled_date)).offset(offset).limit(limit).all()
    
    result = []
    for session in sessions:
        session_dict = {
            **session.__dict__,
            "therapist": therapist.__dict__,
            "client_name": session.client.full_name,
            "client_email": session.client.email
        }
        result.append(session_dict)
    
    return result

@router.put("/sessions/{session_id}/notes")
async def update_session_notes(
    session_id: int,
    notes: dict,
    therapist: Therapist = Depends(get_current_therapist),
    db: Session = Depends(get_db)
):
    """Update therapist notes for a session"""
    
    session = db.query(SessionModel).filter(
        and_(
            SessionModel.id == session_id,
            SessionModel.therapist_id == therapist.id
        )
    ).first()
    
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session.therapist_notes = notes.get("notes", "")
    db.commit()
    
    return {"message": "Notes updated successfully"}

@router.put("/sessions/{session_id}/status")
async def update_session_status(
    session_id: int,
    status_data: dict,
    therapist: Therapist = Depends(get_current_therapist),
    db: Session = Depends(get_db)
):
    """Update session status (start, complete, etc.)"""
    
    session = db.query(SessionModel).filter(
        and_(
            SessionModel.id == session_id,
            SessionModel.therapist_id == therapist.id
        )
    ).first()
    
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    new_status = status_data.get("status")
    
    if new_status == "in_progress":
        session.started_at = datetime.now()
    elif new_status == "completed":
        session.ended_at = datetime.now()
        session.payment_status = "completed"
    
    session.status = new_status
    db.commit()
    
    return {"message": f"Session status updated to {new_status}"}
