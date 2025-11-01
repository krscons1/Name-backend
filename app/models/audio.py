from datetime import datetime
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.db.base import Base

# Check if the table is already defined to prevent redefinition
try:
    class AudioRecord(Base):
        __tablename__ = "audio_records"
        __table_args__ = {'extend_existing': True}  # Allow table redefinition
        
        id = Column(Integer, primary_key=True, index=True)
        file_path = Column(String, nullable=False)
        file_name = Column(String, nullable=False)
        mime_type = Column(String, nullable=False)
        duration = Column(Integer)  # Duration in seconds
        text = Column(Text)  # Optional: Transcribed text
        created_at = Column(DateTime(timezone=True), server_default=func.now())
        updated_at = Column(DateTime(timezone=True), onupdate=func.now())
        
        # Use string-based relationship to avoid circular imports
        name_entries = relationship("NameEntry", back_populates="audio_record")
        
        def __repr__(self):
            return f"<AudioRecord(id={self.id}, file_name='{self.file_name}')>"

except Exception as e:
    # If the table is already defined, just use the existing one
    from sqlalchemy import inspect
    if 'audio_records' in inspect(Base.metadata).tables:
        AudioRecord = Base.metadata.tables['audio_records']
    else:
        raise e
