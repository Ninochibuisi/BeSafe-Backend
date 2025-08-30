from sqlalchemy import Column, Integer, String, DateTime, Text, Boolean, ForeignKey, Enum, Numeric
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.models.database import Base
import enum

class SessionType(enum.Enum):
    VIDEO_CALL = "video_call"
    IN_PERSON = "in_person"

class SessionStatus(enum.Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    NO_SHOW = "no_show"

class TherapistSpecialty(enum.Enum):
    ANXIETY_DEPRESSION = "anxiety_depression"
    TRAUMA_PTSD = "trauma_ptsd"
    RELATIONSHIP_THERAPY = "relationship_therapy"
    ADDICTION_RECOVERY = "addiction_recovery"
    CHILD_ADOLESCENT = "child_adolescent"
    COGNITIVE_BEHAVIORAL = "cognitive_behavioral"
    MINDFULNESS_MEDITATION = "mindfulness_meditation"

class Therapist(Base):
    __tablename__ = "therapists"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    license_number = Column(String(50), unique=True, nullable=False)
    specialty = Column(Enum(TherapistSpecialty), nullable=False)
    bio = Column(Text)
    years_experience = Column(Integer, nullable=False)
    hourly_rate = Column(Numeric(10, 2), nullable=False)
    is_available = Column(Boolean, default=True)
    rating = Column(Numeric(3, 2), default=0.0)
    total_reviews = Column(Integer, default=0)
    video_call_enabled = Column(Boolean, default=True)
    in_person_enabled = Column(Boolean, default=True)
    preferred_video_provider = Column(String(20), default="zoom")  # zoom, google_meet
    zoom_email = Column(String(255))
    google_calendar_email = Column(String(255))
    location_address = Column(String(255))
    location_city = Column(String(100))
    location_state = Column(String(50))
    location_zip = Column(String(20))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="therapist_profile")
    sessions = relationship("Session", back_populates="therapist")
    availability = relationship("TherapistAvailability", back_populates="therapist")

class TherapistAvailability(Base):
    __tablename__ = "therapist_availability"
    
    id = Column(Integer, primary_key=True, index=True)
    therapist_id = Column(Integer, ForeignKey("therapists.id"), nullable=False)
    day_of_week = Column(Integer, nullable=False)  # 0=Monday, 6=Sunday
    start_time = Column(String(5), nullable=False)  # HH:MM format
    end_time = Column(String(5), nullable=False)    # HH:MM format
    is_active = Column(Boolean, default=True)
    
    # Relationships
    therapist = relationship("Therapist", back_populates="availability")

class Session(Base):
    __tablename__ = "sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    therapist_id = Column(Integer, ForeignKey("therapists.id"), nullable=False)
    session_type = Column(Enum(SessionType), nullable=False)
    status = Column(Enum(SessionStatus), default=SessionStatus.PENDING)
    
    # Scheduling
    scheduled_date = Column(DateTime(timezone=True), nullable=False)
    duration_minutes = Column(Integer, default=60)
    
    # Session details
    title = Column(String(200))
    notes = Column(Text)
    therapist_notes = Column(Text)
    
    # Video call specific
    meeting_room_id = Column(String(100))
    meeting_link = Column(String(500))
    
    # In-person specific
    location_address = Column(String(255))
    
    # Payment
    cost = Column(Numeric(10, 2), nullable=False)
    payment_status = Column(String(20), default="pending")
    payment_intent_id = Column(String(100))
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    started_at = Column(DateTime(timezone=True))
    ended_at = Column(DateTime(timezone=True))
    
    # Relationships
    client = relationship("User", foreign_keys=[client_id])
    therapist = relationship("Therapist", back_populates="sessions")

class SessionReview(Base):
    __tablename__ = "session_reviews"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("sessions.id"), nullable=False)
    client_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    therapist_id = Column(Integer, ForeignKey("therapists.id"), nullable=False)
    
    rating = Column(Integer, nullable=False)  # 1-5 stars
    review_text = Column(Text)
    is_anonymous = Column(Boolean, default=False)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    session = relationship("Session")
    client = relationship("User", foreign_keys=[client_id])
    therapist = relationship("Therapist")
