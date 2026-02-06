from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from app.config import settings, get_supabase_client

# Use Supabase PostgreSQL connection with optimized pooling
engine = create_engine(
    settings.DATABASE_URL,
    pool_size=10,  # Number of connections to keep open
    max_overflow=20,  # Additional connections to create on demand
    pool_pre_ping=True,  # Verify connections before using
    pool_recycle=3600,  # Recycle connections after 1 hour
    echo=False  # Disable SQL logging for performance
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_supabase():
    """Get Supabase client for direct database operations"""
    return get_supabase_client()
