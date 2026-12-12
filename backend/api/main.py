"""Hardened FastAPI Backend for the Agentic Marketing Intelligence Platform.

Exposes all authenticated analytical, conversational (Google ADK 2 + Gemini 4 Hydrogen),
proactive workflow, recommendations, research, experiments, predictive, Synthetic Data Lab,
and observability endpoints with zero-bypass security middleware.
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import logging
import re
import uuid
from typing import Any
from urllib.parse import unquote

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from google.cloud import bigquery

from backend.agents.execution import prepare_readonly_execution_plan
from backend.agents.orchestrator import AGENT_CATALOG, run_analyst_chat, stream_analyst_chat
from backend.agents.research import run_research_brief
from backend.analytics.experiments import (
    calculate_required_sample_size,
    evaluate_proportion_experiment,
)
from backend.analytics.metrics import fetch_dimension_breakdown, fetch_portfolio_summary
from backend.analytics.predictive import train_and_evaluate_predictive_suite
from backend.api.schemas import (
    ChatRequest,
    CreateExperimentRequest,
    EvaluateExperimentRequest,
    LoginRequest,
    PubSubEnvelopeRequest,
    PubSubWorkflowData,
    RecommendationDecisionRequest,
    ResearchRunRequest,
    SyntheticGenerateRequest,
    WorkflowTriggerRequest,
)
from backend.api.security import (
    MAX_BODY_BYTES,
    RATE_LIMITER,
    ROUTE_METRICS,
    SessionPrincipal,
    authenticate_user,
    check_json_complexity,
    clear_auth_cookies,
    create_session_token,
    csrf_cookie_name,
    extract_client_ip,
    get_demo_user_by_role,
    get_session_secret,
    issue_csrf_token,
    parse_strict_iso_date,
    rate_limit_tier_for_path,
    require_role,
    revoke_session,
    set_auth_cookies,
    verify_preauth_csrf,
)
from backend.configuration.settings import get_settings
from backend.services.bigquery_service import get_bigquery_service
from backend.services.observability import init_observability
from backend.services.vertex_client import get_hydrogen_client
from backend.tools.marketing_tools import get_creative_performance, investigate_campaign_root_cause
from backend.workflows.engine import Cadence, run_proactive_workflow
from synthetic_data.generator.bq_loader import load_operational_dataset
from synthetic_data.schemas.models import ALL_SCENARIO_CODES, GeneratorConfig

init_observability()
logger = logging.getLogger(__name__)
settings = get_settings()

# Fail fast on startup if production APP_SESSION_SECRET is missing (INV-2.1)
get_session_secret()

app = FastAPI(
    title="Agentic Marketing Intelligence Platform API",
    version="1.0.0",
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Accept", "X-CSRF-Token", "X-Request-Id"],
)


# ==============================================================================
# Zero-Bypass Security & DoS Middleware (INV-2.5, INV-2.6, INV-2.7)
# ==============================================================================

_ALLOWED_METHODS = frozenset({"GET", "POST", "PATCH", "OPTIONS"})
_BAD_PERCENT_RE = re.compile(r"%(?![0-9A-Fa-f]{2})")


def _attach_security_headers(response: Response) -> Response:
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none';"
    if "text/event-stream" in (response.headers.get("content-type") or ""):
        response.headers["Cache-Control"] = "no-cache, no-store, no-transform"
        response.headers["X-Accel-Buffering"] = "no"
    else:
        response.headers["Cache-Control"] = "no-store, private"
    if settings.is_production:
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    return response


@app.middleware("http")
async def security_and_dos_middleware(request: Request, call_next):
    path = request.url.path
    raw_path = request.scope.get("raw_path", b"").decode("latin-1", errors="ignore")
    raw_qs = request.scope.get("query_string", b"").decode("latin-1", errors="ignore")

    # 1. Reject malformed percent-encoding (non-hex or invalid UTF-8) in path & query, or protocol-relative paths (m-3)
    if "//" in path or "%00" in raw_path.lower() or "%00" in raw_qs.lower():
        return _attach_security_headers(JSONResponse({"detail": "Malformed URL path."}, status_code=400))
    if _BAD_PERCENT_RE.search(raw_path) or _BAD_PERCENT_RE.search(raw_qs):
        return _attach_security_headers(JSONResponse({"detail": "Malformed percent-encoding in URL."}, status_code=400))
    try:
        unquote(raw_path, errors="strict")
        unquote(raw_qs, errors="strict")
    except UnicodeDecodeError:
        return _attach_security_headers(JSONResponse({"detail": "Invalid UTF-8 percent-encoding in URL."}, status_code=400))

    # 2. HTTP method allow-list (disable TRACE, PUT, DELETE, etc.)
    if request.method.upper() not in _ALLOWED_METHODS:
        return _attach_security_headers(JSONResponse({"detail": "Method not allowed."}, status_code=405))

    # 3. Tiered LRU rate limiter (skip only minimal liveness probe)
    if path != "/healthz":
        tier, rpm = rate_limit_tier_for_path(path)
        client_ip = extract_client_ip(request)
        if not RATE_LIMITER.allow(f"{tier}:{client_ip}", rpm):
            return _attach_security_headers(
                JSONResponse({"detail": "Rate limit exceeded. Please retry shortly."}, status_code=429)
            )

    # 4. Streaming body size cap (<= 1 MB) + strict JSON Content-Type & depth guard including +json (M-1)
    if request.method.upper() in ("POST", "PATCH"):
        ct_raw = request.headers.get("content-type", "")
        ct_media = ct_raw.split(";", 1)[0].strip().lower()
        chunks: list[bytes] = []
        total = 0
        async for chunk in request.stream():
            total += len(chunk)
            if total > MAX_BODY_BYTES:
                return _attach_security_headers(
                    JSONResponse({"detail": "Payload too large (max 1 MB)."}, status_code=413)
                )
            chunks.append(chunk)
        body_bytes = b"".join(chunks)
        request._body = body_bytes
        if body_bytes:
            is_json_ct = ct_media == "application/json" or ct_media.endswith("+json")
            if not is_json_ct:
                return _attach_security_headers(
                    JSONResponse({"detail": "Unsupported Media Type; application/json required."}, status_code=415)
                )
            try:
                parsed = json.loads(body_bytes.decode("utf-8"))
            except RecursionError:
                return _attach_security_headers(
                    JSONResponse({"detail": "JSON nesting depth exceeds limit."}, status_code=400)
                )
            except Exception:
                return _attach_security_headers(
                    JSONResponse({"detail": "Malformed JSON request body."}, status_code=400)
                )
            try:
                check_json_complexity(parsed)
            except HTTPException as exc:
                return _attach_security_headers(JSONResponse({"detail": exc.detail}, status_code=exc.status_code))

    response = await call_next(request)

    # 5. Route-collapsed telemetry (unknown 404 paths collapse to "/*")
    route = request.scope.get("route")
    template = getattr(route, "path", "/*") if route else "/*"
    ROUTE_METRICS.record(template, response.status_code)

    # 6. Hardened HTTP Security Headers
    return _attach_security_headers(response)


# ==============================================================================
# Public Minimal Liveness & Auth Endpoints
# ==============================================================================


@app.get("/healthz")
async def liveness() -> dict[str, str]:
    """Minimal public liveness probe (zero internal diagnostics leaked)."""
    return {"status": "ok"}


@app.get("/api/auth/csrf")
async def get_csrf(request: Request, response: Response) -> dict[str, str]:
    """Issue a pre-authentication Double-Submit CSRF cookie & token for login."""
    tok = issue_csrf_token("preauth")
    https = request.headers.get("x-forwarded-proto", request.url.scheme).lower() == "https" or settings.is_production
    response.set_cookie(
        key=csrf_cookie_name(request),
        value=tok,
        max_age=1800,
        path="/",
        secure=https,
        httponly=False,
        samesite="lax",
    )
    return {"csrf_token": tok}


@app.post("/api/auth/login")
async def login(payload: LoginRequest, request: Request, response: Response) -> dict[str, Any]:
    """Authenticate user via server-side scrypt check (or gated demo role) with CSRF validation."""
    verify_preauth_csrf(request)
    user = None
    if payload.demo_role is not None:
        user = get_demo_user_by_role(payload.demo_role)
    elif payload.email and payload.password:
        user = authenticate_user(payload.email, payload.password)

    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials.")

    tok, principal = create_session_token(user)
    csrf_tok = set_auth_cookies(request, response, tok, principal)
    return {
        "authenticated": True,
        "user": {
            "email": principal.email,
            "display_name": principal.display_name,
            "role": principal.role,
        },
        "csrf_token": csrf_tok,
    }


@app.post("/api/auth/logout")
async def logout(
    request: Request,
    response: Response,
    principal: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, bool]:
    """Revoke server-side session JTI and clear hardened cookies."""
    revoke_session(principal.jti, principal.exp)
    clear_auth_cookies(request, response)
    return {"logged_out": True}


@app.get("/api/auth/me")
async def auth_me(
    request: Request,
    principal: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, Any]:
    csrf_tok = request.cookies.get("__Host-mi_csrf") or request.cookies.get("mi_csrf") or ""
    return {
        "authenticated": True,
        "user": {
            "email": principal.email,
            "display_name": principal.display_name,
            "role": principal.role,
        },
        "csrf_token": csrf_tok,
    }


# ==============================================================================
# Dashboard Endpoints (Viewer+)
# ==============================================================================


@app.get("/api/dashboard/summary")
async def dashboard_summary(
    days: int = Query(default=180, ge=7, le=365),
    dataset: str = Query(default="marketing_intelligence", pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$"),
    _: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, Any]:
    svc = get_bigquery_service(dataset)
    return fetch_portfolio_summary(svc, days=days)


@app.get("/api/dashboard/trends")
async def dashboard_trends(
    days: int = Query(default=90, ge=7, le=365),
    dataset: str = Query(default="marketing_intelligence", pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$"),
    _: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, Any]:
    svc = get_bigquery_service(dataset)
    rows = svc.query_parameterized(
        """
        WITH bounds AS (SELECT MAX(date) AS max_date FROM `{{PROJECT_ID}}.{{DATASET}}.vw_daily_portfolio_trends`)
        SELECT t.*
        FROM `{{PROJECT_ID}}.{{DATASET}}.vw_daily_portfolio_trends` t, bounds b
        WHERE t.date > DATE_SUB(b.max_date, INTERVAL @days DAY)
        ORDER BY t.date
        """,
        params=[bigquery.ScalarQueryParameter("days", "INT64", days)],
    )
    return {"dataset": dataset, "days": days, "trends": rows}


@app.get("/api/dashboard/breakdowns")
async def dashboard_breakdowns(
    days: int = Query(default=90, ge=7, le=365),
    dataset: str = Query(default="marketing_intelligence", pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$"),
    _: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, Any]:
    svc = get_bigquery_service(dataset)
    return {
        "dataset": dataset,
        "days": days,
        "games": fetch_dimension_breakdown("game", svc, days=days),
        "platforms": fetch_dimension_breakdown("platform", svc, days=days),
        "countries": fetch_dimension_breakdown("country", svc, days=days),
    }


# ==============================================================================
# Campaign Explorer & Deep Drill-Down (Viewer+)
# ==============================================================================


@app.get("/api/campaigns")
async def list_campaigns(
    dataset: str = Query(default="marketing_intelligence", pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$"),
    game_id: str | None = Query(default=None, pattern=r"^[A-Za-z0-9_\-]{1,32}$"),
    platform_id: str | None = Query(default=None, pattern=r"^[A-Za-z0-9_\-]{1,32}$"),
    country_code: str | None = Query(default=None, pattern=r"^[A-Z]{2,3}$"),
    status_filter: str | None = Query(default=None, alias="status", pattern=r"^(active|paused)$"),
    profitability: str | None = Query(default=None, pattern=r"^(profitable|unprofitable)$"),
    min_roas: float | None = Query(default=None, ge=0.0, le=100.0),
    max_cpi: float | None = Query(default=None, ge=0.0, le=1000.0),
    date_from: str | None = Query(default=None),
    date_to: str | None = Query(default=None),
    search: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=100, ge=1, le=200),
    _: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, Any]:
    d_from = parse_strict_iso_date(date_from, "date_from")
    d_to = parse_strict_iso_date(date_to, "date_to")
    if d_from and d_to and d_from > d_to:
        raise HTTPException(status_code=400, detail="date_from must be <= date_to.")

    svc = get_bigquery_service(dataset)
    clauses = ["1=1"]
    params: list[bigquery.ScalarQueryParameter] = [
        bigquery.ScalarQueryParameter("lim", "INT64", limit)
    ]
    if game_id:
        clauses.append("game_id = @game_id")
        params.append(bigquery.ScalarQueryParameter("game_id", "STRING", game_id))
    if platform_id:
        clauses.append("platform_id = @platform_id")
        params.append(bigquery.ScalarQueryParameter("platform_id", "STRING", platform_id))
    if country_code:
        clauses.append("country_code = @country_code")
        params.append(bigquery.ScalarQueryParameter("country_code", "STRING", country_code))
    if status_filter:
        clauses.append("status = @status")
        params.append(bigquery.ScalarQueryParameter("status", "STRING", status_filter))
    if profitability == "profitable":
        clauses.append("contribution_profit > 0")
    elif profitability == "unprofitable":
        clauses.append("contribution_profit <= 0")
    if min_roas is not None:
        clauses.append("roas >= @min_roas")
        params.append(bigquery.ScalarQueryParameter("min_roas", "FLOAT64", min_roas))
    if max_cpi is not None:
        clauses.append("cpi <= @max_cpi")
        params.append(bigquery.ScalarQueryParameter("max_cpi", "FLOAT64", max_cpi))
    if d_from:
        clauses.append("last_date >= @d_from")
        params.append(bigquery.ScalarQueryParameter("d_from", "DATE", d_from.isoformat()))
    if d_to:
        clauses.append("first_date <= @d_to")
        params.append(bigquery.ScalarQueryParameter("d_to", "DATE", d_to.isoformat()))
    if search:
        clauses.append("(LOWER(campaign_id) LIKE @q OR LOWER(campaign_name) LIKE @q OR LOWER(game_name) LIKE @q)")
        params.append(bigquery.ScalarQueryParameter("q", "STRING", f"%{search.strip().lower()}%"))

    rows = svc.query_parameterized(
        f"""
        SELECT *
        FROM `{{{{PROJECT_ID}}}}.{{{{DATASET}}}}.vw_campaign_performance`
        WHERE {' AND '.join(clauses)}
        ORDER BY spend DESC
        LIMIT @lim
        """,
        params=params,
    )
    return {"dataset": dataset, "count": len(rows), "campaigns": rows}


@app.get("/api/campaigns/{campaign_id}")
async def get_campaign_detail(
    campaign_id: str,
    dataset: str = Query(default="marketing_intelligence", pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$"),
    _: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, Any]:
    if not campaign_id or len(campaign_id) > 40 or not all(c.isalnum() or c in "-_" for c in campaign_id):
        raise HTTPException(status_code=400, detail="Invalid campaign_id.")
    svc = get_bigquery_service(dataset)
    p = [bigquery.ScalarQueryParameter("cid", "STRING", campaign_id)]
    daily = svc.query_parameterized(
        """
        SELECT date, SUM(impressions) AS impressions, SUM(clicks) AS clicks, SUM(installs) AS installs,
               ROUND(SUM(spend), 2) AS spend, ROUND(SUM(attributed_revenue), 2) AS attributed_revenue,
               ROUND(SAFE_DIVIDE(SUM(clicks), SUM(impressions)), 6) AS ctr,
               ROUND(SAFE_DIVIDE(SUM(spend), SUM(installs)), 4) AS cpi,
               ROUND(SAFE_DIVIDE(SUM(attributed_revenue), SUM(spend)), 4) AS roas
        FROM `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_daily`
        WHERE campaign_id = @cid
        GROUP BY date
        ORDER BY date
        """,
        params=p,
    )
    if not daily:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    diag = investigate_campaign_root_cause(campaign_id)
    recs = svc.query_parameterized(
        "SELECT * FROM `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_recommendations` WHERE campaign_id = @cid ORDER BY created_at DESC LIMIT 10",
        params=p,
    )
    return {
        "campaign_id": campaign_id,
        "overview": diag.get("overview"),
        "daily_series": daily,
        "creatives": get_creative_performance(campaign_id=campaign_id, limit=10)["creatives"],
        "cohort_iap_reconciliation": diag.get("cohort_iap_reconciliation", []),
        "platform_peer_cpi": diag.get("platform_peer_cpi", {}),
        "recommendations": recs,
    }


# ==============================================================================
# AI Analyst Conversational Interface (Google ADK 2 + Gemini 4 Hydrogen)
# ==============================================================================


@app.post("/api/chat")
async def analyst_chat(
    payload: ChatRequest,
    principal: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, Any]:
    return await run_analyst_chat(
        message=payload.message,
        user_id=principal.email,
        session_id=payload.session_id,
        reasoning_level=payload.reasoning_level,
    )


@app.post("/api/chat/stream")
async def analyst_chat_stream(
    payload: ChatRequest,
    request: Request,
    principal: SessionPrincipal = Depends(require_role("viewer")),
) -> StreamingResponse:
    """Server-Sent Events (SSE) stream emitting live ADK 2 execution steps & incremental Gemini 4 Hydrogen text."""

    async def event_generator():
        try:
            async for ev in stream_analyst_chat(
                message=payload.message,
                user_id=principal.email,
                session_id=payload.session_id,
                reasoning_level=payload.reasoning_level,
            ):
                if await request.is_disconnected():
                    break
                ev_type = str(ev.get("type", "message"))
                data_json = json.dumps(ev, default=str, ensure_ascii=False)
                yield f"event: {ev_type}\ndata: {data_json}\n\n"
        except Exception as exc:
            logger.error("Chat SSE stream failed: %s", type(exc).__name__)
            err_payload = json.dumps(
                {"type": "error", "detail": "An error occurred while streaming the analytical response."}
            )
            yield f"event: error\ndata: {err_payload}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# ==============================================================================
# Proactive Insights & Autonomous Workflows (ADK 2 DAG + Cloud Scheduler / PubSub)
# ==============================================================================


@app.get("/api/insights")
async def list_insights(
    dataset: str = Query(default="marketing_intelligence", pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$"),
    severity: str | None = Query(default=None, pattern=r"^(low|medium|high|critical)$"),
    limit: int = Query(default=50, ge=1, le=200),
    _: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, Any]:
    svc = get_bigquery_service(dataset)
    params: list[bigquery.ScalarQueryParameter] = [bigquery.ScalarQueryParameter("lim", "INT64", limit)]
    where = ""
    if severity:
        where = "WHERE severity = @sev"
        params.append(bigquery.ScalarQueryParameter("sev", "STRING", severity))
    rows = svc.query_parameterized(
        f"SELECT * FROM `{{{{PROJECT_ID}}}}.{{{{DATASET}}}}.fact_daily_insights` {where} ORDER BY created_at DESC LIMIT @lim",
        params=params,
    )
    return {"dataset": dataset, "count": len(rows), "insights": rows}


@app.post("/api/workflows/run/{cadence}")
async def trigger_workflow(
    cadence: Cadence,
    payload: WorkflowTriggerRequest | None = None,
    _: SessionPrincipal = Depends(require_role("analyst", allow_oidc=True)),
) -> dict[str, Any]:
    req = payload or WorkflowTriggerRequest()
    return await run_proactive_workflow(
        cadence=cadence,
        dataset=req.dataset,
        trigger_source=req.trigger_source,
        force=req.force,
        reasoning_level=req.reasoning_level,
    )


@app.post("/api/workflows/pubsub")
async def pubsub_workflow_push(
    payload: PubSubEnvelopeRequest,
    _: SessionPrincipal = Depends(require_role("admin", allow_oidc=True)),
) -> dict[str, Any]:
    """Authenticated Pub/Sub push handler with strict fail-closed Pydantic validation (M-3)."""
    raw_data = payload.message.data
    if raw_data:
        try:
            decoded_obj = json.loads(base64.b64decode(raw_data, validate=True).decode("utf-8"))
            if not isinstance(decoded_obj, dict):
                raise ValueError("Pub/Sub data must decode to a JSON object.")
            wf_data = PubSubWorkflowData.model_validate(decoded_obj)
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid base64 or workflow payload in Pub/Sub message.")
    else:
        wf_data = PubSubWorkflowData()
    return await run_proactive_workflow(
        cadence=wf_data.cadence,
        dataset=wf_data.dataset,
        trigger_source="pubsub_push",
        force=False,
    )


# ==============================================================================
# Recommendations Center (Human-in-the-Loop Approval Gate — Read-Only v1)
# ==============================================================================


@app.get("/api/recommendations")
async def list_recommendations(
    dataset: str = Query(default="marketing_intelligence", pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$"),
    status_filter: str | None = Query(default=None, alias="status", pattern=r"^(pending|approved|rejected|executed)$"),
    limit: int = Query(default=60, ge=1, le=200),
    _: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, Any]:
    svc = get_bigquery_service(dataset)
    params: list[bigquery.ScalarQueryParameter] = [bigquery.ScalarQueryParameter("lim", "INT64", limit)]
    where = ""
    if status_filter:
        where = "WHERE status = @st"
        params.append(bigquery.ScalarQueryParameter("st", "STRING", status_filter))
    rows = svc.query_parameterized(
        f"SELECT * FROM `{{{{PROJECT_ID}}}}.{{{{DATASET}}}}.fact_campaign_recommendations` {where} ORDER BY created_at DESC LIMIT @lim",
        params=params,
    )
    return {"dataset": dataset, "count": len(rows), "recommendations": rows}


@app.post("/api/recommendations/{recommendation_id}/decision")
async def decide_recommendation(
    recommendation_id: str,
    payload: RecommendationDecisionRequest,
    dataset: str = Query(default="marketing_intelligence", pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$"),
    principal: SessionPrincipal = Depends(require_role("analyst")),
) -> dict[str, Any]:
    """Explicit Human-in-the-Loop approval or rejection (v1 strictly read-only on ad platforms)."""
    if not recommendation_id or len(recommendation_id) > 64 or not all(c.isalnum() or c in "-_" for c in recommendation_id):
        raise HTTPException(status_code=400, detail="Invalid recommendation_id.")
    svc = get_bigquery_service(dataset)
    existing = svc.query_parameterized(
        "SELECT * FROM `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_recommendations` WHERE recommendation_id = @rid LIMIT 1",
        params=[bigquery.ScalarQueryParameter("rid", "STRING", recommendation_id)],
    )
    if not existing:
        raise HTTPException(status_code=404, detail="Recommendation not found.")
    rec = existing[0]
    if rec.get("status") not in ("pending",):
        raise HTTPException(
            status_code=409,
            detail=f"Recommendation already finalized with status '{rec.get('status')}'.",
        )

    new_status = "approved" if payload.decision == "approve" else "rejected"
    now_iso = dt.datetime.now(dt.timezone.utc).isoformat()
    plan = (
        prepare_readonly_execution_plan(
            recommendation_id=recommendation_id,
            campaign_id=str(rec["campaign_id"]),
            recommendation_type=str(rec["recommendation_type"]),
            action_description=str(rec["action"]),
        ).model_dump()
        if new_status == "approved"
        else None
    )
    outcome_note = json.dumps(
        {
            "type": "human_decision_audit",
            "decision": new_status,
            "notes": payload.notes,
            "mode": "v1_read_only_no_ad_platform_mutation",
            "execution_plan_id": plan["plan_id"] if plan else None,
        }
    )

    svc.execute_dml_parameterized(
        """
        UPDATE `{{PROJECT_ID}}.{{DATASET}}.fact_campaign_recommendations`
        SET status = @new_status,
            decided_by = @decided_by,
            decided_at = TIMESTAMP(@decided_at),
            actual_outcome = @outcome
        WHERE recommendation_id = @rid
        """,
        params=[
            bigquery.ScalarQueryParameter("new_status", "STRING", new_status),
            bigquery.ScalarQueryParameter("decided_by", "STRING", principal.email),
            bigquery.ScalarQueryParameter("decided_at", "STRING", now_iso),
            bigquery.ScalarQueryParameter("outcome", "STRING", outcome_note),
            bigquery.ScalarQueryParameter("rid", "STRING", recommendation_id),
        ],
        target_table="fact_campaign_recommendations",
    )
    return {
        "recommendation_id": recommendation_id,
        "status": new_status,
        "decided_by": principal.email,
        "decided_at": now_iso,
        "execution_plan": plan,
    }


# ==============================================================================
# Research Center, Experiments Center & Predictive Intelligence
# ==============================================================================


@app.get("/api/research")
async def list_research(
    dataset: str = Query(default="marketing_intelligence", pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$"),
    _: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, Any]:
    svc = get_bigquery_service(dataset)
    rows = svc.query_parameterized(
        "SELECT * FROM `{{PROJECT_ID}}.{{DATASET}}.fact_research_briefs` ORDER BY created_at DESC LIMIT 25"
    )
    return {"dataset": dataset, "count": len(rows), "briefs": rows}


@app.post("/api/research/run")
async def create_research(
    payload: ResearchRunRequest,
    _: SessionPrincipal = Depends(require_role("analyst")),
) -> dict[str, Any]:
    return await run_research_brief(
        topic=payload.topic,
        category=payload.category,
        reasoning_level=payload.reasoning_level,
        persist=True,
    )


@app.get("/api/experiments")
async def list_experiments(
    dataset: str = Query(default="marketing_intelligence", pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$"),
    _: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, Any]:
    svc = get_bigquery_service(dataset)
    rows = svc.query_parameterized(
        "SELECT * FROM `{{PROJECT_ID}}.{{DATASET}}.fact_experiments` ORDER BY created_at DESC LIMIT 50"
    )
    return {"dataset": dataset, "count": len(rows), "experiments": rows}


@app.post("/api/experiments")
async def create_experiment(
    payload: CreateExperimentRequest,
    dataset: str = Query(default="marketing_intelligence", pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$"),
    _: SessionPrincipal = Depends(require_role("analyst")),
) -> dict[str, Any]:
    svc = get_bigquery_service(dataset)
    sizing = calculate_required_sample_size(
        baseline_rate=payload.baseline_rate,
        minimum_detectable_lift=payload.minimum_detectable_lift,
    )
    exp_id = f"EXP-{uuid.uuid4().hex[:6].upper()}"
    today = dt.date.today().isoformat()
    row = {
        "experiment_id": exp_id,
        "campaign_id": payload.campaign_id,
        "hypothesis": payload.hypothesis,
        "control_group": payload.control_group,
        "treatment_group": payload.treatment_group,
        "start_date": today,
        "end_date": None,
        "success_metric": payload.success_metric,
        "sample_size_required": sizing["sample_size_per_arm"],
        "actual_result": "Running — collecting statistically powered cohort observations.",
        "p_value": None,
        "lift_pct": None,
        "experiment_status": "running",
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    svc.insert_rows_json("fact_experiments", [row])
    return {"experiment": row, "power_analysis": sizing}


@app.post("/api/experiments/{experiment_id}/evaluate")
async def evaluate_experiment(
    experiment_id: str,
    payload: EvaluateExperimentRequest,
    dataset: str = Query(default="marketing_intelligence", pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$"),
    _: SessionPrincipal = Depends(require_role("analyst")),
) -> dict[str, Any]:
    if not experiment_id or len(experiment_id) > 40 or not all(c.isalnum() or c in "-_" for c in experiment_id):
        raise HTTPException(status_code=400, detail="Invalid experiment_id.")
    svc = get_bigquery_service(dataset)
    exists = svc.query_parameterized(
        "SELECT experiment_id FROM `{{PROJECT_ID}}.{{DATASET}}.fact_experiments` WHERE experiment_id = @eid LIMIT 1",
        params=[bigquery.ScalarQueryParameter("eid", "STRING", experiment_id)],
    )
    if not exists:
        raise HTTPException(status_code=404, detail="Experiment not found.")
    res = evaluate_proportion_experiment(
        control_successes=payload.control_successes,
        control_total=payload.control_total,
        treatment_successes=payload.treatment_successes,
        treatment_total=payload.treatment_total,
    )
    status_val = "completed" if not res["underpowered"] else "running"
    svc.execute_dml_parameterized(
        """
        UPDATE `{{PROJECT_ID}}.{{DATASET}}.fact_experiments`
        SET p_value = @pv, lift_pct = @lift, actual_result = @res, experiment_status = @st
        WHERE experiment_id = @eid
        """,
        params=[
            bigquery.ScalarQueryParameter("pv", "FLOAT64", res["p_value"]),
            bigquery.ScalarQueryParameter("lift", "FLOAT64", res["lift_pct"]),
            bigquery.ScalarQueryParameter("res", "STRING", f"Verdict: {res['verdict']} (lift {res['lift_pct']:+.2f}%, p={res['p_value']})"),
            bigquery.ScalarQueryParameter("st", "STRING", status_val),
            bigquery.ScalarQueryParameter("eid", "STRING", experiment_id),
        ],
        target_table="fact_experiments",
    )
    return {"experiment_id": experiment_id, "evaluation": res}


@app.get("/api/predictive/summary")
async def predictive_summary(
    incremental_budget_usd: float = Query(default=20_000.0, ge=0.0, le=2_000_000.0),
    dataset: str = Query(default="marketing_intelligence", pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$"),
    _: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, Any]:
    return train_and_evaluate_predictive_suite(
        get_bigquery_service(dataset),
        incremental_budget_usd=incremental_budget_usd,
    )


# ==============================================================================
# Synthetic Data Lab (Admin-Only, Strictly Zero Access to _prod or _ground_truth)
# ==============================================================================


@app.get("/api/synthetic/status")
async def synthetic_status(
    dataset: str = Query(default="marketing_intelligence", pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$"),
    _: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, Any]:
    svc = get_bigquery_service(dataset)
    tables = [
        "dimension_games", "dimension_platforms", "dimension_countries", "dimension_audiences",
        "dimension_campaigns", "dimension_ad_groups", "dimension_creatives",
        "fact_campaign_daily", "fact_user_acquisition", "fact_user_events",
        "fact_user_purchases", "fact_user_retention", "fact_campaign_recommendations",
        "fact_experiments", "fact_daily_insights", "fact_research_briefs", "fact_agent_executions",
    ]
    union_sql = " UNION ALL ".join(
        f"SELECT '{t}' AS tbl, COUNT(*) AS cnt FROM `{{{{PROJECT_ID}}}}.{{{{DATASET}}}}.{t}`"
        for t in tables
    )
    rows = svc.query_parameterized(union_sql)
    counts = {r["tbl"]: int(r["cnt"]) for r in rows}
    return {
        "dataset": dataset,
        "available_scenarios": list(ALL_SCENARIO_CODES),
        "table_counts": counts,
        "protected_datasets": ["marketing_intelligence_prod", "marketing_intelligence_ground_truth"],
    }


@app.post("/api/synthetic/generate")
async def synthetic_generate(
    payload: SyntheticGenerateRequest,
    _: SessionPrincipal = Depends(require_role("admin")),
) -> dict[str, Any]:
    """Admin-only dataset generation into operational/demo/test datasets.
    INV-1.2: NEVER writes to marketing_intelligence_ground_truth or *_prod."""
    cfg = GeneratorConfig(
        target_dataset=payload.target_dataset,
        num_games=payload.num_games,
        num_campaigns=payload.num_campaigns,
        history_days=payload.history_days,
        num_users=payload.num_users,
        num_events_target=payload.num_events_target,
        num_purchases_target=payload.num_purchases_target,
        scenarios=payload.scenarios,
        seed=payload.seed,
        write_ground_truth=False,
    )
    res = load_operational_dataset(cfg, allow_ground_truth_write=False)
    return res.model_dump(mode="json")


@app.post("/api/synthetic/reset")
async def synthetic_reset_demo(
    _: SessionPrincipal = Depends(require_role("admin")),
) -> dict[str, Any]:
    """Reset the demo sandbox dataset (`marketing_intelligence_demo`) to seed 101."""
    cfg = GeneratorConfig(
        target_dataset="marketing_intelligence_demo",
        num_games=5,
        num_campaigns=100,
        history_days=180,
        num_users=15_000,
        num_events_target=60_000,
        num_purchases_target=15_000,
        scenarios=list(ALL_SCENARIO_CODES),
        seed=101,
        write_ground_truth=False,
    )
    res = load_operational_dataset(cfg, allow_ground_truth_write=False)
    return res.model_dump(mode="json")


# ==============================================================================
# System Health, Observability & Latest Evaluation Report (Viewer+)
# ==============================================================================


@app.get("/api/system/health")
async def system_health(
    ping_vertex: bool = Query(default=False),
    dataset: str = Query(default="marketing_intelligence", pattern=r"^(marketing_intelligence|marketing_intelligence_demo|marketing_intelligence_test)$"),
    _: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, Any]:
    svc = get_bigquery_service(dataset)
    bq_status = svc.health_check()
    vertex_status = (
        await get_hydrogen_client().health_check()
        if ping_vertex
        else {
            "status": "configured",
            "model_id": settings.VERTEX_MODEL_ID,
            "location": settings.VERTEX_LOCATION,
        }
    )
    executions = svc.query_parameterized(
        """
        SELECT execution_id, workflow_id, agent_id, execution_timestamp, execution_status,
               model_identifier, reasoning_level, prompt_tokens, output_tokens, total_tokens,
               latency_ms, error_info, trace_id
        FROM `{{PROJECT_ID}}.{{DATASET}}.fact_agent_executions`
        ORDER BY execution_timestamp DESC
        LIMIT 30
        """
    )
    agg = svc.query_parameterized(
        """
        SELECT
          COUNT(*) AS total_runs,
          COUNTIF(execution_status = 'failed') AS failed_runs,
          ROUND(AVG(latency_ms), 2) AS avg_latency_ms,
          COALESCE(SUM(total_tokens), 0) AS total_tokens_used,
          MAX(execution_timestamp) AS last_execution_at
        FROM `{{PROJECT_ID}}.{{DATASET}}.fact_agent_executions`
        """
    )
    return {
        "environment": settings.ENVIRONMENT,
        "agent_framework": "Google ADK 2",
        "bigquery": bq_status,
        "vertex_ai": vertex_status,
        "agent_catalog": AGENT_CATALOG,
        "execution_summary": agg[0] if agg else {},
        "recent_executions": executions,
        "http_metrics": ROUTE_METRICS.snapshot(),
    }


@app.get("/api/evaluation/latest")
async def get_latest_evaluation_report(
    _: SessionPrincipal = Depends(require_role("viewer")),
) -> dict[str, Any]:
    """Serve the latest offline evaluation report artifact (generated outside runtime ground-truth boundary)."""
    from pathlib import Path

    report_path = Path(__file__).resolve().parents[2] / "evaluation" / "reports" / "latest_evaluation_report.json"
    if not report_path.exists():
        return {"status": "not_run_yet", "report": None}
    return {"status": "available", "report": json.loads(report_path.read_text(encoding="utf-8"))}


if __name__ == "__main__":
    import uvicorn

    # Local dev binds strictly to 127.0.0.1 (never 0.0.0.0); Cloud Run container overrides via Dockerfile CMD
    uvicorn.run("backend.api.main:app", host="127.0.0.1", port=8080, reload=False)
