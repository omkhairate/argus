from functools import lru_cache

from argus.config import get_settings
from argus.pipeline import MemoryPipeline
from argus.providers import build_answer_provider, build_caption_provider, build_embedding_provider
from argus.store import MemoryStore


@lru_cache(maxsize=1)
def get_pipeline() -> MemoryPipeline:
    settings = get_settings()
    return MemoryPipeline(
        settings=settings,
        store=MemoryStore(settings.db),
        captions=build_caption_provider(settings),
        embeddings=build_embedding_provider(settings),
        answers=build_answer_provider(settings),
    )
