from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import and_, or_, func, desc
from typing import List, Optional
from datetime import datetime, timedelta
import uuid
import stripe
import os

from app.models.database import get_db
from app.models.user import User
from app.models.session import Session as SessionModel, Therapist, TherapistAvailability, SessionReview
from app.schemas.session import (
    SessionCreate, SessionResponse, SessionUpdate, SessionWithDetails,
    BookingRequest, BookingResponse, ReviewCreate, ReviewResponse,
    TherapistResponse, TherapistDashboardStats, ClientSessionSummary
)
from app.api.auth import get_current_user, get_current_therapist
from app.services.external_video_service import create_external_meeting, send_meeting_notification
from app.services.notification_service import send_session_notification

router = APIRouter(prefix="/sessions", tags=["sessions"])

# Stripe configuration
stripe.api_key = os.getenv("STRIPE_SECRET_KEY")

@router.get("/", response_model=List[SessionWithDetails])
async def get_user_sessions(
    current_user: User = Depends(get_current_user),
    status_filter: Optional[str] = Query(None),
    limit: int = Query(20, le=100),
    offset: int = Query(0),
    db: Session = Depends(get_db)
):
    """Get all sessions for the current user"""
    query = db.query(SessionModel).filter(SessionModel.client_id == current_user.id)
    
    if status_filter:
        query = query.filter(SessionModel.status == status_filter)
    
    sessions = query.options(
        joinedload(SessionModel.therapist).joinedload(Therapist.user)
    ).order_by(desc(SessionModel.scheduled_date)).offset(offset).limit(limit).all()
    
    result = []
    for session in sessions:
        session_dict = {
            **session.__dict__,
            "therapist": session.therapist.__dict__,
            "client_name": current_user.full_name,
            "client_email": current_user.email
        }
        result.append(session_dict)
    
    return result

@router.get("/summary", response_model=ClientSessionSummary)
async def get_session_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get session summary for the current user"""
    total_sessions = db.query(SessionModel).filter(SessionModel.client_id == current_user.id).count()
    
    upcoming_sessions = db.query(SessionModel).filter(
        and_(
            SessionModel.client_id == current_user.id,
            SessionModel.scheduled_date > datetime.now(),
            SessionModel.status.in_(["pending", "confirmed"])
        )
    ).count()
    
    completed_sessions = db.query(SessionModel).filter(
        and_(
            SessionModel.client_id == current_user.id,
            SessionModel.status == "completed"
        )
    ).count()
    
    next_session = db.query(SessionModel).filter(
        and_(
            SessionModel.client_id == current_user.id,
            SessionModel.scheduled_date > datetime.now(),
            SessionModel.status.in_(["pending", "confirmed"])
        )
    ).order_by(SessionModel.scheduled_date).first()
    
    return ClientSessionSummary(
        total_sessions=total_sessions,
        upcoming_sessions=upcoming_sessions,
        completed_sessions=completed_sessions,
        next_session=next_session
    )

@router.post("/book", response_model=BookingResponse)
async def book_session(
    booking: BookingRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Book a new therapy session"""
    
    # Validate therapist exists and is available
    therapist = db.query(Therapist).filter(Therapist.id == booking.therapist_id).first()
    if not therapist:
        raise HTTPException(status_code=404, detail="Therapist not found")
    
    if not therapist.is_available:
        raise HTTPException(status_code=400, detail="Therapist is not currently available")
    
    # Check if therapist supports the requested session type
    if booking.session_type.value == "video_call" and not therapist.video_call_enabled:
        raise HTTPException(status_code=400, detail="Therapist does not offer video call sessions")
    
    if booking.session_type.value == "in_person" and not therapist.in_person_enabled:
        raise HTTPException(status_code=400, detail="Therapist does not offer in-person sessions")
    
    # Check therapist availability for the requested time
    day_of_week = booking.preferred_date.weekday()
    requested_time = booking.preferred_date.strftime("%H:%M")
    
    availability = db.query(TherapistAvailability).filter(
        and_(
            TherapistAvailability.therapist_id == booking.therapist_id,
            TherapistAvailability.day_of_week == day_of_week,
            TherapistAvailability.start_time <= requested_time,
            TherapistAvailability.end_time >= requested_time,
            TherapistAvailability.is_active == True
        )
    ).first()
    
    if not availability:
        raise HTTPException(status_code=400, detail="Therapist is not available at the requested time")
    
    # Check for conflicting sessions
    conflict = db.query(SessionModel).filter(
        and_(
            SessionModel.therapist_id == booking.therapist_id,
            SessionModel.scheduled_date == booking.preferred_date,
            SessionModel.status.in_(["pending", "confirmed", "in_progress"])
        )
    ).first()
    
    if conflict:
        raise HTTPException(status_code=400, detail="Time slot is already booked")
    
    # Calculate cost
    cost = therapist.hourly_rate * (booking.duration_minutes / 60)
    
    # Create session
    session_data = {
        "client_id": current_user.id,
        "therapist_id": booking.therapist_id,
        "session_type": booking.session_type,
        "scheduled_date": booking.preferred_date,
        "duration_minutes": booking.duration_minutes,
        "notes": booking.notes,
        "cost": cost,
        "status": "pending"
    }
    
    # Generate external meeting for video calls
    if booking.session_type.value == "video_call":
        # Get therapist's preferred video provider and email
        video_provider = therapist.preferred_video_provider or "zoom"
        therapist_email = therapist.zoom_email if video_provider == "zoom" else therapist.google_calendar_email
        
        if not therapist_email:
            raise HTTPException(status_code=400, detail=f"Therapist has not configured {video_provider} email")
        
        try:
            meeting_info = await create_external_meeting(
                provider=video_provider,
                therapist_email=therapist_email,
                client_name=current_user.full_name,
                client_email=current_user.email,
                scheduled_time=booking.preferred_date,
                duration_minutes=booking.duration_minutes
            )
            
            session_data["meeting_room_id"] = meeting_info["meeting_id"]
            session_data["meeting_link"] = meeting_info["join_url"]
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to create video meeting: {str(e)}")
    else:
        session_data["location_address"] = therapist.location_address
    
    new_session = SessionModel(**session_data)
    db.add(new_session)
    db.commit()
    db.refresh(new_session)
    
    # Create Stripe payment intent
    try:
        payment_intent = stripe.PaymentIntent.create(
            amount=int(cost * 100),  # Convert to cents
            currency='usd',
            metadata={
                'session_id': new_session.id,
                'client_id': current_user.id,
                'therapist_id': booking.therapist_id
            }
        )
        
        new_session.payment_intent_id = payment_intent.id
        db.commit()
        
        # Send meeting details via email for video calls
        if booking.session_type.value == "video_call":
            await send_meeting_notification(
                therapist_email=therapist_email,
                client_email=current_user.email,
                meeting_info=meeting_info,
                scheduled_time=booking.preferred_date
            )
        
        # Send notifications
        await send_session_notification(new_session.id, "booking_created")
        
        return BookingResponse(
            session_id=new_session.id,
            status="pending_payment",
            message="Session booked successfully. Please complete payment to confirm.",
            payment_required=True,
            payment_amount=cost,
            payment_url=f"/payment/{payment_intent.client_secret}"
        )
        
    except stripe.error.StripeError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Payment processing error: {str(e)}")

@router.put("/{session_id}", response_model=SessionResponse)
async def update_session(
    session_id: int,
    session_update: SessionUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update a session (reschedule, cancel, etc.)"""
    
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Check if user owns this session
    if session.client_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to modify this session")
    
    # Prevent updates to completed or cancelled sessions
    if session.status in ["completed", "cancelled"]:
        raise HTTPException(status_code=400, detail="Cannot modify completed or cancelled sessions")
    
    # Update fields
    for field, value in session_update.dict(exclude_unset=True).items():
        setattr(session, field, value)
    
    # If rescheduling, validate new time
    if session_update.scheduled_date:
        # Check therapist availability for new time
        day_of_week = session_update.scheduled_date.weekday()
        requested_time = session_update.scheduled_date.strftime("%H:%M")
        
        availability = db.query(TherapistAvailability).filter(
            and_(
                TherapistAvailability.therapist_id == session.therapist_id,
                TherapistAvailability.day_of_week == day_of_week,
                TherapistAvailability.start_time <= requested_time,
                TherapistAvailability.end_time >= requested_time,
                TherapistAvailability.is_active == True
            )
        ).first()
        
        if not availability:
            raise HTTPException(status_code=400, detail="Therapist is not available at the new requested time")
    
    db.commit()
    db.refresh(session)
    
    # Send notification for updates
    await send_session_notification(session.id, "session_updated")
    
    return session

@router.delete("/{session_id}")
async def cancel_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Cancel a session"""
    
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if session.client_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to cancel this session")
    
    if session.status in ["completed", "cancelled"]:
        raise HTTPException(status_code=400, detail="Session is already completed or cancelled")
    
    # Check cancellation policy (24 hours notice)
    if session.scheduled_date - datetime.now() < timedelta(hours=24):
        raise HTTPException(status_code=400, detail="Sessions must be cancelled at least 24 hours in advance")
    
    session.status = "cancelled"
    db.commit()
    
    # Process refund if payment was made
    if session.payment_intent_id and session.payment_status == "completed":
        try:
            stripe.Refund.create(payment_intent=session.payment_intent_id)
            session.payment_status = "refunded"
            db.commit()
        except stripe.error.StripeError as e:
            # Log error but don't fail the cancellation
            pass
    
    await send_session_notification(session.id, "session_cancelled")
    
    return {"message": "Session cancelled successfully"}

@router.post("/{session_id}/review", response_model=ReviewResponse)
async def create_review(
    session_id: int,
    review: ReviewCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Create a review for a completed session"""
    
    session = db.query(SessionModel).filter(SessionModel.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    if session.client_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to review this session")
    
    if session.status != "completed":
        raise HTTPException(status_code=400, detail="Can only review completed sessions")
    
    # Check if review already exists
    existing_review = db.query(SessionReview).filter(SessionReview.session_id == session_id).first()
    if existing_review:
        raise HTTPException(status_code=400, detail="Review already exists for this session")
    
    new_review = SessionReview(
        session_id=session_id,
        client_id=current_user.id,
        therapist_id=session.therapist_id,
        rating=review.rating,
        review_text=review.review_text,
        is_anonymous=review.is_anonymous
    )
    
    db.add(new_review)
    
    # Update therapist rating
    therapist = db.query(Therapist).filter(Therapist.id == session.therapist_id).first()
    total_rating = (therapist.rating * therapist.total_reviews) + review.rating
    therapist.total_reviews += 1
    therapist.rating = total_rating / therapist.total_reviews
    
    db.commit()
    db.refresh(new_review)
    
    return new_review

# Therapist Dashboard Endpoints
@router.get("/therapist/dashboard", response_model=TherapistDashboardStats)
async def get_therapist_dashboard(
    therapist: Therapist = Depends(get_current_therapist),
    db: Session = Depends(get_db)
):
    """Get dashboard statistics for therapist"""
    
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

@router.get("/therapist/sessions", response_model=List[SessionWithDetails])
async def get_therapist_sessions(
    therapist: Therapist = Depends(get_current_therapist),
    status_filter: Optional[str] = Query(None),
    date_from: Optional[datetime] = Query(None),
    date_to: Optional[datetime] = Query(None),
    limit: int = Query(20, le=100),
    offset: int = Query(0),
    db: Session = Depends(get_db)
):
    """Get all sessions for the current therapist"""
    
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
