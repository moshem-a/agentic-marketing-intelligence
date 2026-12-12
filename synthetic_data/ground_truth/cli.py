"""Offline CLI to provision BigQuery DDL/views and populate synthetic marketing datasets.

Security note:
  This CLI is strictly offline (administrator / CI / bootstrap operator context).
  Runtime API services never import or invoke ground-truth writes.

Usage:
  .venv/bin/python -m synthetic_data.ground_truth.cli \\
      --dataset marketing_intelligence --users 50000 --days 180 --seed 42 --apply-ddl
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from google.cloud import bigquery

from backend.configuration.gcp_auth import get_gcp_credentials
from backend.configuration.settings import get_settings
from synthetic_data.generator.bq_loader import _ALLOWED_LOAD_DATASETS, load_operational_dataset
from synthetic_data.schemas.models import ALL_SCENARIO_CODES, GeneratorConfig

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DDL_TABLES_PATH = _REPO_ROOT / "bigquery" / "ddl" / "01_create_tables.sql"
_DDL_GROUND_TRUTH_PATH = _REPO_ROOT / "bigquery" / "ddl" / "02_ground_truth.sql"
_VIEWS_PATH = _REPO_ROOT / "bigquery" / "views" / "01_analytical_views.sql"
_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")


def _validate_identifier(value: str, label: str) -> str:
    if not _IDENTIFIER_RE.match(value):
        raise ValueError(f"Invalid BigQuery {label}: {value!r}")
    return value


def _execute_sql_file(
    client: bigquery.Client,
    sql_path: Path,
    replacements: dict[str, str],
) -> None:
    sql_text = sql_path.read_text(encoding="utf-8")
    for placeholder, value in replacements.items():
        sql_text = sql_text.replace(placeholder, value)
    client.query(sql_text).result()


def apply_bigquery_ddl(
    dataset: str,
    *,
    include_ground_truth: bool = True,
) -> dict[str, str]:
    """Create BigQuery dataset(s), all 17 operational tables, 2 views, and optional ground truth."""
    if dataset not in _ALLOWED_LOAD_DATASETS:
        raise ValueError(f"Dataset '{dataset}' is not in the allowed operational dataset list.")

    settings = get_settings()
    creds, project_id = get_gcp_credentials()
    _validate_identifier(project_id, "project_id")
    _validate_identifier(dataset, "dataset")
    _validate_identifier(settings.BIGQUERY_GROUND_TRUTH_DATASET, "ground_truth_dataset")

    client = bigquery.Client(
        project=project_id,
        credentials=creds,
        location=settings.BIGQUERY_LOCATION,
    )

    op_ds = bigquery.Dataset(f"{project_id}.{dataset}")
    op_ds.location = settings.BIGQUERY_LOCATION
    client.create_dataset(op_ds, exists_ok=True)

    replacements = {
        "{{PROJECT_ID}}": project_id,
        "{{DATASET}}": dataset,
        "{{GROUND_TRUTH_DATASET}}": settings.BIGQUERY_GROUND_TRUTH_DATASET,
    }
    _execute_sql_file(client, _DDL_TABLES_PATH, replacements)
    _execute_sql_file(client, _VIEWS_PATH, replacements)

    applied = {
        "project_id": project_id,
        "dataset": dataset,
        "location": settings.BIGQUERY_LOCATION,
        "ground_truth_dataset": "skipped",
    }

    if include_ground_truth:
        gt_ds = bigquery.Dataset(f"{project_id}.{settings.BIGQUERY_GROUND_TRUTH_DATASET}")
        gt_ds.location = settings.BIGQUERY_LOCATION
        client.create_dataset(gt_ds, exists_ok=True)
        _execute_sql_file(client, _DDL_GROUND_TRUTH_PATH, replacements)
        applied["ground_truth_dataset"] = settings.BIGQUERY_GROUND_TRUTH_DATASET

    return applied


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Provision BigQuery schemas and load synthetic marketing data."
    )
    parser.add_argument("--dataset", default="marketing_intelligence")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--users", type=int, default=50_000)
    parser.add_argument("--campaigns", type=int, default=100)
    parser.add_argument("--days", type=int, default=180)
    parser.add_argument(
        "--apply-ddl",
        action="store_true",
        default=False,
        help="Ensure BigQuery dataset(s), tables, and views exist before loading data.",
    )
    parser.add_argument(
        "--only-ddl",
        action="store_true",
        default=False,
        help="Apply BigQuery DDL/views only without generating synthetic rows.",
    )
    parser.add_argument(
        "--ground-truth",
        "--write-ground-truth",
        dest="write_ground_truth",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Write hidden ground-truth dataset (use --no-ground-truth to skip).",
    )
    args = parser.parse_args()

    ddl_info: dict[str, str] | None = None
    if args.apply_ddl or args.only_ddl:
        ddl_info = apply_bigquery_ddl(
            args.dataset,
            include_ground_truth=args.write_ground_truth,
        )
        if args.only_ddl:
            print(json.dumps({"ddl_applied": ddl_info}, indent=2))
            return

    cfg = GeneratorConfig(
        target_dataset=args.dataset,
        seed=args.seed,
        num_users=args.users,
        num_campaigns=args.campaigns,
        history_days=args.days,
        scenarios=list(ALL_SCENARIO_CODES),
        write_ground_truth=args.write_ground_truth,
    )
    res = load_operational_dataset(cfg, allow_ground_truth_write=args.write_ground_truth)
    payload = res.model_dump(mode="json")
    if ddl_info is not None:
        payload["ddl_applied"] = ddl_info
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
