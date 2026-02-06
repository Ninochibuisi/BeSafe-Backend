from fastapi import HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from typing import Optional
from functools import lru_cache
from app.config import settings, get_supabase_client
from app.models.user import User
from app.utils.db import get_db
from sqlalchemy.orm import Session

security = HTTPBearer()

# Simple in-memory cache for user lookups (TTL handled by LRU eviction)
_user_cache = {}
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
        """Get current user from token with caching"""
        global _user_cache
        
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
        
        # Check cache first
        if user_id in _user_cache:
            return _user_cache[user_id]
        
        # Get user from database
        user = db.query(User).filter(User.id == user_id).first()
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found",
                headers={"WWW-Authenticate": "Bearer"},
            )
        
        # Cache user object (simple LRU-like eviction)
        if len(_user_cache) >= _cache_max_size:
            # Remove oldest entry
            _user_cache.pop(next(iter(_user_cache)))
        _user_cache[user_id] = user
        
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
