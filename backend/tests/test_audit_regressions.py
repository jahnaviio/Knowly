"""Regression tests covering critical bugs identified during the Knowly QA audit."""

from docx import Document

from backend.app.api.query import _build_retrieval_query
from backend.app.config import Settings
from backend.app.evaluation.answer_metrics import evaluate_answer
from backend.app.evaluation.retrieval_metrics import aggregate_retrieval_metrics, ndcg_at_k
from backend.app.generation.answer import AnswerGenerator
from backend.app.ingestion.chunker import chunk_pages
from backend.app.ingestion.indexer import DocumentIndexer, sanitize_filename
from backend.app.ingestion.parser import ParsedPage, parse_document
from backend.app.persistence import AppPersistence
from backend.app.retrieval.keyword import tokenize
from backend.app.retrieval.semantic import distance_to_similarity


def _settings(tmp_path):
    return Settings(
        data_dir=tmp_path / "data",
        storage_dir=tmp_path / "storage",
        data_raw=tmp_path / "data" / "raw",
        data_processed=tmp_path / "data" / "processed",
        data_evaluation=tmp_path / "data" / "evaluation",
    )


def test_path_traversal_rejected_on_ingest(tmp_path):
    indexer = DocumentIndexer(_settings(tmp_path))
    record = indexer.ingest_bytes("../escape.txt", b"should not escape", "General")
    assert record["ingestion_status"] == "failed"
    assert not (tmp_path / "data" / "escape.txt").exists()


def test_same_filename_documents_do_not_overwrite_or_cross_delete(tmp_path):
    settings = _settings(tmp_path)
    indexer = DocumentIndexer(settings)
    v1 = indexer.ingest_bytes("policy.txt", b"Version one leave is 20 days.", "HR")
    v2 = indexer.ingest_bytes("policy.txt", b"Version two leave is 24 days.", "HR")
    assert v1["ingestion_status"] == "indexed"
    assert v2["ingestion_status"] == "indexed"
    assert v1["stored_filename"] != v2["stored_filename"]
    assert indexer.delete_document(v1["document_id"])
    assert indexer.get_raw_path(v2).exists()


def test_failed_upload_leaves_no_orphan_and_preserves_file_size(tmp_path):
    settings = _settings(tmp_path)
    indexer = DocumentIndexer(settings)
    bad = indexer.ingest_bytes("empty.txt", b"   ", "General")
    assert bad["ingestion_status"] == "failed"
    assert bad["file_size"] == 3
    assert list(settings.data_raw.iterdir()) == []


def test_duplicate_does_not_mutate_category(tmp_path):
    indexer = DocumentIndexer(_settings(tmp_path))
    first = indexer.ingest_bytes("dup.txt", b"Unique policy text for duplicate check.", "HR")
    second = indexer.ingest_bytes("dup.txt", b"Unique policy text for duplicate check.", "Finance")
    assert second["duplicate"] is True
    assert second["category"] == "HR"
    assert indexer.get_document(first["document_id"])["category"] == "HR"


def test_docx_table_extraction(tmp_path):
    path = tmp_path / "support.docx"
    doc = Document()
    doc.add_paragraph("Support Manual")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Tier"
    table.cell(0, 1).text = "Code"
    table.cell(1, 0).text = "L1"
    table.cell(1, 1).text = "SLA-PORTAL-99"
    doc.save(path)

    pages = parse_document(path)
    assert "SLA-PORTAL-99" in pages[0].text


def test_chunker_avoids_mid_word_breaks():
    text = (
        "Section 1: Full-time employees receive 20 days of annual paid leave per calendar year.\n\n"
        "Section 2: Sick leave is separate from vacation leave and employees get 10 paid days per year. "
        "Medical certificates are required for absences longer than three consecutive working days.\n\n"
        "Section 3: Submit planned leave requests at least 10 working days before departure."
    )
    chunks = chunk_pages(
        [ParsedPage(1, text)],
        document_id="d1",
        source_filename="leave.txt",
        chunk_size=180,
        chunk_overlap=30,
        document_version="v1",
    )
    assert len(chunks) >= 2
    for chunk in chunks[1:]:
        assert not chunk.text[0] in ".,;:!?"


def test_distance_to_similarity_handles_l2_and_cosine():
    assert abs(distance_to_similarity(1.0, "l2") - 0.5) < 1e-6
    assert abs(distance_to_similarity(0.2, "cosine") - 0.8) < 1e-6
    assert distance_to_similarity(3.5, "l2") == 0.0


def test_tokenize_preserves_hyphenated_ids():
    tokens = tokenize("Refer to POL-FIN-006 and error E-503.")
    assert "pol-fin-006" in tokens
    assert "e-503" in tokens


def test_ndcg_bounded_and_unanswerables_excluded():
    assert ndcg_at_k({"doca"}, ["doca", "doca", "docb"], 5) == 1.0
    records = [
        {"question_id": "q1", "relevant_chunk_ids": [], "relevant_document_ids": ["doc_a"], "answerability": "answerable"},
        {"question_id": "q2", "relevant_chunk_ids": [], "relevant_document_ids": [], "answerability": "unanswerable"},
    ]
    metrics = aggregate_retrieval_metrics(
        records,
        {"q1": ["c1", "c2"], "q2": ["c3"]},
        {"q1": ["doc_a.txt", "doc_a.txt"], "q2": ["doc_b.txt"]},
        top_k=5,
    )
    assert metrics["recall@5"] == 1.0
    assert metrics["ndcg@5"] == 1.0
    assert metrics["answerable_evaluated"] == 1


def test_answer_metrics_validate_citations_negation_numbers_and_contradictions():
    wrong_cit = evaluate_answer(
        {"reference_answer": "20 days", "relevant_document_ids": ["leave_policy"], "relevant_chunk_ids": [], "answerability": "answerable"},
        "Employees get 20 days.",
        [{"source_filename": "security_policy.txt", "chunk_id": "c9"}],
        "supported",
    )
    assert wrong_cit["citation_correct"] is False
    assert wrong_cit["faithfulness_proxy"] == 0.0

    neg = evaluate_answer(
        {"reference_answer": "Employees are eligible for remote work.", "relevant_document_ids": ["ops"], "relevant_chunk_ids": [], "answerability": "answerable"},
        "Employees are not eligible for remote work.",
        [{"source_filename": "ops.txt", "chunk_id": "c1"}],
        "supported",
    )
    assert neg["negation_consistent"] is False
    assert neg["correctness_approximation"] <= 0.55

    contra = evaluate_answer(
        {"reference_answer": "Conflict between 20 and 24 days", "relevant_document_ids": ["a", "b"], "relevant_chunk_ids": [], "answerability": "answerable"},
        "Sources conflict: A says 20 days, B says 24 days.",
        [{"source_filename": "a.txt", "chunk_id": "c1"}, {"source_filename": "b.txt", "chunk_id": "c2"}],
        "contradictory",
    )
    assert contra["faithfulness_proxy"] == 1.0


def test_bool_true_not_accepted_as_source_number():
    class BoolOllama:
        def generate(self, prompt, temperature, max_tokens):
            return '{"answer":"Test","evidence_status":"supported","cited_source_numbers":[true, false, 1]}', 1.0

    res = AnswerGenerator(BoolOllama()).generate("q", [{"chunk_id": "c1", "source_filename": "a.txt", "page_number": 1, "text": "t"}])
    assert len(res["citations"]) == 1
    assert res["citations"][0]["chunk_id"] == "c1"


def test_topic_switch_does_not_prepend_old_question():
    history = [{"role": "user", "content": "What is the annual leave entitlement?"}]
    assert _build_retrieval_query("What is the password policy?", history) == "What is the password policy?"
    assert "annual leave" in _build_retrieval_query("Can probation employees use it?", history)


def test_sqlite_persists_retrieved_chunks_and_enables_fk(tmp_path):
    db = AppPersistence(tmp_path / "knowly.db")
    conv = db.create_conversation("Test")
    db.add_message(
        conv["id"],
        "assistant",
        "Answer",
        citations=[{"source_filename": "a.txt", "chunk_id": "c1"}],
        retrieved_chunks=[{"chunk_id": "c1", "text": "Supporting evidence snippet"}],
    )
    loaded = db.get_conversation(conv["id"])
    assert "Supporting evidence snippet" in loaded["messages"][0]["retrieved_chunks"]
    conn = db._connect()
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    conn.close()


def test_sanitize_filename_windows_chars():
    assert sanitize_filename('report:final*?.pdf') == "report_final__.pdf"


def test_deterministic_contradiction_payload_never_picks_one_value():
    class ContradictionOllama:
        def generate(self, prompt, temperature, max_tokens):
            return '{"answer":"20 days","evidence_status":"contradictory","cited_source_numbers":[1,2]}', 5.0

    chunks = [
        {"chunk_id": "c1", "document_id": "d1", "source_filename": "policy_a.txt", "page_number": 1, "text": "HR Addendum A: Full-time employees get 20 days of annual paid leave."},
        {"chunk_id": "c2", "document_id": "d2", "source_filename": "policy_b.txt", "page_number": 2, "text": "HR Addendum B: Full-time employees get 24 days of annual paid leave."},
    ]
    res = AnswerGenerator(ContradictionOllama()).generate("How many annual paid leaves?", chunks)
    assert res["evidence_status"] == "contradictory"
    assert res["contradiction"] is not None
    assert res["contradiction"]["detected"] is True
    assert len(res["contradiction"]["statements"]) == 2
    assert "20 days" in res["answer"]
    assert "24 days" in res["answer"]
    assert "policy_a.txt" in res["answer"]
    assert "policy_b.txt" in res["answer"]


def test_contradiction_backfills_second_source_if_model_cites_only_one():
    class SingleCitationContradictionOllama:
        def generate(self, prompt, temperature, max_tokens):
            return '{"answer":"20 days","evidence_status":"contradictory","cited_source_numbers":[1]}', 5.0

    chunks = [
        {"chunk_id": "c1", "document_id": "d1", "source_filename": "a.txt", "page_number": None, "text": "Leave A: 20 days."},
        {"chunk_id": "c2", "document_id": "d2", "source_filename": "b.txt", "page_number": None, "text": "Leave B: 24 days."},
    ]
    res = AnswerGenerator(SingleCitationContradictionOllama()).generate("How many days?", chunks)
    assert len(res["contradiction"]["statements"]) == 2
    assert len(res["citations"]) == 2


def test_split_multipart_question_decomposes_clauses():
    from backend.app.api.query import split_multipart_question, _is_referential_followup

    parts = split_multipart_question("How many paid leaves and sick leaves are available, and how do I apply?")
    assert len(parts) == 3
    assert any("paid leaves" in p.lower() for p in parts)
    assert any("sick leaves" in p.lower() for p in parts)
    assert any("apply" in p.lower() for p in parts)
    assert split_multipart_question("What is the password policy?") == ["What is the password policy?"]

    history = [{"role": "user", "content": "What is the annual leave entitlement?"}]
    assert _is_referential_followup("What is the password policy?", history) is False
    assert _is_referential_followup("Can probation employees use it?", history) is True


def test_sqlite_persists_contradiction_details(tmp_path):
    db = AppPersistence(tmp_path / "knowly.db")
    conv = db.create_conversation("Conflict test")
    details = {"detected": True, "summary": "Disagreement", "statements": [{"source_filename": "a.txt", "chunk_id": "c1", "excerpt": "20 days"}]}
    db.add_message(conv["id"], "assistant", "Conflict", evidence_status="contradictory", contradiction=details)
    loaded = db.get_conversation(conv["id"])
    assert "Disagreement" in loaded["messages"][0]["contradiction"]


def test_cors_origins_strips_slashes_and_rejects_wildcard(monkeypatch):
    from backend.app.config import get_settings

    monkeypatch.setenv("CORS_ORIGINS", "https://knowly.vercel.app/, *, http://localhost:5173/")
    monkeypatch.setenv("OLLAMA_BASE_URL", "https://ollama.example.com")
    monkeypatch.setenv("LLM_MODEL", "llama3.2:latest")
    monkeypatch.setenv("DATA_DIR", "/var/data/data")
    cfg = get_settings()
    assert cfg.cors_origin_list == ["https://knowly.vercel.app", "http://localhost:5173"]
    assert "*" not in cfg.cors_origin_list
    assert cfg.ollama_base_url == "https://ollama.example.com"
    assert cfg.llm_model == "llama3.2:latest"
    assert str(cfg.data_raw).replace("\\", "/").endswith("/var/data/data/raw")


def test_gemini_client_success_and_error_handling_without_leaking_key(monkeypatch):
    import httpx
    from backend.app.generation.llm import GeminiClient

    secret = "TEST_FAKE_SECRET_DO_NOT_LEAK_12345"
    captured = {}

    class FakeResponse:
        def __init__(self, status_code, payload):
            self.status_code = status_code
            self._payload = payload

        def raise_for_status(self):
            if self.status_code >= 400:
                req = httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/test")
                raise httpx.HTTPStatusError("err", request=req, response=httpx.Response(self.status_code))

        def json(self):
            return self._payload

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["url"] = url
        captured["headers"] = headers or {}
        captured["json"] = json or {}
        return FakeResponse(
            200,
            {"candidates": [{"content": {"parts": [{"text": '{"answer":"20 days","evidence_status":"supported","cited_source_numbers":[1]}'}]}}]},
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    client = GeminiClient(api_key=secret, model="gemini-3.5-flash-lite")
    text, ms = client.generate("How many days?", temperature=0.2, max_tokens=256)
    assert "20 days" in text
    assert ms >= 0
    # Key must go in header, NEVER in URL query string!
    assert secret not in captured["url"]
    assert captured["headers"]["x-goog-api-key"] == secret
    # Gemini 3.x omits deprecated temperature parameter.
    assert "temperature" not in captured["json"]["generationConfig"]

    # Missing key raises clean error.
    try:
        GeminiClient(api_key="").generate("hi")
        assert False, "Expected RuntimeError for missing API key"
    except RuntimeError as exc:
        assert "not configured" in str(exc)

    # HTTP 401/429 do not leak the API key.
    for code, expected in ((401, "authentication failed"), (429, "rate limit")):
        monkeypatch.setattr(httpx, "post", lambda *a, _c=code, **kw: FakeResponse(_c, {}))
        try:
            client.generate("hi")
            assert False, f"Expected RuntimeError for HTTP {_c}"
        except RuntimeError as exc:
            assert expected in str(exc).lower()
            assert secret not in str(exc)


def test_provider_selection_and_health_never_expose_secret(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app.config import Settings
    from backend.app.generation.llm import GeminiClient, OllamaClient
    from backend.app.main import app
    from backend.app.persistence import AppPersistence
    from backend.app.services import AppServices

    secret = "ANOTHER_FAKE_SECRET_98765"
    # Default stays Ollama.
    local_cfg = Settings(
        data_dir=tmp_path / "d1", storage_dir=tmp_path / "s1",
        data_raw=tmp_path / "d1/raw", data_processed=tmp_path / "d1/processed", data_evaluation=tmp_path / "d1/eval",
    )
    assert isinstance(AppServices(local_cfg).llm, OllamaClient)
    assert local_cfg.embedding_provider == "local"

    # Gemini selected when LLM_PROVIDER=gemini.
    gem_cfg = Settings(
        llm_provider="gemini",
        gemini_api_key=secret,
        gemini_model="gemini-3.5-flash-lite",
        embedding_provider="gemini",
        data_dir=tmp_path / "d2", storage_dir=tmp_path / "s2",
        data_raw=tmp_path / "d2/raw", data_processed=tmp_path / "d2/processed", data_evaluation=tmp_path / "d2/eval",
    )
    assert isinstance(AppServices(gem_cfg).llm, GeminiClient)
    assert secret not in repr(gem_cfg)

    with TestClient(app) as client:
        app.state.settings = gem_cfg
        app.state.services = AppServices(gem_cfg)
        app.state.persistence = AppPersistence(gem_cfg.storage_dir / "knowly.db")
        for path in ("/api/llm/health", "/api/ollama/health", "/api/system/status", "/api/config"):
            resp = client.get(path)
            assert resp.status_code == 200
            assert secret not in resp.text
        body = client.get("/api/llm/health").json()
        assert body["provider"] == "gemini"
        assert body["configured"] is True
        assert body["model"] == "gemini-3.5-flash-lite"


def test_gemini_embed_texts_mocked(tmp_path, monkeypatch):
    import httpx
    from backend.app.config import Settings
    from backend.app.ingestion.indexer import DocumentIndexer

    class FakeResp:
        def raise_for_status(self): pass
        def json(self): return {"embedding": {"values": [0.1, 0.2, 0.3]}}

    monkeypatch.setattr(httpx, "post", lambda *a, **kw: FakeResp())
    cfg = Settings(
        embedding_provider="gemini",
        gemini_api_key="FAKE_KEY",
        data_dir=tmp_path / "d", storage_dir=tmp_path / "s",
        data_raw=tmp_path / "d/raw", data_processed=tmp_path / "d/processed", data_evaluation=tmp_path / "d/eval",
    )
    indexer = DocumentIndexer(cfg)
    vecs = indexer.embed_texts(["hello"])
    assert vecs == [[0.1, 0.2, 0.3]]


def test_embedding_provider_collection_and_registry_isolation(tmp_path, monkeypatch):
    import json
    import httpx
    from backend.app.config import Settings
    from backend.app.ingestion.indexer import DocumentIndexer
    from backend.app.retrieval.keyword import BM25Retriever
    from backend.app.retrieval.semantic import SemanticRetriever

    # Shared storage_dir and data_dir: local (384-dim) and Gemini (fake 4-dim) must never mix.
    local_cfg = Settings(
        embedding_provider="local",
        data_dir=tmp_path / "data",
        storage_dir=tmp_path / "storage",
        data_raw=tmp_path / "data/raw",
        data_processed=tmp_path / "data/processed",
        data_evaluation=tmp_path / "data/eval",
    )
    gemini_cfg = Settings(
        embedding_provider="gemini",
        gemini_api_key="FAKE_KEY",
        gemini_embedding_model="gemini-embedding-001",
        data_dir=tmp_path / "data",
        storage_dir=tmp_path / "storage",
        data_raw=tmp_path / "data/raw",
        data_processed=tmp_path / "data/processed",
        data_evaluation=tmp_path / "data/eval",
    )

    local_indexer = DocumentIndexer(local_cfg)
    gemini_indexer = DocumentIndexer(gemini_cfg)

    # Preserve exact legacy local names.
    assert local_indexer.collection_name == "knowly_chunks"
    assert local_indexer.registry_path.name == "documents.json"
    assert local_indexer.processed_path.name == "chunks.json"

    # Separate collision-safe Gemini names (with deterministic SHA-256 suffix) <= 63 chars.
    from backend.app.ingestion.indexer import get_collection_name

    assert gemini_indexer.collection_name.startswith("knowly_chunks_gemini_gemini_embedding_001_")
    assert len(gemini_indexer.collection_name) <= 63
    assert gemini_indexer.registry_path.name.startswith("documents_gemini_gemini_embedding_001_")
    assert gemini_indexer.processed_path.name.startswith("chunks_gemini_gemini_embedding_001_")
    assert gemini_indexer.collection_name != local_indexer.collection_name
    assert gemini_indexer.registry_path != local_indexer.registry_path

    # Long names sharing the same prefix and names normalizing to the same slug must NOT collide.
    long_v1 = gemini_cfg.model_copy(update={"gemini_embedding_model": "models/gemini-embedding-experimental-2026-release-v1"})
    long_v2 = gemini_cfg.model_copy(update={"gemini_embedding_model": "models/gemini-embedding-experimental-2026-release-v2"})
    assert get_collection_name(long_v1) != get_collection_name(long_v2)
    assert len(get_collection_name(long_v1)) <= 63
    assert len(get_collection_name(long_v2)) <= 63

    slug_a = gemini_cfg.model_copy(update={"gemini_embedding_model": "my-model_1"})
    slug_b = gemini_cfg.model_copy(update={"gemini_embedding_model": "my_model-1"})
    assert get_collection_name(slug_a) != get_collection_name(slug_b)

    # Mock distinct dimensions: 384-dim for local, 4-dim for Gemini.
    monkeypatch.setattr(local_indexer, "embed_texts", lambda texts: [[0.5] + [0.0] * 383 for _ in texts])

    class FakeGeminiResp:
        def raise_for_status(self): pass
        def json(self): return {"embedding": {"values": [0.1, 0.2, 0.3, 0.4]}}

    monkeypatch.setattr(httpx, "post", lambda *a, **kw: FakeGeminiResp())

    # Ingest same bytes into both providers and two distinct files into Gemini (N=3 so BM25 IDF > 0).
    shared_bytes = b"Shared policy content: annual leave is 20 days."
    local_doc = local_indexer.ingest_bytes("shared.txt", shared_bytes, "HR")
    gemini_shared = gemini_indexer.ingest_bytes("shared.txt", shared_bytes, "HR")
    gemini_only = gemini_indexer.ingest_bytes("cloud_only.txt", b"Gemini exclusive cloud note: zebra token.", "IT")
    gemini_indexer.ingest_bytes("other.txt", b"Operations handbook covering badge access.", "Ops")

    assert local_indexer.collection.count() == 1
    assert gemini_indexer.collection.count() == 3
    assert len(local_indexer.list_documents()) == 1
    assert len(gemini_indexer.list_documents()) == 3

    # BM25 and semantic retrieval stay strictly isolated.
    local_bm25_hits, _ = BM25Retriever(local_indexer).retrieve("zebra token", 5)
    gemini_bm25_hits, _ = BM25Retriever(gemini_indexer).retrieve("zebra token", 5)
    assert local_bm25_hits == []
    assert [c["source_filename"] for c in gemini_bm25_hits] == ["cloud_only.txt"]

    local_sem_hits, _ = SemanticRetriever(local_indexer).retrieve("zebra token", 5)
    gemini_sem_hits, _ = SemanticRetriever(gemini_indexer).retrieve("zebra token", 5)
    assert [c["source_filename"] for c in local_sem_hits] == ["shared.txt"]
    assert {c["source_filename"] for c in gemini_sem_hits} == {"shared.txt", "cloud_only.txt", "other.txt"}

    # Deleting shared file from Gemini must NOT remove local record, local vector, or shared raw file.
    assert gemini_indexer.delete_document(gemini_shared["document_id"])
    assert len(local_indexer.list_documents()) == 1
    assert local_indexer.collection.count() == 1
    assert local_indexer.get_raw_path(local_doc).exists()
    assert gemini_indexer.collection.count() == 2
    assert {d["source_filename"] for d in gemini_indexer.list_documents()} == {"cloud_only.txt", "other.txt"}
    assert gemini_only["document_id"] in json.loads(gemini_indexer.registry_path.read_text(encoding="utf-8"))
    assert gemini_only["document_id"] not in json.loads(local_indexer.registry_path.read_text(encoding="utf-8"))

    # Reverse direction: re-add shared file to Gemini, delete from Local -> raw file MUST survive for Gemini!
    gemini_readded = gemini_indexer.ingest_bytes("shared.txt", shared_bytes, "HR")
    assert gemini_readded["ingestion_status"] == "indexed"
    assert local_indexer.delete_document(local_doc["document_id"])
    assert local_indexer.collection.count() == 0
    assert gemini_indexer.collection.count() == 3
    assert gemini_indexer.get_raw_path(gemini_readded).exists()
