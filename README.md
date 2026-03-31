# Product Review Analyser

A Python application that scrapes customer reviews from an e-commerce product page, preprocesses the text, sends each review to an OpenAI-compatible LLM for sentiment analysis, and stores the combined results in CSV and JSON.

---

## Chosen Product URL

```
https://www.trustpilot.com/review/www.bestbuy.com
```

**Why Best Buy on Trustpilot?**  
Best Buy is explicitly listed in the assignment as an example target. Trustpilot is the industry-standard platform where customers leave reviews for e-commerce businesses, making it a perfect fit. Trustpilot embeds all review data as structured JSON inside a `<script id="__NEXT_DATA__">` block — `BeautifulSoup` can extract it reliably without JavaScript rendering, no API key required, and no aggressive anti-bot blocking. Each review includes all required metadata: author name, star rating (1–5), published date, title, and full review text.

---

## Features

| Feature | Detail |
|---|---|
| **Scraping** | Trustpilot (Next.js JSON extraction) and Amazon (HTML + BeautifulSoup) |
| **Preprocessing** | HTML entity decoding, unicode normalisation, whitespace cleanup, token-aware chunking via `tiktoken` |
| **LLM Analysis** | OpenAI-compatible API — sentiment label, score (1–10), key points, one-sentence summary |
| **Error handling** | Exponential back-off for rate limits (429), block detection (403/503), per-review fallback on LLM failure |
| **Storage** | Pandas DataFrame → CSV (UTF-8-BOM) + JSON (with metadata header) |
| **Demo mode** | `--demo` flag runs the full pipeline on built-in sample data (no network calls needed) |
| **Provider-agnostic** | Works with OpenAI, Groq, Together AI, local Ollama, or any OpenAI-compatible endpoint |

---

## Project Structure

```
review_analyzer/
├── main.py            ← CLI entry point & pipeline orchestration
├── scraper.py         ← TrustpilotScraper + AmazonScraper + factory function
├── preprocessor.py    ← Text cleaning, unicode normalisation, tiktoken chunking
├── llm_analyzer.py    ← OpenAI-compatible API wrapper with retry logic
├── storage.py         ← Pandas DataFrame, CSV and JSON export, summary table
├── sample_data.py     ← 10 synthetic Best Buy reviews for demo/testing
├── requirements.txt
├── .env.example       ← Copy to .env and fill in your API key
├── .gitignore
└── output/            ← Generated at runtime; CSV + JSON files written here
```

---

## Quick Start

### 1 — Clone the repository

```bash
git clone <your-repo-url>
cd review_analyzer
```

### 2 — Create and activate a virtual environment

```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python -m venv .venv
source .venv/bin/activate
```

### 3 — Install dependencies

```bash
pip install -r requirements.txt
```

### 4 — Configure your API key

```bash
# Copy the example file
cp .env.example .env

# Open .env and set your key:
#   OPENAI_API_KEY=sk-...
```

### 5 — Run

```bash
# Scrape Best Buy reviews from Trustpilot (50 by default) and analyse
python main.py "https://www.trustpilot.com/review/www.bestbuy.com"

# Limit to 20 reviews
python main.py "https://www.trustpilot.com/review/www.bestbuy.com" --max-reviews 20

# Run on built-in sample data (no scraping, ideal for offline testing)
python main.py --demo --no-llm

# Full demo WITH LLM analysis on sample data
python main.py --demo

# Output only CSV (skip JSON)
python main.py "https://www.trustpilot.com/review/www.bestbuy.com" --output csv

# Use a different model
python main.py "https://www.trustpilot.com/review/www.bestbuy.com" --model gpt-4o-mini

# Scrape any other Trustpilot business page
python main.py "https://www.trustpilot.com/review/www.amazon.com" --max-reviews 30
```

---

## All CLI Options

```
usage: review_analyzer [-h] [--max-reviews N] [--output {csv,json,both}]
                       [--output-dir DIR] [--model MODEL] [--demo] [--no-llm]
                       [-v] [url]

positional arguments:
  url                   Product page URL (Trustpilot or Amazon). Omit with --demo.

options:
  --max-reviews N       Max reviews to scrape (default: 50)
  --output {csv,json,both}
                        Output format (default: both)
  --output-dir DIR      Output directory (default: output/)
  --model MODEL         LLM model name (default: gpt-3.5-turbo or $LLM_MODEL)
  --demo                Use built-in sample data (no network required)
  --no-llm              Skip LLM analysis (scraping + preprocessing only)
  -v, --verbose         Enable DEBUG logging
```

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | Yes (unless `--no-llm`) | Your Anthropic (Claude) API key |
| `LLM_MODEL` | No | Claude model to use (default: `claude-haiku-4-5`) |

### Choosing a Claude model

| Model | Cost (in/out per 1M tokens) | Best for |
|---|---|---|
| `claude-haiku-4-5` | $1 / $5 | Default — cheap, fast, great for batch review analysis |
| `claude-sonnet-4-6` | $3 / $15 | Higher quality summaries |
| `claude-opus-4-6` | $5 / $25 | Best quality, use for demos or small batches |

```bash
# Use a specific model
LLM_MODEL=claude-sonnet-4-6 python main.py "https://www.trustpilot.com/review/www.bestbuy.com"
```

---

## Output Files

Both files are written to the `output/` directory with a timestamp suffix.

### CSV (`reviews_YYYYMMDD_HHMMSS.csv`)

| Column | Description |
|---|---|
| `id` | Row number |
| `product_name` | Business name from Trustpilot |
| `source` | `Trustpilot` or `Amazon` |
| `author` | Reviewer display name |
| `rating` | Star rating (1–5) |
| `rating_label` | `Bad` / `Poor` / `Average` / `Great` / `Excellent` |
| `date` | Review published date (YYYY-MM-DD) |
| `title` | Review headline |
| `text` | Original review body |
| `text_length` | Character count |
| `verified_purchase` | Boolean |
| `helpful_votes` | Helpful vote count |
| `sentiment` | `Positive` / `Negative` / `Mixed` |
| `sentiment_score` | Integer 1–10 |
| `key_points` | Pipe-separated bullet points from LLM |
| `summary` | One-sentence LLM summary |
| `tokens_used` | API tokens consumed for this review |
| `analysis_error` | Error message if LLM failed; empty on success |
| `scraped_at` | UTC timestamp |

### JSON (`reviews_YYYYMMDD_HHMMSS.json`)

```json
{
  "metadata": {
    "total_reviews": 50,
    "exported_at": "2025-11-20T12:00:00Z",
    "source": "Trustpilot",
    "product": "Best Buy"
  },
  "reviews": [ { ... }, ... ]
}
```

---

## Design Choices

### 1. Trustpilot as the primary scraping target

Trustpilot is a widely-used platform for e-commerce business reviews and is explicitly mentioned in the assignment context (Best Buy). Its Next.js architecture embeds a complete `__NEXT_DATA__` JSON block in every page response — including all 20 reviews per page — so no JavaScript rendering is needed. Pagination uses a simple `?page=N` query parameter. This makes for a clean, reliable scraping demo.

### 2. tiktoken for token counting

Rather than guessing at token budgets, `tiktoken` (the same tokeniser used by OpenAI) counts tokens precisely. Reviews that exceed `DEFAULT_MAX_TOKENS` (1 500) are split at sentence boundaries, with a two-sentence overlap between chunks to preserve context at boundary points.

### 3. Structured JSON output from the LLM

The `response_format={"type": "json_object"}` parameter forces the model to return valid JSON. This removes the need for fragile regex extraction from free-form prose and makes downstream parsing deterministic.

### 4. Exponential back-off for rate limits

Both the scraper and the LLM analyser implement exponential back-off with jitter:
- HTTP 429 (rate limit): waits `5 × 2ⁿ + random(0,3)` seconds.
- HTTP 403/503 (blocked): waits `3 × 2ⁿ` seconds.
- LLM `RateLimitError`: waits `delay × 2ⁿ + 10` seconds.

### 5. Per-review fallback

If the LLM fails for one review (e.g. malformed JSON response, temporary outage), that review is stored with `analysis_error` set and processing continues. The pipeline never crashes on a single bad review.

### 6. Provider-agnostic LLM client

Setting `OPENAI_BASE_URL` swaps the endpoint, allowing the same code to target OpenAI, Groq, Together AI, Azure OpenAI, or a local Ollama instance with zero code changes.

---

## Limitations

1. **Amazon anti-bot measures** — Amazon redirects Python `requests` to a sign-in page. The scraper detects this and stops gracefully. Use Trustpilot URLs for a reliable demo.
2. **Trustpilot page cap** — Trustpilot returns 20 reviews per page. Scraping more than ~200 reviews may trigger rate limiting; use `--max-reviews 50` (default) for safe operation.
3. **No JavaScript rendering** — The scraper uses `requests` + `BeautifulSoup` only. Sites that load reviews via client-side JavaScript (e.g. Best Buy's own product pages) require browser automation (Selenium/Playwright), which is outside the allowed tools for this assignment.
4. **API cost** — Each review consumes ~200–350 tokens. 50 reviews ≈ 10 000–17 000 tokens, costing ~$0.01–$0.02 at `gpt-3.5-turbo` pricing.
5. **Rate limits on free API tiers** — Free-tier OpenAI keys have strict RPM/TPM limits. Use `--max-reviews 10` for initial testing.

---

## Dependencies

```
requests          HTTP client for scraping
beautifulsoup4    HTML parsing (including __NEXT_DATA__ JSON extraction)
lxml              Fast HTML parser backend for BeautifulSoup
pandas            DataFrame and CSV export
numpy             Numerical support for pandas
openai            OpenAI-compatible LLM client
tiktoken          Tokeniser for accurate token counting and chunking
python-dotenv     Load .env files
tqdm              Progress bar
```

---

## License

MIT
