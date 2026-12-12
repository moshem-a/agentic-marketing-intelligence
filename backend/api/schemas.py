"""Strict fail-closed Pydantic request schemas (`extra="forbid"` on every model)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.services.vertex_client import ReasoningLevel
from synthetic_data.schemas.models import ALL_SCENARIO_CODES, ScenarioCode


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(default="", max_length=120)
    password: str = Field(default="", max_length=128)
    demo_role: Literal["viewer", "analyst", "admin"] | None = None


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str = Field(default="default-analyst-session", min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")
    message: str = Field(min_length=1, max_length=2000)
    reasoning_level: ReasoningLevel = Field(default="MEDIUM")


class RecommendationDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["approve", "reject"]
    notes: str = Field(default="", max_length=500)
    idempotency_key: str = Field(default="", max_length=80)


class WorkflowTriggerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset: Literal["marketing_intelligence", "marketing_intelligence_demo", "marketing_intelligence_test"] = "marketing_intelligence"
    trigger_source: str = Field(default="manual_ui", max_length=64)
    force: bool = True
    reasoning_level: ReasoningLevel = "MEDIUM"


class ResearchRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str = Field(min_length=3, max_length=200)
    category: Literal[
        "industry_trends",
        "creative_trends",
        "geographic_opportunities",
        "platform_changes",
        "competitive_intelligence",
        "audience_behavior",
    ] = "industry_trends"
    reasoning_level: ReasoningLevel = "MEDIUM"


class CreateExperimentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    campaign_id: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_\-]+$")
    hypothesis: str = Field(min_length=10, max_length=400)
    control_group: str = Field(min_length=3, max_length=160)
    treatment_group: str = Field(min_length=3, max_length=160)
    success_metric: Literal["ctr", "cpi", "d7_retention", "d30_roas", "d7_payer_cvr", "contribution_profit"] = "d30_roas"
    baseline_rate: float = Field(default=0.05, gt=0.001, lt=0.95)
    minimum_detectable_lift: float = Field(default=0.15, gt=0.01, le=2.0)


class EvaluateExperimentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    control_successes: int = Field(ge=0, le=10_000_000)
    control_total: int = Field(gt=0, le=10_000_000)
    treatment_successes: int = Field(ge=0, le=10_000_000)
    treatment_total: int = Field(gt=0, le=10_000_000)

    @model_validator(mode="after")
    def _validate_counts_bounded(self) -> "EvaluateExperimentRequest":
        if self.control_successes > self.control_total:
            raise ValueError("control_successes cannot exceed control_total.")
        if self.treatment_successes > self.treatment_total:
            raise ValueError("treatment_successes cannot exceed treatment_total.")
        return self


class PubSubMessagePayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    data: str = Field(default="", max_length=16_384)
    messageId: str | None = Field(default=None, max_length=128)
    publishTime: str | None = Field(default=None, max_length=64)
    attributes: dict[str, str] | None = None


class PubSubEnvelopeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message: PubSubMessagePayload
    subscription: str | None = Field(default=None, max_length=256)


class PubSubWorkflowData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cadence: Literal["hourly", "daily", "weekly", "monthly"] = "daily"
    dataset: Literal["marketing_intelligence", "marketing_intelligence_demo", "marketing_intelligence_test"] = "marketing_intelligence"


class SyntheticGenerateRequest(BaseModel):
    """Runtime Synthetic Data Lab request — NEVER allows ground_truth or prod writes."""

    model_config = ConfigDict(extra="forbid")

    target_dataset: Literal["marketing_intelligence", "marketing_intelligence_demo", "marketing_intelligence_test"] = "marketing_intelligence_demo"
    num_games: int = Field(default=5, ge=5, le=8)
    num_campaigns: int = Field(default=100, ge=25, le=200)
    history_days: int = Field(default=180, ge=30, le=365)
    num_users: int = Field(default=15_000, ge=5_000, le=60_000)
    num_events_target: int = Field(default=50_000, ge=20_000, le=220_000)
    num_purchases_target: int = Field(default=12_000, ge=3_000, le=60_000)
    scenarios: list[ScenarioCode] = Field(default_factory=lambda: list(ALL_SCENARIO_CODES))
    seed: int | None = Field(default=101, ge=0, le=2_147_483_647)
