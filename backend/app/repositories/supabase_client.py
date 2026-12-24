"""Minimal server-side client for Supabase's PostgREST API (service-role key only)."""

import logging
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit

import httpx

SCHEMA = "diya2"
PAGE_SIZE = 1000
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class SupabaseError(RuntimeError):
    """A Supabase request failed. Messages never contain keys or row data."""

    def __init__(self, message: str, status_code: int = 0, code: str = "") -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code


class SupabaseAuthError(SupabaseError):
    """The key was rejected or lacks permission."""


class SupabaseUnavailableError(SupabaseError):
    """Supabase could not be reached, timed out or returned a server error."""


class SupabaseClient:
    def __init__(
        self,
        url: str,
        service_role_key: str,
        timeout: float = 10.0,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        parts = urlsplit(url.strip())
        if parts.scheme != "https" and not (
            parts.scheme == "http" and parts.hostname in _LOCAL_HOSTS
        ):
            raise SupabaseError("SUPABASE_URL must use https (http is allowed for localhost only).")
        headers = {
            "apikey": service_role_key,
            "Accept-Profile": SCHEMA,
            "Content-Profile": SCHEMA,
        }
        # Legacy service keys are JWTs and also go in Authorization; new "sb_secret_" keys do not.
        if service_role_key.startswith("eyJ"):
            headers["Authorization"] = f"Bearer {service_role_key}"
        # httpx logs full URLs at INFO; ours carry usernames and token hashes as filters.
        logging.getLogger("httpx").setLevel(logging.WARNING)
        self._http = httpx.Client(
            base_url=url.strip().rstrip("/") + "/rest/v1/",
            headers=headers,
            timeout=timeout,
            transport=transport,
        )

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        try:
            response = self._http.request(method, path, **kwargs)
        except httpx.TimeoutException:
            raise SupabaseUnavailableError(f"Supabase request timed out ({method} {path}).") from None
        except httpx.HTTPError as exc:
            raise SupabaseUnavailableError(
                f"Supabase could not be reached ({method} {path}: {type(exc).__name__})."
            ) from None
        if response.is_success:
            return response
        try:
            code = str(response.json().get("code", ""))
        except (ValueError, AttributeError):
            code = ""
        # The response body can quote row values, so only status and error code are kept.
        message = f"Supabase request failed (HTTP {response.status_code}, code {code or '-'}, {method} {path})."
        if response.status_code in (401, 403):
            raise SupabaseAuthError(message, response.status_code, code)
        if response.status_code >= 500:
            raise SupabaseUnavailableError(message, response.status_code, code)
        raise SupabaseError(message, response.status_code, code)

    def select(
        self,
        table: str,
        filters: Optional[Dict[str, Any]] = None,
        order: str = "",
        limit: Optional[int] = None,
        columns: str = "*",
    ) -> List[Dict[str, Any]]:
        """Return matching rows, paging past the server's per-request row cap."""
        params: Dict[str, Any] = {"select": columns}
        params.update({k: _eq(v) for k, v in (filters or {}).items()})
        if order:
            params["order"] = order
        rows: List[Dict[str, Any]] = []
        while True:
            want = PAGE_SIZE if limit is None else min(PAGE_SIZE, limit - len(rows))
            if want <= 0:
                return rows
            response = self._request(
                "GET",
                table,
                params={**params, "limit": want, "offset": len(rows)},
                headers={"Prefer": "count=exact"},
            )
            page = response.json()
            rows.extend(page)
            total = response.headers.get("content-range", "").rpartition("/")[2]
            if not page or (total.isdigit() and len(rows) >= int(total)):
                return rows
            if not total.isdigit() and len(page) < want:
                return rows

    def select_one(self, table: str, filters: Dict[str, Any], order: str = "") -> Optional[Dict[str, Any]]:
        rows = self.select(table, filters, order=order, limit=1)
        return rows[0] if rows else None

    def insert(
        self,
        table: str,
        rows: Any,
        on_conflict: str = "",
        resolution: str = "",
    ) -> None:
        """Insert rows. resolution is "", "merge-duplicates" or "ignore-duplicates"."""
        prefer = "return=minimal"
        if resolution:
            prefer += f",resolution={resolution}"
        self._request(
            "POST",
            table,
            params={"on_conflict": on_conflict} if on_conflict else None,
            json=rows,
            headers={"Prefer": prefer},
        )

    def update(self, table: str, filters: Dict[str, Any], values: Dict[str, Any]) -> int:
        response = self._request(
            "PATCH",
            table,
            params={k: _eq(v) for k, v in filters.items()},
            json=values,
            headers={"Prefer": "return=representation"},
        )
        return len(response.json())

    def delete(self, table: str, filters: Dict[str, Any]) -> int:
        if not filters:
            raise SupabaseError("Refusing to delete without a filter.")
        response = self._request(
            "DELETE",
            table,
            params={k: _eq(v) for k, v in filters.items()},
            headers={"Prefer": "return=representation"},
        )
        return len(response.json())

    def rpc(self, function: str, arguments: Optional[Dict[str, Any]] = None) -> Any:
        response = self._request("POST", f"rpc/{function}", json=arguments or {})
        return response.json() if response.content else None

    def ping(self) -> None:
        """One small read proving the URL, key, schema and grants all work."""
        self._request("GET", "app_settings", params={"select": "setting_key", "limit": 1})

    def close(self) -> None:
        self._http.close()


def _eq(value: Any) -> str:
    if isinstance(value, bool):
        return f"eq.{'true' if value else 'false'}"
    return f"eq.{value}"
