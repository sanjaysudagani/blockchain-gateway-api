from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@dataclass(slots=True)
class UpstreamConfig:
    name: str
    url: str
    priority: int = 1
    enabled: bool = True
    tags: list[str] = field(default_factory=list)


@dataclass(slots=True)
class NetworkConfig:
    name: str
    chain_id: int
    read_only: bool
    upstreams: list[UpstreamConfig]


@dataclass(slots=True)
class Settings:
    api_host: str
    api_port: int
    log_level: str
    api_key: str
    default_network: str
    config_path: Path
    data_path: Path
    request_timeout_seconds: float
    health_poll_interval_seconds: int
    networks: list[NetworkConfig]

    def public_dict(self) -> dict[str, object]:
        data = asdict(self)
        data["api_key"] = "***" if self.api_key else ""
        data["config_path"] = str(self.config_path)
        data["data_path"] = str(self.data_path)
        return data


def _read_json(path: Path) -> dict[str, object]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def _resolve_path(raw_path: str) -> Path:
    path = Path(raw_path)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path


def load_settings() -> Settings:
    load_dotenv(PROJECT_ROOT / ".env")

    config_path = _resolve_path(os.getenv("CONFIG_PATH", "config/networks.json"))
    raw_config = _read_json(config_path)

    data_path = _resolve_path(os.getenv("DATA_PATH", "data/gateway_events.jsonl"))
    networks: list[NetworkConfig] = []
    for raw_network in raw_config.get("networks", []):
        upstreams: list[UpstreamConfig] = []
        for raw_upstream in raw_network.get("upstreams", []):
            if not raw_upstream.get("enabled", True):
                continue
            upstreams.append(
                UpstreamConfig(
                    name=str(raw_upstream["name"]).strip(),
                    url=str(raw_upstream["url"]).strip(),
                    priority=int(raw_upstream.get("priority", 1)),
                    enabled=bool(raw_upstream.get("enabled", True)),
                    tags=[str(item).strip() for item in raw_upstream.get("tags", [])],
                )
            )

        if not upstreams:
            continue

        networks.append(
            NetworkConfig(
                name=str(raw_network["name"]).strip(),
                chain_id=int(raw_network["chain_id"]),
                read_only=bool(raw_network.get("read_only", True)),
                upstreams=upstreams,
            )
        )

    settings = Settings(
        api_host=os.getenv("API_HOST", "0.0.0.0").strip(),
        api_port=int(os.getenv("API_PORT", "8000")),
        log_level=os.getenv("LOG_LEVEL", "INFO").strip().upper(),
        api_key=os.getenv("API_KEY", "change-me").strip(),
        default_network=os.getenv(
            "DEFAULT_NETWORK",
            str(raw_config.get("default_network", "ethereum")),
        ).strip(),
        config_path=config_path,
        data_path=data_path,
        request_timeout_seconds=float(os.getenv("REQUEST_TIMEOUT_SECONDS", "10")),
        health_poll_interval_seconds=int(
            os.getenv(
                "HEALTH_POLL_INTERVAL_SECONDS",
                str(raw_config.get("health_poll_interval_seconds", 30)),
            )
        ),
        networks=networks,
    )

    if settings.api_port <= 0:
        raise ValueError("API_PORT must be positive.")
    if settings.request_timeout_seconds <= 0:
        raise ValueError("REQUEST_TIMEOUT_SECONDS must be positive.")
    if settings.health_poll_interval_seconds <= 0:
        raise ValueError("health_poll_interval_seconds must be positive.")
    if not settings.api_key:
        raise ValueError("API_KEY must not be empty.")
    if not settings.networks:
        raise ValueError("At least one network with one enabled upstream must be configured.")

    seen_networks: set[str] = set()
    for network in settings.networks:
        if not network.name:
            raise ValueError("Each network must have a name.")
        if network.name in seen_networks:
            raise ValueError(f"Duplicate network name: {network.name}")
        seen_networks.add(network.name)
        if network.chain_id <= 0:
            raise ValueError(f"Network {network.name} must have a positive chain_id.")

        seen_upstreams: set[str] = set()
        for upstream in network.upstreams:
            if not upstream.name:
                raise ValueError(f"Network {network.name} has an upstream without a name.")
            if upstream.name in seen_upstreams:
                raise ValueError(
                    f"Network {network.name} has duplicate upstream name: {upstream.name}"
                )
            seen_upstreams.add(upstream.name)
            if not upstream.url.startswith(("http://", "https://")):
                raise ValueError(
                    f"Upstream {upstream.name} in network {network.name} must use http:// or https://."
                )
            if upstream.priority <= 0:
                raise ValueError(
                    f"Upstream {upstream.name} in network {network.name} must have positive priority."
                )

    if settings.default_network not in seen_networks:
        raise ValueError(
            f"DEFAULT_NETWORK={settings.default_network} is not present in config/networks.json."
        )

    return settings
