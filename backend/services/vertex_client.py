"""Unified Vertex AI Gemini 4 Hydrogen client using google-genai SDK & ADC.

Always routes to `gemini-4-hydrogen` on Vertex AI (`VERTEX_LOCATION=global`),
supporting configurable reasoning levels (`LOW`, `MEDIUM`, `HIGH`, `XHIGH`),
strict Pydantic structured outputs, retries, token accounting, and Cloud Trace spans.
"""

from __future__ import annotations

import json
import logging
import os
import ssl
import time
from typing import Any, Literal, TypeVar

from google import genai
from google.adk.models.google_llm import Gemini as Adk2Gemini
from google.genai import types
from google.genai.errors import APIError
from pydantic import BaseModel
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from backend.configuration.gcp_auth import get_gcp_credentials
from backend.configuration.settings import get_settings
from backend.services.observability import traced_span

logger = logging.getLogger(__name__)

ReasoningLevel = Literal["LOW", "MEDIUM", "HIGH", "XHIGH"]
T = TypeVar("T", bound=BaseModel)

# Generous output budgets per reasoning level so thinking tokens + rich tables never truncate
_MAX_TOKENS_BY_LEVEL: dict[ReasoningLevel, int] = {
    "LOW": 4096,
    "MEDIUM": 8192,
    "HIGH": 16384,
    "XHIGH": 32768,
}


def _to_sdk_thinking_level(level: ReasoningLevel) -> types.ThinkingLevel:
    normalized = level.upper()
    mapping = {
        "LOW": types.ThinkingLevel.LOW,
        "MEDIUM": types.ThinkingLevel.MEDIUM,
        "HIGH": types.ThinkingLevel.HIGH,
    }
    if normalized == "XHIGH" and hasattr(types.ThinkingLevel, "XHIGH"):
        return getattr(types.ThinkingLevel, "XHIGH")
    return mapping.get(normalized, types.ThinkingLevel.MEDIUM)


class HydrogenResponse(BaseModel):
    """Normalized Gemini 4 Hydrogen inference response with full observability metrics."""

    text: str
    model_id: str
    reasoning_level: ReasoningLevel
    prompt_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    latency_ms: float = 0.0
    grounding_sources: list[dict[str, str]] = []


class VertexHydrogenClient:
    """Process-scoped singleton wrapper around google-genai for Vertex AI Gemini 4 Hydrogen."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._client: genai.Client | None = None

    def _get_client(self) -> genai.Client:
        if self._client is None:
            creds, project_id = get_gcp_credentials()
            loc = self._settings.VERTEX_LOCATION
            base_url = (
                "https://aiplatform.googleapis.com"
                if loc == "global"
                else f"https://{loc}-aiplatform.googleapis.com"
            )
            cafile = os.environ.get("SSL_CERT_FILE")
            ssl_ctx = (
                ssl.create_default_context(cafile=cafile)
                if cafile and os.path.isfile(cafile)
                else ssl.create_default_context()
            )
            self._client = genai.Client(
                vertexai=True,
                project=project_id or self._settings.GCP_PROJECT_ID,
                location=loc,
                credentials=creds,
                http_options=types.HttpOptions(
                    base_url=base_url,
                    async_client_args={"trust_env": True, "ssl": ssl_ctx},
                ),
            )
        return self._client

    def get_adk2_model(self) -> Adk2Gemini:
        """Return a Google ADK 2 Gemini model instance backed by our authenticated Vertex AI client."""
        return Adk2Gemini(
            model=self._settings.VERTEX_MODEL_ID,
            client=self._get_client(),
        )

    def build_generate_config(
        self,
        *,
        reasoning_level: ReasoningLevel = "MEDIUM",
        temperature: float = 0.2,
    ) -> types.GenerateContentConfig:
        """Build a GenerateContentConfig with configurable Gemini 4 Hydrogen thinking level."""
        return types.GenerateContentConfig(
            temperature=temperature,
            max_output_tokens=_MAX_TOKENS_BY_LEVEL.get(reasoning_level, 4096),
            thinking_config=types.ThinkingConfig(
                thinking_level=_to_sdk_thinking_level(reasoning_level)
            ),
        )

    def _extract_usage(self, response: Any) -> tuple[int, int, int]:
        meta = getattr(response, "usage_metadata", None)
        if not meta:
            return 0, 0, 0
        p = int(getattr(meta, "prompt_token_count", 0) or 0)
        o = int(getattr(meta, "candidates_token_count", 0) or 0)
        t = int(getattr(meta, "total_token_count", p + o) or (p + o))
        return p, o, t

    def _extract_grounding_sources(self, response: Any) -> list[dict[str, str]]:
        sources: list[dict[str, str]] = []
        try:
            candidates = getattr(response, "candidates", None) or []
            if not candidates:
                return sources
            gm = getattr(candidates[0], "grounding_metadata", None)
            chunks = getattr(gm, "grounding_chunks", None) or []
            for ch in chunks:
                web = getattr(ch, "web", None)
                if web and getattr(web, "uri", None):
                    uri = str(web.uri)
                    if uri.startswith("https://"):
                        sources.append(
                            {
                                "title": str(getattr(web, "title", "External Source") or "External Source"),
                                "url": uri,
                            }
                        )
        except Exception:
            pass
        return sources

    @retry(
        retry=retry_if_exception_type(APIError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    async def generate_text(
        self,
        *,
        system_instruction: str,
        user_content: str,
        reasoning_level: ReasoningLevel = "MEDIUM",
        enable_google_search: bool = False,
        temperature: float = 0.2,
    ) -> HydrogenResponse:
        """Async text generation on Vertex AI Gemini 4 Hydrogen."""
        client = self._get_client()
        model_id = self._settings.VERTEX_MODEL_ID
        tools = [types.Tool(google_search=types.GoogleSearch())] if enable_google_search else None

        cfg = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=temperature,
            max_output_tokens=_MAX_TOKENS_BY_LEVEL.get(reasoning_level, 4096),
            thinking_config=types.ThinkingConfig(
                thinking_level=_to_sdk_thinking_level(reasoning_level)
            ),
            tools=tools,
        )

        t0 = time.perf_counter()
        with traced_span(
            "vertex.gemini_4_hydrogen.generate_text",
            {"model": model_id, "reasoning_level": reasoning_level, "search": enable_google_search},
        ):
            response = await client.aio.models.generate_content(
                model=model_id,
                contents=user_content,
                config=cfg,
            )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        p_tok, o_tok, t_tok = self._extract_usage(response)
        return HydrogenResponse(
            text=(response.text or "").strip(),
            model_id=model_id,
            reasoning_level=reasoning_level,
            prompt_tokens=p_tok,
            output_tokens=o_tok,
            total_tokens=t_tok,
            latency_ms=latency_ms,
            grounding_sources=self._extract_grounding_sources(response),
        )

    @retry(
        retry=retry_if_exception_type(APIError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        reraise=True,
    )
    async def generate_structured(
        self,
        *,
        system_instruction: str,
        user_content: str,
        response_schema: type[T],
        reasoning_level: ReasoningLevel = "MEDIUM",
        temperature: float = 0.1,
    ) -> tuple[T, HydrogenResponse]:
        """Async structured JSON output generation validated strictly against a Pydantic schema."""
        client = self._get_client()
        model_id = self._settings.VERTEX_MODEL_ID
        cfg = types.GenerateContentConfig(
            system_instruction=system_instruction,
            temperature=temperature,
            max_output_tokens=_MAX_TOKENS_BY_LEVEL.get(reasoning_level, 4096),
            response_mime_type="application/json",
            response_schema=response_schema,
            thinking_config=types.ThinkingConfig(
                thinking_level=_to_sdk_thinking_level(reasoning_level)
            ),
        )

        t0 = time.perf_counter()
        with traced_span(
            "vertex.gemini_4_hydrogen.generate_structured",
            {
                "model": model_id,
                "reasoning_level": reasoning_level,
                "schema": response_schema.__name__,
            },
        ):
            response = await client.aio.models.generate_content(
                model=model_id,
                contents=user_content,
                config=cfg,
            )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        p_tok, o_tok, t_tok = self._extract_usage(response)
        raw_text = (response.text or "").strip()
        parsed = response_schema.model_validate_json(raw_text)
        meta = HydrogenResponse(
            text=raw_text,
            model_id=model_id,
            reasoning_level=reasoning_level,
            prompt_tokens=p_tok,
            output_tokens=o_tok,
            total_tokens=t_tok,
            latency_ms=latency_ms,
        )
        return parsed, meta

    async def health_check(self) -> dict[str, Any]:
        """Live ping to Vertex AI Gemini 4 Hydrogen."""
        try:
            resp = await self.generate_text(
                system_instruction="Respond concisely.",
                user_content="Reply with OK.",
                reasoning_level="LOW",
                temperature=0.0,
            )
            return {
                "status": "connected",
                "model_id": resp.model_id,
                "location": self._settings.VERTEX_LOCATION,
                "latency_ms": resp.latency_ms,
                "sample_tokens": resp.total_tokens,
            }
        except Exception as exc:
            return {
                "status": "error",
                "model_id": self._settings.VERTEX_MODEL_ID,
                "location": self._settings.VERTEX_LOCATION,
                "error_type": type(exc).__name__,
            }


_HYDROGEN_CLIENT: VertexHydrogenClient | None = None


def get_hydrogen_client() -> VertexHydrogenClient:
    global _HYDROGEN_CLIENT
    if _HYDROGEN_CLIENT is None:
        _HYDROGEN_CLIENT = VertexHydrogenClient()
    return _HYDROGEN_CLIENT
