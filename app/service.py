from __future__ import annotations

import logging
import threading
from copy import deepcopy
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from time import perf_counter, time
from typing import Any

from app.config import NetworkConfig, Settings, UpstreamConfig
from app.gateway import CandidateSnapshot, ordered_candidates
from app.metrics import (
    DEGRADED_UPSTREAMS_TOTAL,
    DOWN_UPSTREAMS_TOTAL,
    HEALTHY_UPSTREAMS_TOTAL,
    MONITORED_UPSTREAMS_TOTAL,
    RPC_RESPONSES_TOTAL,
    SERVICE_CYCLES_TOTAL,
    SERVICE_INTERNAL_ERRORS_TOTAL,
    SERVICE_LAST_RUN_TIMESTAMP,
    SERVICE_LAST_SUCCESS_TIMESTAMP,
    UPSTREAM_BLOCK_NUMBER,
    UPSTREAM_CONSECUTIVE_FAILURES,
    UPSTREAM_FORWARD_FAILURES_TOTAL,
    UPSTREAM_LATENCY_SECONDS,
    UPSTREAM_REQUEST_DURATION_SECONDS,
    UPSTREAM_SELECTION_TOTAL,
    UPSTREAM_STATUS_CODE,
    UPSTREAM_UP,
)
from app.rpc_client import JsonRpcClient
from app.storage import append_jsonl, read_recent_jsonl

STATUS_CODE = {
    "down": 0,
    "degraded": 1,
    "up": 2,
    "starting": -1,
}


@dataclass(slots=True)
class UpstreamState:
    network: str
    name: str
    url: str
    priority: int
    tags: list[str]
    status: str
    chain_id: int | None
    expected_chain_id: int
    block_number: int | None
    latency_ms: float | None
    client_version: str | None
    last_checked: str | None
    last_success: str | None
    last_error: str | None
    consecutive_failures: int


@dataclass(slots=True)
class GatewayState:
    status: str
    total_networks: int
    total_upstreams: int
    healthy_upstreams: int
    degraded_upstreams: int
    down_upstreams: int
    default_network: str
    last_run: str | None
    last_success: str | None
    last_error: str | None
    cycle_count: int


def _parse_hex_int(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if not isinstance(value, str):
        return None
    value = value.strip().lower()
    if not value:
        return None
    try:
        return int(value, 16) if value.startswith("0x") else int(value)
    except ValueError:
        return None


def _empty_upstream_state(network: NetworkConfig, upstream: UpstreamConfig) -> UpstreamState:
    return UpstreamState(
        network=network.name,
        name=upstream.name,
        url=upstream.url,
        priority=upstream.priority,
        tags=list(upstream.tags),
        status="starting",
        chain_id=None,
        expected_chain_id=network.chain_id,
        block_number=None,
        latency_ms=None,
        client_version=None,
        last_checked=None,
        last_success=None,
        last_error=None,
        consecutive_failures=0,
    )


def _check_upstream(
    client: JsonRpcClient,
    network: NetworkConfig,
    upstream: UpstreamConfig,
) -> UpstreamState:
    checked_at = datetime.now(timezone.utc).isoformat()
    started_at = perf_counter()
    try:
        chain_id = _parse_hex_int(client.call(upstream.url, "eth_chainId"))
        block_number = _parse_hex_int(client.call(upstream.url, "eth_blockNumber"))
        client_version = client.call_optional(upstream.url, "web3_clientVersion")

        issues: list[str] = []
        if chain_id != network.chain_id:
            issues.append(f"Expected chain_id {network.chain_id}, got {chain_id}.")

        status = "degraded" if issues else "up"
        return UpstreamState(
            network=network.name,
            name=upstream.name,
            url=upstream.url,
            priority=upstream.priority,
            tags=list(upstream.tags),
            status=status,
            chain_id=chain_id,
            expected_chain_id=network.chain_id,
            block_number=block_number,
            latency_ms=round((perf_counter() - started_at) * 1000, 2),
            client_version=str(client_version) if client_version is not None else None,
            last_checked=checked_at,
            last_success=checked_at,
            last_error=" ".join(issues) if issues else None,
            consecutive_failures=0,
        )
    except Exception as exc:
        return UpstreamState(
            network=network.name,
            name=upstream.name,
            url=upstream.url,
            priority=upstream.priority,
            tags=list(upstream.tags),
            status="down",
            chain_id=None,
            expected_chain_id=network.chain_id,
            block_number=None,
            latency_ms=round((perf_counter() - started_at) * 1000, 2),
            client_version=None,
            last_checked=checked_at,
            last_success=None,
            last_error=str(exc),
            consecutive_failures=0,
        )


def _summarize_upstreams(upstreams: list[UpstreamState]) -> tuple[str, int, int, int]:
    healthy = sum(1 for item in upstreams if item.status == "up")
    degraded = sum(1 for item in upstreams if item.status == "degraded")
    down = sum(1 for item in upstreams if item.status == "down")
    if not upstreams:
        status = "starting"
    elif down == 0 and degraded == 0:
        status = "healthy"
    elif healthy == 0 and degraded == 0:
        status = "down"
    else:
        status = "degraded"
    return status, healthy, degraded, down


class BlockchainGatewayService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = JsonRpcClient(timeout=settings.request_timeout_seconds)
        self.logger = logging.getLogger("blockchain-gateway-api")
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._network_map = {network.name: network for network in settings.networks}
        self._selection_cursors = {network.name: 0 for network in settings.networks}
        self._upstream_state = {
            (network.name, upstream.name): _empty_upstream_state(network, upstream)
            for network in settings.networks
            for upstream in network.upstreams
        }
        self._state = GatewayState(
            status="starting",
            total_networks=len(settings.networks),
            total_upstreams=len(self._upstream_state),
            healthy_upstreams=0,
            degraded_upstreams=0,
            down_upstreams=0,
            default_network=settings.default_network,
            last_run=None,
            last_success=None,
            last_error=None,
            cycle_count=0,
        )

    def start(self) -> None:
        self.run_cycle()
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self.run_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)

    def run_forever(self) -> None:
        self.logger.info(
            "Starting blockchain gateway service with %s networks and %s upstreams",
            len(self.settings.networks),
            len(self._upstream_state),
        )
        while not self._stop_event.is_set():
            self.run_cycle()
            self._stop_event.wait(self.settings.health_poll_interval_seconds)

    def run_cycle(self) -> None:
        previous_state = self._upstream_state
        previous_last_success = self._state.last_success
        refreshed: list[UpstreamState] = []
        try:
            for network in self.settings.networks:
                for upstream in network.upstreams:
                    previous = previous_state.get(
                        (network.name, upstream.name),
                        _empty_upstream_state(network, upstream),
                    )
                    current = _check_upstream(self.client, network, upstream)
                    if current.status == "down":
                        current.consecutive_failures = previous.consecutive_failures + 1
                        current.last_success = previous.last_success
                    refreshed.append(current)

            overall_status, healthy, degraded, down = _summarize_upstreams(refreshed)
            self._record_health_events(previous_state, refreshed)
            self._update_health_metrics(refreshed, healthy, degraded, down, overall_status)

            cycle_timestamp = refreshed[-1].last_checked if refreshed else None
            last_success = cycle_timestamp if overall_status != "down" else previous_last_success
            issue_messages = [
                f"{item.network}/{item.name}: {item.last_error or item.status}"
                for item in refreshed
                if item.status != "up"
            ]
            with self._lock:
                self._upstream_state = {
                    (item.network, item.name): item
                    for item in refreshed
                }
                self._state.status = overall_status
                self._state.total_networks = len(self.settings.networks)
                self._state.total_upstreams = len(refreshed)
                self._state.healthy_upstreams = healthy
                self._state.degraded_upstreams = degraded
                self._state.down_upstreams = down
                self._state.last_run = cycle_timestamp
                self._state.last_success = last_success
                self._state.last_error = issue_messages[0] if issue_messages else None
                self._state.cycle_count += 1
        except Exception as exc:  # pragma: no cover - defensive guard
            self.logger.exception("Gateway health cycle failed: %s", exc)
            SERVICE_INTERNAL_ERRORS_TOTAL.inc()
            with self._lock:
                self._state.status = "down"
                self._state.last_error = str(exc)

    def forward_request(self, network_name: str, payload: dict[str, Any], method: str) -> dict[str, Any]:
        network = self._network_map[network_name]
        with self._lock:
            candidates = [
                CandidateSnapshot(
                    network=item.network,
                    name=item.name,
                    status=item.status,
                    priority=item.priority,
                    latency_ms=item.latency_ms,
                )
                for item in self._upstream_state.values()
                if item.network == network_name
            ]
            cursor = self._selection_cursors[network_name]
            self._selection_cursors[network_name] = cursor + 1
            selected_states = {
                item.name: deepcopy(self._upstream_state[(network_name, item.name)])
                for item in candidates
            }
        if not candidates:
            raise RuntimeError("No healthy or degraded upstream is currently available.")

        ordered = ordered_candidates(candidates, cursor)
        if not ordered:
            raise RuntimeError("No healthy or degraded upstream is currently available.")

        last_error = "No upstreams were attempted."
        for candidate in ordered:
            state = selected_states[candidate.name]
            UPSTREAM_SELECTION_TOTAL.labels(network=network_name, upstream=candidate.name).inc()
            try:
                response, duration_seconds = self.client.post(state.url, payload)
                UPSTREAM_REQUEST_DURATION_SECONDS.labels(
                    network=network_name,
                    upstream=candidate.name,
                    method=method,
                ).set(duration_seconds)
                result = "error" if response.get("error") else "success"
                RPC_RESPONSES_TOTAL.labels(
                    network=network_name,
                    method=method,
                    result=result,
                ).inc()
                return response
            except Exception as exc:
                last_error = str(exc)
                UPSTREAM_FORWARD_FAILURES_TOTAL.labels(
                    network=network_name,
                    upstream=candidate.name,
                    reason=exc.__class__.__name__,
                ).inc()
                self._mark_forward_failure(network, state, last_error)

        raise RuntimeError(
            f"All upstreams failed for network {network_name}. Last error: {last_error}"
        )

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            state_data = deepcopy(asdict(self._state))
            upstreams = [deepcopy(asdict(item)) for item in self._upstream_state.values()]

        networks: list[dict[str, object]] = []
        for network in self.settings.networks:
            network_upstreams = [item for item in upstreams if item["network"] == network.name]
            healthy = sum(1 for item in network_upstreams if item["status"] == "up")
            degraded = sum(1 for item in network_upstreams if item["status"] == "degraded")
            down = sum(1 for item in network_upstreams if item["status"] == "down")
            networks.append(
                {
                    "name": network.name,
                    "chain_id": network.chain_id,
                    "read_only": network.read_only,
                    "healthy_upstreams": healthy,
                    "degraded_upstreams": degraded,
                    "down_upstreams": down,
                    "upstreams": sorted(network_upstreams, key=lambda item: item["name"]),
                }
            )

        networks.sort(key=lambda item: item["name"])
        state_data["networks"] = networks
        state_data["recent_events"] = read_recent_jsonl(self.settings.data_path, limit=20)
        state_data["config"] = self.settings.public_dict()
        return state_data

    def _record_health_events(
        self,
        previous_state: dict[tuple[str, str], UpstreamState],
        refreshed: list[UpstreamState],
    ) -> None:
        for current in refreshed:
            previous = previous_state.get((current.network, current.name))
            if previous is None:
                continue
            if previous.status == current.status and previous.last_error == current.last_error:
                continue
            append_jsonl(
                self.settings.data_path,
                {
                    "timestamp": current.last_checked,
                    "kind": "health_transition",
                    "network": current.network,
                    "upstream": current.name,
                    "old_status": previous.status,
                    "new_status": current.status,
                    "old_error": previous.last_error,
                    "new_error": current.last_error,
                    "block_number": current.block_number,
                },
            )

    def _update_health_metrics(
        self,
        refreshed: list[UpstreamState],
        healthy: int,
        degraded: int,
        down: int,
        overall_status: str,
    ) -> None:
        MONITORED_UPSTREAMS_TOTAL.set(len(refreshed))
        HEALTHY_UPSTREAMS_TOTAL.set(healthy)
        DEGRADED_UPSTREAMS_TOTAL.set(degraded)
        DOWN_UPSTREAMS_TOTAL.set(down)
        SERVICE_CYCLES_TOTAL.inc()
        SERVICE_LAST_RUN_TIMESTAMP.set(time())
        if overall_status != "down":
            SERVICE_LAST_SUCCESS_TIMESTAMP.set(time())

        for item in refreshed:
            labels = {"network": item.network, "upstream": item.name}
            UPSTREAM_STATUS_CODE.labels(**labels).set(STATUS_CODE[item.status])
            UPSTREAM_UP.labels(**labels).set(1 if item.status == "up" else 0)
            UPSTREAM_LATENCY_SECONDS.labels(**labels).set(
                item.latency_ms / 1000 if item.latency_ms is not None else float("nan")
            )
            UPSTREAM_BLOCK_NUMBER.labels(**labels).set(
                item.block_number if item.block_number is not None else float("nan")
            )
            UPSTREAM_CONSECUTIVE_FAILURES.labels(**labels).set(item.consecutive_failures)

    def _mark_forward_failure(
        self,
        network: NetworkConfig,
        state: UpstreamState,
        error_message: str,
    ) -> None:
        timestamp = datetime.now(timezone.utc).isoformat()
        with self._lock:
            current = self._upstream_state[(network.name, state.name)]
            current.status = "down"
            current.last_checked = timestamp
            current.last_error = error_message
            current.consecutive_failures += 1
            self._state.last_error = f"{network.name}/{state.name}: {error_message}"

        append_jsonl(
            self.settings.data_path,
            {
                "timestamp": timestamp,
                "kind": "forward_failure",
                "network": network.name,
                "upstream": state.name,
                "error": error_message,
            },
        )
