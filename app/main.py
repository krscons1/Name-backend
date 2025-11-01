from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
import os
from pathlib import Path

from app.config import settings
from app.api.v1 import auth, names, users

# Create FastAPI app
app = FastAPI(
    title="Name Correction API",
    description="API for name correction with authentication and TTS support",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Setup CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for audio
os.makedirs("static/audio", exist_ok=True)
app.mount("/static", StaticFiles(directory="static"), name="static")

# Include API routers
app.include_router(auth.router, prefix="/api/v1/auth", tags=["Authentication"])
app.include_router(users.router, prefix="/api/v1/users", tags=["Users"])
app.include_router(names.router, prefix="/api/v1/names", tags=["Names"])

@app.get("/")
async def root():
    """Root endpoint that provides basic API information."""
    return {
        "message": "Welcome to the Name Correction API",
        "docs": "/docs",
        "version": "0.1.0"
    }

@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring."""
    return {"status": "healthy"}

# Create necessary directories on startup
@app.on_event("startup")
async def startup_event():
    """Initialize application services."""
    # Ensure directories exist
    os.makedirs(settings.AUDIO_DIR, exist_ok=True)

# For development
if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
