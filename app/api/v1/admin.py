from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from typing import List, Dict, Any
import logging
from datetime import datetime, timedelta
import csv
import io

from app.db.base import get_db
from app.models import User, NameEntry, TTSAudio, APIAccessLog
from app.schemas.admin_schemas import SystemStats, APIRequestLog, BulkImportRequest
from app.core.security import get_current_user
from app.services.import_service import process_name_import

router = APIRouter(prefix="/admin", tags=["Admin"])

# Helper function to check if user is admin
async def get_admin_user(current_user: User = Depends(get_current_user)):
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    return current_user

@router.get("/stats", response_model=SystemStats)
async def get_system_stats(
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """
    Get system statistics and metrics.
    """
    try:
        # Get total counts
        total_users = db.query(User).count()
        total_names = db.query(NameEntry).count()
        total_tts = db.query(TTSAudio).count()
        
        # Get active users (logged in last 30 days)
        active_users = db.query(User).filter(
            User.last_login >= datetime.utcnow() - timedelta(days=30)
        ).count()
        
        # Get recent activity
        recent_tts = db.query(TTSAudio).order_by(
            TTSAudio.created_at.desc()
        ).limit(10).all()
        
        # Get usage by day for the last 30 days
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        usage_by_day = db.query(
            func.date(APIAccessLog.timestamp).label('date'),
            func.count('*').label('count')
        ).filter(
            APIAccessLog.timestamp >= thirty_days_ago
        ).group_by(
            func.date(APIAccessLog.timestamp)
        ).all()
        
        return {
            "total_users": total_users,
            "active_users": active_users,
            "total_names": total_names,
            "total_tts": total_tts,
            "recent_activity": [
                {
                    "id": tts.id,
                    "text": tts.text[:50] + ("..." if len(tts.text) > 50 else ""),
                    "created_at": tts.created_at,
                    "user_id": tts.user_id
                } for tts in recent_tts
            ],
            "daily_usage": [
                {"date": str(day), "count": count} 
                for day, count in usage_by_day
            ]
        }
        
    except Exception as e:
        logging.error(f"Error getting system stats: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve system statistics"
        )

@router.get("/requests", response_model=List[APIRequestLog])
async def get_api_requests(
    skip: int = 0,
    limit: int = 100,
    user_id: int = None,
    status_code: int = None,
    method: str = None,
    path: str = None,
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """
    Get API request logs with filtering options.
    
    - **skip**: Number of records to skip for pagination
    - **limit**: Maximum number of records to return (1-1000)
    - **user_id**: Filter by user ID
    - **status_code**: Filter by HTTP status code
    - **method**: Filter by HTTP method (GET, POST, etc.)
    - **path**: Filter by request path
    """
    try:
        # Ensure limit is reasonable
        limit = min(1000, max(1, limit))
        
        # Build query
        query = db.query(APIAccessLog)
        
        # Apply filters
        if user_id:
            query = query.filter(APIAccessLog.user_id == user_id)
        if status_code:
            query = query.filter(APIAccessLog.status_code == status_code)
        if method:
            query = query.filter(APIAccessLog.method == method.upper())
        if path:
            query = query.filter(APIAccessLog.path.like(f"%{path}%"))
        
        # Apply pagination and order
        logs = query.order_by(APIAccessLog.timestamp.desc())\
                   .offset(skip).limit(limit).all()
        
        return logs
        
    except Exception as e:
        logging.error(f"Error getting API request logs: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve API request logs"
        )

@router.post("/names/import", status_code=status.HTTP_202_ACCEPTED)
async def import_names(
    file: UploadFile = File(...),
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """
    Bulk import names from a CSV file.
    
    Expected CSV format:
    - canonical_name: The standard name
    - language: Language code (e.g., 'en', 'es')
    - variants: Semicolon-separated list of variants (optional)
    - metadata: JSON string with additional metadata (optional)
    """
    if not file.filename.endswith('.csv'):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only CSV files are supported"
        )
    
    try:
        # Read the file content
        content = await file.read()
        
        # Process the import
        result = await process_name_import(
            content=content,
            user_id=current_user.id,
            db=db
        )
        
        return {
            "message": "Import started",
            "import_id": result.import_id,
            "total_rows": result.total_rows,
            "status": "processing"
        }
        
    except Exception as e:
        logging.error(f"Error importing names: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process import: {str(e)}"
        )

@router.get("/imports/{import_id}")
async def get_import_status(
    import_id: str,
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """
    Get the status of a bulk import.
    """
    # In a real implementation, you would check the status in your database or task queue
    # This is a simplified example
    return {
        "import_id": import_id,
        "status": "completed",  # or "processing", "failed"
        "processed": 100,
        "total": 100,
        "successful": 95,
        "failed": 5,
        "errors": [
            {"row": 42, "error": "Invalid language code"},
            # ... other errors
        ]
    }
