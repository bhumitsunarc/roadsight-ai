"""Black-box API tests for /api/v1/ai/status and /api/v1/chat."""

from __future__ import annotations

from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

from fastapi.testclient import TestClient

from app.api.deps import get_gemini_service
from app.services.ai.gemini import GeminiService
from app.services.ai.rate_limiter import RateLimiter


class _FakeModelsAPI:
    def __init__(self, reply_text: str = "Mocked Gemini road inspection guidance.") -> None:
        self.reply_text = reply_text
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
        self.calls.append({"model": model, "contents": contents, "config": config})
        return SimpleNamespace(
            text=self.reply_text,
            candidates=[SimpleNamespace(finish_reason="STOP")],
            usage_metadata=SimpleNamespace(
                prompt_token_count=12,
                candidates_token_count=18,
                total_token_count=30,
            ),
        )


class _FakeGenAIClient:
    def __init__(self, reply_text: str = "Mocked Gemini road inspection guidance.") -> None:
        self.models = _FakeModelsAPI(reply_text=reply_text)


def test_ai_status_reports_honest_unconfigured_state_and_5_cv_stubs(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/ai/status")

    assert response.status_code == 200
    body = response.json()

    assert body["gemini"]["configured"] is False
    assert body["gemini"]["sdk"] == "google-genai"
    assert body["gemini"]["status"] == "unconfigured"

    cv_names = [svc["name"] for svc in body["cv_services"]]
    assert cv_names == [
        "PotholeDetectionService",
        "PotholeSegmentationService",
        "DepthEstimationService",
        "MeasurementService",
        "MaterialEstimationService",
    ]
    for svc in body["cv_services"]:
        assert svc["status"] == "not_integrated"
        assert svc["ready"] is False
        assert svc["cv_auto_measure_ready"] is False

    agent_names = [ag["name"] for ag in body["agents"]]
    assert agent_names == [
        "RoadInspectionAgent",
        "MeasurementEstimationAgent",
        "ReportKnowledgeAgent",
    ]
    for ag in body["agents"]:
        assert ag["langgraph_ready"] is True
        assert ag["status"] == "awaiting_gemini_key"

    assert body["rag"]["status"] == "architecture_ready"
    assert body["rag"]["vector_backend"] == "pgvector_prepared"
    assert body["rag"]["embeddings_configured"] is False
    assert body["rag"]["retriever_configured"] is False


def test_chat_returns_503_when_gemini_unconfigured(
    build_client: Callable[..., TestClient],
) -> None:
    with build_client(gemini_api_key="") as client:
        resp = client.post(
            "/api/v1/chat",
            json={"message": "How should we triage severe edge cracking?"},
        )
    assert resp.status_code == 503
    body = resp.json()
    assert body["error"]["code"] == "AI_NOT_CONFIGURED"
    assert "GEMINI_API_KEY" in body["error"]["message"]

    # Placeholder key must also be treated as unconfigured
    with build_client(gemini_api_key="your-gemini-api-key-here") as placeholder_client:
        placeholder_resp = placeholder_client.post(
            "/api/v1/chat",
            json={"message": "Hello"},
        )
    assert placeholder_resp.status_code == 503
    assert placeholder_resp.json()["error"]["code"] == "AI_NOT_CONFIGURED"


def test_chat_succeeds_with_mocked_gemini_and_reports_unconfigured_rag(
    client: TestClient,
) -> None:
    fake_client = _FakeGenAIClient("Inspect subgrade drainage before placing hot mix asphalt.")
    mock_service = GeminiService(
        api_key="test-fake-live-key",
        model="gemini-2.5-flash",
        client=fake_client,
    )
    client.app.dependency_overrides[get_gemini_service] = lambda: mock_service  # type: ignore[union-attr]

    # Normal auto-routed road-intake chat
    resp = client.post(
        "/api/v1/chat",
        json={
            "message": "What safety checks are needed for pothole dashcam triage?",
            "agent_role": "auto",
            "use_rag": False,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["reply"] == "Inspect subgrade drainage before placing hot mix asphalt."
    assert body["agent_used"] == "RoadInspectionAgent"
    assert body["model"] == "gemini-2.5-flash"
    assert body["rag_context_used"] is False
    assert body["rag_status"] == "disabled"
    assert body["citations"] == []

    # RAG-enabled chat when pgvector is unconfigured -> honest rag_status="unconfigured"
    rag_resp = client.post(
        "/api/v1/chat",
        json={
            "message": "Look up AASHTO pothole patching compaction specifications.",
            "agent_role": "auto",
            "use_rag": True,
        },
    )
    assert rag_resp.status_code == 200
    rag_body = rag_resp.json()
    assert rag_body["agent_used"] == "ReportKnowledgeAgent"
    assert rag_body["rag_context_used"] is False
    assert rag_body["rag_status"] == "unconfigured"
    assert rag_body["citations"] == []
    assert len(rag_body["warnings"]) >= 1


def test_chat_rate_limiter_returns_429_ai_rate_limited(
    client: TestClient,
) -> None:
    fake_client = _FakeGenAIClient("Rate limited response OK.")
    limiter = RateLimiter(max_requests=2, window_seconds=60.0)
    mock_service = GeminiService(
        api_key="test-fake-live-key",
        model="gemini-2.5-flash",
        rate_limiter=limiter,
        client=fake_client,
    )
    client.app.dependency_overrides[get_gemini_service] = lambda: mock_service  # type: ignore[union-attr]

    r1 = client.post("/api/v1/chat", json={"message": "First question"})
    r2 = client.post("/api/v1/chat", json={"message": "Second question"})
    r3 = client.post("/api/v1/chat", json={"message": "Third question"})

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r3.status_code == 429
    assert r3.json()["error"]["code"] == "AI_RATE_LIMITED"
