"""Answer generation fallback and citation tests."""

from backend.app.generation.answer import AnswerGenerator


class FakeOllama:
    def generate(self, prompt, temperature, max_tokens):
        return '{"answer":"The leave allowance is 15 days.","evidence_status":"supported","cited_source_numbers":[1]}', 2.0


def test_answer_generator_builds_citations():
    generator = AnswerGenerator(FakeOllama())
    result = generator.generate("How many leave days?", [{
        "chunk_id": "c1", "document_id": "d1", "source_filename": "leave.txt",
        "page_number": 2, "text": "Employees receive 15 days.", "score": 1.0, "rank": 1,
    }])
    assert result["answer"] == "The leave allowance is 15 days."
    assert result["citations"][0]["source_filename"] == "leave.txt"


def test_missing_evidence_is_insufficient():
    generator = AnswerGenerator(FakeOllama())
    result = generator.generate("Unknown question", [])
    assert result["evidence_status"] == "insufficient"
    assert result["citations"] == []


def test_ollama_failure_returns_error_status():
    class UnavailableOllama:
        def generate(self, prompt, temperature, max_tokens):
            raise RuntimeError("Ollama is unavailable")

    generator = AnswerGenerator(UnavailableOllama())
    result = generator.generate("Question", [{
        "chunk_id": "c1", "document_id": "d1", "source_filename": "policy.txt",
        "page_number": None, "text": "Evidence", "score": 1.0, "rank": 1,
    }])
    assert result["evidence_status"] == "error"
    assert "unavailable" in result["answer"]
