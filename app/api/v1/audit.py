from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc, func

from app.db.base import get_db
from app.models import AuditLog, User
from app.schemas.audit_schemas import AuditLogResponse, AuditLogListResponse, AuditStatsResponse
from app.core.security import get_current_user
from app.core.logger import get_logger

router = APIRouter(prefix="/audit", tags=["Audit"])
logger = get_logger(__name__)

# Helper function to check if user is admin
async def get_admin_user(current_user: User = Depends(get_current_user)):
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    return current_user

@router.get("/logs", response_model=AuditLogListResponse)
async def get_audit_logs(
    skip: int = 0,
    limit: int = 100,
    user_id: Optional[int] = None,
    action: Optional[str] = None,
    resource_type: Optional[str] = None,
    resource_id: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """
    Get audit logs with filtering options.
    
    - **skip**: Number of records to skip for pagination
    - **limit**: Maximum number of records to return (1-1000)
    - **user_id**: Filter by user ID
    - **action**: Filter by action type (e.g., 'create', 'update', 'delete')
    - **resource_type**: Filter by resource type (e.g., 'user', 'name', 'tts')
    - **resource_id**: Filter by resource ID
    - **start_date**: Filter logs after this date
    - **end_date**: Filter logs before this date
    """
    try:
        # Ensure limit is reasonable
        limit = min(1000, max(1, limit))
        
        # Build query
        query = db.query(AuditLog)
        
        # Apply filters
        if user_id is not None:
            query = query.filter(AuditLog.user_id == user_id)
        if action:
            query = query.filter(AuditLog.action == action)
        if resource_type:
            query = query.filter(AuditLog.resource_type == resource_type)
        if resource_id:
            query = query.filter(AuditLog.resource_id == resource_id)
        if start_date:
            query = query.filter(AuditLog.created_at >= start_date)
        if end_date:
            # Add 1 day to include the entire end date
            end_date = end_date + timedelta(days=1)
            query = query.filter(AuditLog.created_at < end_date)
        
        # Get total count for pagination
        total = query.count()
        
        # Apply pagination and order
        logs = query.order_by(desc(AuditLog.created_at))\
                  .offset(skip).limit(limit).all()
        
        return {
            "items": logs,
            "total": total,
            "skip": skip,
            "limit": limit
        }
        
    except Exception as e:
        logger.error(f"Error getting audit logs: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve audit logs"
        )

@router.get("/logs/{log_id}", response_model=AuditLogResponse)
async def get_audit_log(
    log_id: int,
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """
    Get a specific audit log by ID.
    """
    log = db.query(AuditLog).filter(AuditLog.id == log_id).first()
    if not log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audit log not found"
        )
    return log

@router.get("/stats", response_model=Dict[str, Any])
async def get_audit_stats(
    days: int = Query(30, ge=1, le=365, description="Number of days to include in stats"),
    current_user: User = Depends(get_admin_user),
    db: Session = Depends(get_db)
):
    """
    Get audit statistics.
    
    - **days**: Number of days to include in statistics (1-365)
    """
    try:
        # Calculate date range
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)
        
        # Get total logs
        total_logs = db.query(func.count(AuditLog.id)).scalar()
        
        # Get logs by action type
        actions = db.query(
            AuditLog.action,
            func.count(AuditLog.id).label('count')
        ).group_by(AuditLog.action).all()
        
        # Get logs by resource type
        resources = db.query(
            AuditLog.resource_type,
            func.count(AuditLog.id).label('count')
        ).group_by(AuditLog.resource_type).all()
        
        # Get logs by user
        top_users = db.query(
            AuditLog.user_id,
            User.email,
            func.count(AuditLog.id).label('count')
        ).join(
            User, User.id == AuditLog.user_id
        ).group_by(
            AuditLog.user_id, User.email
        ).order_by(
            func.count(AuditLog.id).desc()
        ).limit(10).all()
        
        # Get daily activity
        daily_activity = db.query(
            func.date(AuditLog.created_at).label('date'),
            func.count(AuditLog.id).label('count')
        ).filter(
            AuditLog.created_at >= start_date
        ).group_by(
            func.date(AuditLog.created_at)
        ).order_by(
            func.date(AuditLog.created_at)
        ).all()
        
        return {
            "total_logs": total_logs,
            "time_period": {
                "start_date": start_date,
                "end_date": end_date,
                "days": days
            },
            "by_action": [{"action": a, "count": c} for a, c in actions],
            "by_resource": [{"resource": r, "count": c} for r, c in resources],
            "top_users": [{"user_id": u, "email": e, "count": c} for u, e, c in top_users],
            "daily_activity": [{"date": d, "count": c} for d, c in daily_activity]
        }
        
    except Exception as e:
        logger.error(f"Error getting audit stats: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve audit statistics"
        )
