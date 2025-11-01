from datetime import datetime
from typing import List, Optional
from sqlalchemy import Boolean, Column, Integer, String, DateTime, ForeignKey, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base
from app.core.security import get_password_hash, verify_password

# Check if the table is already defined to prevent redefinition
try:
    class UserRole(str, Enum):
        USER = "user"
        ADMIN = "admin"
        SUPERUSER = "superuser"

    class UserProvider(str, Enum):
        LOCAL = "local"
        GOOGLE = "google"
        GITHUB = "github"

    class User(Base):
        """
        User model for authentication and user management.
        """
        __tablename__ = "users"
        __table_args__ = {'extend_existing': True}  # Allow table redefinition
        
        id = Column(Integer, primary_key=True, index=True)
        email = Column(String(255), unique=True, index=True, nullable=False)
        hashed_password = Column(String(255), nullable=True)  # Nullable for OAuth users
        full_name = Column(String(100), nullable=True)
        is_active = Column(Boolean, default=True, nullable=False)
        is_superuser = Column(Boolean, default=False, nullable=False)
        role = Column(Enum(UserRole), default=UserRole.USER, nullable=False)
        provider = Column(Enum(UserProvider), default=UserProvider.LOCAL, nullable=False)
        provider_id = Column(String(255), nullable=True)  # For OAuth providers
        
        # Timestamps
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
        last_login = Column(DateTime(timezone=True), nullable=True)
        
        # Relationships
        tts_audios = relationship("TTSAudio", back_populates="user")
        name_entries = relationship("NameEntry", back_populates="created_by_user")
        audit_logs = relationship("AuditLog", back_populates="user")
        
        def set_password(self, password: str) -> None:
            """Set hashed password."""
            self.hashed_password = get_password_hash(password)
            self.updated_at = datetime.utcnow()

        def check_password(self, password: str) -> bool:
            """Verify password."""
            if not self.hashed_password:
                return False
            return verify_password(password, self.hashed_password)
        
        def update_last_login(self) -> None:
            """Update the last login timestamp."""
            self.last_login = datetime.utcnow()
        
        @property
        def is_authenticated(self) -> bool:
            """Check if user is authenticated."""
            return True

        @property
        def is_anonymous(self) -> bool:
            """Check if user is anonymous."""
            return False

        def get_id(self) -> str:
            """Get user ID as string."""
            return str(self.id)
        
        def __repr__(self) -> str:
            return f"<User(id={self.id}, email='{self.email}', role='{self.role}')>"
        
        def to_dict(self) -> dict:
            """Convert user to dictionary."""
            return {
                "id": self.id,
                "email": self.email,
                "full_name": self.full_name,
                "is_active": self.is_active,
                "is_superuser": self.is_superuser,
                "role": self.role.value,
                "provider": self.provider.value,
                "created_at": self.created_at.isoformat() if self.created_at else None,
                "updated_at": self.updated_at.isoformat() if self.updated_at else None,
                "last_login": self.last_login.isoformat() if self.last_login else None
            }

except Exception as e:
    # If the table is already defined, just use the existing one
    from sqlalchemy import inspect
    if 'users' in inspect(Base.metadata).tables:
        User = Base.metadata.tables['users']
    else:
        raise e
