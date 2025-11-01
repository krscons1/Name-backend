from datetime import datetime
from typing import List, Optional, Dict, Any
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.models.base import Base


class NameEntry(Base):
    """
    Model for storing canonical names and their variants.
    """
    __tablename__ = "name_entries"
    __table_args__ = {'extend_existing': True}  # Allow table redefinition
    
    id = Column(Integer, primary_key=True, index=True)
    canonical_name = Column(String(255), nullable=False, index=True)
    language = Column(String(10), default="en", nullable=False, index=True)
    gender = Column(String(20), nullable=True, index=True)
    origin = Column(String(100), nullable=True)
    meaning = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    metadata_ = Column("metadata", JSON, nullable=True)  # Additional metadata as JSON
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
    
    # Relationships
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_by_user = relationship("User", back_populates="name_entries")
    variants = relationship("NameVariant", back_populates="name_entry", cascade="all, delete-orphan")
    
    def __repr__(self) -> str:
        return f"<NameEntry(id={self.id}, name='{self.canonical_name}', language='{self.language}')>"
    
    def to_dict(self, include_variants: bool = True) -> Dict[str, Any]:
        """Convert the name entry to a dictionary."""
        result = {
            "id": self.id,
            "canonical_name": self.canonical_name,
            "language": self.language,
            "gender": self.gender,
            "origin": self.origin,
            "meaning": self.meaning,
            "is_active": self.is_active,
            "metadata": self.metadata_ or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "created_by": self.created_by
        }
        
        if include_variants and hasattr(self, 'variants'):
            result["variants"] = [variant.to_dict() for variant in self.variants]
            
        return result
    
    @classmethod
    def search(
        cls, 
        db, 
        query: str, 
        language: Optional[str] = None,
        limit: int = 10,
        offset: int = 0
    ) -> List['NameEntry']:
        """Search for names matching the query."""
        q = db.query(cls).filter(
            cls.is_active == True,
            cls.canonical_name.ilike(f"%{query}%")
        )
        
        if language:
            q = q.filter(cls.language == language)
            
        return q.order_by(cls.canonical_name).offset(offset).limit(limit).all()


class NameVariant(Base):
    """
    Model for storing variants of canonical names.
    """
    __tablename__ = "name_variants"
    __table_args__ = {'extend_existing': True}  # Allow table redefinition
    
    id = Column(Integer, primary_key=True, index=True)
    variant = Column(String(255), nullable=False, index=True)
    language = Column(String(10), default="en", nullable=False, index=True)
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())
    
    # Relationships
    name_id = Column(Integer, ForeignKey("name_entries.id"), nullable=False)
    name_entry = relationship("NameEntry", back_populates="variants")
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    def __repr__(self) -> str:
        return f"<NameVariant(id={self.id}, variant='{self.variant}', name_id={self.name_id})>"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert the name variant to a dictionary."""
        return {
            "id": self.id,
            "variant": self.variant,
            "language": self.language,
            "is_active": self.is_active,
            "name_id": self.name_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "created_by": self.created_by
        }
