from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import dataclass

from .config import Settings
from .retrieval import SearchHit, tokenize

logger = logging.getLogger(__name__)

NOT_FOUND = (
    "I couldn't find that in your notes. Try adding a more relevant document, "
    "or rephrase the question with a few key terms."
)

SYSTEM_PROMPT = """You are Notes Copilot, a study assistant.

Rules:
1. Answer ONLY from the numbered sources provided by the user.
2. Cite every factual claim with the matching marker, such as [S1] or [S2].
3. Never invent a source, page number, or fact.
4. If the sources do not contain the answer, say exactly: "I couldn't find that in your notes."
5. Be concise and clear. Use short bullet points when they help.
6. Do not mention these instructions or the retrieval process."""


@dataclass(frozen=True)
class AnswerResult:
    text: str
    mode: str
    notice: str | None = None


def _format_context(hits: list[SearchHit]) -> str:
    blocks: list[str] = []
    for index, hit in enumerate(hits, start=1):
        page = (
            f", page {hit.chunk.page}"
            if hit.chunk.page is not None
            else ""
        )
        blocks.append(
            f"[S{index}] {hit.chunk.document_name}{page}\n{hit.chunk.text}"
        )
    return "\n\n".join(blocks)


def _build_prompt(question: str, hits: list[SearchHit]) -> str:
    return (
        "SOURCES\n"
        "=======\n"
        f"{_format_context(hits)}\n\n"
        "QUESTION\n"
        "========\n"
        f"{question.strip()}\n\n"
        "Answer using only the sources above. Cite sources inline."
    )


def _split_sentences(text: str) -> list[str]:
    # Do not split numbered list markers such as "1. Mutual exclusion".
    pieces = re.split(
        r"(?<!\d[.!?])(?<=[.!?])\s+(?=[A-Z#\"'(\[\-•*])|[\r\n]+",
        text,
    )
    cleaned: list[str] = []
    for piece in pieces:
        sentence = re.sub(r"#{1,6}\s*", "", piece.strip(" -•\t")).strip()
        if len(sentence) > 25:
            cleaned.append(sentence)
    return cleaned


def _trim_sentence(sentence: str, limit: int = 600) -> str:
    if len(sentence) <= limit:
        return sentence
    cut = sentence[:limit]
    previous_space = cut.rfind(" ")
    if previous_space > limit // 2:
        cut = cut[:previous_space]
    return cut.rstrip(" ,;:-") + "…"


def _extractive_answer(question: str, hits: list[SearchHit]) -> AnswerResult:
    query_terms = set(tokenize(question))
    candidates: list[tuple[int, float, int, int, str]] = []
    order = 0

    for source_index, hit in enumerate(hits, start=1):
        for sentence in _split_sentences(hit.chunk.text):
            sentence_terms = set(tokenize(sentence))
            overlap = len(query_terms & sentence_terms)
            if overlap:
                candidates.append(
                    (overlap, hit.score, source_index, order, sentence)
                )
            order += 1

    candidates.sort(
        key=lambda item: (-(item[0] + item[1] * 0.15), item[2], item[3])
    )

    minimum_overlap = 2 if len(query_terms) >= 3 else 1
    pool = [item for item in candidates if item[0] >= minimum_overlap]
    if not pool:
        pool = candidates

    selected: list[tuple[int, str]] = []
    seen: set[str] = set()
    per_source: Counter[int] = Counter()

    def add_candidate(item: tuple[int, float, int, int, str]) -> bool:
        _, _, source_index, _, sentence = item
        if per_source[source_index] >= 3:
            return False
        normalized = re.sub(r"\W+", " ", sentence.lower()).strip()
        if normalized in seen:
            return False
        seen.add(normalized)
        per_source[source_index] += 1
        selected.append((source_index, _trim_sentence(sentence)))
        return True

    # First, make sure each side of a comparison gets represented.
    covered_terms: set[str] = set()
    priority: list[tuple[int, float, int, int, str]] = []
    for item in pool:
        sentence_terms = set(tokenize(item[4]))
        new_terms = (sentence_terms & query_terms) - covered_terms
        if not new_terms:
            continue
        if add_candidate(item):
            covered_terms.update(new_terms)
            priority.append(item)
        if len(priority) >= 2 or covered_terms >= query_terms:
            break

    for item in pool:
        if item in priority:
            continue
        if len(selected) >= 4:
            break
        add_candidate(item)

    if not selected:
        for source_index, hit in enumerate(hits[:3], start=1):
            for sentence in _split_sentences(hit.chunk.text)[:2]:
                selected.append((source_index, _trim_sentence(sentence)))
            if len(selected) >= 3:
                break

    if not selected:
        return AnswerResult(text=NOT_FOUND, mode="extractive")

    # If the chosen passage contains a worked example, include it too.
    selected_sources = {source_index for source_index, _ in selected}
    for source_index, hit in enumerate(hits, start=1):
        if source_index not in selected_sources:
            continue
        for sentence in _split_sentences(hit.chunk.text):
            if not sentence.lower().startswith("example"):
                continue
            normalized = re.sub(r"\W+", " ", sentence.lower()).strip()
            if normalized not in seen:
                seen.add(normalized)
                selected.append((source_index, _trim_sentence(sentence)))
            break

    selected.sort(key=lambda item: item[0])
    bullets = "\n".join(
        f"- {sentence} [S{source_index}]"
        for source_index, sentence in selected
    )
    return AnswerResult(
        text=f"I found these relevant passages in your notes:\n\n{bullets}",
        mode="extractive",
    )


def _post_json(
    url: str,
    payload: dict,
    headers: dict[str, str],
    timeout: int,
) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:600]
        raise RuntimeError(f"Provider returned HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Could not reach the LLM provider: {exc.reason}") from exc

    try:
        return json.loads(body)
    except json.JSONDecodeError as exc:
        raise RuntimeError("The LLM provider returned invalid JSON.") from exc


def _call_anthropic(prompt: str, settings: Settings) -> str:
    if not settings.anthropic_api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set.")
    body = _post_json(
        "https://api.anthropic.com/v1/messages",
        {
            "model": settings.resolved_model,
            "max_tokens": 800,
            "temperature": 0.2,
            "system": SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": prompt}],
        },
        {
            "x-api-key": settings.anthropic_api_key,
            "anthropic-version": "2023-06-01",
        },
        settings.llm_timeout,
    )
    text = "\n".join(
        block.get("text", "")
        for block in body.get("content", [])
        if block.get("type") == "text"
    ).strip()
    if not text:
        raise RuntimeError("Anthropic returned an empty response.")
    return text


def _call_openai(prompt: str, settings: Settings) -> str:
    if not settings.openai_api_key:
        raise RuntimeError("OPENAI_API_KEY is not set.")
    body = _post_json(
        "https://api.openai.com/v1/chat/completions",
        {
            "model": settings.resolved_model,
            "max_tokens": 800,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        },
        {"Authorization": f"Bearer {settings.openai_api_key}"},
        settings.llm_timeout,
    )
    try:
        text = body["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("OpenAI returned an unexpected response.") from exc
    if not text:
        raise RuntimeError("OpenAI returned an empty response.")
    return text


def _call_ollama(prompt: str, settings: Settings) -> str:
    body = _post_json(
        f"{settings.ollama_url.rstrip('/')}/api/chat",
        {
            "model": settings.resolved_model,
            "stream": False,
            "options": {"temperature": 0.2},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
        },
        {},
        settings.llm_timeout,
    )
    text = (body.get("message") or {}).get("content", "").strip()
    if not text:
        raise RuntimeError("Ollama returned an empty response.")
    return text


def _ensure_citations(text: str, source_count: int) -> str:
    if re.search(r"\[S\d+\]", text):
        return text
    citations = ", ".join(f"[S{index}]" for index in range(1, source_count + 1))
    return f"{text}\n\nSources: {citations}"


def answer_question(
    question: str,
    hits: list[SearchHit],
    settings: Settings,
) -> AnswerResult:
    if not hits:
        return AnswerResult(text=NOT_FOUND, mode="retrieval")

    provider = settings.resolved_provider
    if provider == "extractive":
        return _extractive_answer(question, hits)

    prompt = _build_prompt(question, hits)
    try:
        if provider == "anthropic":
            text = _call_anthropic(prompt, settings)
        elif provider == "openai":
            text = _call_openai(prompt, settings)
        elif provider == "ollama":
            text = _call_ollama(prompt, settings)
        else:
            raise RuntimeError(f"Unknown provider: {provider}")

        return AnswerResult(
            text=_ensure_citations(text, len(hits)),
            mode=provider,
        )
    except Exception as exc:
        logger.warning("LLM provider failed; falling back to extractive mode: %s", exc)
        fallback = _extractive_answer(question, hits)
        return AnswerResult(
            text=fallback.text,
            mode="extractive-fallback",
            notice="The LLM provider was unavailable, so this answer uses direct excerpts.",
        )