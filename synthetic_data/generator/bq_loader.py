"""BigQuery batch loader for the Synthetic Marketing Data Engine.

Security Invariant (INV-1.2):
  - `load_operational_dataset()` strictly accepts only operational datasets
    (`marketing_intelligence`, `marketing_intelligence_demo`, `marketing_intelligence_test`)
    and NEVER writes to `marketing_intelligence_ground_truth` or any `*_prod` dataset.
  - `load_ground_truth_offline()` is invoked ONLY by offline CLI / evaluation harness
    outside the runtime API trust boundary.
"""

from __future__ import annotations

import time
import uuid
from typing import Any

import pandas as pd
from google.cloud import bigquery

from backend.configuration.gcp_auth import get_gcp_credentials
from backend.configuration.settings import get_settings
from synthetic_data.generator.engine import generate_synthetic_tables
from synthetic_data.schemas.models import GenerationResult, GeneratorConfig
from synthetic_data.validation.validator import validate_tables_in_memory

_ALLOWED_LOAD_DATASETS = frozenset(
    {
        "marketing_intelligence",
        "marketing_intelligence_demo",
        "marketing_intelligence_test",
    }
)


def _get_bq_client() -> tuple[bigquery.Client, str]:
    settings = get_settings()
    creds, project_id = get_gcp_credentials()
    return (
        bigquery.Client(
            project=project_id,
            credentials=creds,
            location=settings.BIGQUERY_LOCATION,
        ),
        project_id,
    )


def load_operational_dataset(
    config: GeneratorConfig,
    *,
    allow_ground_truth_write: bool = False,
) -> GenerationResult:
    """Generate synthetic data, validate referential/financial integrity, and load to BigQuery.

    NOTE: Runtime API endpoints MUST ALWAYS pass `allow_ground_truth_write=False`.
    """
    if config.target_dataset not in _ALLOWED_LOAD_DATASETS:
        raise ValueError(
            f"Dataset '{config.target_dataset}' is not permitted for synthetic generation."
        )
    if "prod" in config.target_dataset.lower() or "ground_truth" in config.target_dataset.lower():
        raise ValueError("Refusing to write synthetic data to protected dataset.")

    t0 = time.perf_counter()
    job_id = f"GEN-{uuid.uuid4().hex[:10].upper()}"
    tables, ground_truth_rows, seed_used = generate_synthetic_tables(config)

    check_mins = (
        config.num_users >= 50_000
        and config.num_campaigns >= 100
        and config.num_events_target >= 150_000
        and config.num_purchases_target >= 30_000
    )
    validation = validate_tables_in_memory(
        tables, dataset_name=config.target_dataset, check_prd_minimums=check_mins
    )
    if not validation.passed:
        failed = [c.check_name for c in validation.checks if not c.passed]
        raise RuntimeError(f"Synthetic data failed validation checks: {failed}")

    client, project_id = _get_bq_client()
    job_config = bigquery.LoadJobConfig(write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE)

    for table_name, df in tables.items():
        if len(df) == 0:
            # Clear existing rows cleanly without losing schema
            client.query(
                f"TRUNCATE TABLE `{project_id}.{config.target_dataset}.{table_name}`"
            ).result()
            continue
        table_id = f"{project_id}.{config.target_dataset}.{table_name}"
        load_job = client.load_table_from_dataframe(df, table_id, job_config=job_config)
        load_job.result()

    gt_written = 0
    if allow_ground_truth_write and config.write_ground_truth and ground_truth_rows:
        gt_written = load_ground_truth_offline(ground_truth_rows)

    elapsed = round(time.perf_counter() - t0, 2)
    return GenerationResult(
        job_id=job_id,
        dataset=config.target_dataset,
        seed_used=seed_used,
        scenarios_embedded=list(config.scenarios),
        table_counts={k: int(len(v)) for k, v in tables.items()},
        ground_truth_records=gt_written,
        duration_seconds=elapsed,
        validation=validation,
    )


def load_ground_truth_offline(ground_truth_rows: list[dict[str, Any]]) -> int:
    """Offline-only helper to write hidden ground truth to `marketing_intelligence_ground_truth`.
    Never imported or invoked by runtime API routes."""
    settings = get_settings()
    client, project_id = _get_bq_client()
    df_gt = pd.DataFrame(ground_truth_rows)
    table_id = f"{project_id}.{settings.BIGQUERY_GROUND_TRUTH_DATASET}.scenario_ground_truth"
    job_config = bigquery.LoadJobConfig(write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE)
    client.load_table_from_dataframe(df_gt, table_id, job_config=job_config).result()
    return int(len(df_gt))
