"""Secure secret management backed by Google Cloud Secret Manager.

Never hardcode API keys or credentials in source files. In production, secrets
are retrieved from Google Cloud Secret Manager using Workload Identity / ADC.
In local development and CI, environment variables serve as a controlled fallback.
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Protocol


class SecretClientProtocol(Protocol):
    """Minimal protocol for a Secret Manager client to enable clean testing."""

    def access_secret_version(self, request: dict[str, str]): ...


class SecretNotFoundError(RuntimeError):
    """Raised when a required secret cannot be resolved from any backend."""


class SecretProvider:
    """Resolves application secrets via GCP Secret Manager or environment variables."""

    def __init__(
        self,
        project_id: str | None = None,
        use_secret_manager: bool = False,
        client: SecretClientProtocol | None = None,
    ) -> None:
        self.project_id = project_id or os.getenv("GOOGLE_CLOUD_PROJECT")
        self.use_secret_manager = use_secret_manager
        self._client = client

    def _get_gcp_client(self) -> SecretClientProtocol:
        if self._client is not None:
            return self._client
        from google.cloud import secretmanager  # type: ignore[import-untyped]

        self._client = secretmanager.SecretManagerServiceClient()
        return self._client

    def get_secret(
        self,
        secret_name: str,
        env_var: str | None = None,
        version: str = "latest",
        required: bool = True,
    ) -> str | None:
        """Retrieve a secret value securely.

        Args:
            secret_name: Secret ID in Google Cloud Secret Manager (e.g. ``gemini-api-key``).
            env_var: Optional environment variable name for local/CI fallback.
            version: Secret Manager version label (default ``latest``).
            required: If True, raises ``SecretNotFoundError`` when missing.

        Returns:
            The secret string, or ``None`` if not required and unavailable.
        """
        if self.use_secret_manager:
            if not self.project_id:
                raise SecretNotFoundError(
                    "GOOGLE_CLOUD_PROJECT must be set when TRIPBUDDY_USE_SECRET_MANAGER=TRUE."
                )
            resource_name = f"projects/{self.project_id}/secrets/{secret_name}/versions/{version}"
            client = self._get_gcp_client()
            response = client.access_secret_version(request={"name": resource_name})
            payload = response.payload.data.decode("utf-8").strip()
            if payload:
                return payload

        fallback_env = env_var or secret_name.upper().replace("-", "_")
        value = os.getenv(fallback_env)
        if value:
            return value.strip()

        if required:
            raise SecretNotFoundError(
                f"Secret '{secret_name}' not found. Configure Google Cloud Secret Manager "
                f"or set environment variable '{fallback_env}'."
            )
        return None


@lru_cache(maxsize=1)
def get_secret_provider() -> SecretProvider:
    """Return a cached SecretProvider configured from runtime settings."""
    from tripbuddy.config import get_settings

    settings = get_settings()
    return SecretProvider(
        project_id=settings.google_cloud_project,
        use_secret_manager=settings.use_secret_manager,
    )


def bootstrap_runtime_credentials() -> None:
    """Inject runtime API credentials from Secret Manager into the process environment.

    Called once at startup when ``TRIPBUDDY_USE_SECRET_MANAGER=TRUE`` and
    ``GOOGLE_GENAI_USE_VERTEXAI=FALSE`` so ``google-genai`` picks up the key
    without storing it on disk or in source control.
    """
    from tripbuddy.config import get_settings

    settings = get_settings()
    if settings.use_vertexai or not settings.use_secret_manager:
        return

    provider = get_secret_provider()
    api_key = provider.get_secret("gemini-api-key", env_var="GOOGLE_API_KEY", required=False)
    if api_key and not os.getenv("GOOGLE_API_KEY"):
        os.environ["GOOGLE_API_KEY"] = api_key
