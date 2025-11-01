from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta

from app.db.base import get_db
from app.models import User, TTSAudio, NameEntry
from app.schemas.user_schemas import UserResponse, UserUpdate, UserUsageStats
from app.core.security import get_current_user, get_current_active_user

router = APIRouter(
    prefix="/users",
    tags=["users"],
    responses={404: {"description": "Not found"}},
)

@router.get("/", response_model=List[UserResponse])
async def read_users(
    skip: int = 0, 
    limit: int = 100, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retrieve all users (admin only)."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    users = db.query(User).offset(skip).limit(limit).all()
    return users

@router.get("/me", response_model=UserResponse)
async def read_user_me(
    current_user: User = Depends(get_current_active_user)
):
    """Get current user."""
    return current_user

@router.get("/{user_id}", response_model=UserResponse)
async def read_user(
    user_id: int, 
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Get a specific user by id."""
    if not current_user.is_superuser and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )
    return user

@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int, 
    user_in: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Update a user."""
    if not current_user.is_superuser and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )
    
    # Update user data
    update_data = user_in.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user, field, value)
    
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Delete a user (admin only).
    
    - **user_id**: ID of the user to delete
    """
    # Only allow admins to delete users
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    # Prevent deleting yourself
    if current_user.id == user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own account"
        )
    
    # Find the user to delete
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # In a real app, you might want to anonymize data instead of hard delete
    db.delete(user)
    db.commit()
    
    return None  # 204 No Content

@router.post("/{user_id}/deactivate", response_model=UserResponse)
async def deactivate_user(
    user_id: int,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Deactivate a user (admin only).
    
    - **user_id**: ID of the user to deactivate
    """
    # Only allow admins to deactivate users
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    # Find the user to deactivate
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    # Update user status
    user.is_active = False
    user.updated_at = datetime.utcnow()
    
    db.add(user)
    db.commit()
    db.refresh(user)
    
    return user

@router.get("/me/usage", response_model=UserUsageStats)
async def get_user_usage(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Get usage statistics for the current user.
    """
    # Get TTS usage
    tts_count = db.query(TTSAudio).filter(
        TTSAudio.user_id == current_user.id
    ).count()
    
    # Get name correction usage
    name_entries_count = db.query(NameEntry).filter(
        NameEntry.created_by == current_user.id
    ).count()
    
    # Get recent activity (last 30 days)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    
    recent_tts = db.query(TTSAudio).filter(
        TTSAudio.user_id == current_user.id,
        TTSAudio.created_at >= thirty_days_ago
    ).order_by(TTSAudio.created_at.desc()).limit(5).all()
    
    recent_names = db.query(NameEntry).filter(
        NameEntry.created_by == current_user.id,
        NameEntry.created_at >= thirty_days_ago
    ).order_by(NameEntry.created_at.desc()).limit(5).all()
    
    return {
        "user_id": current_user.id,
        "tts_usage": {
            "total": tts_count,
            "recent": [{
                "id": tts.id,
                "text": tts.text[:50] + ("..." if len(tts.text) > 50 else ""),
                "created_at": tts.created_at
            } for tts in recent_tts]
        },
        "name_corrections": {
            "total": name_entries_count,
            "recent": [{
                "id": name.id,
                "name": name.canonical_name,
                "created_at": name.created_at
            } for name in recent_names]
        },
        "last_active": current_user.last_login,
        "account_created": current_user.created_at,
        "is_active": current_user.is_active,
        "role": current_user.role.value
    }
