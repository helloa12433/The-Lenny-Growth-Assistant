import abc
import httpx
from typing import List
from app.core.config import settings

class EmbeddingProvider(abc.ABC):
    @abc.abstractmethod
    def embed_text(self, text: str) -> List[float]:
        """Generate an embedding vector for the given text."""
        pass

class OllamaEmbedder(EmbeddingProvider):
    def __init__(self, model_name: str = None):
        self.model_name = model_name or settings.EMBEDDING_MODEL
        self.base_url = f"{settings.OLLAMA_BASE_URL}/api/embeddings"
        self.client = httpx.Client(timeout=30.0)

    def embed_text(self, text: str) -> List[float]:
        try:
            response = self.client.post(
                self.base_url,
                json={"model": self.model_name, "prompt": text}
            )
            response.raise_for_status()
            data = response.json()
            return data.get("embedding", [])
        except Exception as e:
            # In a real system, we'd log this properly
            print(f"Error generating embedding with Ollama: {e}")
            raise

def get_embedder() -> EmbeddingProvider:
    # We could add conditional logic here to return a CloudEmbedder if MODEL_PROVIDER != "ollama"
    # But for Phase 2, we default to Ollama to meet the mandatory local requirement.
    return OllamaEmbedder()
