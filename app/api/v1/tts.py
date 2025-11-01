from fastapi import APIRouter, Depends, HTTPException, status, Response, Header
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List, Optional
import os
import uuid
from datetime import datetime

from app.db.base import get_db
from app.models import TTSAudio, User, NameEntry
from app.schemas.tts_schemas import TTSRequest, BatchTTSRequest, TTSResponse
from app.core.security import get_current_user
from app.services.tts_service import generate_tts_audio, get_tts_audio_path
from app.core.config import settings

router = APIRouter(prefix="/tts", tags=["Text-to-Speech"])

@router.post("/generate", response_model=TTSResponse, status_code=status.HTTP_201_CREATED)
async def generate_tts(
    tts_request: TTSRequest,
    current_user: user_schemas.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Generate TTS audio for a given text.
    
    - **text**: Text to convert to speech
    - **language**: Language code (e.g., 'en', 'es', 'fr')
    - **voice_id**: Optional voice ID to use
    - **name_id**: Optional name ID to associate with this audio
    """
    try:
        # Generate a unique filename
        audio_id = str(uuid.uuid4())
        file_extension = "mp3"  # or get from settings
        filename = f"{audio_id}.{file_extension}"
        filepath = os.path.join(settings.TTS_AUDIO_DIR, filename)
        
        # Generate the TTS audio file
        audio_url = await generate_tts_audio(
            text=tts_request.text,
            language=tts_request.language,
            voice_id=tts_request.voice_id,
            output_path=filepath
        )
        
        # Save to database
        tts_audio = TTSAudio(
            id=audio_id,
            user_id=current_user.id,
            name_id=tts_request.name_id,
            text=tts_request.text,
            language=tts_request.language,
            voice_id=tts_request.voice_id,
            file_path=filepath,
            file_url=audio_url,
            content_type=f"audio/{file_extension}"
        )
        
        db.add(tts_audio)
        db.commit()
        db.refresh(tts_audio)
        
        return tts_audio
        
    except Exception as e:
        # Clean up file if it was created
        if 'filepath' in locals() and os.path.exists(filepath):
            os.remove(filepath)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate TTS: {str(e)}"
        )

@router.get("/{audio_id}")
async def get_tts_audio(
    audio_id: str,
    current_user: user_schemas.User = Depends(get_current_user),
    db: Session = Depends(get_db),
    range: Optional[str] = Header(None)
):
    """
    Get a TTS audio file by ID with support for byte-range requests.
    """
    tts_audio = db.query(TTSAudio).filter(TTSAudio.id == audio_id).first()
    if not tts_audio:
        raise HTTPException(status_code=404, detail="Audio not found")
    
    # Check permissions (only the owner or admin can access)
    if not current_user.is_superuser and tts_audio.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to access this resource")
    
    # Get the file path and check if it exists
    file_path = get_tts_audio_path(tts_audio.file_path)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Audio file not found")
    
    # Handle byte-range requests for streaming
    file_size = os.path.getsize(file_path)
    start, end = 0, file_size - 1
    
    if range:
        # Parse range header
        range_parts = range.strip().lower().split('=')[1]
        start, end = map(int, range_parts.split('-'))
        end = min(end, file_size - 1)
        
        # Create a partial content response
        content_length = end - start + 1
        headers = {
            'Content-Range': f'bytes {start}-{end}/{file_size}',
            'Accept-Ranges': 'bytes',
            'Content-Length': str(content_length),
            'Content-Type': tts_audio.content_type
        }
        
        return FileResponse(
            file_path,
            headers=headers,
            media_type=tts_audio.content_type,
            status_code=206
        )
    
    # Full file response
    return FileResponse(
        file_path,
        media_type=tts_audio.content_type,
        filename=f"tts_{audio_id}.{tts_audio.content_type.split('/')[-1]}"
    )

@router.post("/batch", response_model=List[TTSResponse], status_code=status.HTTP_201_CREATED)
async def batch_generate_tts(
    batch_request: BatchTTSRequest,
    current_user: user_schemas.User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Generate TTS audio for multiple texts in a single request.
    
    - **requests**: List of TTS requests
    - **language**: Default language for all requests (can be overridden per request)
    - **voice_id**: Default voice ID for all requests (can be overridden per request)
    """
    results = []
    
    for req in batch_request.requests:
        try:
            # Use request-specific language/voice or fall back to batch defaults
            language = req.language or batch_request.language
            voice_id = req.voice_id or batch_request.voice_id
            
            # Generate TTS for this request
            audio_id = str(uuid.uuid4())
            file_extension = "mp3"
            filename = f"{audio_id}.{file_extension}"
            filepath = os.path.join(settings.TTS_AUDIO_DIR, filename)
            
            audio_url = await generate_tts_audio(
                text=req.text,
                language=language,
                voice_id=voice_id,
                output_path=filepath
            )
            
            # Save to database
            tts_audio = TTSAudio(
                id=audio_id,
                user_id=current_user.id,
                name_id=req.name_id,
                text=req.text,
                language=language,
                voice_id=voice_id,
                file_path=filepath,
                file_url=audio_url,
                content_type=f"audio/{file_extension}"
            )
            
            db.add(tts_audio)
            db.commit()
            db.refresh(tts_audio)
            
            results.append(tts_audio)
            
        except Exception as e:
            # Log the error but continue with other requests
            logger.error(f"Error generating TTS for text '{req.text}': {str(e)}")
            
            # Create an error response for this item
            results.append({
                "error": str(e),
                "text": req.text,
                "success": False
            })
    
    return results
