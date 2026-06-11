import base64
import hashlib
from pathlib import Path

import numpy as np
import requests

from argus.config import Settings


CAPTION_PROMPT = """Caption this first-person wearable-camera image for later memory retrieval.
Include: visible people or objects, place/context, actions, readable text, and anything useful for
answering questions like "where was I", "what did I do", or "where did I put something".
Be concise and factual. If uncertain, say so."""


class CaptionProvider:
    def caption_image(self, image_path: Path) -> str:
        raise NotImplementedError


class EmbeddingProvider:
    dimension: int

    def embed(self, text: str) -> list[float]:
        raise NotImplementedError


class AnswerProvider:
    def answer(self, question: str, context: str) -> str:
        raise NotImplementedError


class FallbackCaptionProvider(CaptionProvider):
    def caption_image(self, image_path: Path) -> str:
        return f"Uncaptioned image captured from wearable camera: {image_path.name}"


class FallbackAnswerProvider(AnswerProvider):
    def answer(self, question: str, context: str) -> str:
        if not context.strip():
            return "I do not have enough memories yet to answer that."
        return (
            "Here is what I found from the stored memories. "
            "I could not run a local language model for synthesis, so I am returning the closest "
            f"evidence directly.\n\nQuestion: {question}\n\n{context}"
        )


class HashEmbeddingProvider(EmbeddingProvider):
    dimension = 384

    def embed(self, text: str) -> list[float]:
        vector = np.zeros(self.dimension, dtype=np.float32)
        words = [word.strip(".,!?;:()[]{}\"'").lower() for word in text.split()]
        for word in filter(None, words):
            digest = hashlib.sha256(word.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dimension
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign
        norm = float(np.linalg.norm(vector))
        if norm:
            vector /= norm
        return vector.tolist()


class OllamaCaptionProvider(CaptionProvider):
    def __init__(self, settings: Settings):
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.ollama_vision_model

    def caption_image(self, image_path: Path) -> str:
        image_b64 = base64.b64encode(image_path.read_bytes()).decode("utf-8")
        response = requests.post(
            f"{self.base_url}/api/generate",
            json={
                "model": self.model,
                "prompt": CAPTION_PROMPT,
                "images": [image_b64],
                "stream": False,
                "options": {"temperature": 0.1},
            },
            timeout=180,
        )
        response.raise_for_status()
        return response.json()["response"].strip()


class OllamaEmbeddingProvider(EmbeddingProvider):
    dimension = 384

    def __init__(self, settings: Settings):
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.ollama_embedding_model

    def embed(self, text: str) -> list[float]:
        response = requests.post(
            f"{self.base_url}/api/embed",
            json={"model": self.model, "input": text},
            timeout=60,
        )
        response.raise_for_status()
        payload = response.json()
        if "embeddings" in payload:
            return payload["embeddings"][0]
        return payload["embedding"]


class OllamaAnswerProvider(AnswerProvider):
    def __init__(self, settings: Settings):
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.ollama_text_model

    def answer(self, question: str, context: str) -> str:
        prompt = f"""You are Argus, a private local memory assistant.
Answer the user's question using only the retrieved memories below.
If the memories do not answer it, say what is missing. Include timestamps when useful.

Retrieved memories:
{context}

Question: {question}
Answer:"""
        response = requests.post(
            f"{self.base_url}/api/generate",
            json={
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0.2},
            },
            timeout=120,
        )
        response.raise_for_status()
        return response.json()["response"].strip()


def build_caption_provider(settings: Settings) -> CaptionProvider:
    if settings.require_ollama or ollama_available(settings):
        return OllamaCaptionProvider(settings)
    return FallbackCaptionProvider()


def build_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.require_ollama or ollama_available(settings):
        return OllamaEmbeddingProvider(settings)
    return HashEmbeddingProvider()


def build_answer_provider(settings: Settings) -> AnswerProvider:
    if settings.require_ollama or ollama_available(settings):
        return OllamaAnswerProvider(settings)
    return FallbackAnswerProvider()


def ollama_available(settings: Settings) -> bool:
    try:
        response = requests.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags", timeout=2)
        return response.ok
    except requests.RequestException:
        return False
