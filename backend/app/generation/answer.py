"""Evidence-grounded answer assembly and citation validation."""

import json
from time import perf_counter

from .llm import OllamaClient
from .prompts import build_answer_prompt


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

        return {
            "answer": answer,
            "citations": citations,
            "evidence_status": status,
            "latency_ms": {"generation_ms": generation_ms, "total_ms": (perf_counter() - start) * 1000},
        }
