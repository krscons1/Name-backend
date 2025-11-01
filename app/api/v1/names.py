from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional

from app.core.security import get_current_user
from app.db.database import get_db
from app.schemas import name_schemas, user_schemas
from app.services.name_matcher import NameMatcher, MatchResult
from app.models import User, NameEntry, NameVariant
from app.config import settings
import logging
from datetime import datetime
from fastapi.responses import Response

router = APIRouter(prefix="/names", tags=["Names"])
logger = logging.getLogger(__name__)

# Initialize name matcher with sample data (in production, load from database)
SAMPLE_NAMES = [
    ("John Doe", {"origin": "English", "gender": "male"}),
    ("Jane Smith", {"origin": "English", "gender": "female"}),
    ("Juan Pérez", {"origin": "Spanish", "gender": "male"}),
    ("Jean Dupont", {"origin": "French", "gender": "male"}),
    ("Jan Kowalski", {"origin": "Polish", "gender": "male"}),
]

name_matcher = NameMatcher(SAMPLE_NAMES)

@router.post("/correct", response_model=name_schemas.NameCorrectionResponse)
async def correct_name(
    request: name_schemas.NameCorrectionRequest,
    current_user: user_schemas.User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> name_schemas.NameCorrectionResponse:
    """
    Correct a name using fuzzy matching and phonetic algorithms.
    
    - **name**: The name to correct
    - **language**: Language code (e.g., 'en', 'es', 'fr')
    - **include_alternatives**: Whether to include alternative suggestions
    """
    try:
        # Get matches from the name matcher
        matches = name_matcher.find_matches(
            query=request.name,
            limit=5  # Get top 5 matches
        )
        
        if not matches:
            return name_schemas.NameCorrectionResponse(
                input=request.name,
                corrected_name=request.name,
                confidence=0.0,
                is_corrected=False,
                suggestions=[]
            )
        
        # Get the best match
        best_match = matches[0]
        
        # Prepare suggestions if requested
        suggestions = []
        if request.include_alternatives and len(matches) > 1:
            suggestions = [
                name_schemas.NameSuggestion(
                    name=match.matched_name,
                    score=match.score,
                    is_phonetic_match=match.is_phonetic_match,
                    metadata=match.metadata
                )
                for match in matches[1:6]  # Get up to 5 alternative suggestions
            ]
        
        return name_schemas.NameCorrectionResponse(
            input=request.name,
            corrected_name=best_match.matched_name,
            confidence=best_match.score,
            is_corrected=not best_match.is_exact_match,
            suggestions=suggestions,
            metadata=best_match.metadata or {}
        )
        
    except Exception as e:
        logger.error(f"Error correcting name '{request.name}': {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing name: {str(e)}"
        )

@router.post("/correct/batch", response_model=name_schemas.BatchNameCorrectionResponse)
async def correct_names_batch(
    request: name_schemas.BatchNameCorrectionRequest,
    current_user: user_schemas.User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> name_schemas.BatchNameCorrectionResponse:
    """
    Correct multiple names in a single request.
    
    - **names**: List of names to correct
    - **language**: Language code (e.g., 'en', 'es', 'fr')
    - **include_alternatives**: Whether to include alternative suggestions
    """
    try:
        results = []
        for name in request.names:
            # Reuse the single correction endpoint logic
            correction = await correct_name(
                name_schemas.NameCorrectionRequest(
                    name=name,
                    language=request.language,
                    include_alternatives=request.include_alternatives
                ),
                current_user=current_user,
                db=db
            )
            results.append(correction)
            
        return name_schemas.BatchNameCorrectionResponse(results=results)
        
    except Exception as e:
        logger.error(f"Error in batch name correction: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing batch request: {str(e)}"
        )

@router.get("/{name_id}", response_model=name_schemas.NameEntryResponse)
async def get_name(
    name_id: int,
    current_user: user_schemas.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Get details for a specific name entry by ID.
    """
    name_entry = db.query(NameEntry).filter(NameEntry.id == name_id).first()
    if not name_entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Name not found"
        )
    return name_entry

@router.get("/search", response_model=List[name_schemas.NameEntryResponse])
async def search_names(
    query: str,
    language: Optional[str] = None,
    limit: int = 10,
    min_confidence: float = 0.5,
    current_user: user_schemas.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Search for names matching the query.
    
    - **query**: The search query
    - **language**: Optional language filter (e.g., 'en', 'ta', 'hi')
    - **limit**: Maximum number of results to return (1-100)
    - **min_confidence**: Minimum confidence score (0-1) for matches
    """
    # Validate inputs
    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Limit must be between 1 and 100"
        )
        
    if min_confidence < 0 or min_confidence > 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Confidence must be between 0 and 1"
        )
    
    try:
        # Convert min_confidence to 0-100 range for the matcher
        min_score = min_confidence * 100
        
        # Get matches from the name matcher
        matches = name_matcher.find_matches(
            query=query,
            limit=limit
        )
        
        # Filter by minimum confidence
        matches = [m for m in matches if m.score >= min_score]
        
        # Convert to response format
        results = []
        for match in matches:
            # In a real implementation, you would look up the full name entry from the database
            # Here we're just returning a simplified response
            results.append({
                "id": match.metadata.get("id") if match.metadata else None,
                "canonical_name": match.matched_name,
                "metadata": match.metadata or {},
                "score": match.score / 100.0,  # Convert back to 0-1 range
                "is_phonetic_match": match.is_phonetic_match
            })
            
        return results
        
    except Exception as e:
        logger.error(f"Error searching names: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error processing search request"
        )

@router.get("/", response_model=List[name_schemas.NameEntryResponse])
async def list_names(
    skip: int = 0,
    limit: int = 100,
    language: Optional[str] = None,
    current_user: user_schemas.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    List all name entries with pagination.
    
    - **skip**: Number of records to skip for pagination
    - **limit**: Maximum number of records to return (1-1000)
    - **language**: Optional language filter (e.g., 'en', 'ta', 'hi')
    """
    # Ensure limit is reasonable
    limit = min(1000, max(1, limit))
    
    # Build query
    query = db.query(NameEntry)
    if language:
        query = query.filter(NameEntry.language == language)
    
    # Apply pagination and execute
    names = query.offset(skip).limit(limit).all()
    return names

@router.put("/{name_id}", response_model=name_schemas.NameEntryResponse)
async def update_name(
    name_id: int,
    name_data: name_schemas.NameEntryUpdate,
    current_user: user_schemas.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Update a name entry.
    
    - **canonical_name**: Updated canonical name
    - **language**: Updated language code
    - **metadata**: Updated metadata dictionary
    """
    # Check if user has admin privileges
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    # Get the existing name entry
    name_entry = db.query(NameEntry).filter(NameEntry.id == name_id).first()
    if not name_entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Name not found"
        )
    
    # Update fields if provided
    update_data = name_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(name_entry, field, value)
    
    # Update timestamps
    name_entry.updated_at = datetime.utcnow()
    
    db.add(name_entry)
    db.commit()
    db.refresh(name_entry)
    
    # Update the name in the matcher if it exists
    if name_matcher:
        name_matcher.update_name(
            name_entry.canonical_name,
            {
                "id": name_entry.id,
                "language": name_entry.language,
                **name_entry.metadata
            }
        )
    
    return name_entry

@router.delete("/{name_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_name(
    name_id: int,
    current_user: user_schemas.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Delete a name entry.
    
    - **name_id**: ID of the name entry to delete
    """
    # Check if user has admin privileges
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    # Get the name entry
    name_entry = db.query(NameEntry).filter(NameEntry.id == name_id).first()
    if not name_entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Name not found"
        )
    
    # Remove from the name matcher if it exists
    if name_matcher:
        name_matcher.remove_name(name_entry.canonical_name)
    
    # Delete the name entry
    db.delete(name_entry)
    db.commit()
    
    return Response(status_code=status.HTTP_204_NO_CONTENT)

@router.post("/", status_code=status.HTTP_201_CREATED, response_model=name_schemas.NameEntryResponse)
async def create_name(
    name_data: name_schemas.NameEntryCreate,
    current_user: user_schemas.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Create a new name entry (admin only).
    
    - **canonical_name**: Standard name in its original script
    - **language**: Language code (e.g., 'en', 'ta', 'hi')
    - **metadata**: Additional metadata about the name
    - **variants**: List of name variants
    """
    # Check if user has admin privileges
    if current_user.role not in ["admin", "superuser"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    try:
        # Check if name already exists
        existing_name = db.query(NameEntry).filter(
            NameEntry.canonical_name == name_data.canonical_name,
            NameEntry.language == name_data.language
        ).first()
        
        if existing_name:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Name already exists"
            )
        
        # Create new name entry
        name_entry = NameEntry(
            canonical_name=name_data.canonical_name,
            language=name_data.language,
            metadata=name_data.metadata or {},
            created_by=current_user.id
        )
        
        # Add variants if provided
        if name_data.variants:
            for variant in name_data.variants:
                name_variant = NameVariant(
                    variant_text=variant.variant_text,
                    variant_type=variant.variant_type,
                    language=variant.language or name_data.language,
                    metadata=variant.metadata or {}
                )
                name_entry.variants.append(name_variant)
        
        # Add to database
        db.add(name_entry)
        db.commit()
        db.refresh(name_entry)
        
        # Update the name matcher with the new entry
        name_matcher.add_name(
            name_entry.canonical_name,
            {
                "id": name_entry.id,
                "language": name_entry.language,
                **name_entry.metadata
            }
        )
        
        return name_entry
        
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Error creating name: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error creating name entry"
        )
