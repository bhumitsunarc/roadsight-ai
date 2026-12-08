"""Unit tests for RAG chunker/extractors/retriever, CV stubs, and 3 logical agents."""

from __future__ import annotations

import importlib
from types import SimpleNamespace
from typing import Any

import pytest

from app.services.agents import (
    AgentOrchestrator,
    MeasurementEstimationAgent,
    ReportKnowledgeAgent,
    RoadInspectionAgent,
)
from app.services.ai.gemini import GeminiService
from app.services.cv import (
    CVModelNotIntegratedError,
    DeterministicMaterialEstimationService,
    StubDepthEstimationService,
    StubMeasurementService,
    StubPotholeDetectionService,
    StubPotholeSegmentationService,
    get_cv_service_statuses,
)
from app.services.estimation import EstimationRequest
from app.services.rag import (
    DocumentExtractor,
    EmbeddingNotConfiguredError,
    ExtractorDependencyError,
    GeminiEmbeddingProvider,
    PgVectorRetriever,
    RetrievalQuery,
    TextChunker,
    UnsupportedDocumentFormatError,
)


class _StubModels:
    def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
        _ = (model, contents, config)
        return SimpleNamespace(
            text="Agent deterministic test reply.",
            candidates=[SimpleNamespace(finish_reason="STOP")],
            usage_metadata=None,
        )


def _mock_gemini_service() -> GeminiService:
    return GeminiService(
        api_key="test-key-for-agent-unit",
        model="gemini-2.5-flash",
        client=SimpleNamespace(models=_StubModels()),
    )


def test_text_chunker_is_deterministic_and_respects_boundaries() -> None:
    sample = (
        "Section 1: Road surface preparation requires removing loose aggregate.\n"
        "Section 2: Tack coat emulsion shall be applied evenly across vertical faces.\n"
        "Section 3: Compact hot mix asphalt in lifts not exceeding 50 mm thickness.\n"
    ) * 8

    chunker = TextChunker(chunk_size=180, overlap=30)
    run_a = chunker.chunk(sample, metadata={"doc": "spec"})
    run_b = chunker.chunk(sample, metadata={"doc": "spec"})

    assert len(run_a) > 1
    assert run_a == run_b
    assert [c.chunk_index for c in run_a] == list(range(len(run_a)))
    for chunk in run_a:
        assert len(chunk.content) <= 180
        assert chunk.token_estimate >= 1
        assert chunk.metadata == {"doc": "spec"}

    assert chunker.chunk("   \n\t  ") == []

    with pytest.raises(ValueError):
        TextChunker(chunk_size=0, overlap=0)
    with pytest.raises(ValueError):
        TextChunker(chunk_size=100, overlap=100)


def test_document_extractor_native_formats_and_optional_dependency_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    extractor = DocumentExtractor()

    txt_doc = extractor.extract(b"Compact HMA in two lifts.", "guide.txt")
    assert txt_doc.file_type == "text"
    assert txt_doc.text == "Compact HMA in two lifts."

    md_doc = extractor.extract(b"# Spec\n- Depth >= 40mm", "spec.md")
    assert md_doc.file_type == "markdown"
    assert "Spec" in md_doc.text

    csv_doc = extractor.extract(b"material,density\nHMA,2350\nCMA,2150\n", "materials.csv")
    assert csv_doc.file_type == "csv"
    assert csv_doc.metadata["row_count"] == 3
    assert "HMA | 2350" in csv_doc.text

    json_doc = extractor.extract(b'{"standard": "ASTM D6927", "compaction_pct": 10}', "mix.json")
    assert json_doc.file_type == "json"
    assert '"standard": "ASTM D6927"' in json_doc.text

    with pytest.raises(UnsupportedDocumentFormatError):
        extractor.extract(b"binary", "malware.exe")

    with pytest.raises(ValueError):
        extractor.extract(b"", "empty.txt")

    # Simulate missing optional RAG packages (pypdf, docx, openpyxl)
    real_import = importlib.import_module

    def _missing_optional(name: str, package: str | None = None) -> Any:
        if name in {"pypdf", "docx", "openpyxl"}:
            raise ImportError(f"Simulated missing {name}")
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", _missing_optional)

    with pytest.raises(ExtractorDependencyError) as pdf_err:
        extractor.extract(b"%PDF-1.4", "manual.pdf")
    assert pdf_err.value.details["missing_package"] == "pypdf"

    with pytest.raises(ExtractorDependencyError) as docx_err:
        extractor.extract(b"PK\x03\x04", "manual.docx")
    assert docx_err.value.details["missing_package"] == "python-docx"

    with pytest.raises(ExtractorDependencyError) as xlsx_err:
        extractor.extract(b"PK\x03\x04", "table.xlsx")
    assert xlsx_err.value.details["missing_package"] == "openpyxl"


def test_cv_stubs_report_not_integrated_and_never_fabricate_results() -> None:
    statuses = get_cv_service_statuses()
    assert len(statuses) == 5
    for item in statuses:
        assert item["status"] == "not_integrated"
        assert item["ready"] is False
        assert item["cv_auto_measure_ready"] is False

    detector = StubPotholeDetectionService()
    with pytest.raises(CVModelNotIntegratedError) as det_exc:
        detector.detect(b"\x89PNG\r\n\x1a\nfake")
    assert det_exc.value.status == "not_integrated"
    assert det_exc.value.status_code == 501

    segmenter = StubPotholeSegmentationService()
    with pytest.raises(CVModelNotIntegratedError):
        segmenter.segment(b"\x89PNG\r\n\x1a\nfake")

    depth_svc = StubDepthEstimationService()
    with pytest.raises(CVModelNotIntegratedError):
        depth_svc.estimate_depth(b"\x89PNG\r\n\x1a\nfake")

    measurer = StubMeasurementService()
    with pytest.raises(CVModelNotIntegratedError):
        measurer.measure()

    grid_measure = measurer.measure(depth_grid_m=[[0.05, 0.05]], pixel_gsd_mm=100.0)
    assert grid_measure.status == "not_integrated"
    assert grid_measure.calibration_status == "uncalibrated"
    assert grid_measure.volume_m3 == pytest.approx(0.001)

    est_svc = DeterministicMaterialEstimationService()
    cv_est = est_svc.estimate_from_measurement(
        EstimationRequest(length=1.0, width=1.0, depth=0.1)
    )
    assert cv_est.cv_auto_measure_ready is False
    assert cv_est.engine_operational is True
    assert cv_est.estimation.volume_m3 == pytest.approx(0.1)


def test_three_logical_agents_and_orchestrator_routing() -> None:
    gemini = _mock_gemini_service()
    orchestrator = AgentOrchestrator(gemini_service=gemini)

    assert len(orchestrator.describe_agents()) == 3
    assert orchestrator.route_role("Estimate asphalt tonnage for 2m pothole") == (
        "measurement_estimation"
    )
    assert orchestrator.route_role("Draft inspection summary per AASHTO spec") == (
        "report_knowledge"
    )
    assert orchestrator.route_role("Check uploaded dashcam frames") == "road_inspection"
    assert orchestrator.route_role("Hello", use_rag=True) == "report_knowledge"
    assert orchestrator.route_role("Hello", has_estimation_request=True) == (
        "measurement_estimation"
    )
    assert orchestrator.route_role("Estimate cost", requested_role="road_inspection") == (
        "road_inspection"
    )
    # Regression: 'spec' inside 'inspection' must not trigger report_knowledge
    assert orchestrator.route_role("What safety checks are needed for a pothole inspection?") == (
        "road_inspection"
    )
    assert orchestrator.route_role("Check ASTM spec for tack coat") == "report_knowledge"

    # MeasurementEstimationAgent runs deterministically without Gemini when estimation_request given
    est_agent = MeasurementEstimationAgent(gemini_service=gemini)
    est_node = est_agent.to_langgraph_node()
    est_state = est_node(
        {
            "user_message": "Calculate HMA",
            "estimation_request": {"length": 1.0, "width": 1.0, "depth": 0.1},
        }
    )
    assert est_state["agent_used"] == "MeasurementEstimationAgent"
    assert est_state["model"] == "deterministic-estimation-engine"
    assert est_state["estimation_result"]["volume_m3"] == pytest.approx(0.1)

    # RoadInspectionAgent preserves CV not_integrated warning
    road_agent = RoadInspectionAgent(gemini_service=gemini)
    road_state = road_agent.run({"user_message": "Triage frame", "inspection_id": "insp-1"})
    assert road_state["agent_used"] == "RoadInspectionAgent"
    assert any("not_integrated" in w for w in road_state["warnings"])

    # ReportKnowledgeAgent with use_rag=True reports unconfigured RAG without fabricating citations
    report_agent = ReportKnowledgeAgent(gemini_service=gemini)
    report_state = report_agent.run({"user_message": "Summarize spec", "use_rag": True})
    assert report_state["agent_used"] == "ReportKnowledgeAgent"
    assert report_state["rag_context_used"] is False
    assert report_state["rag_status"] == "unconfigured"
    assert report_state["citations"] == []


def test_pgvector_retriever_and_embedding_provider_unconfigured_and_parameterized() -> None:
    emb_provider = GeminiEmbeddingProvider(api_key="")
    assert emb_provider.is_configured() is False
    with pytest.raises(EmbeddingNotConfiguredError):
        emb_provider.embed_texts(["Hot mix asphalt compaction"])

    unconfigured_retriever = PgVectorRetriever(db_dialect="sqlite", pgvector_available=False)
    assert unconfigured_retriever.is_configured() is False
    query = RetrievalQuery(
        query_text="compaction spec",
        top_k=3,
        project_id="proj-1",
        document_type="specification",
        jurisdiction="US-DOT",
    )
    fallback = unconfigured_retriever.retrieve(query)
    assert fallback.status == "unconfigured"
    assert fallback.chunks == []
    assert fallback.sql_preview is not None
    assert ":query_vector" in fallback.sql_preview
    assert ":project_id" in fallback.sql_preview
    assert ":document_type" in fallback.sql_preview
    assert ":jurisdiction" in fallback.sql_preview
    assert ":top_k" in fallback.sql_preview

    # Parameterized SQL + row mapping when executor is supplied
    captured: dict[str, Any] = {}

    def _fake_executor(sql: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        captured["sql"] = sql
        captured["params"] = params
        return [
            {
                "chunk_id": "chunk-1",
                "document_id": "doc-1",
                "document_title": "DOT Manual",
                "source_filename": "dot.txt",
                "chunk_index": 0,
                "content": "Compact HMA to 92-96% theoretical maximum density.",
                "similarity_score": 0.91,
                "metadata": {"section": "4.2"},
            }
        ]

    pg_retriever = PgVectorRetriever(
        db_dialect="postgresql",
        pgvector_available=True,
        executor=_fake_executor,
    )
    assert pg_retriever.is_configured() is True
    ready = pg_retriever.retrieve(
        RetrievalQuery(query_text="density", query_embedding=[0.1, 0.2, 0.3], top_k=2)
    )
    assert ready.status == "ready"
    assert len(ready.chunks) == 1
    assert ready.chunks[0].score == pytest.approx(0.91)
    assert captured["params"]["query_vector"] == [0.1, 0.2, 0.3]
    assert captured["params"]["top_k"] == 2
