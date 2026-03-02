from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
import uvicorn

from app.config import load_settings
from app.gateway import extract_method, is_blocked_in_read_only, rpc_error_response, validate_rpc_payload
from app.logger import configure_logging
from app.metrics import AUTH_FAILURES_TOTAL, BLOCKED_METHODS_TOTAL, RPC_REQUESTS_TOTAL, RPC_RESPONSES_TOTAL
from app.service import BlockchainGatewayService

SETTINGS = load_settings()
configure_logging(SETTINGS.log_level)
SERVICE = BlockchainGatewayService(SETTINGS)


@asynccontextmanager
async def lifespan(_: FastAPI):
    SERVICE.start()
    yield
    SERVICE.stop()


app = FastAPI(title="Blockchain Gateway API", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, object]:
    snapshot = SERVICE.snapshot()
    return {
        "status": snapshot["status"],
        "default_network": snapshot["default_network"],
        "total_networks": snapshot["total_networks"],
        "total_upstreams": snapshot["total_upstreams"],
        "healthy_upstreams": snapshot["healthy_upstreams"],
        "degraded_upstreams": snapshot["degraded_upstreams"],
        "down_upstreams": snapshot["down_upstreams"],
        "last_run": snapshot["last_run"],
        "last_success": snapshot["last_success"],
        "last_error": snapshot["last_error"],
    }


@app.get("/state")
def state() -> dict[str, object]:
    return SERVICE.snapshot()


@app.get("/networks")
def networks() -> dict[str, object]:
    snapshot = SERVICE.snapshot()
    return {
        "default_network": snapshot["default_network"],
        "networks": snapshot["networks"],
    }


@app.post("/rpc")
def rpc_default_network(payload: dict, x_api_key: str = Header(default="")) -> dict[str, object]:
    return _forward_rpc_request(SETTINGS.default_network, payload, x_api_key)


@app.post("/rpc/{network}")
def rpc_for_network(network: str, payload: dict, x_api_key: str = Header(default="")) -> dict[str, object]:
    return _forward_rpc_request(network, payload, x_api_key)


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


def _forward_rpc_request(network: str, payload: dict, x_api_key: str) -> dict[str, object]:
    if network not in {item.name for item in SETTINGS.networks}:
        raise HTTPException(status_code=404, detail=f"Unknown network: {network}")

    if x_api_key != SETTINGS.api_key:
        AUTH_FAILURES_TOTAL.inc()
        raise HTTPException(status_code=401, detail="Invalid API key")

    validation_error = validate_rpc_payload(payload)
    if validation_error:
        RPC_RESPONSES_TOTAL.labels(network=network, method="invalid", result="error").inc()
        return rpc_error_response(payload, -32600, validation_error)

    method = extract_method(payload)
    if method is None:
        RPC_RESPONSES_TOTAL.labels(network=network, method="invalid", result="error").inc()
        return rpc_error_response(payload, -32600, "Payload must include a string method field.")

    network_config = next(item for item in SETTINGS.networks if item.name == network)
    if network_config.read_only and is_blocked_in_read_only(method):
        BLOCKED_METHODS_TOTAL.labels(network=network, method=method).inc()
        RPC_RESPONSES_TOTAL.labels(network=network, method=method, result="error").inc()
        return rpc_error_response(
            payload,
            -32001,
            f"Method {method} is blocked because network {network} is configured in read-only mode.",
        )

    RPC_REQUESTS_TOTAL.labels(network=network, method=method).inc()
    try:
        return SERVICE.forward_request(network, payload, method)
    except RuntimeError as exc:
        RPC_RESPONSES_TOTAL.labels(network=network, method=method, result="error").inc()
        return rpc_error_response(payload, -32002, str(exc))


if __name__ == "__main__":
    uvicorn.run(app, host=SETTINGS.api_host, port=SETTINGS.api_port)
