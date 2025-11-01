import os
import uuid
from pathlib import Path
from typing import Optional, Dict, Any, Union
import logging
from gtts import gTTS
from fastapi import HTTPException, status

from app.config import settings
from app.db.models import AudioRecord, NameEntry, User
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

class TTSService:
    """
    Text-to-Speech service for generating audio files from text.
    
    Supports multiple TTS providers with a fallback mechanism.
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.audio_dir = settings.AUDIO_DIR
        self.ensure_audio_dir()
    
    def ensure_audio_dir(self) -> None:
        """Ensure the audio directory exists."""
        os.makedirs(self.audio_dir, exist_ok=True)
    
    def get_audio_path(self, filename: str) -> str:
        """Get the full path to an audio file."""
        return os.path.join(self.audio_dir, filename)
    
    def get_audio_url(self, filename: str) -> str:
        """Get the URL to access an audio file."""
        return f"/static/audio/{filename}"
    
    async def generate_tts(
        self,
        text: str,
        language: str = 'en',
        provider: str = 'gtts',
        name_entry_id: Optional[int] = None,
        user_id: Optional[int] = None
    ) -> AudioRecord:
        """
        Generate TTS audio for the given text.
        
        Args:
            text: The text to convert to speech
            language: Language code (e.g., 'en', 'ta', 'hi')
            provider: TTS provider to use ('gtts', 'google', 'azure')
            name_entry_id: Optional ID of the associated name entry
            user_id: Optional ID of the user requesting the TTS
            
        Returns:
            AudioRecord instance with the generated audio file
        """
        # Generate a unique filename
        filename = f"{uuid.uuid4()}.mp3"
        filepath = self.get_audio_path(filename)
        
        try:
            # Generate TTS based on the provider
            if provider == 'gtts':
                await self._generate_gtts(text, language, filepath)
            elif provider in ['google', 'azure']:
                raise HTTPException(
                    status_code=status.HTTP_501_NOT_IMPLEMENTED,
                    detail=f"{provider.capitalize()} TTS not yet implemented"
                )
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unsupported TTS provider: {provider}"
                )
            
            # Create audio record in the database
            audio_record = AudioRecord(
                name_entry_id=name_entry_id,
                user_id=user_id,
                input_text=text,
                file_path=filename,
                language=language,
                tts_provider=provider
            )
            
            self.db.add(audio_record)
            self.db.commit()
            self.db.refresh(audio_record)
            
            return audio_record
            
        except Exception as e:
            # Clean up the file if it was partially created
            if os.path.exists(filepath):
                os.remove(filepath)
            logger.error(f"Error generating TTS: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to generate TTS: {str(e)}"
            )
    
    async def _generate_gtts(
        self, 
        text: str, 
        language: str, 
        output_path: str
    ) -> None:
        """Generate TTS using gTTS (Google Text-to-Speech)."""
        try:
            tts = gTTS(text=text, lang=language, slow=False)
            tts.save(output_path)
        except Exception as e:
            logger.error(f"gTTS error: {str(e)}")
            raise Exception(f"gTTS generation failed: {str(e)}")
    
    async def get_or_create_audio(
        self,
        text: str,
        language: str = 'en',
        name_entry_id: Optional[int] = None,
        user_id: Optional[int] = None
    ) -> AudioRecord:
        """
        Get an existing audio record or create a new one if it doesn't exist.
        
        This helps avoid generating duplicate audio files for the same text.
        """
        # Try to find an existing audio record
        query = self.db.query(AudioRecord).filter(
            AudioRecord.input_text == text,
            AudioRecord.language == language
        )
        
        if name_entry_id is not None:
            query = query.filter(AudioRecord.name_entry_id == name_entry_id)
        if user_id is not None:
            query = query.filter(AudioRecord.user_id == user_id)
        
        audio_record = query.first()
        
        # If no existing record, create a new one
        if not audio_record:
            audio_record = await self.generate_tts(
                text=text,
                language=language,
                provider='gtts',  # Default to gTTS
                name_entry_id=name_entry_id,
                user_id=user_id
            )
        
        return audio_record
    
    async def get_tts_for_name(
        self,
        name_entry_id: int,
        language: Optional[str] = None,
        user_id: Optional[int] = None
    ) -> AudioRecord:
        """
        Get or generate TTS audio for a name entry.
        
        Args:
            name_entry_id: ID of the name entry
            language: Desired language for the TTS (defaults to name's language)
            user_id: Optional ID of the user requesting the TTS
            
        Returns:
            AudioRecord with the generated or existing audio
        """
        # Get the name entry
        name_entry = self.db.query(NameEntry).filter(NameEntry.id == name_entry_id).first()
        if not name_entry:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Name entry not found"
            )
        
        # Use the name's language if not specified
        if not language:
            language = name_entry.language or 'en'
        
        # Generate the text to speak (use native script if available, otherwise English)
        text_to_speak = name_entry.canonical_native or name_entry.canonical_name_en
        
        # Get or create the audio record
        return await self.get_or_create_audio(
            text=text_to_speak,
            language=language,
            name_entry_id=name_entry_id,
            user_id=user_id
        )
