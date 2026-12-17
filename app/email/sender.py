from typing import Any

import httpx

from app.collectors.base import request
from app.config import Settings, get_settings


class EmailConfigurationError(RuntimeError):
    pass


class ResendAPIError(RuntimeError):
    pass


class ResendSender:
    endpoint = "https://api.resend.com/emails"

    def __init__(self, api_key: str | None = None, client: httpx.AsyncClient | None = None,
                 settings: Settings | None = None) -> None:
        settings = settings or get_settings()
        self.api_key = api_key or settings.resend_api_key
        self.email_from = settings.email_from
        self.recipients = [value.strip() for value in (settings.email_to or "").split(",") if value.strip()]
        if not self.api_key:
            raise EmailConfigurationError("Configure RESEND_API_KEY before sending email.")
        if not self.email_from or not self.recipients:
            raise EmailConfigurationError("Configure EMAIL_FROM and EMAIL_TO before sending email.")
        self.client = client or httpx.AsyncClient(timeout=settings.http_timeout_seconds)
        self._owns_client = client is None

    async def close(self) -> None:
        if self._owns_client:
            await self.client.aclose()

    async def send(self, subject: str, html: str, idempotency_key: str) -> dict[str, Any]:
        try:
            response = await request(
                self.client,
                "POST",
                self.endpoint,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                    "Idempotency-Key": idempotency_key,
                },
                json={"from": self.email_from, "to": self.recipients, "subject": subject, "html": html},
            )
        except httpx.HTTPStatusError as exc:
            try:
                error_data = exc.response.json()
            except ValueError:
                error_data = {}
            message = error_data.get("message") if isinstance(error_data, dict) else None
            error_name = error_data.get("name") if isinstance(error_data, dict) else None
            details = ": ".join(str(value) for value in (error_name, message) if value)
            if not details:
                details = exc.response.text[:1000] or "No error details returned"
            raise ResendAPIError(f"Resend rejected the email (HTTP {exc.response.status_code}): {details}") from exc
        data = response.json()
        if not isinstance(data, dict) or not data.get("id"):
            raise RuntimeError("Resend response did not contain an email id")
        return data
