from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional

from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, JSON, Enum as SQLEnum, func
from sqlalchemy.orm import relationship

from app.models.base import Base


class AuditActionType(str, Enum):
    """Types of actions that can be logged in the audit log."""
    LOGIN = "login"
    LOGOUT = "logout"
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    PASSWORD_CHANGE = "password_change"
    PASSWORD_RESET = "password_reset"
    USER_CREATE = "user_create"
    USER_UPDATE = "user_update"
    USER_DELETE = "user_delete"
    NAME_ENTRY_CREATE = "name_entry_create"
    NAME_ENTRY_UPDATE = "name_entry_update"
    NAME_ENTRY_DELETE = "name_entry_delete"
    TTS_GENERATE = "tts_generate"
    TTS_DELETE = "tts_delete"
    CONFIG_UPDATE = "config_update"
    BULK_IMPORT = "bulk_import"
    BULK_EXPORT = "bulk_export"


class AuditLog(Base):
    """
    Audit log for tracking all significant actions in the system.
    """
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    action = Column(SQLEnum(AuditActionType), nullable=False)
    resource_type = Column(String(50), nullable=False)  # e.g., 'user', 'name_entry', 'tts_audio'
    resource_id = Column(String(50), nullable=True)  # ID of the affected resource
    
    # Request details
    ip_address = Column(String(45), nullable=True)  # IPv6 can be up to 45 chars
    user_agent = Column(Text, nullable=True)
    
    # Additional context
    status_code = Column(Integer, nullable=True)  # HTTP status code
    details = Column(JSON, nullable=True)  # Additional details as JSON
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    
    # Relationships
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)  # Null for unauthenticated actions
    user = relationship("User", back_populates="audit_logs")
    
    def __repr__(self) -> str:
        return f"<AuditLog {self.id} - {self.action} - {self.resource_type} - {self.resource_id}>"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert the audit log entry to a dictionary."""
        return {
            "id": self.id,
            "action": self.action.value,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "status_code": self.status_code,
            "details": self.details,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "user_id": self.user_id
        }
    
    @classmethod
    def create_log(
        cls,
        db,
        action: AuditActionType,
        resource_type: str,
        user_id: Optional[int] = None,
        resource_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        status_code: Optional[int] = None,
        details: Optional[Dict] = None,
    ) -> 'AuditLog':
        """Helper method to create a new audit log entry."""
        log = cls(
            action=action,
            resource_type=resource_type,
            resource_id=str(resource_id) if resource_id else None,
            user_id=user_id,
            ip_address=ip_address,
            user_agent=user_agent,
            status_code=status_code,
            details=details or {}
        )
        db.add(log)
        db.commit()
        db.refresh(log)
        return log
