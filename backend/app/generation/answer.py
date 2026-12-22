"""Evidence-grounded answer assembly, citation validation, and contradiction formatting."""

import json
import re
from time import perf_counter

from .llm import OllamaClient
from .prompts import build_answer_prompt

_CONTRADICTION_SUMMARY = (
    "The retrieved documents disagree on this question, so Knowly cannot confidently select one answer."
)


def _extract_section_label(text: str) -> str | None:
    """Extract a concise heading or label from a chunk when clearly present."""
    first_line = next((line.strip() for line in text.splitlines() if line.strip()), "")
    if not first_line:
        return None
    if ":" in first_line and len(first_line.split(":", 1)[0]) <= 60:
        return first_line.split(":", 1)[0].strip()
    if re.match(r"^\d+\.\s+\S", first_line) and len(first_line) <= 80:
        return first_line
    if len(first_line) <= 80 and not first_line.endswith("."):
        return first_line
    return None


def _build_contradiction_payload(chunks: list[dict], citations: list[dict]) -> tuple[dict, str, list[dict]]:
    """Build deterministic contradiction statements, summary answer, and normalized citations."""
    chunk_by_id = {chunk["chunk_id"]: chunk for chunk in chunks}
    selected_chunks: list[dict] = []
    seen_ids: set[str] = set()

    for citation in citations:
        cid = citation.get("chunk_id")
        if cid in chunk_by_id and cid not in seen_ids:
            selected_chunks.append(chunk_by_id[cid])
            seen_ids.add(cid)

    # Guarantee at least two distinct conflicting sources/chunks when available.
    if len(selected_chunks) < 2:
        for chunk in chunks:
            cid = chunk["chunk_id"]
            if cid in seen_ids:
                continue
            selected_chunks.append(chunk)
            seen_ids.add(cid)
            if len(selected_chunks) >= 2:
                break

    statements = []
    normalized_citations = []
    answer_lines = [_CONTRADICTION_SUMMARY, ""]
    for chunk in selected_chunks:
        excerpt = re.sub(r"\s+", " ", chunk["text"]).strip()
        if len(excerpt) > 360:
            excerpt = excerpt[:357].rstrip() + "..."
        section = _extract_section_label(chunk["text"])
        page = chunk.get("page_number")
        location_parts = [chunk["source_filename"]]
        if page is not None:
            location_parts.append(f"page {page}")
        if section:
            location_parts.append(section)
        location = " · ".join(location_parts)

        statements.append({
            "source_filename": chunk["source_filename"],
            "page_number": page,
            "section": section,
            "chunk_id": chunk["chunk_id"],
            "excerpt": excerpt,
        })
        normalized_citations.append({
            "source_filename": chunk["source_filename"],
            "page_number": page,
            "chunk_id": chunk["chunk_id"],
        })
        answer_lines.append(f"- **{location}**: {excerpt}")

    answer_lines.append("")
    answer_lines.append("Please review both sources to confirm which policy applies.")
    contradiction = {
        "detected": True,
        "summary": _CONTRADICTION_SUMMARY,
        "statements": statements,
    }
    return contradiction, "\n".join(answer_lines), normalized_citations


class AnswerGenerator:
    def __init__(self, ollama: OllamaClient, temperature: float = 0.0, max_tokens: int = 512):
        self.ollama = ollama
        self.temperature = temperature
        self.max_tokens = max_tokens

    def generate(self, question: str, chunks: list[dict], conversation_context: str = "") -> dict:
        start = perf_counter()
        if not chunks:
            return {
                "answer": "The available documents do not contain sufficient evidence to answer this question.",
                "citations": [],
                "evidence_status": "insufficient",
                "contradiction": None,
                "latency_ms": {"generation_ms": 0.0, "total_ms": (perf_counter() - start) * 1000},
            }

        prompt = build_answer_prompt(question, chunks, conversation_context=conversation_context)
        raw = ""
        try:
            raw, generation_ms = self.ollama.generate(prompt, self.temperature, self.max_tokens)
            parsed = json.loads(raw)
            if not isinstance(parsed, dict):
                raise json.JSONDecodeError("Expected JSON object", raw, 0)
            raw_answer = parsed.get("answer", "")
            if isinstance(raw_answer, list):
                answer = "\n".join(f"- {str(item).strip()}" for item in raw_answer if str(item).strip())
            else:
                answer = str(raw_answer).strip()
            if not answer:
                answer = "The model returned an empty answer."
            status = parsed.get("evidence_status", "supported")
            if status not in {"supported", "insufficient", "contradictory"}:
                status = "supported"
            source_numbers = parsed.get("cited_source_numbers", [])
            if not isinstance(source_numbers, list):
                source_numbers = []
        except json.JSONDecodeError:
            answer = "The model returned an improperly formatted response. Please try again."
            status = "error"
            source_numbers = []
            generation_ms = (perf_counter() - start) * 1000
        except RuntimeError as exc:
            return {
                "answer": f"Answer generation is unavailable: {exc}. Retrieved evidence is still shown below.",
                "citations": [],
                "evidence_status": "error",
                "contradiction": None,
                "latency_ms": {"generation_ms": (perf_counter() - start) * 1000, "total_ms": (perf_counter() - start) * 1000},
            }

        citations = []
        seen = set()
        for number in source_numbers:
            # Guard against bool since isinstance(True, int) is True in Python.
            if isinstance(number, bool) or not isinstance(number, int) or number < 1 or number > len(chunks):
                continue
            chunk = chunks[number - 1]
            citation_key = (chunk["source_filename"], chunk.get("page_number"), chunk["chunk_id"])
            if citation_key in seen:
                continue
            seen.add(citation_key)
            citations.append({
                "source_filename": chunk["source_filename"],
                "page_number": chunk.get("page_number"),
                "chunk_id": chunk["chunk_id"],
            })

        contradiction = None
        if status == "contradictory":
            contradiction, answer, citations = _build_contradiction_payload(chunks, citations)

        return {
            "answer": answer,
            "citations": citations,
            "evidence_status": status,
            "contradiction": contradiction,
            "latency_ms": {"generation_ms": generation_ms, "total_ms": (perf_counter() - start) * 1000},
        }
