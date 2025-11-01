from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import Optional

from app.db.base import get_db
from app.models.user import User
from app.schemas.auth_schemas import PasswordResetRequest, PasswordReset
from app.core.security import get_password_hash, create_access_token
from app.core.config import settings
from app.services.email_service import send_password_reset_email
from app.core.security import verify_password_reset_token

router = APIRouter(tags=["Password"])

@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
async def forgot_password(
    email_data: PasswordResetRequest,
    db: Session = Depends(get_db)
):
    """
    Request a password reset email.
    
    - **email**: User's email address
    """
    user = db.query(User).filter(User.email == email_data.email).first()
    if user:
        # Create a password reset token that expires in 1 hour
        reset_token = create_access_token(
            data={"sub": user.email}, 
            expires_delta=timedelta(hours=1)
        )
        # In a real app, you would send an email with the reset link
        reset_link = f"{settings.FRONTEND_URL}/reset-password?token={reset_token}"
        await send_password_reset_email(user.email, reset_link)
    
    # Always return 202 regardless of whether the email exists or not
    # to prevent email enumeration attacks
    return {"message": "If your email is registered, you will receive a password reset link."}

@router.post("/reset-password", status_code=status.HTTP_200_OK)
async def reset_password(
    reset_data: PasswordReset,
    db: Session = Depends(get_db)
):
    """
    Reset user's password using a valid reset token.
    
    - **token**: Password reset token from email
    - **new_password**: New password (min 8 chars, 1 uppercase, 1 digit)
    """
    # Verify the reset token
    email = verify_password_reset_token(reset_data.token)
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired token"
        )
    
    # Find the user by email
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Update the password
    user.hashed_password = get_password_hash(reset_data.new_password)
    user.updated_at = datetime.utcnow()
    db.add(user)
    db.commit()
    
    return {"message": "Password updated successfully"}
