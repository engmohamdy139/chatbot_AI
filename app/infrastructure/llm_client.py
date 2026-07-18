from __future__ import annotations

import json
import logging
from typing import Any, Dict, List, Optional

import httpx
from openai import OpenAI
from huggingface_hub import InferenceClient
from app.core.config import settings
from app.core.exceptions import LLMConnectionError, LLMResponseError

logger = logging.getLogger(__name__)


class OpenAIClient:
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None) -> None:
        self.api_key = api_key or settings.openai_api_key
        self.base_url = settings.openai_base_url
        self.model = model or settings.openai_model

        self.client = (
            OpenAI(
                api_key=self.api_key,
                base_url=self.base_url,
            )
            if self.api_key
            else None
        )
        logger.info(
        "LLM Provider: %s | Model: %s",
        self.base_url,
        self.model,
        )
    

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        max_tokens: int = 2048,
        response_format: Optional[Dict[str, str]] = None,
    ) -> str:
        if not self.client:
            raise LLMConnectionError("OpenAI client not initialized (missing API key)")
        kwargs: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            kwargs["response_format"] = response_format
        try:
            response = self.client.chat.completions.create(**kwargs)
            content = response.choices[0].message.content or ""
            return content
        except Exception as e:
            raise LLMResponseError(f"OpenAI API call failed: {e!s}") from e

    def embed(self, text: str) -> List[float]:
        if not self.client:
            raise LLMConnectionError("OpenAI client not initialized (missing API key)")
        try:
            response = self.client.embeddings.create(
                model=settings.openai_embedding_model, input=text
            )
            return response.data[0].embedding
        except Exception as e:
            raise LLMResponseError(f"Embedding API call failed: {e!s}") from e
        
class HuggingFaceEmbeddingClient:
    def __init__(self):
        self.client = InferenceClient(
            api_key=settings.huggingface_api_key
        )
        self.model = settings.huggingface_embedding_model

    def embed(self, text: str) -> List[float]:
        embedding = self.client.feature_extraction(
            text,
            model=self.model,
        )
        return embedding    


class OllamaClient:
    def __init__(self, base_url: Optional[str] = None, model: Optional[str] = None) -> None:
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.ollama_model
        self.temperature = settings.ollama_temperature
        self.http_client = httpx.Client(
        timeout=httpx.Timeout(
        connect=10.0,   # time to establish connection
        read=240.0,     # time to wait for the model to respond — bump this up
        write=10.0,
        pool=10.0,
    )
)

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: int = 2048,
    ) -> str:
        payload = {
            "model": self.model,
            "messages": messages,
            "think": False,
            "keep_alive": "30m",   # keep model loaded for 30 minutes of inactivity
            "stream": False,
            "options": {
                "temperature": temperature if temperature is not None else self.temperature,
                "num_predict": max_tokens,
            },
        }
        logger.debug("Ollama request: %s", json.dumps(payload, indent=2))
        try:
            response = self.http_client.post(
                f"{self.base_url}/api/chat", json=payload
            )

            if response.status_code != 200:
                logger.error("Ollama error: status=%s, response=%s", response.status_code, response.text)
                response.raise_for_status()
            data = response.json()
            content = data.get("message", {}).get("content", "")
            if not content:
                raise LLMResponseError("Empty response from Ollama")
            return content
        except httpx.HTTPError as e:
            raise LLMConnectionError(f"Ollama API call failed: {e!s}") from e
        except json.JSONDecodeError as e:
            raise LLMResponseError(f"Invalid JSON response from Ollama: {e!s}") from e

    def close(self) -> None:
        self.http_client.close()


openai_client = OpenAIClient()
hf_embedding_client = HuggingFaceEmbeddingClient()
ollama_client = OllamaClient()