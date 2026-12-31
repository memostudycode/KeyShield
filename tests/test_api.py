import pytest
from fastapi.testclient import TestClient

import app.main as main
from app.main import MAX_INPUT_CHARS, app

client = TestClient(app)

BODY = "Zz9Yy8Xx7Ww6Vv5Uu4Tt3Ss2"  # clearly fake filler


def test_index_serves_ui():
    res = client.get("/")
    assert res.status_code == 200
    assert 'id="input"' in res.text and 'id="output"' in res.text


def test_health():
    assert client.get("/health").json() == {"status": "ok"}


def test_mask_endpoint():
    text = "openai=" + "sk-" + BODY + " tavily=" + "tvly-" + BODY
    res = client.post("/api/mask", json={"text": text})
    assert res.status_code == 200
    data = res.json()
    assert data["masked_text"] == "openai=sk-**** tavily=tvly-****"
    assert data["count"] == 2
    assert data["findings"] == [
        {"type": "openai", "start": 7, "end": 34, "masked": "sk-****"},
        {"type": "tavily", "start": 42, "end": 71, "masked": "tvly-****"},
    ]
    assert BODY not in res.text  # raw secret never echoed back


def test_mask_endpoint_no_keys():
    res = client.post("/api/mask", json={"text": "hello world"})
    assert res.json() == {"masked_text": "hello world", "count": 0, "findings": []}


@pytest.mark.parametrize("payload", [
    {"other": "sk-" + BODY},
    {"text": {"key": "sk-" + BODY}},
    {"text": "sk-" + BODY + " " * MAX_INPUT_CHARS},
    ["sk-" + BODY],
], ids=["missing-text", "wrong-type", "oversized", "non-object"])
def test_validation_does_not_echo_input(payload):
    res = client.post("/api/mask", json=payload)
    assert res.status_code == 422
    assert BODY not in res.text
    assert res.json() == {"detail": "Invalid request."}


@pytest.mark.parametrize("suffix, status", [(b'', 422), (b'\xff"}', 400)])
def test_malformed_json_does_not_echo_input(suffix, status):
    res = client.post(
        "/api/mask",
        content=b'{"text":"sk-' + BODY.encode() + suffix,
        headers={"Content-Type": "application/json"},
    )
    assert res.status_code == status
    assert BODY not in res.text


def test_mask_failure_does_not_propagate_submitted_text(monkeypatch, caplog, capsys):
    def fail(text):
        raise RuntimeError(f"scanner failed on {text}")

    monkeypatch.setattr(main, "scan", fail)
    # Keep TestClient's exception propagation enabled: an unhandled exception
    # would also reach the ASGI server's traceback logger.
    res = client.post("/api/mask", json={"text": "sk-" + BODY})
    assert res.status_code == 500
    assert res.json() == {"detail": "Could not mask input."}
    captured = capsys.readouterr()
    assert BODY not in res.text + caplog.text + captured.out + captured.err


def test_git_failure_does_not_echo_exception(monkeypatch):
    def fail(root):
        raise main.GitIndexError("sk-" + BODY)

    monkeypatch.setattr(main, "check_git_staged_files", fail)
    res = client.get("/api/monitor/git")
    assert res.status_code == 503
    assert BODY not in res.text


def test_list_providers():
    res = client.get("/api/providers")
    assert res.status_code == 200
    providers = res.json()
    assert isinstance(providers, list)
    assert len(providers) > 2  # More than just sk- and tvly-
    provider_names = {p["provider"] for p in providers}
    assert "openai" in provider_names
    assert "anthropic" in provider_names
    assert "google" in provider_names
    assert {"openrouter", "groq", "xai", "fireworks"} <= provider_names


def test_check_git_endpoint():
    res = client.get("/api/monitor/git")
    assert res.status_code == 200
    data = res.json()
    # Should return either safe status or warning context
    assert "status" in data or "operation" in data


def test_scan_directory_endpoint():
    res = client.get("/api/monitor/scan")
    assert res.status_code == 200
    data = res.json()
    # Should return either safe status or warning context
    assert "status" in data or "operation" in data
