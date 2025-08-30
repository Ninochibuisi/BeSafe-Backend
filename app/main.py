from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
import os
from dotenv import load_dotenv

from .api import auth, sessions, therapists, exports, chat, journal
from app.utils.db import engine, Base
from app.config import settings

load_dotenv()

# Initialize Sentry for error tracking
if settings.SENTRY_DSN:
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        integrations=[
            FastApiIntegration(auto_enabling_integrations=False),
            SqlalchemyIntegration(),
        ],
        traces_sample_rate=0.1,
        environment=settings.ENVIRONMENT,
    )

app = FastAPI(
    title="BeSafe AI API",
    description="Mental health companion backend API",
    version="1.0.0",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None
)

# CORS middleware - Fixed for Vercel deployment
allowed_origins = [
    "http://localhost:3000",
    "http://localhost:5173",
    "https://besafe-ai.vercel.app",
    "https://besafe-ai-git-main.vercel.app",
    "https://besafe-ai-git-develop.vercel.app",
]

# Add custom frontend URL if provided
if settings.FRONTEND_URL:
    allowed_origins.append(settings.FRONTEND_URL)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Create database tables
@app.on_event("startup")
async def startup_event():
    try:
        Base.metadata.create_all(bind=engine)
        print("Database tables created successfully")
    except Exception as e:
        print(f"Error creating database tables: {e}")
        if settings.ENVIRONMENT == "production":
            raise e

# Health check endpoint
@app.get("/health")
async def health_check():
    return {
        "status": "healthy", 
        "service": "BeSafe AI API",
        "environment": settings.ENVIRONMENT,
        "version": "1.0.0"
    }

# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    if settings.DEBUG:
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "error": str(exc)}
        )
    else:
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error"}
        )

# Include API routers
app.include_router(auth.router, tags=["Authentication"])
app.include_router(sessions.router, tags=["Sessions"])
app.include_router(therapists.router, tags=["Therapists"])
app.include_router(exports.router, tags=["Exports"])
app.include_router(chat.router, tags=["Chat"])
app.include_router(journal.router, tags=["Journal"])

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app, 
        host="0.0.0.0", 
        port=int(os.getenv("PORT", 8000)),
        log_level="info" if settings.ENVIRONMENT == "production" else "debug"
    )
