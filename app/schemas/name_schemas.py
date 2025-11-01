from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum

class NameVariantType(str, Enum):
    TRANSLITERATION = "transliteration"
    MISSPELLING = "misspelling"
    PHONETIC = "phonetic"

class NameVariantBase(BaseModel):
    variant_text: str
    variant_language: str  # ISO language code
    variant_type: NameVariantType
    confidence_hint: Optional[float] = Field(None, ge=0, le=1)
    notes: Optional[str] = None

class NameVariantCreate(NameVariantBase):
    pass

class NameVariantResponse(NameVariantBase):
    id: int
    created_at: datetime

    class Config:
        orm_mode = True

class NameEntryBase(BaseModel):
    canonical_name_en: str
    canonical_native: str
    language: str  # ISO language code
    meaning: Optional[str] = None
    origin: Optional[str] = None

class NameEntryCreate(NameEntryBase):
    variants: Optional[List[NameVariantCreate]] = []

class NameEntryUpdate(BaseModel):
    canonical_name_en: Optional[str] = None
    canonical_native: Optional[str] = None
    language: Optional[str] = None
    meaning: Optional[str] = None
    origin: Optional[str] = None

class NameEntryResponse(NameEntryBase):
    id: int
    created_by: Optional[int] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    variants: List[NameVariantResponse] = []

    class Config:
        orm_mode = True

class NameCorrectionRequest(BaseModel):
    """Schema for name correction request."""
    name: str = Field(..., description="The name to be corrected")
    language: str = Field("en", description="Language code (ISO 639-1)")
    include_alternatives: bool = Field(True, description="Whether to include alternative suggestions")

class NameSuggestion(BaseModel):
    """Schema for name suggestion in the response."""
    name: str = Field(..., description="Suggested name")
    score: float = Field(..., ge=0, le=100, description="Confidence score (0-100)")
    is_phonetic_match: bool = Field(..., description="Whether this is a phonetic match")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata about the match")

class NameCorrectionResponse(BaseModel):
    """Schema for name correction response."""
    input: str = Field(..., description="Original input name")
    corrected_name: str = Field(..., description="The best matching corrected name")
    confidence: float = Field(..., ge=0, le=100, description="Confidence score of the correction (0-100)")
    is_corrected: bool = Field(..., description="Whether the name was corrected")
    suggestions: List[NameSuggestion] = Field(default_factory=list, description="Alternative suggestions")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata about the match")

class BatchNameCorrectionRequest(BaseModel):
    """Schema for batch name correction request."""
    names: List[str] = Field(..., description="List of names to correct")
    language: str = Field("en", description="Language code (ISO 639-1)")
    include_alternatives: bool = Field(True, description="Whether to include alternative suggestions")

class BatchNameCorrectionResponse(BaseModel):
    """Schema for batch name correction response."""
    results: List[NameCorrectionResponse] = Field(..., description="List of correction results")

class NameSearchRequest(BaseModel):
    query: str
    language: Optional[str] = None
    limit: int = Field(10, ge=1, le=100)
    min_confidence: float = Field(0.5, ge=0, le=1)

class NameSearchResponse(BaseModel):
    results: List[NameEntryResponse]
    total: int
    query: str
    language: Optional[str] = None
