from datetime import datetime
from enum import Enum
from typing import Optional
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.models.base import Base


class TTSStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class TTSAudio(Base):
    """
    Model for storing text-to-speech audio files.
    """
    __tablename__ = "tts_audios"
    __table_args__ = {'extend_existing': True}  # Allow table redefinition
    
    id = Column(Integer, primary_key=True, index=True)
    text = Column(Text, nullable=False)
    audio_path = Column(String(512), nullable=True)  # Path to the audio file
    language = Column(String(10), default="en", nullable=False)
    status = Column(SQLEnum(TTSStatus), default=TTSStatus.PENDING, nullable=False)
    error_message = Column(Text, nullable=True)
    
    # Metadata
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
    
    # Relationships
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    user = relationship("User", back_populates="tts_audios")
    
    def __repr__(self) -> str:
        return f"<TTSAudio {self.id} - {self.status} - {self.language}>"
    
    def to_dict(self) -> dict:
        """Convert the TTS audio to a dictionary."""
        return {
            "id": self.id,
            "text": self.text,
            "audio_path": self.audio_path,
            "language": self.language,
            "status": self.status.value,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "user_id": self.user_id
        }
