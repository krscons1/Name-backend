from pydantic import BaseModel, EmailStr, Field, validator, HttpUrl
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum

class UserRole(str, Enum):
    USER = "user"
    ADMIN = "admin"
    SUPERUSER = "superuser"

class UserProvider(str, Enum):
    LOCAL = "local"
    GOOGLE = "google"

class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None
    is_active: bool = True
    role: UserRole = UserRole.USER
    provider: UserProvider = UserProvider.LOCAL

class UserCreate(UserBase):
    password: str = Field(..., min_length=8, max_length=100)

    @validator('password')
    def password_strength(cls, v):
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        if not any(c.isupper() for c in v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not any(c.islower() for c in v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not any(c.isdigit() for c in v):
            raise ValueError('Password must contain at least one digit')
        return v

class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    password: Optional[str] = Field(None, min_length=8, max_length=100)
    is_active: Optional[bool] = None
    role: Optional[UserRole] = None

    @validator('password')
    def password_strength(cls, v):
        if v is None:
            return v
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        if not any(c.isupper() for c in v):
            raise ValueError('Password must contain at least one uppercase letter')
        if not any(c.islower() for c in v):
            raise ValueError('Password must contain at least one lowercase letter')
        if not any(c.isdigit() for c in v):
            raise ValueError('Password must contain at least one digit')
        return v

class UserInDBBase(UserBase):
    id: int
    created_at: datetime
    updated_at: datetime
    last_login: Optional[datetime] = None
    
    class Config:
        from_attributes = True
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }

class User(UserInDBBase):
    """User schema for API responses."""
    pass

class UserResponse(UserInDBBase):
    provider: UserProvider

    class Config:
        orm_mode = True
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }

class UserInDB(UserInDBBase):
    hashed_password: str

class UserWithStats(UserResponse):
    total_requests: int = 0
    successful_requests: int = 0
    name_entries_count: int = 0
    audio_records_count: int = 0
    last_active: Optional[datetime] = None

class UserListResponse(BaseModel):
    users: List[UserResponse]
    total: int
    page: int
    size: int
    total_pages: int

class UserUsageStats(BaseModel):
    """Schema for user usage statistics."""
    user_id: int
    tts_usage: Dict[str, Any]
    name_corrections: Dict[str, Any]
    last_active: Optional[datetime]
    account_created: datetime
    is_active: bool
    role: str

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }

class TTSUsageItem(BaseModel):
    """Schema for TTS usage item."""
    id: int
    text: str
    created_at: datetime

class NameCorrectionItem(BaseModel):
    """Schema for name correction item."""
    id: int
    name: str
    created_at: datetime

class UserDeactivateResponse(BaseModel):
    """Response schema for user deactivation."""
    status: str
    user_id: int
    deactivated_at: datetime
    message: str = "User has been deactivated"

class UserDeleteResponse(BaseModel):
    """Response schema for user deletion."""
    status: str
    user_id: int
    deleted_at: datetime
    message: str = "User has been deleted"
