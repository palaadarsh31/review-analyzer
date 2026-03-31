"""
llm_analyzer.py — LLM-powered sentiment analysis using the Anthropic (Claude) API.

Configuration (environment variables):
  ANTHROPIC_API_KEY  — Required. Your Anthropic API key.
  LLM_MODEL          — Optional. Claude model to use (default: claude-haiku-4-5).

Supported Claude models (cheapest → most capable):
  claude-haiku-4-5    $1 / $5 per 1M tokens  ← default (best for batch review analysis)
  claude-sonnet-4-6   $3 / $15 per 1M tokens
  claude-opus-4-6     $5 / $25 per 1M tokens
"""

import json
import logging
import os
import time
from typing import Dict, List, Optional

import anthropic

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """\
You are a product review analyst. Analyse the customer review provided by the user and respond
with a JSON object that has EXACTLY these four keys:

  "sentiment"       — one of "Positive", "Negative", or "Mixed"
  "sentiment_score" — integer 1–10 (1 = extremely negative, 10 = extremely positive)
  "key_points"      — JSON array of 2–4 concise strings, each capturing a key aspect mentioned
  "summary"         — one sentence summarising the review

Respond ONLY with the JSON object. No markdown fences, no extra text."""

_USER_TEMPLATE = """\
Analyse this product review:

---
{review_text}
---"""

# ---------------------------------------------------------------------------
# Fallback result skeleton
# ---------------------------------------------------------------------------

def _fallback(reason: str, detail: str = "") -> Dict:
    msg = f"{reason}: {detail}".strip(": ")
    logger.warning("LLM analysis failed — %s", msg)
    return {
        "sentiment": "Unknown",
        "sentiment_score": 0,
        "key_points": [],
        "summary": "",
        "tokens_used": 0,
        "error": msg,
    }


# ---------------------------------------------------------------------------
# Main analyser class
# ---------------------------------------------------------------------------

class LLMAnalyzer:
    """
    Wraps the Anthropic Claude API to analyse review text.

    Features
    --------
    - Uses `claude-haiku-4-5` by default — cheapest model, ideal for batch review analysis.
    - Automatic retry with exponential back-off for rate-limit & transient errors.
    - Multi-chunk aggregation for long reviews split by TextPreprocessor.
    - Structured JSON output enforced via system prompt.
    """

    def __init__(
        self,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        max_retries: int = 3,
        retry_delay: float = 2.0,
    ) -> None:
        # Default to haiku for cost-efficiency in batch review analysis
        self.model = model or os.getenv("LLM_MODEL", "claude-haiku-4-5")
        self.max_retries = max_retries
        self.retry_delay = retry_delay

        resolved_key = api_key or os.getenv("ANTHROPIC_API_KEY", "")
        if not resolved_key:
            raise ValueError(
                "No Anthropic API key found.\n"
                "Set the ANTHROPIC_API_KEY environment variable or pass api_key= to LLMAnalyzer()."
            )

        self._client = anthropic.Anthropic(api_key=resolved_key)
        logger.info("LLMAnalyzer ready — model=%s", self.model)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def analyze(self, review_text: str) -> Dict:
        """
        Analyse a single (preprocessed) review string.

        Returns a dict with keys: sentiment, sentiment_score, key_points, summary,
        tokens_used, error.  ``error`` is ``None`` on success.
        """
        if not review_text.strip():
            return _fallback("empty_review")

        # Cap at 4 000 chars as a safety net
        text_safe = review_text[:4_000]

        for attempt in range(self.max_retries):
            try:
                response = self._client.messages.create(
                    model=self.model,
                    max_tokens=350,
                    system=_SYSTEM_PROMPT,
                    messages=[
                        {
                            "role": "user",
                            "content": _USER_TEMPLATE.format(review_text=text_safe),
                        }
                    ],
                )

                # Extract text content
                raw = next(
                    (block.text for block in response.content if block.type == "text"),
                    "",
                )

                # Strip potential markdown fences just in case
                raw = raw.strip()
                if raw.startswith("```"):
                    raw = "\n".join(raw.split("\n")[1:])
                if raw.endswith("```"):
                    raw = "\n".join(raw.split("\n")[:-1])

                result = json.loads(raw.strip())

                return {
                    "sentiment": str(result.get("sentiment", "Unknown")),
                    "sentiment_score": max(1, min(10, int(result.get("sentiment_score", 5)))),
                    "key_points": list(result.get("key_points", [])),
                    "summary": str(result.get("summary", "")),
                    "tokens_used": (
                        response.usage.input_tokens + response.usage.output_tokens
                        if response.usage
                        else 0
                    ),
                    "error": None,
                }

            except anthropic.RateLimitError as exc:
                wait = self.retry_delay * (2 ** attempt) + 10.0
                logger.warning(
                    "Rate limit hit (attempt %d/%d). Waiting %.1fs.",
                    attempt + 1, self.max_retries, wait,
                )
                if attempt < self.max_retries - 1:
                    time.sleep(wait)
                else:
                    return _fallback("rate_limit", str(exc))

            except anthropic.APIStatusError as exc:
                if exc.status_code >= 500:
                    wait = self.retry_delay * (2 ** attempt)
                    logger.warning(
                        "Server error %d (attempt %d/%d). Waiting %.1fs.",
                        exc.status_code, attempt + 1, self.max_retries, wait,
                    )
                    if attempt < self.max_retries - 1:
                        time.sleep(wait)
                        continue
                return _fallback(f"api_error_{exc.status_code}", str(exc))

            except anthropic.APIConnectionError as exc:
                wait = self.retry_delay * (2 ** attempt)
                logger.warning(
                    "Connection error (attempt %d/%d). Waiting %.1fs: %s",
                    attempt + 1, self.max_retries, wait, exc,
                )
                if attempt < self.max_retries - 1:
                    time.sleep(wait)
                else:
                    return _fallback("connection_error", str(exc))

            except json.JSONDecodeError as exc:
                # LLM returned non-JSON — don't retry
                return _fallback("json_parse_error", str(exc))

            except Exception as exc:  # noqa: BLE001
                logger.error("Unexpected LLM error: %s", exc, exc_info=True)
                return _fallback("unexpected_error", str(exc))

        return _fallback("max_retries_exceeded")

    def analyze_chunks(self, chunks: List[str]) -> Dict:
        """
        Analyse a list of text chunks (from one long review) and merge the results.

        Aggregation strategy:
        - Sentiment: majority vote across chunks.
        - Score: arithmetic mean, rounded to 1 decimal.
        - Key points: union of all chunk key points (deduplicated, capped at 4).
        - Summary: taken from the first successfully analysed chunk.
        """
        if len(chunks) == 1:
            return self.analyze(chunks[0])

        logger.info("Analysing review across %d chunk(s)", len(chunks))
        results = [self.analyze(chunk) for chunk in chunks]

        valid = [r for r in results if r.get("error") is None]
        if not valid:
            return _fallback("all_chunks_failed")

        avg_score = sum(r["sentiment_score"] for r in valid) / len(valid)
        sentiments = [r["sentiment"] for r in valid]
        majority = max(set(sentiments), key=sentiments.count)

        all_points: List[str] = []
        for r in valid:
            all_points.extend(r.get("key_points", []))
        # Deduplicate while preserving insertion order
        seen: set = set()
        unique_points = [p for p in all_points if not (p in seen or seen.add(p))]  # type: ignore[func-returns-value]

        return {
            "sentiment": majority,
            "sentiment_score": round(avg_score, 1),
            "key_points": unique_points[:4],
            "summary": valid[0].get("summary", ""),
            "tokens_used": sum(r.get("tokens_used", 0) for r in valid),
            "error": None,
        }
