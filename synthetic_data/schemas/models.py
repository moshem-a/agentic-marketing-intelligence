"""Pydantic configuration and validation models for the Synthetic Marketing Data Engine."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ScenarioCode = Literal["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"]
ALL_SCENARIO_CODES: tuple[ScenarioCode, ...] = (
    "A", "B", "C", "D", "E", "F", "G", "H", "I", "J"
)


class GeneratorConfig(BaseModel):
    """Configurable parameters for generating synthetic marketing datasets."""

    model_config = ConfigDict(extra="forbid")

    target_dataset: str = Field(
        default="marketing_intelligence",
        pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$",
    )
    num_games: int = Field(default=5, ge=5, le=10)
    num_campaigns: int = Field(default=100, ge=25, le=300)
    history_days: int = Field(default=180, ge=30, le=365)
    num_users: int = Field(default=50_000, ge=5_000, le=200_000)
    num_events_target: int = Field(default=160_000, ge=20_000, le=500_000)
    num_purchases_target: int = Field(default=32_000, ge=3_000, le=150_000)
    scenarios: list[ScenarioCode] = Field(default_factory=lambda: list(ALL_SCENARIO_CODES))
    seed: int | None = Field(default=42, ge=0, le=2_147_483_647)
    end_date: date = Field(default=date(2026, 12, 12))
    write_ground_truth: bool = Field(default=True)


class ValidationCheck(BaseModel):
    """Single data quality or referential integrity assertion."""

    model_config = ConfigDict(extra="forbid")

    check_name: str
    passed: bool
    expected: str
    actual: str
    details: str = ""


class ValidationReport(BaseModel):
    """Comprehensive referential integrity and financial consistency validation report."""

    model_config = ConfigDict(extra="forbid")

    dataset: str
    passed: bool
    total_checks: int
    passed_checks: int
    failed_checks: int
    table_counts: dict[str, int]
    checks: list[ValidationCheck]


class GenerationResult(BaseModel):
    """Summary returned after synthetic dataset generation and BigQuery load."""

    model_config = ConfigDict(extra="forbid")

    job_id: str
    dataset: str
    seed_used: int
    scenarios_embedded: list[str]
    table_counts: dict[str, int]
    ground_truth_records: int
    duration_seconds: float
    validation: ValidationReport
