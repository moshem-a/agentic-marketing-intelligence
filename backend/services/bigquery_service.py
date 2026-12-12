"""Hardened BigQuery Data Access Layer with AST-level SQL Firewall (sqlglot).

Enforces Spec Audit Invariants INV-1.1 and INV-1.2:
  - Runtime queries are strictly restricted to allowlisted operational datasets
    (`marketing_intelligence`, `marketing_intelligence_demo`, `marketing_intelligence_test`).
  - `marketing_intelligence_ground_truth` is NEVER queryable through BigQueryService.
  - Any LLM-supplied SQL passes through sqlglot BigQuery AST validation:
      * Single SELECT / UNION statement only (zero DML/DDL/CALL/EXPORT/EXECUTE IMMEDIATE).
      * Zero SQL comments (--, /*, #), zero semicolons.
      * Zero INFORMATION_SCHEMA, __TABLES__, or EXTERNAL_QUERY references.
      * Every AST Table node must resolve to an allowlisted dataset and 17-table/view allowlist.
      * Dry-run byte check + maximum_bytes_billed cap + query timeout + hard LIMIT <= 1000.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import re
from typing import Any

import sqlglot
from google.cloud import bigquery
from sqlglot import exp
from sqlglot.optimizer.scope import build_scope

from backend.configuration.gcp_auth import get_gcp_credentials
from backend.configuration.settings import get_settings
from backend.services.observability import redact_sensitive, traced_span

logger = logging.getLogger(__name__)

ALLOWED_TABLES_AND_VIEWS: frozenset[str] = frozenset(
    {
        "dimension_games",
        "dimension_platforms",
        "dimension_countries",
        "dimension_audiences",
        "dimension_campaigns",
        "dimension_ad_groups",
        "dimension_creatives",
        "fact_campaign_daily",
        "fact_user_acquisition",
        "fact_user_events",
        "fact_user_purchases",
        "fact_user_retention",
        "fact_campaign_recommendations",
        "fact_experiments",
        "fact_daily_insights",
        "fact_agent_executions",
        "fact_research_briefs",
        "vw_campaign_performance",
        "vw_daily_portfolio_trends",
    }
)

_FORBIDDEN_TOKENS_RE = re.compile(
    r"(--|/\*|\*/|#|;|@@|\b(DROP|DELETE|UPDATE|INSERT|MERGE|TRUNCATE|ALTER|CREATE|GRANT|REVOKE|"
    r"EXECUTE|EXPORT|CALL|EXTERNAL_QUERY|INFORMATION_SCHEMA|__TABLES__|SESSION_USER|CURRENT_USER)\b)",
    re.IGNORECASE,
)

_SAFE_ANONYMOUS_FUNCS: frozenset[str] = frozenset(
    {
        "SAFE_DIVIDE",
        "DATE_SUB",
        "DATE_ADD",
        "DATE_DIFF",
        "DATE_TRUNC",
        "COUNTIF",
        "IFNULL",
        "NULLIF",
        "COALESCE",
        "ROUND",
        "ABS",
        "SAFE_CAST",
        "ENDS_WITH",
        "STARTS_WITH",
        "LOWER",
        "UPPER",
        "SUBSTR",
        "FORMAT_DATE",
        "EXTRACT",
        "GREATEST",
        "LEAST",
        "STDDEV",
        "STDDEV_POP",
        "STDDEV_SAMP",
        "VARIANCE",
        "APPROX_QUANTILES",
        "PERCENTILE_CONT",
    }
)


class SQLSecurityError(ValueError):
    """Raised when a SQL query violates the BigQuery AST security firewall."""


def validate_readonly_bigquery_sql(
    sql: str,
    *,
    project_id: str,
    allowed_datasets: frozenset[str],
    default_dataset: str,
) -> str:
    """Validate and normalize a read-only BigQuery SQL query using sqlglot AST + lexical scope analysis."""
    if not sql or not sql.strip():
        raise SQLSecurityError("SQL query must not be empty.")
    cleaned = sql.strip()
    if len(cleaned) > 8_000:
        raise SQLSecurityError("SQL query exceeds maximum allowed length (8000 chars).")

    # Direct substring guard (no word-boundary bypass on *_ground_truth)
    lower_sql = cleaned.lower()
    if "ground_truth" in lower_sql or "information_schema" in lower_sql:
        raise SQLSecurityError("Access to restricted or metadata tables is forbidden.")

    # Fast block of comments, multi-statements, session vars (@@), DML/DDL, metadata functions
    match = _FORBIDDEN_TOKENS_RE.search(cleaned)
    if match:
        raise SQLSecurityError(f"Forbidden SQL construct detected: {match.group(0)!r}")

    try:
        parsed_list = sqlglot.parse(cleaned, read="bigquery")
    except Exception as exc:
        raise SQLSecurityError(f"Invalid BigQuery SQL syntax: {type(exc).__name__}") from exc

    if len(parsed_list) != 1 or parsed_list[0] is None:
        raise SQLSecurityError("Exactly one SQL statement is required.")

    root = parsed_list[0]
    if not isinstance(root, (exp.Select, exp.Union)):
        raise SQLSecurityError(f"Only SELECT/UNION statements are allowed (got {type(root).__name__}).")

    # Block session parameters (@@project_id etc.), qualified UDFs / remote functions / AI.* / ML.* / NET.*
    if list(root.find_all(exp.SessionParameter)):
        raise SQLSecurityError("BigQuery session parameters (@@) are forbidden.")

    for dot_node in root.find_all(exp.Dot):
        if isinstance(dot_node.expression, (exp.Anonymous, exp.Func)):
            raise SQLSecurityError("Qualified function/UDF/ML/AI calls are forbidden.")
        dot_sql = dot_node.sql(dialect="bigquery").lower()
        if any(prefix in dot_sql for prefix in ("ai.", "ml.", "net.", "bqutil.", "ground_truth")):
            raise SQLSecurityError("Restricted BigQuery function namespace detected.")

    for anon in root.find_all(exp.Anonymous):
        fn_name = (anon.name or "").strip("`").upper()
        if "." in fn_name or "`" in (anon.name or "") or fn_name not in _SAFE_ANONYMOUS_FUNCS:
            raise SQLSecurityError(f"Function '{anon.name}' is not in the analytical allowlist.")

    for fn in root.find_all(exp.Func):
        fn_sql_name = (fn.sql_name() or "").upper()
        if fn_sql_name in ("SESSION_USER", "CURRENT_USER", "EXTERNAL_QUERY"):
            raise SQLSecurityError(f"Restricted function '{fn_sql_name}' is forbidden.")

    # Lexical scope-aware physical table validation (eliminates CTE shadowing bypass [M-5])
    root_scope = build_scope(root)
    if root_scope is None:
        raise SQLSecurityError("Unable to resolve SQL scope safely.")

    physical_tables: list[exp.Table] = []
    for scope in root_scope.traverse():
        for tbl in scope.tables:
            # Skip table aliases that resolve to a visible CTE in this lexical scope
            if not tbl.db and not tbl.catalog and tbl.name in scope.cte_sources:
                continue
            physical_tables.append(tbl)

    if not physical_tables:
        raise SQLSecurityError("Query must reference at least one allowlisted physical analytical table.")

    for tbl in physical_tables:
        t_name = (tbl.name or "").strip("`")
        if "ground_truth" in t_name.lower() or "information_schema" in t_name.lower():
            raise SQLSecurityError("Access to restricted or metadata tables is forbidden.")
        if t_name not in ALLOWED_TABLES_AND_VIEWS:
            raise SQLSecurityError(f"Table '{t_name}' is not in the analytical allowlist.")

        db_name = (tbl.db or "").strip("`")
        cat_name = (tbl.catalog or "").strip("`")

        if cat_name and cat_name != project_id:
            raise SQLSecurityError(f"Cross-project query to '{cat_name}' is forbidden.")
        if db_name:
            if "ground_truth" in db_name.lower() or db_name not in allowed_datasets:
                raise SQLSecurityError(f"Dataset '{db_name}' is not in the runtime allowlist.")
        else:
            tbl.set("db", exp.to_identifier(default_dataset, quoted=True))
            tbl.set("catalog", exp.to_identifier(project_id, quoted=True))

    # Enforce positive LIMIT <= 1000 on root query (reject LIMIT <= 0 cleanly [m-4])
    limit_node = root.args.get("limit")
    if limit_node is None:
        root = root.limit(200)
    else:
        try:
            lim_val = int(limit_node.expression.this)  # type: ignore[union-attr]
        except Exception as exc:
            raise SQLSecurityError("LIMIT must be a positive integer literal.") from exc
        if lim_val <= 0:
            raise SQLSecurityError("LIMIT must be a positive integer (> 0).")
        if lim_val > 1000:
            root.set("limit", exp.Limit(expression=exp.Literal.number(1000)))

    return root.sql(dialect="bigquery")


def _serialize_row(row: bigquery.Row) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in dict(row.items()).items():
        if isinstance(v, (dt.date, dt.datetime)):
            out[k] = v.isoformat()
        else:
            out[k] = v
    return out


class BigQueryService:
    """Thread-safe BigQuery client wrapper enforcing allowlisted datasets, parameterized SQL, and byte limits."""

    def __init__(self, dataset: str | None = None) -> None:
        self._settings = get_settings()
        self._dataset = self._validate_dataset(dataset or self._settings.BIGQUERY_DATASET)
        self._client: bigquery.Client | None = None
        self._project_id: str = self._settings.GCP_PROJECT_ID

    def _validate_dataset(self, dataset: str) -> str:
        if "ground_truth" in dataset.lower() or dataset not in self._settings.allowed_runtime_datasets:
            raise SQLSecurityError(f"Dataset '{dataset}' is not permitted for runtime access.")
        return dataset

    @property
    def dataset(self) -> str:
        return self._dataset

    @property
    def project_id(self) -> str:
        return self._project_id

    def _get_client(self) -> bigquery.Client:
        if self._client is None:
            creds, proj = get_gcp_credentials()
            self._project_id = proj or self._settings.GCP_PROJECT_ID
            self._client = bigquery.Client(
                project=self._project_id,
                credentials=creds,
                location=self._settings.BIGQUERY_LOCATION,
            )
        return self._client

    def table_ref(self, table_name: str, dataset: str | None = None) -> str:
        ds = self._validate_dataset(dataset or self._dataset)
        if table_name not in ALLOWED_TABLES_AND_VIEWS:
            raise SQLSecurityError(f"Table '{table_name}' is not allowlisted.")
        return f"`{self._project_id}.{ds}.{table_name}`"

    def query_parameterized(
        self,
        sql_template: str,
        params: list[bigquery.ScalarQueryParameter] | None = None,
        *,
        dataset: str | None = None,
        max_bytes_billed: int | None = None,
    ) -> list[dict[str, Any]]:
        """Execute an internal verified parameterized SELECT query."""
        ds = self._validate_dataset(dataset or self._dataset)
        sql = sql_template.replace("{{PROJECT_ID}}", self._project_id).replace("{{DATASET}}", ds)
        if "ground_truth" in sql.lower():
            raise SQLSecurityError("Ground truth dataset access is strictly blocked at runtime.")

        client = self._get_client()
        byte_cap = min(
            max_bytes_billed or self._settings.BQ_MAX_BYTES_BILLED,
            self._settings.thresholds.bq_max_bytes_billed,
        )
        cfg = bigquery.QueryJobConfig(
            query_parameters=params or [],
            maximum_bytes_billed=byte_cap,
            use_query_cache=True,
        )
        with traced_span("bigquery.query_parameterized", {"dataset": ds, "byte_cap": byte_cap}):
            job = client.query(sql, job_config=cfg, timeout=30.0)
            rows = list(job.result(timeout=30.0))
            return [_serialize_row(r) for r in rows]

    def execute_agent_readonly_sql(
        self,
        sql: str,
        *,
        dataset: str | None = None,
        max_bytes_billed: int = 100_000_000,
    ) -> dict[str, Any]:
        """Execute an LLM/agent-generated SQL query strictly through the sqlglot AST firewall + dry-run preflight."""
        ds = self._validate_dataset(dataset or self._dataset)
        safe_sql = validate_readonly_bigquery_sql(
            sql,
            project_id=self._project_id,
            allowed_datasets=self._settings.allowed_runtime_datasets,
            default_dataset=ds,
        )
        client = self._get_client()
        byte_cap = min(max_bytes_billed, 100_000_000)

        # Preflight dry-run to enforce cost cap before billing
        with traced_span("bigquery.agent_sql_dry_run", {"dataset": ds}):
            dry_cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
            dry_job = client.query(safe_sql, job_config=dry_cfg, timeout=15.0)
            est_bytes = int(dry_job.total_bytes_processed or 0)
            if est_bytes > byte_cap:
                raise SQLSecurityError(
                    f"Query scan estimate ({est_bytes} bytes) exceeds maximum allowed ({byte_cap} bytes)."
                )

        with traced_span("bigquery.agent_sql_execute", {"dataset": ds, "est_bytes": est_bytes}):
            run_cfg = bigquery.QueryJobConfig(
                maximum_bytes_billed=byte_cap,
                use_query_cache=True,
                job_timeout_ms=15_000,
            )
            job = client.query(safe_sql, job_config=run_cfg, timeout=20.0)
            rows = [_serialize_row(r) for r in job.result(timeout=20.0)]
            return {
                "dataset": ds,
                "row_count": len(rows),
                "bytes_processed": int(job.total_bytes_processed or est_bytes),
                "rows": rows[:1000],
            }

    def insert_rows_json(
        self,
        table_name: str,
        rows: list[dict[str, Any]],
        *,
        dataset: str | None = None,
    ) -> int:
        """Append operational rows strictly to operational audit/output tables (never dimensions or raw facts)."""
        writable_tables = frozenset(
            {
                "fact_campaign_recommendations",
                "fact_experiments",
                "fact_daily_insights",
                "fact_agent_executions",
                "fact_research_briefs",
            }
        )
        if table_name not in writable_tables:
            raise SQLSecurityError(f"Runtime writes to table '{table_name}' are forbidden.")
        ds = self._validate_dataset(dataset or self._dataset)
        if not rows:
            return 0
        client = self._get_client()
        table_id = f"{self._project_id}.{ds}.{table_name}"
        # Use load_table_from_json (batch append) so immediate DML UPDATEs work cleanly without streaming-buffer lock!
        job_cfg = bigquery.LoadJobConfig(
            write_disposition=bigquery.WriteDisposition.WRITE_APPEND,
            source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
        )
        with traced_span("bigquery.append_json", {"table": table_name, "count": len(rows)}):
            job = client.load_table_from_json(rows, table_id, job_config=job_cfg)
            job.result(timeout=30.0)
        return len(rows)

    def execute_dml_parameterized(
        self,
        sql_template: str,
        params: list[bigquery.ScalarQueryParameter],
        *,
        target_table: str,
        dataset: str | None = None,
    ) -> int:
        """Execute a strictly parameterized DML UPDATE on allowlisted operational workflow tables."""
        mutable_tables = frozenset(
            {
                "fact_campaign_recommendations",
                "fact_experiments",
                "fact_daily_insights",
            }
        )
        if target_table not in mutable_tables:
            raise SQLSecurityError(f"DML updates on table '{target_table}' are forbidden.")
        ds = self._validate_dataset(dataset or self._dataset)
        sql = sql_template.replace("{{PROJECT_ID}}", self._project_id).replace("{{DATASET}}", ds)
        if "ground_truth" in sql.lower():
            raise SQLSecurityError("Ground truth mutation forbidden.")
        client = self._get_client()
        cfg = bigquery.QueryJobConfig(query_parameters=params)
        with traced_span("bigquery.dml_update", {"table": target_table}):
            job = client.query(sql, job_config=cfg, timeout=30.0)
            job.result(timeout=30.0)
            return int(job.num_dml_affected_rows or 0)

    def log_agent_execution(
        self,
        *,
        execution_id: str,
        workflow_id: str,
        agent_id: str,
        input_references: Any,
        tool_calls: list[dict[str, Any]],
        output: Any,
        execution_status: str,
        model_identifier: str,
        reasoning_level: str,
        prompt_tokens: int,
        output_tokens: int,
        total_tokens: int,
        latency_ms: float,
        error_info: str | None = None,
        trace_id: str | None = None,
    ) -> None:
        """Persist redacted agent execution audit trace into BigQuery `fact_agent_executions`."""
        row = {
            "execution_id": execution_id,
            "workflow_id": workflow_id,
            "agent_id": agent_id,
            "execution_timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
            "input_references": redact_sensitive(json.dumps(input_references, default=str))[:4000],
            "tool_calls": redact_sensitive(json.dumps(tool_calls, default=str))[:8000],
            "output": redact_sensitive(json.dumps(output, default=str))[:8000],
            "execution_status": execution_status,
            "model_identifier": model_identifier,
            "reasoning_level": reasoning_level,
            "prompt_tokens": int(prompt_tokens),
            "output_tokens": int(output_tokens),
            "total_tokens": int(total_tokens),
            "latency_ms": round(float(latency_ms), 2),
            "error_info": redact_sensitive(error_info)[:1000] if error_info else None,
            "trace_id": trace_id or "",
        }
        try:
            self.insert_rows_json("fact_agent_executions", [row])
        except Exception as exc:
            logger.warning("Failed to persist agent trace to BigQuery (%s)", type(exc).__name__)

    def health_check(self) -> dict[str, Any]:
        """Verify live BigQuery connectivity and measure data freshness."""
        try:
            rows = self.query_parameterized(
                "SELECT MAX(date) AS latest_date, COUNT(*) AS daily_rows "
                "FROM `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_daily`"
            )
            r = rows[0] if rows else {}
            return {
                "status": "connected",
                "project_id": self._project_id,
                "dataset": self._dataset,
                "latest_data_date": r.get("latest_date"),
                "daily_fact_rows": r.get("daily_rows", 0),
            }
        except Exception as exc:
            return {
                "status": "error",
                "dataset": self._dataset,
                "error_type": type(exc).__name__,
            }


_DEFAULT_BQ_SERVICE: BigQueryService | None = None


def get_bigquery_service(dataset: str | None = None) -> BigQueryService:
    global _DEFAULT_BQ_SERVICE
    if dataset:
        return BigQueryService(dataset=dataset)
    if _DEFAULT_BQ_SERVICE is None:
        _DEFAULT_BQ_SERVICE = BigQueryService()
    return _DEFAULT_BQ_SERVICE
