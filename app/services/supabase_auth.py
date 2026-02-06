from fastapi import HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from typing import Optional
from functools import lru_cache
from app.config import settings, get_supabase_client
from app.models.user import User
from app.utils.db import get_db
from sqlalchemy.orm import Session
import threading

security = HTTPBearer()

# Thread-safe cache for user data (not ORM objects to avoid session issues)
_user_data_cache = {}
_cache_lock = threading.Lock()
_cache_max_size = 1000

class SupabaseAuth:
    def __init__(self):
        self.supabase = get_supabase_client()
    
    async def verify_token(self, token: str) -> Optional[dict]:
        """Verify JWT token from Supabase"""
        try:
            # Decode the JWT token
            payload = jwt.decode(
                token, 
                settings.SUPABASE_ANON_KEY, 
                algorithms=["HS256"],
                audience="authenticated"
            )
            return payload
        except JWTError:
            return None
    
    async def get_current_user(self, token: str, db: Session) -> User:
        """Get current user from token with thread-safe caching"""
        global _user_data_cache
        
        payload = await self.verify_token(token)
        if payload is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Could not validate credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Check cache first (read with lock for thread safety)
        with _cache_lock:
            cached_data = _user_data_cache.get(user_id)
        
        # Get user from database
        user = db.query(User).filter(User.id == user_id).first()
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Update cache with fresh data (thread-safe)
        # Note: We cache that the user exists and is valid, but always return the current session's user object
        with _cache_lock:
            if len(_user_data_cache) >= _cache_max_size:
                # Remove oldest entry (first key)
                _user_data_cache.pop(next(iter(_user_data_cache)))
            _user_data_cache[user_id] = True  # Just cache existence for faster validation
        
        return user

# Create auth instance
auth_service = SupabaseAuth()

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    """Dependency to get current authenticated user"""
    return await auth_service.get_current_user(credentials.credentials, db)

async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
    db: Session = Depends(get_db)
) -> Optional[User]:
    """Dependency to get current user (optional - for public endpoints)"""
    if credentials is None:
        return None
    try:
        return await auth_service.get_current_user(credentials.credentials, db)
    except HTTPException:
        return None
