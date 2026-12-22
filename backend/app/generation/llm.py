"""LLM HTTP clients for local Ollama and optional Google Gemini REST API."""

from time import perf_counter

import httpx


class OllamaClient:
    def __init__(self, base_url: str, model: str, timeout_seconds: float = 60.0):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds

    def generate(self, prompt: str, temperature: float = 0.0, max_tokens: int = 512) -> tuple[str, float]:
        start = perf_counter()
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        try:
            response = httpx.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            data = response.json()
            return str(data.get("response", "")), (perf_counter() - start) * 1000
        except httpx.TimeoutException as exc:
            raise RuntimeError("Ollama request timed out") from exc
        except httpx.RequestError as exc:
            raise RuntimeError("Ollama is unavailable") from exc
        except httpx.HTTPStatusError as exc:
            raise RuntimeError(f"Ollama returned HTTP {exc.response.status_code}") from exc


class GeminiClient:
    """Google Gemini REST API client matching OllamaClient's generate() interface.

    API keys are sent strictly in the `x-goog-api-key` HTTP header (never in URLs,
    logs, or error messages).
    """

    def __init__(
        self,
        api_key: str | None,
        model: str = "gemini-3.5-flash-lite",
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        timeout_seconds: float = 60.0,
    ):
        self._api_key = (api_key or "").strip()
        self.model = model.removeprefix("models/")
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
        }

    def generate(self, prompt: str, temperature: float = 0.0, max_tokens: int = 512) -> tuple[str, float]:
        if not self._api_key:
            raise RuntimeError("Gemini API key is not configured")

        start = perf_counter()
        generation_config: dict[str, object] = {
            "responseMimeType": "application/json",
            "maxOutputTokens": max_tokens,
        }
        # Gemini 3.5+ models deprecate custom temperature/top_p/top_k; only pass on older series.
        if not self.model.startswith("gemini-3"):
            generation_config["temperature"] = temperature

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": generation_config,
        }
        url = f"{self.base_url}/models/{self.model}:generateContent"
        try:
            response = httpx.post(
                url,
                headers=self._headers(),
                json=payload,
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            data = response.json()
            candidates = data.get("candidates") or []
            if not candidates:
                raise RuntimeError("Gemini returned no candidates")
            parts = candidates[0].get("content", {}).get("parts") or []
            text = "".join(str(part.get("text", "")) for part in parts if isinstance(part, dict)).strip()
            if not text:
                raise RuntimeError("Gemini returned an empty response")
            return text, (perf_counter() - start) * 1000
        except httpx.TimeoutException as exc:
            raise RuntimeError("Gemini request timed out") from exc
        except httpx.RequestError as exc:
            raise RuntimeError("Gemini API is unavailable") from exc
        except httpx.HTTPStatusError as exc:
            status = exc.response.status_code
            if status in {401, 403}:
                raise RuntimeError("Gemini API authentication failed") from exc
            if status == 429:
                raise RuntimeError("Gemini API rate limit exceeded") from exc
            raise RuntimeError(f"Gemini API returned HTTP {status}") from exc

    def embed_texts(self, texts: list[str], embedding_model: str = "gemini-embedding-001") -> list[list[float]]:
        """Generate normalized text embeddings via Gemini REST API (zero PyTorch RAM overhead)."""
        if not self._api_key:
            raise RuntimeError("Gemini API key is not configured")
        model_name = embedding_model.removeprefix("models/")
        url = f"{self.base_url}/models/{model_name}:embedContent"
        vectors: list[list[float]] = []
        for text in texts:
            payload = {
                "model": f"models/{model_name}",
                "content": {"parts": [{"text": text}]},
            }
            try:
                response = httpx.post(
                    url,
                    headers=self._headers(),
                    json=payload,
                    timeout=self.timeout_seconds,
                )
                response.raise_for_status()
                data = response.json()
                values = data.get("embedding", {}).get("values")
                if not isinstance(values, list) or not values:
                    raise RuntimeError("Gemini embedding response was empty")
                vectors.append([float(v) for v in values])
            except httpx.TimeoutException as exc:
                raise RuntimeError("Gemini embedding request timed out") from exc
            except httpx.RequestError as exc:
                raise RuntimeError("Gemini embedding API is unavailable") from exc
            except httpx.HTTPStatusError as exc:
                raise RuntimeError(f"Gemini embedding API returned HTTP {exc.response.status_code}") from exc
        return vectors
