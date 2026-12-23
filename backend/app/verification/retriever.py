import asyncio
import html
import logging
import re
from urllib.parse import urlparse

import httpx

from app.config import get_settings
from app.models.schemas import AtomicClaim, EvidenceItem, EvidenceSourceType, NumericMatchStatus

logger = logging.getLogger(__name__)

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "were", "was", "are",
    "have", "has", "had", "into", "over", "under", "about", "total", "reported",
    "stated", "shows", "chart", "table", "page", "indicates", "visual", "reading",
    "management", "following", "driven", "representing", "stood", "reached",
}

_NUMBER_RE = re.compile(
    r"(?P<sign>-?)(?P<currency>[\$€£])?\s*(?P<num>\d+(?:,\d{3})*(?:\.\d+)?)\s*"
    r"(?P<scale>%|percent|billion|million|thousand|bn|mn|b|m|k|bps)?\b",
    re.IGNORECASE,
)

_HIGH_AUTHORITY_DOMAINS = (
    "sec.gov",
    "federalreserve.gov",
    "bls.gov",
    "bea.gov",
    "treasury.gov",
    "imf.org",
    "worldbank.org",
)

_FINANCIAL_PRESS_DOMAINS = (
    "reuters.com",
    "bloomberg.com",
    "wsj.com",
    "ft.com",
    "cnbc.com",
    "finance.yahoo.com",
    "marketwatch.com",
    "morningstar.com",
    "seekingalpha.com",
    "nasdaq.com",
    "nyse.com",
)


def sanitize_http_url(raw_url: str | None) -> str:
    """Allow only well-formed http/https URLs; reject javascript:, data:, or malformed links."""
    if not raw_url:
        return ""
    candidate = raw_url.strip()
    try:
        parsed = urlparse(candidate)
    except ValueError:
        return ""
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return ""
    return candidate


def _extract_domain(url: str) -> str:
    try:
        host = urlparse(url).netloc.lower()
        return host[4:] if host.startswith("www.") else host
    except ValueError:
        return "unknown"


def _strip_html(text: str) -> str:
    no_tags = re.sub(r"<[^>]+>", " ", text or "")
    unescaped = html.unescape(no_tags)
    return re.sub(r"\s+", " ", unescaped).strip()


def _tokenize(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]{2,}", (text or "").lower())
    return {tok for tok in tokens if tok not in _STOPWORDS}


def _authority_score_for_domain(domain: str, source_type: EvidenceSourceType) -> float:
    d = domain.lower()
    if source_type == "sec_edgar" or any(d == h or d.endswith(f".{h}") for h in _HIGH_AUTHORITY_DOMAINS):
        return 0.95
    if d.startswith("investor.") or d.startswith("ir."):
        return 0.90
    if any(d == f or d.endswith(f".{f}") for f in _FINANCIAL_PRESS_DOMAINS):
        return 0.85
    if d.endswith(".gov") or d.endswith(".edu"):
        return 0.84
    if source_type == "wikipedia" or d.endswith("wikipedia.org"):
        return 0.72
    if source_type == "tavily":
        return 0.68
    return 0.60


def _extract_scaled_numbers(text: str) -> list[tuple[float, str]]:
    """Extract normalized (numeric_value, kind) pairs where kind is 'pct' or 'num'."""
    results: list[tuple[float, str]] = []
    for match in _NUMBER_RE.finditer(text or ""):
        raw_num = match.group("num").replace(",", "")
        try:
            val = float(raw_num)
        except ValueError:
            continue
        if match.group("sign") == "-":
            val = -val

        # Skip bare calendar years like 2024/2025 when not paired with currency or scale
        scale = (match.group("scale") or "").lower()
        currency = match.group("currency") or ""
        if not currency and not scale and 1990 <= val <= 2035 and val.is_integer():
            continue

        if scale in ("%", "percent"):
            results.append((val, "pct"))
            continue

        multiplier = 1.0
        if scale in ("b", "bn", "billion"):
            multiplier = 1e9
        elif scale in ("m", "mn", "million"):
            multiplier = 1e6
        elif scale in ("k", "thousand"):
            multiplier = 1e3

        results.append((val * multiplier, "num"))
        # Also retain raw unscaled magnitude for table cells whose unit was in headers ($M)
        if multiplier != 1.0:
            results.append((val, "num"))
    return results


def assess_numeric_match(claim: AtomicClaim, evidence_text: str) -> NumericMatchStatus:
    """Compare numeric values in the claim against an evidence snippet."""
    claim_basis = " ".join(
        part for part in (claim.value or "", claim.unit or "", claim.claim_text) if part
    )
    claim_nums = _extract_scaled_numbers(claim_basis)
    if not claim_nums:
        return "none"

    ev_nums = _extract_scaled_numbers(evidence_text)
    if not ev_nums:
        return "none"

    best_rel_diff: float | None = None
    for c_val, c_kind in claim_nums:
        for e_val, e_kind in ev_nums:
            if c_kind != e_kind:
                continue
            denom = max(abs(c_val), abs(e_val), 1e-9)
            rel_diff = abs(c_val - e_val) / denom
            if best_rel_diff is None or rel_diff < best_rel_diff:
                best_rel_diff = rel_diff

    if best_rel_diff is None:
        return "none"
    if best_rel_diff <= 0.005:
        return "exact"
    if best_rel_diff <= 0.03:
        return "close"
    return "mismatch"


def _compute_relevance_score(claim: AtomicClaim, title: str, snippet: str) -> float:
    claim_tokens = _tokenize(
        " ".join(
            part
            for part in (
                claim.entity or "",
                claim.metric or "",
                claim.period or "",
                claim.claim_text,
            )
            if part
        )
    )
    if not claim_tokens:
        return 0.25

    doc_tokens = _tokenize(f"{title} {snippet}")
    if not doc_tokens:
        return 0.1

    overlap = len(claim_tokens & doc_tokens)
    jaccard_like = overlap / max(1, min(len(claim_tokens), 12))

    # Bonus if entity or period appears verbatim
    combined_lower = f"{title} {snippet}".lower()
    bonus = 0.0
    if claim.entity and claim.entity.lower() in combined_lower:
        bonus += 0.20
    if claim.period and claim.period.lower() in combined_lower:
        bonus += 0.12
    if claim.metric and claim.metric.lower() in combined_lower:
        bonus += 0.10

    return round(max(0.05, min(0.99, jaccard_like * 0.65 + bonus)), 3)


def build_retrieval_query(claim: AtomicClaim) -> str:
    """Build a concise, high-signal search query for external financial verification."""
    parts: list[str] = []
    if claim.entity:
        parts.append(claim.entity)
    if claim.metric:
        parts.append(claim.metric)
    if claim.period:
        parts.append(claim.period)
    if claim.value:
        val_str = claim.value
        if claim.unit and claim.unit.lower() not in val_str.lower():
            val_str = f"{val_str} {claim.unit}"
        parts.append(val_str)

    if len(parts) >= 2:
        query = " ".join(parts)
    else:
        cleaned = re.sub(
            r"^(?:In table on page \d+,\s*|Chart '[^']+' on page \d+ (?:indicates|shows OCR reading:)\s*)",
            "",
            claim.claim_text,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        query = cleaned[:160]

    return query.strip()


async def _fetch_tavily(
    client: httpx.AsyncClient, query: str, api_key: str, max_results: int
) -> list[dict]:
    try:
        resp = await client.post(
            "https://api.tavily.com/search",
            json={
                "api_key": api_key,
                "query": query,
                "search_depth": "basic",
                "max_results": max_results,
                "include_answer": False,
            },
            timeout=10.0,
        )
        resp.raise_for_status()
        payload = resp.json()
        items = []
        for entry in payload.get("results", []) or []:
            url = sanitize_http_url(entry.get("url"))
            if not url:
                continue
            items.append(
                {
                    "source_type": "tavily",
                    "title": _strip_html(str(entry.get("title") or url))[:180],
                    "url": url,
                    "snippet": _strip_html(str(entry.get("content") or ""))[:420],
                    "published_date": entry.get("published_date"),
                }
            )
        return items
    except Exception as exc:
        logger.debug("Tavily search failed for query '%s': %s", query, exc)
        return []


async def _fetch_sec_edgar(
    client: httpx.AsyncClient, query: str, user_agent: str, max_results: int
) -> list[dict]:
    try:
        resp = await client.get(
            "https://efts.sec.gov/LATEST/search-index",
            params={"q": query, "forms": "10-K,10-Q,8-K"},
            headers={"User-Agent": user_agent, "Accept": "application/json"},
            timeout=8.0,
        )
        resp.raise_for_status()
        payload = resp.json()
        hits = ((payload.get("hits") or {}).get("hits") or [])[:max_results]
        items = []
        for hit in hits:
            src = hit.get("_source") or {}
            display_names = src.get("display_names") or []
            company = display_names[0] if display_names else "SEC Filing"
            form = src.get("form") or "Filing"
            file_date = src.get("file_date")
            adsh = str(src.get("adsh") or "").replace("-", "")
            ciks = src.get("ciks") or []
            cik_num = str(ciks[0]).lstrip("0") if ciks else ""
            url = (
                f"https://www.sec.gov/Archives/edgar/data/{cik_num}/{adsh}/"
                if cik_num and adsh
                else "https://www.sec.gov/edgar/search/"
            )
            url = sanitize_http_url(url)
            if not url:
                continue
            snippet_parts = [
                f"{company} filed Form {form}",
                f"on {file_date}" if file_date else "",
                f"(Period ending {src.get('period_ending')})" if src.get("period_ending") else "",
            ]
            items.append(
                {
                    "source_type": "sec_edgar",
                    "title": f"{company} — Form {form}"[:180],
                    "url": url,
                    "snippet": " ".join(p for p in snippet_parts if p).strip(),
                    "published_date": file_date,
                }
            )
        return items
    except Exception as exc:
        logger.debug("SEC EDGAR search failed for query '%s': %s", query, exc)
        return []


async def _fetch_wikipedia(
    client: httpx.AsyncClient, query: str, max_results: int
) -> list[dict]:
    try:
        resp = await client.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": max_results,
                "format": "json",
            },
            headers={"User-Agent": "TruthLensAudit/0.2"},
            timeout=8.0,
        )
        resp.raise_for_status()
        payload = resp.json()
        search_hits = ((payload.get("query") or {}).get("search") or [])[:max_results]
        items = []
        for hit in search_hits:
            title = str(hit.get("title") or "").strip()
            if not title:
                continue
            slug = title.replace(" ", "_")
            url = sanitize_http_url(f"https://en.wikipedia.org/wiki/{slug}")
            if not url:
                continue
            snippet = _strip_html(str(hit.get("snippet") or ""))
            items.append(
                {
                    "source_type": "wikipedia",
                    "title": f"{title} — Wikipedia"[:180],
                    "url": url,
                    "snippet": snippet[:420],
                    "published_date": hit.get("timestamp"),
                }
            )
        return items
    except Exception as exc:
        logger.debug("Wikipedia search failed for query '%s': %s", query, exc)
        return []


async def _fetch_duckduckgo(
    client: httpx.AsyncClient, query: str, max_results: int
) -> list[dict]:
    try:
        resp = await client.get(
            "https://api.duckduckgo.com/",
            params={"q": query, "format": "json", "no_html": 1, "skip_disambig": 1},
            headers={"User-Agent": "TruthLensAudit/0.2"},
            timeout=8.0,
        )
        resp.raise_for_status()
        payload = resp.json()
        items: list[dict] = []

        abstract_text = _strip_html(str(payload.get("AbstractText") or ""))
        abstract_url = sanitize_http_url(payload.get("AbstractURL"))
        heading = _strip_html(str(payload.get("Heading") or query))
        if abstract_text and abstract_url:
            items.append(
                {
                    "source_type": "duckduckgo",
                    "title": heading[:180],
                    "url": abstract_url,
                    "snippet": abstract_text[:420],
                    "published_date": None,
                }
            )

        for topic in (payload.get("RelatedTopics") or [])[:max_results]:
            if not isinstance(topic, dict):
                continue
            text = _strip_html(str(topic.get("Text") or ""))
            url = sanitize_http_url(topic.get("FirstURL"))
            if text and url:
                items.append(
                    {
                        "source_type": "duckduckgo",
                        "title": text[:100],
                        "url": url,
                        "snippet": text[:420],
                        "published_date": None,
                    }
                )
        return items[:max_results]
    except Exception as exc:
        logger.debug("DuckDuckGo search failed for query '%s': %s", query, exc)
        return []


async def retrieve_evidence_for_claim(
    claim: AtomicClaim,
    max_evidence: int | None = None,
    enable_external_retrieval: bool = True,
) -> tuple[str, list[EvidenceItem]]:
    """Query configured external retrieval sources and rank evidence for a single atomic claim."""
    settings = get_settings()
    limit = max_evidence or settings.max_evidence_per_claim
    query = build_retrieval_query(claim)

    if not enable_external_retrieval or not query:
        return query, []

    raw_candidates: list[dict] = []
    timeout = httpx.Timeout(min(12.0, settings.verification_timeout_seconds))

    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        tasks = [
            _fetch_sec_edgar(client, query, settings.sec_user_agent, max_results=3),
            _fetch_wikipedia(client, query, max_results=3),
            _fetch_duckduckgo(client, query, max_results=2),
        ]
        if settings.has_tavily:
            tasks.insert(0, _fetch_tavily(client, query, settings.tavily_api_key, max_results=limit))

        results = await asyncio.gather(*tasks, return_exceptions=True)
        for batch in results:
            if isinstance(batch, list):
                raw_candidates.extend(batch)

    deduped: list[EvidenceItem] = []
    seen_urls: set[str] = set()
    numeric_bonus_map = {"exact": 0.20, "close": 0.12, "mismatch": 0.08, "none": 0.0}

    scored: list[tuple[float, dict, str, float, float, NumericMatchStatus]] = []
    for item in raw_candidates:
        url = sanitize_http_url(item.get("url"))
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)

        title = str(item.get("title") or "").strip()
        snippet = str(item.get("snippet") or "").strip()
        if not title and not snippet:
            continue

        source_type: EvidenceSourceType = item["source_type"]
        domain = _extract_domain(url)
        authority = _authority_score_for_domain(domain, source_type)
        relevance = _compute_relevance_score(claim, title, snippet)
        num_match = assess_numeric_match(claim, f"{title} {snippet}")

        rank_score = 0.55 * relevance + 0.30 * authority + numeric_bonus_map[num_match]
        scored.append((rank_score, item, domain, authority, relevance, num_match))

    scored.sort(key=lambda row: row[0], reverse=True)

    for idx, (_, item, domain, authority, relevance, num_match) in enumerate(scored[:limit], start=1):
        deduped.append(
            EvidenceItem(
                evidence_id=f"ev_{claim.claim_id}_{idx}",
                source_type=item["source_type"],
                title=item["title"],
                url=item["url"],
                domain=domain,
                snippet=item["snippet"],
                published_date=item.get("published_date"),
                authority_score=authority,
                relevance_score=relevance,
                numeric_match=num_match,
            )
        )

    return query, deduped
