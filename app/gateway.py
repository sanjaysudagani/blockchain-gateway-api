from __future__ import annotations

from dataclasses import dataclass
from typing import Any

BLOCKED_METHOD_PREFIXES = (
    "admin_",
    "anvil_",
    "debug_",
    "engine_",
    "hardhat_",
    "miner_",
    "personal_",
    "txpool_",
    "wallet_",
)
BLOCKED_METHODS = {
    "eth_sendRawTransaction",
    "eth_sendTransaction",
    "eth_sign",
    "eth_signTransaction",
    "eth_signTypedData",
    "eth_signTypedData_v4",
    "eth_subscribe",
    "eth_unsubscribe",
}
STATUS_PRIORITY = {
    "up": 0,
    "degraded": 1,
    "starting": 2,
    "down": 3,
}


@dataclass(slots=True)
class CandidateSnapshot:
    network: str
    name: str
    status: str
    priority: int
    latency_ms: float | None


def extract_method(payload: dict[str, Any]) -> str | None:
    method = payload.get("method")
    if not isinstance(method, str):
        return None
    method = method.strip()
    return method or None


def validate_rpc_payload(payload: Any) -> str | None:
    if not isinstance(payload, dict):
        return "Payload must be a JSON object."
    if payload.get("jsonrpc") not in {None, "2.0"}:
        return "Only JSON-RPC 2.0 requests are supported."
    if extract_method(payload) is None:
        return "Payload must include a string method field."
    params = payload.get("params", [])
    if not isinstance(params, (list, dict)):
        return "params must be a JSON array or object."
    return None


def rpc_error_response(payload: dict[str, Any], code: int, message: str) -> dict[str, Any]:
    return {
        "jsonrpc": payload.get("jsonrpc", "2.0"),
        "id": payload.get("id"),
        "error": {
            "code": code,
            "message": message,
        },
    }


def is_blocked_in_read_only(method: str) -> bool:
    if method in BLOCKED_METHODS:
        return True
    if method.startswith("eth_send"):
        return True
    if method.startswith("eth_sign"):
        return True
    return method.startswith(BLOCKED_METHOD_PREFIXES)


def ordered_candidates(candidates: list[CandidateSnapshot], cursor: int) -> list[CandidateSnapshot]:
    available = [item for item in candidates if item.status in {"up", "degraded"}]
    if not available:
        return []

    available.sort(
        key=lambda item: (
            STATUS_PRIORITY.get(item.status, 99),
            item.priority,
            item.latency_ms if item.latency_ms is not None else float("inf"),
            item.name,
        )
    )
    best_status = available[0].status
    best_group = [item for item in available if item.status == best_status]
    offset = cursor % len(best_group)
    rotated = best_group[offset:] + best_group[:offset]
    remainder = [item for item in available if item.status != best_status]
    return rotated + remainder
