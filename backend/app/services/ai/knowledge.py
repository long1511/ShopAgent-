from functools import lru_cache

from app.core.config import get_settings
from app.services.ai.embeddings import Embedder, HashingEmbedder, OpenAIEmbedder
from app.services.ai.rag import KnowledgeBase


def build_embedder() -> Embedder:
    settings = get_settings()
    if settings.llm_provider == "openai" and settings.openai_api_key:
        return OpenAIEmbedder(settings.openai_api_key)
    return HashingEmbedder()


@lru_cache
def get_knowledge_base() -> KnowledgeBase:
    """Built once per process: the policy documents are small and change only with a deploy."""
    return KnowledgeBase(build_embedder(), min_score=get_settings().rag_min_score)
