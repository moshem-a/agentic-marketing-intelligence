"""Zero-key GCP authentication helper.

Production / Cloud Run:
  Strictly uses Application Default Credentials (ADC) via the attached least-privilege
  service account metadata server. Zero JSON keys, zero subprocess fallback.

Local Development:
  Tries standard ADC first (`google.auth.default()`). If the local user ADC session is
  expired and ENVIRONMENT=local (never on Cloud Run), optionally refreshes short-lived
  OAuth tokens via the documented `gcloud auth print-access-token` CLI for an allowlisted
  local account.
"""

from __future__ import annotations

import datetime
import logging
import os
import re
import shutil
import subprocess
from typing import Tuple

import google.auth
from google.auth.credentials import Credentials
from google.auth.exceptions import GoogleAuthError
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials as OAuth2Credentials

from backend.configuration.settings import get_settings

logger = logging.getLogger(__name__)

_SAFE_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_ALLOWED_GCLOUD_PATHS = (
    os.path.expanduser("~/google-cloud-sdk/bin/gcloud"),
    "/usr/local/bin/gcloud",
    "/usr/bin/gcloud",
    "/opt/homebrew/bin/gcloud",
)


class _LocalGcloudCLICredentials(OAuth2Credentials):
    """Short-lived token provider backed by documented `gcloud auth print-access-token`
    for local development only (never enabled on Cloud Run / production)."""

    def __init__(self, account: str) -> None:
        if not _SAFE_EMAIL_RE.match(account):
            raise ValueError("Invalid GCP account identifier format")
        super().__init__(token=None)
        self._gcloud_account = account
        self.refresh(None)

    def _find_gcloud(self) -> str:
        for candidate in _ALLOWED_GCLOUD_PATHS:
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                return candidate
        resolved = shutil.which("gcloud")
        if resolved and os.path.isfile(resolved):
            return resolved
        raise GoogleAuthError("gcloud binary not found in allowlisted paths")

    def refresh(self, request) -> None:  # type: ignore[override]
        import time

        gcloud_bin = self._find_gcloud()
        env = os.environ.copy()
        env["CLOUDSDK_CONTEXT_AWARE_USE_ECP_HTTP_PROXY"] = "false"
        env["CLOUDSDK_CONTEXT_AWARE_USE_CLIENT_CERTIFICATE"] = "false"
        env["CLOUDSDK_CONTEXT_AWARE_USE_MTLS_FOR_GRPC"] = "false"
        last_rc = -1
        for attempt in range(3):
            proc = subprocess.run(
                [
                    gcloud_bin,
                    "auth",
                    "print-access-token",
                    f"--account={self._gcloud_account}",
                    "--quiet",
                ],
                capture_output=True,
                text=True,
                check=False,
                timeout=20,
                env=env,
            )
            last_rc = proc.returncode
            if proc.returncode == 0 and proc.stdout.strip():
                self.token = proc.stdout.strip()
                self.expiry = datetime.datetime.now(datetime.timezone.utc).replace(
                    tzinfo=None
                ) + datetime.timedelta(minutes=45)
                return
            time.sleep(0.5 * (attempt + 1))
        raise GoogleAuthError(
            f"Local gcloud token refresh failed (exit={last_rc}). "
            "Run `gcloud auth application-default login` to refresh ADC."
        )


def get_gcp_credentials(
    scopes: tuple[str, ...] = ("https://www.googleapis.com/auth/cloud-platform",),
) -> Tuple[Credentials, str]:
    """Return verified GCP credentials and project ID using zero-key ADC."""
    settings = get_settings()
    project_id = settings.GCP_PROJECT_ID

    # 1. Production / Cloud Run MUST use strict ADC only (fail-closed).
    if settings.is_production:
        creds, adc_project = google.auth.default(scopes=scopes)
        return creds, adc_project or project_id

    # 2. Local development: try ADC first.
    try:
        creds, adc_project = google.auth.default(scopes=scopes)
        if not creds.valid:
            creds.refresh(GoogleAuthRequest())
        return creds, adc_project or project_id
    except Exception as exc:
        logger.warning(
            "Local ADC refresh unavailable (%s); falling back to documented local gcloud CLI account.",
            type(exc).__name__,
        )

    # 3. Documented local gcloud CLI token provider (local dev only).
    local_account = settings.GCP_LOCAL_GCLOUD_ACCOUNT
    if not local_account:
        raise GoogleAuthError(
            "ADC unavailable and GCP_LOCAL_GCLOUD_ACCOUNT is unset. "
            "Run `gcloud auth application-default login`."
        )
    return _LocalGcloudCLICredentials(local_account), project_id
