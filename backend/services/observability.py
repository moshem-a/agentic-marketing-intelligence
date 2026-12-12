"""Structured Cloud Logging, OpenTelemetry Cloud Trace, and BigQuery agent observability."""

from __future__ import annotations

import datetime as dt
import json
import logging
import re
import sys
import uuid
from contextlib import contextmanager
from typing import Any, Iterator

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from backend.configuration.settings import get_settings

_SECRET_PATTERN = re.compile(
    r"(bearer\s+[A-Za-z0-9._\-]+|ya29\.[A-Za-z0-9._\-]+|cookie['\"]?\s*[:=]\s*[^\s,;]+|password['\"]?\s*[:=]\s*[^\s,}]+)",
    re.IGNORECASE,
)

_TRACER_INITIALIZED = False


def redact_sensitive(text: str | None) -> str:
    """Strip credentials, tokens, cookies, and passwords before logging or auditing."""
    if not text:
        return ""
    return _SECRET_PATTERN.sub("[REDACTED]", str(text))


class CloudJsonFormatter(logging.Formatter):
    """Single-line JSON formatter compatible with Google Cloud Logging & Cloud Trace correlation."""

    def __init__(self, project_id: str) -> None:
        super().__init__()
        self._project_id = project_id

    def format(self, record: logging.LogRecord) -> str:
        span = trace.get_current_span()
        ctx = span.get_span_context() if span else None
        trace_id = (
            f"projects/{self._project_id}/traces/{ctx.trace_id:032x}"
            if ctx and ctx.trace_id
            else None
        )
        payload: dict[str, Any] = {
            "severity": record.levelname,
            "message": redact_sensitive(record.getMessage()),
            "logger": record.name,
            "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
        }
        if trace_id:
            payload["logging.googleapis.com/trace"] = trace_id
            payload["logging.googleapis.com/spanId"] = f"{ctx.span_id:016x}"
        if hasattr(record, "extra_fields") and isinstance(record.extra_fields, dict):
            for k, v in record.extra_fields.items():
                payload[k] = redact_sensitive(v) if isinstance(v, str) else v
        return json.dumps(payload, default=str)


def init_observability() -> trace.Tracer:
    """Configure structured JSON Cloud Logging and OpenTelemetry (exporting to Cloud Trace in prod)."""
    global _TRACER_INITIALIZED
    settings = get_settings()

    root_logger = logging.getLogger()
    if not any(isinstance(h.formatter, CloudJsonFormatter) for h in root_logger.handlers):
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(CloudJsonFormatter(settings.GCP_PROJECT_ID))
        root_logger.handlers = [handler]
        root_logger.setLevel(logging.INFO)

    if not _TRACER_INITIALIZED:
        provider = TracerProvider(
            resource=Resource.create(
                {
                    "service.name": "marketing-intel-api",
                    "service.version": "1.0.0",
                    "deployment.environment": settings.ENVIRONMENT,
                }
            )
        )
        if settings.is_production:
            try:
                from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter

                exporter = CloudTraceSpanExporter(project_id=settings.GCP_PROJECT_ID)
                provider.add_span_processor(BatchSpanProcessor(exporter))
            except Exception as exc:
                logging.getLogger(__name__).warning(
                    "Cloud Trace exporter unavailable (%s); continuing with local OTel tracer.",
                    type(exc).__name__,
                )
        trace.set_tracer_provider(provider)
        _TRACER_INITIALIZED = True

    return trace.get_tracer("marketing-intel-api")


def get_current_trace_id() -> str:
    span = trace.get_current_span()
    ctx = span.get_span_context() if span else None
    if ctx and ctx.trace_id:
        return f"{ctx.trace_id:032x}"
    return uuid.uuid4().hex


@contextmanager
def traced_span(name: str, attributes: dict[str, Any] | None = None) -> Iterator[trace.Span]:
    tracer = trace.get_tracer("marketing-intel-api")
    with tracer.start_as_current_span(name) as span:
        if attributes:
            for k, v in attributes.items():
                span.set_attribute(k, redact_sensitive(str(v))[:256])
        yield span
