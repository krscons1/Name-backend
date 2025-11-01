from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, Enum, Float
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from enum import Enum as PyEnum
import uuid

from .base import Base

class UserRole(str, PyEnum):
    USER = "user"
    ADMIN = "admin"

class UserProvider(str, PyEnum):
    LOCAL = "local"
    GOOGLE = "google"

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=True)
    hashed_password = Column(String(255), nullable=True)  # Nullable for OAuth users
    is_active = Column(Boolean, default=True)
    role = Column(Enum(UserRole), default=UserRole.USER, nullable=False)
    provider = Column(Enum(UserProvider), default=UserProvider.LOCAL, nullable=False)
    google_sub = Column(String(255), unique=True, nullable=True)  # Google's unique identifier
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    name_entries = relationship("NameEntry", back_populates="created_by_user")
    audio_records = relationship("AudioRecord", back_populates="user")

class NameEntry(Base):
    __tablename__ = "name_entries"

    id = Column(Integer, primary_key=True, index=True)
    canonical_name_en = Column(String(255), nullable=False, index=True)
    canonical_native = Column(String(255), nullable=False, index=True)
    language = Column(String(10), nullable=False, index=True)  # ISO language code
    meaning = Column(Text, nullable=True)
    origin = Column(String(255), nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationships
    created_by_user = relationship("User", back_populates="name_entries")
    variants = relationship("NameVariant", back_populates="name_entry")
    audio_records = relationship("AudioRecord", back_populates="name_entry")

class VariantType(str, PyEnum):
    TRANSLITERATION = "transliteration"
    MISSPELLING = "misspelling"
    PHONETIC = "phonetic"

class NameVariant(Base):
    __tablename__ = "name_variants"

    id = Column(Integer, primary_key=True, index=True)
    name_entry_id = Column(Integer, ForeignKey("name_entries.id"), nullable=False)
    variant_text = Column(String(255), nullable=False, index=True)
    variant_language = Column(String(10), nullable=False)  # ISO language code
    variant_type = Column(Enum(VariantType), nullable=False)
    confidence_hint = Column(Float, nullable=True)  # Optional confidence score (0-1)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    name_entry = relationship("NameEntry", back_populates="variants")

class AudioRecord(Base):
    __tablename__ = "audio_records"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name_entry_id = Column(Integer, ForeignKey("name_entries.id"), nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    input_text = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)
    language = Column(String(10), nullable=False)  # ISO language code
    tts_provider = Column(String(50), nullable=False)  # e.g., 'gtts', 'google', 'azure'
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    name_entry = relationship("NameEntry", back_populates="audio_records")
    user = relationship("User", back_populates="audio_records")
