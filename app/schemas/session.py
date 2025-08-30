from pydantic import BaseModel, validator
from typing import Optional, List
from datetime import datetime
from decimal import Decimal
from app.models.session import SessionType, SessionStatus, TherapistSpecialty

# Therapist Schemas
class TherapistBase(BaseModel):
    license_number: str
    specialty: TherapistSpecialty
    bio: Optional[str] = None
    years_experience: int
    hourly_rate: Decimal
    video_call_enabled: bool = True
    in_person_enabled: bool = True
    location_address: Optional[str] = None
    location_city: Optional[str] = None
    location_state: Optional[str] = None
    location_zip: Optional[str] = None

class TherapistCreate(TherapistBase):
    user_id: int

class TherapistUpdate(BaseModel):
    bio: Optional[str] = None
    years_experience: Optional[int] = None
    hourly_rate: Optional[Decimal] = None
    is_available: Optional[bool] = None
    video_call_enabled: Optional[bool] = None
    in_person_enabled: Optional[bool] = None
    location_address: Optional[str] = None
    location_city: Optional[str] = None
    location_state: Optional[str] = None
    location_zip: Optional[str] = None

class TherapistResponse(TherapistBase):
    id: int
    user_id: int
    is_available: bool
    rating: Decimal
    total_reviews: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# Availability Schemas
class AvailabilityBase(BaseModel):
    day_of_week: int
    start_time: str
    end_time: str
    is_active: bool = True
    
    @validator('day_of_week')
    def validate_day_of_week(cls, v):
        if not 0 <= v <= 6:
            raise ValueError('day_of_week must be between 0 (Monday) and 6 (Sunday)')
        return v
    
    @validator('start_time', 'end_time')
    def validate_time_format(cls, v):
        try:
            datetime.strptime(v, '%H:%M')
        except ValueError:
            raise ValueError('Time must be in HH:MM format')
        return v

class AvailabilityCreate(AvailabilityBase):
    therapist_id: int

class AvailabilityResponse(AvailabilityBase):
    id: int
    therapist_id: int
    
    class Config:
        from_attributes = True

# Session Schemas
class SessionBase(BaseModel):
    therapist_id: int
    session_type: SessionType
    scheduled_date: datetime
    duration_minutes: int = 60
    title: Optional[str] = None
    notes: Optional[str] = None

class SessionCreate(SessionBase):
    client_id: int
    
    @validator('scheduled_date')
    def validate_future_date(cls, v):
        if v <= datetime.now():
            raise ValueError('Session must be scheduled for a future date')
        return v

class SessionUpdate(BaseModel):
    scheduled_date: Optional[datetime] = None
    status: Optional[SessionStatus] = None
    notes: Optional[str] = None
    therapist_notes: Optional[str] = None
    meeting_link: Optional[str] = None
    location_address: Optional[str] = None

class SessionResponse(SessionBase):
    id: int
    client_id: int
    status: SessionStatus
    cost: Decimal
    payment_status: str
    meeting_room_id: Optional[str] = None
    meeting_link: Optional[str] = None
    location_address: Optional[str] = None
    therapist_notes: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    ended_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class SessionWithDetails(SessionResponse):
    therapist: TherapistResponse
    client_name: str
    client_email: str

# Booking Schemas
class BookingRequest(BaseModel):
    therapist_id: int
    session_type: SessionType
    preferred_date: datetime
    duration_minutes: int = 60
    notes: Optional[str] = None
    
    @validator('preferred_date')
    def validate_booking_date(cls, v):
        if v <= datetime.now():
            raise ValueError('Booking date must be in the future')
        return v

class BookingResponse(BaseModel):
    session_id: int
    status: str
    message: str
    payment_required: bool
    payment_amount: Optional[Decimal] = None
    payment_url: Optional[str] = None

# Review Schemas
class ReviewCreate(BaseModel):
    session_id: int
    rating: int
    review_text: Optional[str] = None
    is_anonymous: bool = False
    
    @validator('rating')
    def validate_rating(cls, v):
        if not 1 <= v <= 5:
            raise ValueError('Rating must be between 1 and 5')
        return v

class ReviewResponse(BaseModel):
    id: int
    session_id: int
    rating: int
    review_text: Optional[str] = None
    is_anonymous: bool
    created_at: datetime
    client_name: Optional[str] = None
    
    class Config:
        from_attributes = True

# Dashboard Schemas
class TherapistDashboardStats(BaseModel):
    total_sessions: int
    completed_sessions: int
    upcoming_sessions: int
    cancelled_sessions: int
    total_earnings: Decimal
    average_rating: Decimal
    total_reviews: int

class ClientSessionSummary(BaseModel):
    total_sessions: int
    upcoming_sessions: int
    completed_sessions: int
    next_session: Optional[SessionResponse] = None
