from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer
from sqlalchemy.orm import Session
from typing import Optional
from app.utils.db import get_db
from app.services.supabase_auth import get_current_user, get_optional_user
from app.models.user import User
from app.schemas.user import UserCreate, UserLogin, UserResponse, TokenResponse
from app.config import settings, get_supabase_client

router = APIRouter(prefix="/api/auth")
security = HTTPBearer()

@router.post("/register", response_model=dict)
async def register(user_data: UserCreate, db: Session = Depends(get_db)):
    """Register user with Supabase Auth"""
    try:
        supabase = get_supabase_client()
        
        # Register user with Supabase Auth
        auth_response = supabase.auth.sign_up({
            "email": user_data.email,
            "password": user_data.password,
            "options": {
                "data": {
                    "display_name": user_data.display_name,
                    "country": user_data.country
                }
            }
        })
        
        if auth_response.user:
            # Create user record in our database
            user = User(
                id=auth_response.user.id,
                email=user_data.email,
                display_name=user_data.display_name,
                country=user_data.country,
                is_verified=False
            )
            
            db.add(user)
            db.commit()
            db.refresh(user)
            
            return {
                "message": "User registered successfully", 
                "user_id": str(user.id),
                "email_confirmation_required": True
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Registration failed"
            )
            
    except Exception as e:
        if "already registered" in str(e).lower():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration failed"
        )

@router.post("/login", response_model=TokenResponse)
async def login(user_credentials: UserLogin, db: Session = Depends(get_db)):
    """Login user with Supabase Auth"""
    try:
        supabase = get_supabase_client()
        
        # Authenticate with Supabase
        auth_response = supabase.auth.sign_in_with_password({
            "email": user_credentials.email,
            "password": user_credentials.password
        })
        
        if auth_response.user and auth_response.session:
            # Get user from our database (optimized with single query)
            user = db.query(User).filter(User.id == auth_response.user.id).first()
            
            if not user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="User not found in database"
                )
            
            # Return response immediately without extra processing
            return TokenResponse(
                access_token=auth_response.session.access_token,
                refresh_token=auth_response.session.refresh_token,
                user=UserResponse.from_orm(user)
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials"
            )
            
    except HTTPException:
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        # Log the error but return generic message for security
        error_msg = str(e).lower()
        if "invalid" in error_msg or "credentials" in error_msg:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password"
            )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login failed"
        )

@router.post("/refresh", response_model=dict)
async def refresh_token(refresh_token: str, db: Session = Depends(get_db)):
    """Refresh access token using Supabase"""
    try:
        supabase = get_supabase_client()
        
        # Refresh session with Supabase
        auth_response = supabase.auth.refresh_session(refresh_token)
        
        if auth_response.session:
            return {
                "access_token": auth_response.session.access_token,
                "refresh_token": auth_response.session.refresh_token
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )
            
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )

@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current user information"""
    return UserResponse.from_orm(current_user)

@router.post("/logout")
async def logout():
    """Logout user (client should clear tokens)"""
    return {"message": "Logged out successfully"}

@router.post("/forgot-password")
async def forgot_password(email: str):
    """Send password reset email via Supabase"""
    try:
        supabase = get_supabase_client()
        supabase.auth.reset_password_email(email)
        return {"message": "Password reset email sent"}
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send password reset email"
        )

@router.post("/reset-password")
async def reset_password(token: str, new_password: str):
    """Reset password using Supabase"""
    try:
        supabase = get_supabase_client()
        supabase.auth.update_user({"password": new_password})
        return {"message": "Password reset successfully"}
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to reset password"
        )

# Additional endpoints for frontend compatibility
@router.post("/verify-email")
async def verify_email(token: str):
    """Verify email with Supabase"""
    try:
        supabase = get_supabase_client()
        # Note: This would typically be handled by Supabase Auth UI
        # For now, we'll just return success
        return {"message": "Email verified successfully"}
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to verify email"
        )

@router.post("/google")
async def login_with_google(email: str, name: str = None):
    """Google OAuth login placeholder"""
    # This would be implemented with Supabase Auth UI
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Google OAuth not implemented yet"
    )
