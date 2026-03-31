"""
main.py — Entry point for the Product Review Analyser.

Usage examples
--------------
# Scrape Portal 2 on Steam (50 reviews) and analyse with OpenAI gpt-3.5-turbo:
    python main.py "https://store.steampowered.com/app/620/Portal_2/"

# Limit to 20 reviews, output only CSV:
    python main.py "https://store.steampowered.com/app/620/Portal_2/" --max-reviews 20 --output csv

# Run in demo mode (no scraping, uses built-in sample data):
    python main.py --demo

# Skip LLM calls (scraping only, useful for testing the scraper):
    python main.py "https://store.steampowered.com/app/620/Portal_2/" --no-llm

# Use a local LLM (e.g. Ollama) instead of OpenAI:
    OPENAI_BASE_URL=http://localhost:11434/v1 LLM_MODEL=llama3 \\
        python main.py "https://store.steampowered.com/app/620/Portal_2/"

Environment variables
---------------------
  OPENAI_API_KEY   Required unless --no-llm is set.
  OPENAI_BASE_URL  Optional — override the API endpoint.
  LLM_MODEL        Optional — default is gpt-3.5-turbo.
"""

import argparse
import logging
import os
import sys
from typing import List, Dict

# Load .env file if present (python-dotenv)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv is optional; env vars can be set manually

from scraper import get_scraper
from preprocessor import TextPreprocessor
from llm_analyzer import LLMAnalyzer
from storage import DataStorage
from sample_data import SAMPLE_REVIEWS

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------

def _configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    datefmt = "%H:%M:%S"
    logging.basicConfig(level=level, format=fmt, datefmt=datefmt)
    # Silence noisy third-party loggers
    for lib in ("urllib3", "httpx", "httpcore", "openai._base_client"):
        logging.getLogger(lib).setLevel(logging.WARNING)


logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Progress helpers (tqdm optional)
# ---------------------------------------------------------------------------

def _progress(iterable, total, desc):
    try:
        from tqdm import tqdm
        return tqdm(iterable, total=total, desc=desc, unit="review", ncols=80)
    except ImportError:
        return iterable


# ---------------------------------------------------------------------------
# CLI argument parsing
# ---------------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="review_analyzer",
        description="Scrape product reviews, analyse sentiment with an LLM, and export results.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument(
        "url",
        nargs="?",
        default=None,
        help="Product page URL (Steam or Amazon). Omit when using --demo.",
    )
    p.add_argument(
        "--max-reviews",
        type=int,
        default=50,
        metavar="N",
        help="Maximum number of reviews to scrape (default: 50).",
    )
    p.add_argument(
        "--output",
        choices=["csv", "json", "both"],
        default="both",
        help="Output format (default: both).",
    )
    p.add_argument(
        "--output-dir",
        default="output",
        metavar="DIR",
        help="Directory to write output files (default: output/).",
    )
    p.add_argument(
        "--model",
        default=None,
        metavar="MODEL",
        help="LLM model name, e.g. gpt-3.5-turbo or gpt-4o (default: from LLM_MODEL env or gpt-3.5-turbo).",
    )
    p.add_argument(
        "--demo",
        action="store_true",
        help="Use built-in sample data instead of scraping (no network required).",
    )
    p.add_argument(
        "--no-llm",
        action="store_true",
        help="Skip LLM analysis (scraping and preprocessing only).",
    )
    p.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable DEBUG logging.",
    )
    return p


# ---------------------------------------------------------------------------
# Core pipeline
# ---------------------------------------------------------------------------

def run(
    url: str,
    max_reviews: int,
    output_format: str,
    output_dir: str,
    model: str,
    demo: bool,
    no_llm: bool,
) -> None:

    # ---- 1. Scrape (or use sample data) -----------------------------------
    if demo:
        logger.info("Demo mode — using built-in sample data (%d reviews)", len(SAMPLE_REVIEWS))
        reviews: List[Dict] = SAMPLE_REVIEWS[:max_reviews]
    else:
        if not url:
            logger.error("URL is required unless --demo is set.")
            sys.exit(1)
        logger.info("Scraping: %s (max %d reviews)", url, max_reviews)
        scraper = get_scraper(url)
        reviews = scraper.scrape(url, max_reviews=max_reviews)

    if not reviews:
        logger.error("No reviews were collected. Exiting.")
        sys.exit(1)

    logger.info("Collected %d reviews.", len(reviews))

    # ---- 2. Preprocessing -------------------------------------------------
    preprocessor = TextPreprocessor(
        model=model or os.getenv("LLM_MODEL", "gpt-3.5-turbo")
    )

    # ---- 3. LLM analysis ---------------------------------------------------
    analyzer: LLMAnalyzer | None = None
    if not no_llm:
        try:
            analyzer = LLMAnalyzer(model=model)
        except (ImportError, ValueError) as exc:
            logger.error("Cannot initialise LLM: %s", exc)
            logger.warning("Continuing without LLM analysis (use --no-llm to suppress this warning).")
            no_llm = True

    # ---- 4. Process each review -------------------------------------------
    storage = DataStorage(output_dir=output_dir)

    print(f"\nProcessing {len(reviews)} review(s) …\n")
    for review in _progress(reviews, total=len(reviews), desc="Analysing"):
        text = review.get("text", "")

        # Preprocess + chunk
        chunks = preprocessor.prepare_for_llm(text)

        # LLM analysis
        if no_llm or analyzer is None:
            analysis: Dict = {
                "sentiment": "N/A",
                "sentiment_score": 0,
                "key_points": [],
                "summary": "",
                "tokens_used": 0,
                "error": "llm_disabled",
            }
        else:
            analysis = analyzer.analyze_chunks(chunks)

        # Store
        record = storage.add_record(review, analysis)

        if not no_llm:
            status = (
                f"[{analysis.get('sentiment', '?'):8s} | {analysis.get('sentiment_score', 0):4.1f}/10]"
            )
            err = f" ⚠ {analysis['error']}" if analysis.get("error") else ""
            logger.debug("Review #%d %s%s", record["id"], status, err)

    # ---- 5. Save output ---------------------------------------------------
    saved: List[str] = []
    if output_format in ("csv", "both"):
        saved.append(storage.save_csv())
    if output_format in ("json", "both"):
        saved.append(storage.save_json())

    # ---- 6. Summary -------------------------------------------------------
    storage.print_summary()

    print("Output files:")
    for path in saved:
        print(f"  {path}")
    print()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    _configure_logging(args.verbose)

    if not args.demo and not args.url:
        parser.print_help()
        print("\nError: provide a URL or use --demo\n")
        sys.exit(1)

    run(
        url=args.url or "",
        max_reviews=args.max_reviews,
        output_format=args.output,
        output_dir=args.output_dir,
        model=args.model,
        demo=args.demo,
        no_llm=args.no_llm,
    )


if __name__ == "__main__":
    main()
