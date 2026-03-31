"""
preprocessor.py — Review text cleaning, normalization, and token-aware chunking.

Pipeline (in order):
  1. Fix encoding issues (UTF-8 / latin-1 mojibake)
  2. Decode HTML entities  (&amp; → &, &#39; → ')
  3. Unicode normalization (NFKC – collapses compatibility characters)
  4. Strip invisible / zero-width characters
  5. Collapse excessive whitespace
  6. Chunk to fit within LLM token budget (using tiktoken when available)
"""

import html
import logging
import re
import unicodedata
from typing import List

logger = logging.getLogger(__name__)

# Fall back to character-based estimation when tiktoken is absent
try:
    import tiktoken
    _TIKTOKEN_AVAILABLE = True
except ImportError:
    _TIKTOKEN_AVAILABLE = False
    logger.warning(
        "tiktoken not installed — token counting will use the ~4 chars/token heuristic."
    )

# Default token budget: 1 500 tokens leaves plenty of room for the system
# prompt and the model's response even on gpt-3.5-turbo (4 096-token context).
DEFAULT_MAX_TOKENS = 1_500
_CHUNK_OVERLAP_SENTENCES = 2  # sentences carried over to the next chunk


class TextPreprocessor:
    """
    Cleans review text and splits long reviews into LLM-safe chunks.

    Parameters
    ----------
    model : str
        Model name used by tiktoken to pick the correct tokeniser.
        Falls back to ``cl100k_base`` for unknown model names.
    max_tokens : int
        Maximum tokens allowed per chunk sent to the LLM.
    """

    def __init__(self, model: str = "gpt-3.5-turbo", max_tokens: int = DEFAULT_MAX_TOKENS) -> None:
        self.max_tokens = max_tokens

        if _TIKTOKEN_AVAILABLE:
            try:
                self._encoder = tiktoken.encoding_for_model(model)
                logger.debug("tiktoken encoder loaded for model: %s", model)
            except KeyError:
                self._encoder = tiktoken.get_encoding("cl100k_base")
                logger.debug("Fell back to cl100k_base encoder")
        else:
            self._encoder = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def preprocess(self, text: str) -> str:
        """Clean and normalise a single review string."""
        if not text:
            return ""

        text = self._fix_encoding(text)
        text = html.unescape(text)                          # HTML entities
        text = unicodedata.normalize("NFKC", text)          # Unicode normalise
        text = re.sub(r"[\u200b\u200c\u200d\ufeff\u00ad]", "", text)  # invisible chars
        text = re.sub(r"[^\S\n]+", " ", text)               # collapse spaces/tabs
        text = re.sub(r"\n{3,}", "\n\n", text)              # max 2 consecutive newlines
        return text.strip()

    def count_tokens(self, text: str) -> int:
        """Return token count using tiktoken, or a character-based estimate."""
        if self._encoder:
            return len(self._encoder.encode(text))
        return max(1, len(text) // 4)  # ~4 chars per token heuristic

    def chunk_text(self, text: str) -> List[str]:
        """
        Split *text* into a list of chunks each ≤ ``max_tokens`` tokens.

        Strategy:
        - First try sentence-boundary splitting.
        - For sentences that are themselves over-budget, fall back to word splitting.
        - Carry the last ``_CHUNK_OVERLAP_SENTENCES`` sentences into the next chunk
          to preserve context at boundary points.
        """
        if self.count_tokens(text) <= self.max_tokens:
            return [text]

        sentences = re.split(r"(?<=[.!?])\s+", text)
        chunks: List[str] = []
        current: List[str] = []
        current_tokens = 0

        for sentence in sentences:
            stokens = self.count_tokens(sentence)

            if stokens > self.max_tokens:
                # Single oversized sentence → split by words
                if current:
                    chunks.append(" ".join(current))
                    current = []
                    current_tokens = 0
                chunks.extend(self._chunk_by_words(sentence))
                continue

            if current_tokens + stokens > self.max_tokens:
                chunks.append(" ".join(current))
                # Overlap: keep last N sentences for context continuity
                overlap = current[-_CHUNK_OVERLAP_SENTENCES:]
                current = overlap + [sentence]
                current_tokens = sum(self.count_tokens(s) for s in current)
            else:
                current.append(sentence)
                current_tokens += stokens

        if current:
            chunks.append(" ".join(current))

        logger.debug("Split review into %d chunk(s)", len(chunks))
        return chunks

    def prepare_for_llm(self, text: str) -> List[str]:
        """Full pipeline: preprocess → chunk. Returns list of LLM-ready strings."""
        return self.chunk_text(self.preprocess(text))

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    @staticmethod
    def _fix_encoding(text: str) -> str:
        """Best-effort repair of common encoding corruption (mojibake)."""
        if isinstance(text, bytes):
            return text.decode("utf-8", errors="replace")
        # Attempt to fix text that was decoded as latin-1 but is really UTF-8
        try:
            candidate = text.encode("latin-1", errors="ignore").decode("utf-8", errors="ignore")
            if candidate:
                return candidate
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
        return text

    def _chunk_by_words(self, text: str) -> List[str]:
        """Emergency word-level chunking for an over-budget sentence."""
        words = text.split()
        chunks: List[str] = []
        current: List[str] = []
        current_tokens = 0

        for word in words:
            wtokens = self.count_tokens(word)
            if current_tokens + wtokens > self.max_tokens:
                if current:
                    chunks.append(" ".join(current))
                current = [word]
                current_tokens = wtokens
            else:
                current.append(word)
                current_tokens += wtokens

        if current:
            chunks.append(" ".join(current))
        return chunks
