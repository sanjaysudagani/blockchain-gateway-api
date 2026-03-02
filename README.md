# Blockchain Gateway API

Production-style EVM JSON-RPC gateway built with Python and DevOps tooling.

This repository gives you a clear starting point for running a small blockchain gateway service in front of one or more RPC providers. It accepts authenticated JSON-RPC requests, routes them to healthy upstreams, blocks dangerous write methods by default, and exposes metrics for monitoring and operations.

## Why This Project Is Useful

You can use this project to:
- put a simple control layer in front of blockchain RPC providers
- add API-key protection for internal tools or small teams
- fail over between multiple upstream RPC endpoints
- monitor upstream health, latency, and block height
- learn how to package a Python infrastructure service with Docker, Prometheus, Grafana, GitHub Actions, and Kubernetes
- showcase Python + DevOps skills for infrastructure, SRE, and platform roles

This repo is especially useful if you work with:
- Ethereum RPC endpoints
- Base RPC endpoints
- public provider fallbacks
- internal RPC gateways
- Web3 backend infrastructure

## What The Gateway Does

The gateway:
- requires an API key for RPC requests
- supports `POST /rpc` for the default network
- supports `POST /rpc/{network}` for network-specific routing
- checks upstream health in the background
- forwards requests to healthy upstreams first
- falls back to degraded upstreams if needed
- blocks dangerous methods when a network is configured in read-only mode
- exposes health, state, and Prometheus metrics endpoints

## Safety Default

The sample networks in this repository are configured with:
- `read_only=true`
- public demo upstreams

That means:
- safe read methods such as `eth_blockNumber`, `eth_call`, and `eth_getBlockByNumber` can be forwarded
- dangerous methods such as `eth_sendRawTransaction` are blocked

This makes the default setup much safer for demos, local learning, and portfolio review.

## Included Stack

This repository includes:
- Python FastAPI gateway service
- health-aware upstream routing
- Prometheus metrics endpoint
- Grafana with pre-provisioned datasource and dashboard
- Dockerfile
- Docker Compose stack
- GitHub Actions CI
- Kubernetes deployment example
- `.env.example`, `.gitignore`, tests, and Makefile

Supported environments:
- macOS
- Linux
- Windows
- Docker Desktop

## Default Demo Configuration

The repo starts with a working sample config in [networks.json](config/networks.json).

It monitors and forwards to these public demo endpoints:
- `https://ethereum.publicnode.com`
- `https://eth.llamarpc.com`
- `https://base-rpc.publicnode.com`
- `https://mainnet.base.org`

These demo endpoints are useful for local testing, but for serious usage you should replace them with your own providers or self-hosted RPC infrastructure.

## API Endpoints

- `GET /health`
- `GET /state`
- `GET /networks`
- `GET /metrics`
- `POST /rpc`
- `POST /rpc/{network}`

Example checks:

```bash
curl http://localhost:8000/health
curl http://localhost:8000/state
curl http://localhost:8000/networks
curl http://localhost:8000/metrics
```

## Example RPC Requests

Default network request:

```bash
curl -X POST http://localhost:8000/rpc \
  -H "Content-Type: application/json" \
  -H "X-API-Key: change-me" \
  --data '{"jsonrpc":"2.0","method":"eth_blockNumber","params":[],"id":1}'
```

Specific network request:

```bash
curl -X POST http://localhost:8000/rpc/base \
  -H "Content-Type: application/json" \
  -H "X-API-Key: change-me" \
  --data '{"jsonrpc":"2.0","method":"eth_chainId","params":[],"id":2}'
```

Blocked write-method example:

```bash
curl -X POST http://localhost:8000/rpc/ethereum \
  -H "Content-Type: application/json" \
  -H "X-API-Key: change-me" \
  --data '{"jsonrpc":"2.0","method":"eth_sendRawTransaction","params":["0xdeadbeef"],"id":3}'
```

## Quick Start For Beginners (macOS / Linux)

1. Download the repository.
2. Open a terminal in the project folder.
3. Run:

```bash
chmod +x easy_start.sh
./easy_start.sh
```

`easy_start.sh` will:
- create `.venv`
- upgrade `pip`
- install development dependencies
- copy `.env.example` to `.env` if needed
- start the gateway service

After startup:
- health endpoint: `http://localhost:8000/health`
- state endpoint: `http://localhost:8000/state`
- metrics endpoint: `http://localhost:8000/metrics`

## Manual Setup

### macOS / Linux

Runtime only:

```bash
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
pip3 install -r requirements.txt
python3 -m app.main
```

Development setup:

```bash
cp .env.example .env
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
pip3 install -r requirements-dev.txt
python3 -m app.main
```

### Windows PowerShell

Runtime only:

```powershell
Copy-Item .env.example .env
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
py -m app.main
```

Development setup:

```powershell
Copy-Item .env.example .env
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
py -m pip install -r requirements-dev.txt
py -m app.main
```

### Windows Command Prompt

Runtime only:

```cmd
copy .env.example .env
py -m venv .venv
.\.venv\Scripts\activate.bat
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
py -m app.main
```

Development setup:

```cmd
copy .env.example .env
py -m venv .venv
.\.venv\Scripts\activate.bat
py -m pip install --upgrade pip
py -m pip install -r requirements-dev.txt
py -m app.main
```

## Docker Quick Start

1. Copy the environment file:

```bash
cp .env.example .env
```

2. Start the gateway, Prometheus, and Grafana:

```bash
docker compose up -d --build
```

3. Check services:

```bash
docker compose ps
curl http://localhost:8000/health
```

4. Open:
- gateway health: `http://localhost:8000/health`
- gateway state: `http://localhost:8000/state`
- gateway metrics: `http://localhost:8000/metrics`
- Prometheus UI: `http://localhost:9090`
- Grafana UI: `http://localhost:3000`

Stop the stack:

```bash
docker compose down
```

Default Grafana login:
- username: `admin`
- password: `admin`

## Environment Variables

Copy `.env.example` to `.env` and adjust values only if needed:

```env
API_HOST=0.0.0.0
API_PORT=8000
LOG_LEVEL=INFO
API_KEY=change-me
DEFAULT_NETWORK=ethereum
CONFIG_PATH=config/networks.json
DATA_PATH=data/gateway_events.jsonl
REQUEST_TIMEOUT_SECONDS=10
HEALTH_POLL_INTERVAL_SECONDS=30
PROMETHEUS_PORT=9090
GRAFANA_PORT=3000
GRAFANA_ADMIN_USER=admin
GRAFANA_ADMIN_PASSWORD=admin
```

Meaning of each value:
- `API_HOST`: FastAPI bind host
- `API_PORT`: FastAPI port
- `LOG_LEVEL`: logging level such as `INFO` or `DEBUG`
- `API_KEY`: required header value for `X-API-Key`
- `DEFAULT_NETWORK`: network used by `POST /rpc`
- `CONFIG_PATH`: gateway network config path
- `DATA_PATH`: local gateway event journal path
- `REQUEST_TIMEOUT_SECONDS`: timeout for upstream JSON-RPC requests
- `HEALTH_POLL_INTERVAL_SECONDS`: how often upstream health is refreshed
- `PROMETHEUS_PORT`: local Prometheus port in Docker Compose
- `GRAFANA_PORT`: local Grafana port in Docker Compose
- `GRAFANA_ADMIN_USER`: Grafana admin username
- `GRAFANA_ADMIN_PASSWORD`: Grafana admin password

## Network Configuration

All networks and upstreams are defined in [networks.json](config/networks.json).

Current file:

```json
{
  "default_network": "ethereum",
  "health_poll_interval_seconds": 30,
  "networks": [
    {
      "name": "ethereum",
      "chain_id": 1,
      "read_only": true,
      "upstreams": [
        {
          "name": "ethereum-publicnode",
          "url": "https://ethereum.publicnode.com",
          "priority": 1,
          "enabled": true,
          "tags": ["public", "primary", "demo"]
        },
        {
          "name": "ethereum-llamarpc",
          "url": "https://eth.llamarpc.com",
          "priority": 2,
          "enabled": true,
          "tags": ["public", "fallback", "demo"]
        }
      ]
    }
  ]
}
```

Meaning:
- `default_network`: network used by `POST /rpc`
- `health_poll_interval_seconds`: background upstream health interval
- `name`: network route key
- `chain_id`: expected chain id for upstream validation
- `read_only`: block dangerous methods when `true`
- `upstreams`: list of upstream RPC endpoints for that network
- `priority`: lower number means higher preference
- `enabled`: include or skip the upstream
- `tags`: optional labels for human readability

If you run your own infrastructure:
- replace the demo URLs with your own RPC endpoints
- keep multiple upstreams per network for failover
- use `read_only=false` only if you intentionally want write methods to pass through
- use private networking and stronger auth for internal production traffic

## Local DevOps Commands

Install development dependencies:

```bash
make install
```

Run the gateway:

```bash
make run
```

Run tests:

```bash
make test
```

Validate Python syntax:

```bash
make pycheck
```

Run local CI checks:

```bash
make ci-local
```

Build the Docker image:

```bash
make docker-build
```

Start the Docker stack:

```bash
make compose-up
```

Stop the Docker stack:

```bash
make compose-down
```

## Metrics And Grafana

Key Prometheus metrics include:
- `gateway_rpc_requests_total`
- `gateway_rpc_responses_total`
- `gateway_auth_failures_total`
- `gateway_blocked_methods_total`
- `gateway_upstream_status_code`
- `gateway_upstream_up`
- `gateway_upstream_latency_seconds`
- `gateway_upstream_block_number`
- `gateway_upstream_forward_failures_total`
- `gateway_upstream_selection_total`

Grafana files included in the repo:
- [blockchain-gateway-api.json](grafana/dashboards/blockchain-gateway-api.json)
- [default.yml](grafana/provisioning/datasources/default.yml)
- [default.yml](grafana/provisioning/dashboards/default.yml)

## Kubernetes Example

Example manifest: [blockchain-gateway-api.yaml](deploy/kubernetes/blockchain-gateway-api.yaml)

The manifest demonstrates:
- Deployment
- Service
- ConfigMap for environment values
- Secret for API key
- ConfigMap for network JSON config
- readiness probe
- liveness probe
- Prometheus scrape annotations

It is a practical starter manifest, not a full production cluster design.

## Output Data

Gateway health transitions and forward failures are written to:

```text
data/gateway_events.jsonl
```

This file helps you:
- inspect upstream outages
- review failover behavior
- debug gateway incidents over time

## Project Structure

```text
app/
  config.py
  gateway.py
  logger.py
  main.py
  metrics.py
  rpc_client.py
  service.py
  storage.py

config/
  networks.json

data/
  .gitkeep

deploy/kubernetes/
  blockchain-gateway-api.yaml

grafana/
  dashboards/
    blockchain-gateway-api.json
  provisioning/
    dashboards/
      default.yml
    datasources/
      default.yml

prometheus/
  prometheus.yml

tests/
  test_gateway.py

.github/workflows/
  ci.yml

.dockerignore
.env.example
.gitignore
Dockerfile
docker-compose.yml
easy_start.sh
Makefile
README.md
requirements-dev.txt
requirements.txt
```

## Production Notes

For real infrastructure use:
- replace public demo endpoints with dedicated providers or self-hosted RPC nodes
- rotate and store API keys securely
- put the gateway behind proper network controls
- add stronger rate limiting if you expect untrusted clients
- separate read-only and write-capable traffic paths

## License

MIT. See [LICENSE](LICENSE).
