from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from typing import Any

from app.core.security import get_current_user, create_access_token, create_refresh_token
from app.db.base import get_db
from app.schemas.auth_schemas import (
    Token, TokenRefresh, UserCreate, UserResponse, GoogleAuth, 
    PasswordResetRequest, PasswordReset, UserLogin
)
from app.services.auth_service import AuthService
from app.models.user import User
from app.config import settings

router = APIRouter(tags=["Authentication"])

@router.post("/signup", response_model=Token, status_code=status.HTTP_201_CREATED)
async def signup(
    user_data: UserCreate,
    db: Session = Depends(get_db)
) -> Any:
    """
    Create a new user account.
    
    - **email**: User's email address (must be unique)
    - **password**: User's password (min 8 chars, 1 uppercase, 1 digit)
    - **full_name**: User's full name (optional)
    """
    # Create new user
    user = AuthService.create_user(db, user_data)
    
    # Generate tokens
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.email, "user_id": user.id},
        expires_delta=access_token_expires
    )
    refresh_token = create_refresh_token(data={"sub": user.email})
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }

@router.post("/login", response_model=Token)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
) -> Any:
    """
    OAuth2 compatible token login, get an access token for future requests.
    
    - **username**: User's email
    - **password**: User's password
    """
    result = AuthService.login_user(
        db=db,
        email=form_data.username,
        password=form_data.password
    )
    return {
        "access_token": result["access_token"],
        "token_type": "bearer",
        "refresh_token": result["refresh_token"]
    }

@router.post("/google", response_model=Token)
async def google_auth(
    google_data: GoogleAuth,
    db: Session = Depends(get_db)
) -> Any:
    """
    Authenticate or create a user using Google OAuth.
    
    - **id_token**: Google ID token from the client
    """
    result = await AuthService.google_auth(
        db=db,
        id_token_str=google_data.id_token
    )
    return {
        "access_token": result["access_token"],
        "token_type": "bearer",
        "refresh_token": result["refresh_token"]
    }

@router.post("/refresh-token", response_model=Token)
async def refresh_token(
    refresh_data: TokenRefresh,
    db: Session = Depends(get_db)
) -> Any:
    """
    Refresh an access token using a refresh token.
    
    - **refresh_token**: Valid refresh token
    """
    result = AuthService.refresh_token(
        db=db,
        refresh_token=refresh_data.refresh_token
    )
    return {
        "access_token": result["access_token"],
        "token_type": "bearer"
    }

@router.get("/me", response_model=UserResponse)
async def read_users_me(
    current_user: User = Depends(get_current_user)
) -> Any:
    """
    Get current user information.
    """
    return current_user
