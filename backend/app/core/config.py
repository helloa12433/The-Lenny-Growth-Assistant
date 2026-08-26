from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql://postgres:password@localhost:5433/lenny_growth"

    # LLM Settings
    MODEL_PROVIDER: str = "ollama"  # 'ollama', 'anthropic'
    ANTHROPIC_API_KEY: Optional[str] = None
    OLLAMA_MODEL: str = "llama3.2:1b"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    
    # RAG Settings
    RETRIEVAL_THRESHOLD: float = 0.5  # Cosine distance threshold for "Insufficient Evidence"
    EMBEDDING_MODEL: str = "nomic-embed-text" # Default embedding model for Ollama

    class Config:
        env_file = ".env"

settings = Settings()
