from typing import Optional, Dict, Any
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from fastapi import HTTPException, status

from app.config import settings

class GoogleOAuth:
    """Google OAuth2.0 authentication utilities."""
    
    @staticmethod
    async def verify_google_token(id_token_str: str) -> Dict[str, Any]:
        """
        Verify a Google ID token and return the decoded token.
        
        Args:
            id_token_str: The ID token string from Google Sign-In
            
        Returns:
            Decoded token payload if verification is successful
            
        Raises:
            HTTPException: If token verification fails
        """
        try:
            # Verify the token
            id_info = id_token.verify_oauth2_token(
                id_token_str,
                google_requests.Request(),
                settings.GOOGLE_CLIENT_ID,
                clock_skew_in_seconds=10  # Allow 10 seconds of clock skew
            )
            
            # Check the token's audience
            if id_info['aud'] != settings.GOOGLE_CLIENT_ID:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid token audience"
                )
                
            return id_info
            
        except ValueError as e:
            # Invalid token
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid token: {str(e)}"
            )
        except Exception as e:
            # Other errors
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error verifying Google token: {str(e)}"
            )
    
    @staticmethod
    def get_google_user_info(token_info: Dict[str, Any]) -> Dict[str, str]:
        """
        Extract user information from Google token.
        
        Args:
            token_info: Decoded Google token
            
        Returns:
            Dictionary with user information
        """
        return {
            'email': token_info.get('email'),
            'full_name': token_info.get('name', ''),
            'google_sub': token_info['sub'],  # Google's unique user ID
            'email_verified': token_info.get('email_verified', False),
            'picture': token_info.get('picture', '')
        }
