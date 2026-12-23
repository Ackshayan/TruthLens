import asyncio
import json
import logging
import re
import time

import httpx
from pydantic import BaseModel, Field

from app.config import get_settings
from app.models.schemas import AtomicClaim, EvidenceItem, VerificationLabel, VerifierVote

logger = logging.getLogger(__name__)


class _VerifierOutput(BaseModel):
    verdict: VerificationLabel
    confidence: float = Field(ge=0.0, le=1.0)
    rationale: str = Field(default="")
    cited_evidence_ids: list[str] = Field(default_factory=list)


def _clamp(value: float, low: float = 0.05, high: float = 0.99) -> float:
    return round(max(low, min(high, value)), 3)


def _build_verification_prompt(claim: AtomicClaim, evidence: list[EvidenceItem]) -> str:
    evidence_lines: list[str] = []
    if evidence:
        for ev in evidence:
            date_str = f" | date={ev.published_date}" if ev.published_date else ""
            evidence_lines.append(
                f"[{ev.evidence_id}] ({ev.source_type} · {ev.domain}{date_str})\n"
                f"Title: {ev.title}\n"
                f"Snippet: {ev.snippet}"
            )
    else:
        evidence_lines.append("(No external evidence snippets were retrieved for this claim.)")

    structured_meta = (
        f"modality={claim.modality}, page={claim.page_number}, "
        f"entity={claim.entity or 'N/A'}, metric={claim.metric or 'N/A'}, "
        f"value={claim.value or 'N/A'}, unit={claim.unit or 'N/A'}, "
        f"period={claim.period or 'N/A'}, extraction_confidence={claim.extraction_confidence:.2f}"
    )

    return (
        "You are an independent financial fact-checking auditor serving on a 3-LLM verification panel.\n"
        "Evaluate the ATOMIC CLAIM below strictly against the RETRIEVED EVIDENCE.\n\n"
        "Decision Rules:\n"
        "- Choose 'supported' ONLY if the retrieved evidence explicitly corroborates the claim's entity, metric, period, and figure.\n"
        "- Choose 'contradicted' ONLY if the retrieved evidence explicitly conflicts with the claim's value, direction, or factual assertion.\n"
        "- Choose 'unverifiable' if no relevant evidence was retrieved or the evidence is insufficient/ambiguous.\n"
        "- Never fabricate citations; cite only evidence IDs present in brackets below.\n"
        "- Provide a calibrated confidence score between 0.0 and 1.0 and a concise 1-2 sentence rationale.\n\n"
        "Return valid JSON matching this exact schema:\n"
        '{"verdict": "supported" | "contradicted" | "unverifiable", '
        '"confidence": 0.0-1.0, '
        '"rationale": "concise explanation", '
        '"cited_evidence_ids": ["ev_..."]}\n\n'
        f"ATOMIC CLAIM ({claim.claim_id}):\n"
        f"{claim.claim_text}\n"
        f"Metadata: {structured_meta}\n\n"
        "RETRIEVED EVIDENCE:\n"
        + "\n\n".join(evidence_lines)
    )


def _extract_json_object(raw_text: str) -> dict:
    cleaned = (raw_text or "").strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            raise
        return json.loads(match.group(0))


def _normalize_output(
    raw_payload: dict, valid_evidence_ids: set[str]
) -> _VerifierOutput:
    verdict_raw = str(raw_payload.get("verdict") or "unverifiable").strip().lower()
    if verdict_raw not in ("supported", "contradicted", "unverifiable"):
        verdict_raw = "unverifiable"

    try:
        conf_val = float(raw_payload.get("confidence", 0.5))
    except (TypeError, ValueError):
        conf_val = 0.5
    conf_val = _clamp(conf_val, 0.05, 0.99)

    rationale = str(raw_payload.get("rationale") or "").strip()[:400]
    raw_cited = raw_payload.get("cited_evidence_ids") or []
    cited = [
        str(cid).strip()
        for cid in raw_cited
        if isinstance(cid, str) and str(cid).strip() in valid_evidence_ids
    ]

    return _VerifierOutput(
        verdict=verdict_raw,  # type: ignore[arg-type]
        confidence=conf_val,
        rationale=rationale,
        cited_evidence_ids=cited,
    )


def _call_gemini_sync(prompt: str, api_key: str, model: str) -> dict:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=_VerifierOutput,
            temperature=0.0,
        ),
    )
    return _extract_json_object(response.text or "{}")


async def _verify_with_gemini(
    claim: AtomicClaim, evidence: list[EvidenceItem], valid_ids: set[str]
) -> VerifierVote:
    settings = get_settings()
    if not settings.has_gemini:
        return VerifierVote(
            provider="gemini",
            model=settings.gemini_model,
            status="unconfigured",
            error_message="GEMINI_API_KEY is not configured.",
        )

    prompt = _build_verification_prompt(claim, evidence)
    started = time.perf_counter()
    try:
        raw_payload = await asyncio.wait_for(
            asyncio.to_thread(
                _call_gemini_sync,
                prompt,
                settings.gemini_api_key,
                settings.gemini_model,
            ),
            timeout=settings.verification_timeout_seconds,
        )
        parsed = _normalize_output(raw_payload, valid_ids)
        latency_ms = int((time.perf_counter() - started) * 1000)
        return VerifierVote(
            provider="gemini",
            model=settings.gemini_model,
            status="completed",
            verdict=parsed.verdict,
            confidence=parsed.confidence,
            rationale=parsed.rationale,
            cited_evidence_ids=parsed.cited_evidence_ids,
            latency_ms=latency_ms,
        )
    except Exception as exc:
        logger.warning("Gemini verifier failed on %s: %s", claim.claim_id, type(exc).__name__)
        return VerifierVote(
            provider="gemini",
            model=settings.gemini_model,
            status="error",
            latency_ms=int((time.perf_counter() - started) * 1000),
            error_message=f"Gemini verification error: {type(exc).__name__}",
        )


async def _verify_openai_compatible(
    provider: str,
    endpoint_url: str,
    api_key: str,
    model: str,
    claim: AtomicClaim,
    evidence: list[EvidenceItem],
    valid_ids: set[str],
    timeout_seconds: float,
) -> VerifierVote:
    if not api_key.strip():
        env_var = "OPENAI_API_KEY" if provider == "openai" else "DEEPSEEK_API_KEY"
        return VerifierVote(
            provider=provider,  # type: ignore[arg-type]
            model=model,
            status="unconfigured",
            error_message=f"{env_var} is not configured.",
        )

    prompt = _build_verification_prompt(claim, evidence)
    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(timeout_seconds)) as client:
            resp = await client.post(
                endpoint_url,
                headers={
                    "Authorization": f"Bearer {api_key.strip()}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "temperature": 0.0,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are a strict financial audit verifier. Respond only with valid JSON.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                },
            )
            resp.raise_for_status()
            body = resp.json()
            content = body["choices"][0]["message"]["content"]
            raw_payload = _extract_json_object(content)
            parsed = _normalize_output(raw_payload, valid_ids)
            latency_ms = int((time.perf_counter() - started) * 1000)
            return VerifierVote(
                provider=provider,  # type: ignore[arg-type]
                model=model,
                status="completed",
                verdict=parsed.verdict,
                confidence=parsed.confidence,
                rationale=parsed.rationale,
                cited_evidence_ids=parsed.cited_evidence_ids,
                latency_ms=latency_ms,
            )
    except httpx.HTTPStatusError as exc:
        status_code = exc.response.status_code if exc.response is not None else "HTTP"
        logger.warning("%s verifier HTTP error (%s) on %s", provider, status_code, claim.claim_id)
        return VerifierVote(
            provider=provider,  # type: ignore[arg-type]
            model=model,
            status="error",
            latency_ms=int((time.perf_counter() - started) * 1000),
            error_message=f"{provider.title()} API returned HTTP {status_code}.",
        )
    except Exception as exc:
        logger.warning("%s verifier failed on %s: %s", provider, claim.claim_id, type(exc).__name__)
        return VerifierVote(
            provider=provider,  # type: ignore[arg-type]
            model=model,
            status="error",
            latency_ms=int((time.perf_counter() - started) * 1000),
            error_message=f"{provider.title()} verification error: {type(exc).__name__}",
        )


async def run_verifier_panel(
    claim: AtomicClaim, evidence: list[EvidenceItem]
) -> list[VerifierVote]:
    """Run all 3 verifier seats (Gemini, OpenAI, DeepSeek) concurrently."""
    settings = get_settings()
    valid_ids = {ev.evidence_id for ev in evidence}

    votes = await asyncio.gather(
        _verify_with_gemini(claim, evidence, valid_ids),
        _verify_openai_compatible(
            provider="openai",
            endpoint_url="https://api.openai.com/v1/chat/completions",
            api_key=settings.openai_api_key,
            model=settings.openai_model,
            claim=claim,
            evidence=evidence,
            valid_ids=valid_ids,
            timeout_seconds=settings.verification_timeout_seconds,
        ),
        _verify_openai_compatible(
            provider="deepseek",
            endpoint_url="https://api.deepseek.com/chat/completions",
            api_key=settings.deepseek_api_key,
            model=settings.deepseek_model,
            claim=claim,
            evidence=evidence,
            valid_ids=valid_ids,
            timeout_seconds=settings.verification_timeout_seconds,
        ),
    )
    return list(votes)
