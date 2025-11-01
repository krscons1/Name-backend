from sqlalchemy import Column, Integer, String, ForeignKey, Text, Enum
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from enum import Enum as PyEnum

from app.db.base import Base

class NameVariantType(str, PyEnum):
    """Types of name variants."""
    SPELLING = "spelling"
    PHONETIC = "phonetic"
    TRANSLITERATION = "transliteration"
    NICKNAME = "nickname"
    ABBREVIATION = "abbreviation"
    OTHER = "other"

# Create a list of enum values for SQLAlchemy's Enum
NAME_VARIANT_TYPES = [e.value for e in NameVariantType]

class NameVariant(Base):
    """Model for storing different variants of names."""
    __tablename__ = "name_variants"
    __table_args__ = {'extend_existing': True}  # Allow table redefinition
    
    id = Column(Integer, primary_key=True, index=True)
    name_entry_id = Column(Integer, ForeignKey("name_entries.id", ondelete="CASCADE"), nullable=False)
    variant_text = Column(String(255), nullable=False)
    variant_type = Column(Enum(*NAME_VARIANT_TYPES, name="variant_type"), default=NameVariantType.SPELLING.value)
    language = Column(String(10), nullable=True)  # ISO 639-1 language code
    confidence = Column(Integer, default=100)  # 0-100 confidence score
    metadata_ = Column("metadata", Text, nullable=True)  # JSON string for additional data
    
    # Relationship
    name_entry = relationship("NameEntry", back_populates="variants")
    
    def __repr__(self):
        return f"<NameVariant(id={self.id}, variant='{self.variant_text}', type='{self.variant_type}')>"

# Add this to handle table redefinition
try:
    NameVariant
except NameError:
    from sqlalchemy import inspect
    if 'name_variants' in inspect(Base.metadata).tables:
        NameVariant = Base.metadata.tables['name_variants']
