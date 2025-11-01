from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum

class AuditAction(str, Enum):
    """Possible audit log actions."""
    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    LOGIN = "login"
    LOGOUT = "logout"
    PASSWORD_RESET = "password_reset"
    IMPERSONATE = "impersonate"
    BULK_IMPORT = "bulk_import"
    BULK_EXPORT = "bulk_export"

class AuditResourceType(str, Enum):
    """Resource types that can be audited."""
    USER = "user"
    NAME = "name"
    NAME_VARIANT = "name_variant"
    TTS = "tts"
    AUDIT = "audit"
    CONFIG = "config"

class AuditLogBase(BaseModel):
    """Base schema for audit logs."""
    action: AuditAction
    resource_type: AuditResourceType
    resource_id: str
    user_id: int
    user_ip: Optional[str] = None
    user_agent: Optional[str] = None
    details: Optional[Dict[str, Any]] = None

class AuditLogCreate(AuditLogBase):
    """Schema for creating a new audit log."""
    pass

class AuditLogResponse(AuditLogBase):
    """Schema for audit log responses."""
    id: int
    created_at: datetime
    
    class Config:
        orm_mode = True
        json_encoders = {
            datetime: lambda v: v.isoformat() if v else None
        }

class AuditLogListResponse(BaseModel):
    """Schema for paginated list of audit logs."""
    items: List[AuditLogResponse]
    total: int
    skip: int
    limit: int

class AuditStatsTimePeriod(BaseModel):
    """Time period for audit statistics."""
    start_date: datetime
    end_date: datetime
    days: int

class AuditStatsResponse(BaseModel):
    """Schema for audit statistics response."""
    total_logs: int
    time_period: AuditStatsTimePeriod
    by_action: List[Dict[str, Any]]
    by_resource: List[Dict[str, Any]]
    top_users: List[Dict[str, Any]]
    daily_activity: List[Dict[str, Any]]

class AuditFilterParams(BaseModel):
    """Query parameters for filtering audit logs."""
    skip: int = 0
    limit: int = 100
    user_id: Optional[int] = None
    action: Optional[AuditAction] = None
    resource_type: Optional[AuditResourceType] = None
    resource_id: Optional[str] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None

class AuditStatsParams(BaseModel):
    """Query parameters for audit statistics."""
    days: int = 30

# Helper functions for audit logging
def create_audit_log(
    action: AuditAction,
    resource_type: AuditResourceType,
    resource_id: str,
    user_id: int,
    details: Optional[Dict[str, Any]] = None,
    request=None
) -> AuditLogCreate:
    """Helper function to create an audit log entry."""
    user_ip = None
    user_agent = None
    
    if request:
        user_ip = request.client.host if request.client else None
        user_agent = request.headers.get("user-agent")
    
    return AuditLogCreate(
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        user_id=user_id,
        user_ip=user_ip,
        user_agent=user_agent,
        details=details or {}
    )
