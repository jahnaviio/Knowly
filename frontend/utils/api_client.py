"""HTTP client for the Knowly FastAPI backend."""

import os

import httpx


BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


class APIClient:
    def __init__(self, base_url: str = BASE_URL, timeout: float = 60.0):
        self.base_url = base_url
        self.timeout = timeout

    def get(self, path: str):
        response = httpx.get(f"{self.base_url}{path}", timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def post(self, path: str, json: dict | None = None):
        response = httpx.post(f"{self.base_url}{path}", json=json, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    def upload(self, path: str, filename: str, content: bytes):
        response = httpx.post(
            f"{self.base_url}{path}",
            files={"file": (filename, content)},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()

    def delete(self, path: str):
        response = httpx.delete(f"{self.base_url}{path}", timeout=self.timeout)
        response.raise_for_status()
        return response.json()
