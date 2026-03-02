from prometheus_client import Counter, Gauge

AUTH_FAILURES_TOTAL = Counter(
    "gateway_auth_failures_total",
    "Number of failed gateway authentication attempts.",
)
BLOCKED_METHODS_TOTAL = Counter(
    "gateway_blocked_methods_total",
    "Number of blocked JSON-RPC methods.",
    ["network", "method"],
)
RPC_REQUESTS_TOTAL = Counter(
    "gateway_rpc_requests_total",
    "Total JSON-RPC requests accepted by the gateway.",
    ["network", "method"],
)
RPC_RESPONSES_TOTAL = Counter(
    "gateway_rpc_responses_total",
    "JSON-RPC responses produced by the gateway.",
    ["network", "method", "result"],
)
UPSTREAM_SELECTION_TOTAL = Counter(
    "gateway_upstream_selection_total",
    "Number of times an upstream was selected for forwarding.",
    ["network", "upstream"],
)
UPSTREAM_FORWARD_FAILURES_TOTAL = Counter(
    "gateway_upstream_forward_failures_total",
    "Forwarding failures from the gateway to upstream RPC endpoints.",
    ["network", "upstream", "reason"],
)
UPSTREAM_REQUEST_DURATION_SECONDS = Gauge(
    "gateway_upstream_request_duration_seconds",
    "Last successful forwarding duration for an upstream request.",
    ["network", "upstream", "method"],
)
SERVICE_CYCLES_TOTAL = Counter(
    "gateway_service_cycles_total",
    "Total upstream health-check cycles completed by the gateway service.",
)
SERVICE_INTERNAL_ERRORS_TOTAL = Counter(
    "gateway_service_internal_errors_total",
    "Internal service errors raised by the background health loop.",
)
SERVICE_LAST_RUN_TIMESTAMP = Gauge(
    "gateway_service_last_run_timestamp",
    "Unix timestamp of the last health-check cycle.",
)
SERVICE_LAST_SUCCESS_TIMESTAMP = Gauge(
    "gateway_service_last_success_timestamp",
    "Unix timestamp of the last successful health-check cycle.",
)
MONITORED_UPSTREAMS_TOTAL = Gauge(
    "gateway_monitored_upstreams_total",
    "Total upstreams monitored by the gateway service.",
)
HEALTHY_UPSTREAMS_TOTAL = Gauge(
    "gateway_healthy_upstreams_total",
    "Number of upstreams currently marked healthy.",
)
DEGRADED_UPSTREAMS_TOTAL = Gauge(
    "gateway_degraded_upstreams_total",
    "Number of upstreams currently marked degraded.",
)
DOWN_UPSTREAMS_TOTAL = Gauge(
    "gateway_down_upstreams_total",
    "Number of upstreams currently marked down.",
)
UPSTREAM_STATUS_CODE = Gauge(
    "gateway_upstream_status_code",
    "Upstream status code where 0=down, 1=degraded, 2=up.",
    ["network", "upstream"],
)
UPSTREAM_UP = Gauge(
    "gateway_upstream_up",
    "Whether the upstream is currently healthy (1) or not (0).",
    ["network", "upstream"],
)
UPSTREAM_LATENCY_SECONDS = Gauge(
    "gateway_upstream_latency_seconds",
    "Measured latency for the last upstream health check.",
    ["network", "upstream"],
)
UPSTREAM_BLOCK_NUMBER = Gauge(
    "gateway_upstream_block_number",
    "Latest block number reported by the upstream.",
    ["network", "upstream"],
)
UPSTREAM_CONSECUTIVE_FAILURES = Gauge(
    "gateway_upstream_consecutive_failures",
    "Number of consecutive failed checks or forwarding attempts.",
    ["network", "upstream"],
)
