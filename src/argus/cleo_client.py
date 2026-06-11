from dataclasses import dataclass
from typing import Any

import requests


@dataclass
class CleoArgusClient:
    """Small adapter Cleo can use to talk to a running Argus service."""

    base_url: str = "http://127.0.0.1:8000"
    timeout: float = 60.0

    def manifest(self) -> dict[str, Any]:
        response = requests.get(f"{self.base_url.rstrip('/')}/addon/manifest", timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def query_memory(self, query: str, limit: int = 8) -> dict[str, Any]:
        response = requests.post(
            f"{self.base_url.rstrip('/')}/addon/query",
            json={"query": query, "limit": limit},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()

    def recent_memories(self, limit: int = 20) -> list[dict[str, Any]]:
        response = requests.get(
            f"{self.base_url.rstrip('/')}/memories/recent",
            params={"limit": limit},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()
