"""
storage.py — Structured storage for scraped reviews and LLM analysis results.

Outputs:
  - Pandas DataFrame (in-memory, for inspection / further analysis)
  - CSV  (UTF-8-BOM, Excel-compatible)
  - JSON (pretty-printed, with metadata header)
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd

logger = logging.getLogger(__name__)

# Canonical column order for CSV / DataFrame
_COLUMNS = [
    "id",
    "product_name",
    "product_url",
    "source",
    "author",
    "rating",
    "rating_label",
    "date",
    "title",
    "text",
    "text_length",
    "verified_purchase",
    "helpful_votes",
    "sentiment",
    "sentiment_score",
    "key_points",
    "summary",
    "tokens_used",
    "analysis_error",
    "scraped_at",
]


class DataStorage:
    """
    Accumulates (review, analysis) pairs and can export them to CSV / JSON.

    Example
    -------
    storage = DataStorage(output_dir="output")
    storage.add_record(review_dict, analysis_dict)
    storage.save_csv()
    storage.save_json()
    storage.print_summary()
    """

    def __init__(self, output_dir: str = "output") -> None:
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._records: List[Dict] = []

    # ------------------------------------------------------------------
    # Adding records
    # ------------------------------------------------------------------

    def add_record(self, review: Dict, analysis: Dict) -> Dict:
        """Merge a review with its LLM analysis and append to the internal list."""
        record: Dict = {
            "id": len(self._records) + 1,
            "product_name": review.get("product_name", ""),
            "product_url": review.get("product_url", ""),
            "source": review.get("source", ""),
            "author": review.get("author", ""),
            "rating": review.get("rating", 0),
            "rating_label": review.get("rating_label", ""),
            "date": review.get("date", ""),
            "title": review.get("title", ""),
            "text": review.get("text", ""),
            "text_length": len(review.get("text", "")),
            "verified_purchase": review.get("verified_purchase", False),
            "helpful_votes": review.get("helpful_votes", 0),
            # LLM analysis
            "sentiment": analysis.get("sentiment", "Unknown"),
            "sentiment_score": analysis.get("sentiment_score", 0),
            "key_points": " | ".join(analysis.get("key_points", [])),
            "summary": analysis.get("summary", ""),
            "tokens_used": analysis.get("tokens_used", 0),
            "analysis_error": analysis.get("error"),
            "scraped_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        }
        self._records.append(record)
        return record

    def __len__(self) -> int:
        return len(self._records)

    # ------------------------------------------------------------------
    # Exports
    # ------------------------------------------------------------------

    def to_dataframe(self) -> pd.DataFrame:
        """Return all records as a pandas DataFrame with canonical column order."""
        if not self._records:
            return pd.DataFrame(columns=_COLUMNS)
        df = pd.DataFrame(self._records)
        cols = [c for c in _COLUMNS if c in df.columns]
        return df[cols]

    def save_csv(self, filename: Optional[str] = None) -> str:
        """Save to CSV. Returns the absolute path of the written file."""
        if not filename:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"reviews_{ts}.csv"
        filepath = self.output_dir / filename
        df = self.to_dataframe()
        df.to_csv(filepath, index=False, encoding="utf-8-sig")
        logger.info("Saved %d reviews → CSV: %s", len(df), filepath)
        return str(filepath.resolve())

    def save_json(self, filename: Optional[str] = None) -> str:
        """Save to JSON with a metadata wrapper. Returns the absolute path."""
        if not filename:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"reviews_{ts}.json"
        filepath = self.output_dir / filename

        product = self._records[0].get("product_name", "") if self._records else ""
        source = self._records[0].get("source", "") if self._records else ""

        output = {
            "metadata": {
                "total_reviews": len(self._records),
                "exported_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
                "source": source,
                "product": product,
            },
            "reviews": self._records,
        }
        with open(filepath, "w", encoding="utf-8") as fh:
            json.dump(output, fh, ensure_ascii=False, indent=2, default=str)

        logger.info("Saved %d reviews → JSON: %s", len(self._records), filepath)
        return str(filepath.resolve())

    # ------------------------------------------------------------------
    # Console summary
    # ------------------------------------------------------------------

    def print_summary(self) -> None:
        """Print a formatted summary table to stdout."""
        if not self._records:
            print("No records to summarise.")
            return

        df = self.to_dataframe()
        total = len(df)
        ok = df["analysis_error"].isna().sum()
        failed = total - ok

        line = "=" * 62
        print(f"\n{line}")
        print("  REVIEW ANALYSIS SUMMARY")
        print(line)
        print(f"  Product       : {df['product_name'].iloc[0]}")
        print(f"  Source        : {df['source'].iloc[0]}")
        print(f"  Total Reviews : {total}")
        print(f"  Analysed      : {ok}")
        print(f"  Failed        : {failed}")

        if ok > 0:
            good = df[df["analysis_error"].isna()]
            avg = good["sentiment_score"].mean()
            counts = good["sentiment"].value_counts()
            print(f"\n  Sentiment Distribution:")
            for label, n in counts.items():
                bar = "█" * int(n / total * 30)
                print(f"    {label:<12} {n:3d} ({n/total*100:5.1f}%)  {bar}")
            print(f"\n  Avg Sentiment Score : {avg:.1f} / 10")
            print(f"  Total Tokens Used   : {df['tokens_used'].sum():,}")

        print(f"{line}\n")
