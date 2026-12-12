"""Centralized configuration and validated settings for the Agentic Marketing Intelligence Platform."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


CONFIG_JSON_PATH = Path(__file__).resolve().parent / "gcp_config.json"


class ThresholdConfig(BaseModel):
    """Configurable analytical thresholds (never hardcoded in analytics logic)."""

    model_config = ConfigDict(extra="forbid")

    anomaly_zscore_warning: float = Field(default=2.2, ge=1.0, le=10.0)
    anomaly_zscore_critical: float = Field(default=3.0, ge=1.5, le=12.0)
    creative_fatigue_ctr_drop_pct: float = Field(default=-0.20, ge=-0.95, le=-0.05)
    creative_fatigue_cpi_rise_pct: float = Field(default=0.15, ge=0.05, le=5.0)
    attribution_maturity_days: int = Field(default=7, ge=1, le=30)
    min_experiment_sample_size: int = Field(default=1000, ge=100, le=1_000_000)
    fraud_click_to_install_threshold: float = Field(default=0.45, ge=0.20, le=1.0)
    fraud_d1_retention_ceiling: float = Field(default=0.10, ge=0.01, le=0.50)
    variable_cost_rate: float = Field(default=0.30, ge=0.0, le=0.80)
    bq_max_bytes_billed: int = Field(default=500_000_000, ge=10_000_000, le=5_000_000_000)


class Settings(BaseSettings):
    """Application settings sourced from environment variables and gcp_config.json."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    GCP_PROJECT_ID: str = Field(default="")
    GCP_REGION: str = Field(default="us-central1")
    VERTEX_LOCATION: str = Field(default="global")
    BIGQUERY_LOCATION: str = Field(default="US")
    BIGQUERY_DATASET: str = Field(default="marketing_intelligence")
    BIGQUERY_DEMO_DATASET: str = Field(default="marketing_intelligence_demo")
    BIGQUERY_TEST_DATASET: str = Field(default="marketing_intelligence_test")
    BIGQUERY_GROUND_TRUTH_DATASET: str = Field(default="marketing_intelligence_ground_truth")
    VERTEX_MODEL_ID: str = Field(default="gemini-4-hydrogen")
    CLOUD_RUN_REGION: str = Field(default="us-central1")
    ENVIRONMENT: str = Field(default="local")

    # Security & runtime controls
    APP_SESSION_SECRET: str = Field(default="")
    ALLOWED_ORIGINS: str = Field(
        default="http://127.0.0.1:3000,http://localhost:3000"
    )
    BQ_MAX_BYTES_BILLED: int = Field(default=500_000_000)
    API_RATE_LIMIT_PER_MINUTE: int = Field(default=120)
    RUNTIME_SERVICE_ACCOUNT: str = Field(default="")
    # Optional local development fallback account (ignored automatically on Cloud Run / production)
    GCP_LOCAL_GCLOUD_ACCOUNT: str = Field(default="")
    PUBSUB_WORKFLOW_TOPIC: str = Field(default="marketing-intel-workflows")

    def model_post_init(self, __context: Any) -> None:
        if not self.GCP_PROJECT_ID:
            self.GCP_PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT", "")
        if not self.RUNTIME_SERVICE_ACCOUNT and self.GCP_PROJECT_ID:
            self.RUNTIME_SERVICE_ACCOUNT = f"marketing-intel-sa@{self.GCP_PROJECT_ID}.iam.gserviceaccount.com"

    @property
    def is_cloud_run(self) -> bool:
        return bool(os.getenv("K_SERVICE"))

    @property
    def is_production(self) -> bool:
        return self.is_cloud_run or self.ENVIRONMENT.lower() == "production"

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def allowed_runtime_datasets(self) -> frozenset[str]:
        """Datasets runtime agents and API endpoints are permitted to query.
        NEVER includes BIGQUERY_GROUND_TRUTH_DATASET."""
        return frozenset(
            {
                self.BIGQUERY_DATASET,
                self.BIGQUERY_DEMO_DATASET,
                self.BIGQUERY_TEST_DATASET,
            }
        )

    @property
    def thresholds(self) -> ThresholdConfig:
        raw = _load_config_json()
        return ThresholdConfig(**raw.get("THRESHOLDS", {}))


@lru_cache(maxsize=1)
def _load_config_json() -> dict[str, Any]:
    if CONFIG_JSON_PATH.exists():
        return json.loads(CONFIG_JSON_PATH.read_text(encoding="utf-8"))
    return {}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
