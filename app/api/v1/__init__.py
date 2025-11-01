# This file makes the v1 directory a Python package.

from fastapi import APIRouter

from app.api.v1 import auth, names, users

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(names.router, prefix="/names", tags=["names"])
