from app.gateway import (
    CandidateSnapshot,
    extract_method,
    is_blocked_in_read_only,
    ordered_candidates,
    rpc_error_response,
    validate_rpc_payload,
)


def test_validate_rpc_payload_rejects_missing_method():
    assert validate_rpc_payload({"jsonrpc": "2.0", "id": 1}) == "Payload must include a string method field."


def test_extract_method_returns_clean_method_name():
    assert extract_method({"method": " eth_blockNumber "}) == "eth_blockNumber"


def test_read_only_mode_blocks_send_methods():
    assert is_blocked_in_read_only("eth_sendRawTransaction") is True
    assert is_blocked_in_read_only("eth_call") is False


def test_ordered_candidates_prefers_healthy_group_and_rotates():
    candidates = [
        CandidateSnapshot(network="ethereum", name="b", status="up", priority=1, latency_ms=50),
        CandidateSnapshot(network="ethereum", name="a", status="up", priority=1, latency_ms=40),
        CandidateSnapshot(network="ethereum", name="c", status="degraded", priority=1, latency_ms=10),
    ]
    ordered = ordered_candidates(candidates, cursor=1)
    assert [item.name for item in ordered[:2]] == ["b", "a"]
    assert ordered[-1].name == "c"


def test_rpc_error_response_preserves_request_id():
    response = rpc_error_response({"jsonrpc": "2.0", "id": 7}, -32001, "blocked")
    assert response["id"] == 7
    assert response["error"]["code"] == -32001
