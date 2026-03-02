from __future__ import annotations

from time import perf_counter
from typing import Any

import requests


class RpcError(RuntimeError):
    pass


class JsonRpcClient:
    def __init__(self, timeout: float):
        self.timeout = timeout
        self.session = requests.Session()
        self._request_id = 0

    def _next_request_id(self) -> int:
        self._request_id += 1
        return self._request_id

    def post(self, url: str, payload: dict[str, Any]) -> tuple[dict[str, Any], float]:
        started_at = perf_counter()
        response = self.session.post(
            url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=self.timeout,
        )
        response.raise_for_status()
        body = response.json()
        if not isinstance(body, dict):
            raise RpcError("Upstream did not return a JSON object response.")
        return body, perf_counter() - started_at

    def call(self, url: str, method: str, params: list[Any] | None = None) -> Any:
        payload = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params or [],
            "id": self._next_request_id(),
        }
        body, _ = self.post(url, payload)
        if body.get("error"):
            error = body["error"]
            raise RpcError(f"{method} failed: {error.get('code')} {error.get('message')}")
        if "result" not in body:
            raise RpcError(f"{method} did not return a result.")
        return body["result"]

    def call_optional(self, url: str, method: str, params: list[Any] | None = None) -> Any | None:
        try:
            return self.call(url, method, params)
        except Exception:
            return None
