# This file makes the models directory a Python package

# Import all models here to make them available when importing from app.models
from .base import Base
from .user import User, UserRole, UserProvider
from .name_entry import NameEntry, NameVariant
from .tts_audio import TTSAudio, TTSStatus
from .audit_log import AuditLog

# This will make it easier to import all models with: from app.models import *
__all__ = [
    'Base',
    'User',
    'UserRole',
    'UserProvider',
    'NameEntry',
    'NameVariant',
    'TTSAudio',
    'TTSStatus',
    'AuditLog'
]
