from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.health import router as health_router
from app.api.sessions import router as sessions_router

from contextlib import asynccontextmanager
from sqlalchemy import text
from app.core.database import engine, Base
import app.models  # This ensures all models are imported and registered in Base.metadata

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialize database tables on startup
    with engine.begin() as conn:
        # Ensure pgvector extension exists before creating tables (requires superuser or trusted extension)
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
    
    # Create all tables (idempotent)
    Base.metadata.create_all(bind=engine)
    
    yield
    # Shutdown logic if needed

app = FastAPI(
    title="Lenny Growth Assistant API",
    description="Backend for the Lenny Growth Assistant conversational AI.",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for the React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router, prefix="/api", tags=["health"])
app.include_router(sessions_router, prefix="/api", tags=["sessions"])

@app.get("/")
def read_root():
    return {"message": "Welcome to the Lenny Growth Assistant API"}
