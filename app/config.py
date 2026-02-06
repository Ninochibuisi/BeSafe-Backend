import os
from dotenv import load_dotenv
from supabase import create_client, Client
import threading

load_dotenv()

class Settings:
    # Supabase Configuration
    SUPABASE_URL = os.getenv("SUPABASE_URL")
    SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY")
    SUPABASE_SERVICE_ROLE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    
    # Database (using Supabase PostgreSQL)
    DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/besafe")
    
    # JWT (using Supabase JWT)
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "your-secret-key-change-in-production")
    JWT_REFRESH_SECRET_KEY = os.getenv("JWT_REFRESH_SECRET_KEY", "your-refresh-secret-key")
    JWT_ALGORITHM = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES = 30
    REFRESH_TOKEN_EXPIRE_DAYS = 7
    
    # Frontend - Updated for Vercel
    FRONTEND_URL = os.getenv("FRONTEND_URL", "https://besafe-ai.vercel.app")
    
    # Email
    EMAIL_API_KEY = os.getenv("EMAIL_API_KEY")
    EMAIL_FROM = os.getenv("EMAIL_FROM", "noreply@besafe-ai.com")
    
    # AI/LLM
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    MAX_TOKENS_PER_RESPONSE = 150
    MAX_DAILY_TOKENS_PER_USER = 10000
    
    # Payments
    STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY")
    STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET")
    PAYSTACK_SECRET_KEY = os.getenv("PAYSTACK_SECRET_KEY")
    
    # Rate Limiting
    CHAT_RATE_LIMIT = 5  # messages per 30 seconds
    MAX_MESSAGES_PER_DAY_FREE = 100
    MAX_MESSAGES_PER_DAY_PREMIUM = 500
    
    # Monitoring
    SENTRY_DSN = os.getenv("SENTRY_DSN")
    
    # Environment
    ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
    DEBUG = os.getenv("DEBUG", "false").lower() == "true"

settings = Settings()

# Thread-safe singleton Supabase clients for better performance
_supabase_client: Client = None
_supabase_admin_client: Client = None
_client_lock = threading.Lock()

# Initialize Supabase client (thread-safe singleton pattern)
def get_supabase_client() -> Client:
    global _supabase_client
    if _supabase_client is None:
        with _client_lock:
            # Double-check after acquiring lock
            if _supabase_client is None:
                if not settings.SUPABASE_URL or not settings.SUPABASE_ANON_KEY:
                    raise ValueError("Supabase URL and Anon Key must be set")
                _supabase_client = create_client(settings.SUPABASE_URL, settings.SUPABASE_ANON_KEY)
    return _supabase_client

# Initialize Supabase admin client (thread-safe singleton pattern)
def get_supabase_admin_client() -> Client:
    global _supabase_admin_client
    if _supabase_admin_client is None:
        with _client_lock:
            # Double-check after acquiring lock
            if _supabase_admin_client is None:
                if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_ROLE_KEY:
                    raise ValueError("Supabase URL and Service Role Key must be set")
                _supabase_admin_client = create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_ROLE_KEY)
    return _supabase_admin_client
