"""
scraper.py — Multi-site product review scraper.

Supports:
  - Trustpilot  (trustpilot.com)  — primary; parses Next.js __NEXT_DATA__ JSON
  - Amazon      (amazon.com)      — secondary; HTML parsing with BeautifulSoup

Usage:
    from scraper import get_scraper
    scraper = get_scraper("https://www.trustpilot.com/review/www.bestbuy.com")
    reviews = scraper.scrape(url, max_reviews=50)
"""

import json
import logging
import random
import re
import time
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Rotating User-Agent pool
# ---------------------------------------------------------------------------

USER_AGENTS: List[str] = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36 Edg/119.0.0.0",
]


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------

class ScrapingError(Exception):
    """Raised when scraping fails after all retries."""


class BlockedError(ScrapingError):
    """Raised when the target site actively blocks the request (CAPTCHA / 403)."""


# ---------------------------------------------------------------------------
# Base scraper
# ---------------------------------------------------------------------------

class BaseScraper:
    """
    Provides a persistent session with rotating User-Agent headers, polite
    delays, and exponential back-off retry logic.
    """

    # Full browser-like headers to minimise bot detection
    _BASE_HEADERS: Dict[str, str] = {
        "Accept": (
            "text/html,application/xhtml+xml,application/xml;q=0.9,"
            "image/webp,*/*;q=0.8"
        ),
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "DNT": "1",
        "Upgrade-Insecure-Requests": "1",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
    }

    def __init__(self, delay_range: Tuple[float, float] = (1.5, 3.5)) -> None:
        self.delay_range = delay_range
        self.session = requests.Session()
        self._rotate_headers()

    def _rotate_headers(self) -> None:
        self.session.headers.clear()
        self.session.headers.update(
            {"User-Agent": random.choice(USER_AGENTS), **self._BASE_HEADERS}
        )

    def _delay(self) -> None:
        secs = random.uniform(*self.delay_range)
        logger.debug("Sleeping %.2fs", secs)
        time.sleep(secs)

    def _get(
        self,
        url: str,
        params: Optional[Dict] = None,
        max_retries: int = 3,
    ) -> requests.Response:
        """GET with retry + exponential back-off on 429 / 503 / network errors."""
        last_exc: Optional[Exception] = None
        for attempt in range(max_retries):
            try:
                self._delay()
                self._rotate_headers()
                resp = self.session.get(url, params=params, timeout=30)

                if resp.status_code == 429:
                    wait = (2 ** attempt) * 5 + random.uniform(0, 3)
                    logger.warning(
                        "Rate limited (429) — waiting %.1fs (attempt %d/%d)",
                        wait, attempt + 1, max_retries,
                    )
                    time.sleep(wait)
                    continue

                if resp.status_code in (403, 503):
                    wait = (2 ** attempt) * 3
                    logger.warning(
                        "Blocked HTTP %d — waiting %.1fs (attempt %d/%d)",
                        resp.status_code, wait, attempt + 1, max_retries,
                    )
                    time.sleep(wait)
                    continue

                resp.raise_for_status()
                return resp

            except requests.exceptions.ConnectionError as exc:
                logger.warning("Connection error (attempt %d/%d): %s", attempt + 1, max_retries, exc)
                last_exc = exc
                time.sleep(2 ** attempt)
            except requests.exceptions.Timeout:
                logger.warning("Timeout (attempt %d/%d)", attempt + 1, max_retries)
                last_exc = requests.exceptions.Timeout()
                time.sleep(2)
            except requests.exceptions.HTTPError:
                raise  # Non-retryable

        raise ScrapingError(f"Failed after {max_retries} attempts: {url}") from last_exc

    def scrape(self, url: str, max_reviews: int = 50) -> List[Dict]:
        raise NotImplementedError("Subclasses must implement scrape()")


# ---------------------------------------------------------------------------
# Trustpilot scraper  ← primary
# ---------------------------------------------------------------------------

class TrustpilotScraper(BaseScraper):
    """
    Scrapes business reviews from Trustpilot.

    Trustpilot embeds all review data in a <script id="__NEXT_DATA__"> JSON
    block, making parsing reliable and fast — no JavaScript rendering needed.

    Supported URL patterns:
      https://www.trustpilot.com/review/{domain}
      e.g. https://www.trustpilot.com/review/www.bestbuy.com

    Each page returns 20 reviews; pagination uses ?page=N.
    """

    BASE = "https://www.trustpilot.com"

    def __init__(self) -> None:
        super().__init__(delay_range=(1.0, 2.5))

    # ------------------------------------------------------------------

    def _extract_domain(self, url: str) -> str:
        """Return the review slug from a Trustpilot URL, e.g. 'www.bestbuy.com'."""
        m = re.search(r"trustpilot\.com/review/([^/?#]+)", url)
        if m:
            return m.group(1)
        # Fallback: treat the whole URL as the slug
        return urlparse(url).path.lstrip("/review/")

    def _parse_next_data(self, html: str) -> Optional[Dict]:
        """Extract and parse the __NEXT_DATA__ JSON block from a Trustpilot page."""
        soup = BeautifulSoup(html, "html.parser")
        script = soup.find("script", id="__NEXT_DATA__")
        if not script or not script.string:
            return None
        try:
            return json.loads(script.string)
        except json.JSONDecodeError as exc:
            logger.warning("Failed to parse __NEXT_DATA__: %s", exc)
            return None

    @staticmethod
    def _iso_to_date(iso: Optional[str]) -> str:
        if iso:
            return iso[:10]  # 'YYYY-MM-DD'
        return ""

    def scrape(self, url: str, max_reviews: int = 50) -> List[Dict]:
        domain = self._extract_domain(url)
        base_url = f"{self.BASE}/review/{domain}"
        logger.info("Scraping Trustpilot reviews for: %s", domain)

        reviews: List[Dict] = []
        page = 1

        while len(reviews) < max_reviews:
            page_url = base_url if page == 1 else f"{base_url}?page={page}"
            logger.info("Fetching page %d…", page)

            try:
                resp = self._get(page_url)
            except ScrapingError as exc:
                logger.error("Scraping error on page %d: %s", page, exc)
                break

            data = self._parse_next_data(resp.text)
            if data is None:
                logger.warning("No __NEXT_DATA__ found on page %d", page)
                break

            props = data.get("props", {}).get("pageProps", {})

            # Extract business metadata (only once, from page 1)
            if page == 1:
                bu = props.get("businessUnit", {})
                product_name = bu.get("displayName", domain)
                nr = bu.get("numberOfReviews", 0)
                total_reviews = nr.get("total", nr) if isinstance(nr, dict) else nr
                logger.info(
                    "Business: %s — total reviews: %s",
                    product_name,
                    total_reviews,
                )
            else:
                product_name = domain  # already logged

            batch = props.get("reviews", [])
            if not batch:
                logger.info("No reviews on page %d — stopping", page)
                break

            for r in batch:
                text = (r.get("text") or "").strip()
                if not text:
                    continue
                consumer = r.get("consumer") or {}
                dates = r.get("dates") or {}
                reviews.append(
                    {
                        "product_name": product_name,
                        "product_url": url,
                        "source": "Trustpilot",
                        "author": consumer.get("displayName", "Anonymous"),
                        "rating": float(r.get("rating", 0)),
                        "rating_label": _star_label(r.get("rating", 0)),
                        "date": self._iso_to_date(dates.get("publishedDate")),
                        "title": (r.get("title") or "").strip(),
                        "text": text,
                        "verified_purchase": consumer.get("isVerified", False),
                        "helpful_votes": r.get("likes", 0),
                        "total_votes": 0,
                        "playtime_at_review_hours": 0,
                    }
                )

            logger.info("Page %d: %d reviews collected (%d total)", page, len(batch), len(reviews))

            if len(reviews) >= max_reviews:
                break

            page += 1

        logger.info("Total reviews scraped: %d", len(reviews))
        return reviews[:max_reviews]


def _star_label(rating: int) -> str:
    labels = {1: "Bad", 2: "Poor", 3: "Average", 4: "Great", 5: "Excellent"}
    return labels.get(int(rating), "")


# ---------------------------------------------------------------------------
# Amazon scraper  ← secondary
# ---------------------------------------------------------------------------

class AmazonScraper(BaseScraper):
    """
    Scrapes product reviews from Amazon via HTML parsing.

    Note: Amazon uses sophisticated anti-bot measures and may redirect to
    sign-in or return CAPTCHAs. The scraper implements realistic headers and
    delays, but a VPN or residential proxy may be required for reliable access.
    Use --demo or Trustpilot URLs for guaranteed working demos.
    """

    BASE_URL = "https://www.amazon.com"

    _ASIN_PATTERNS = [
        r"/dp/([A-Z0-9]{10})",
        r"/product/([A-Z0-9]{10})",
        r"/gp/product/([A-Z0-9]{10})",
        r"/product-reviews/([A-Z0-9]{10})",
        r"/ASIN/([A-Z0-9]{10})",
    ]

    def __init__(self) -> None:
        super().__init__(delay_range=(3.0, 7.0))
        self.session.headers["Referer"] = "https://www.amazon.com/"

    def _extract_asin(self, url: str) -> Optional[str]:
        for pattern in self._ASIN_PATTERNS:
            m = re.search(pattern, url)
            if m:
                return m.group(1)
        return None

    def scrape(self, url: str, max_reviews: int = 50) -> List[Dict]:
        asin = self._extract_asin(url)
        if not asin:
            raise ValueError(f"Could not extract ASIN from Amazon URL: {url}")

        logger.info("Fetching Amazon reviews for ASIN: %s", asin)
        reviews: List[Dict] = []
        reviews_url = f"{self.BASE_URL}/product-reviews/{asin}"

        for page in range(1, 11):
            if len(reviews) >= max_reviews:
                break
            try:
                resp = self._get(
                    reviews_url,
                    params={"pageNumber": page, "sortBy": "recent", "reviewerType": "all_reviews"},
                )
            except ScrapingError as exc:
                logger.error("Failed page %d: %s", page, exc)
                break

            text = resp.text
            if any(
                phrase in text
                for phrase in ["Robot Check", "captcha", "CAPTCHA", "Amazon Sign-In", "sign-in"]
            ):
                logger.warning(
                    "Amazon anti-bot / sign-in detected on page %d — halting.", page
                )
                break

            soup = BeautifulSoup(text, "html.parser")
            page_reviews = self._parse_page(soup, url)

            if not page_reviews:
                logger.info("No reviews on page %d — stopping", page)
                break

            reviews.extend(page_reviews)
            logger.info("Page %d: %d reviews (%d total)", page, len(page_reviews), len(reviews))

            if not soup.select_one("li.a-last:not(.a-disabled) a"):
                break

        logger.info("Total reviews scraped: %d", len(reviews))
        return reviews[:max_reviews]

    def _parse_page(self, soup: BeautifulSoup, source_url: str) -> List[Dict]:
        reviews = []
        product_name = self._text(soup, '[data-hook="product-link"]') or "Unknown Product"

        for elem in soup.select('[data-hook="review"]'):
            try:
                text = self._text(elem, '[data-hook="review-body"] span')
                if not text.strip():
                    continue
                reviews.append(
                    {
                        "product_name": product_name,
                        "product_url": source_url,
                        "source": "Amazon",
                        "author": self._text(elem, ".a-profile-name"),
                        "rating": self._parse_rating(elem),
                        "rating_label": "",
                        "date": self._text(elem, '[data-hook="review-date"]'),
                        "title": self._text(
                            elem, '[data-hook="review-title"] span:not([class])'
                        ),
                        "text": text,
                        "verified_purchase": bool(
                            elem.select_one('[data-hook="avp-badge"]')
                        ),
                        "helpful_votes": self._parse_helpful(elem),
                        "total_votes": 0,
                        "playtime_at_review_hours": 0,
                    }
                )
            except Exception as exc:
                logger.debug("Skipped malformed review: %s", exc)

        return reviews

    @staticmethod
    def _text(elem, selector: str) -> str:
        found = elem.select_one(selector)
        return found.get_text(strip=True) if found else ""

    def _parse_rating(self, elem) -> float:
        for sel in (
            '[data-hook="review-star-rating"]',
            '[data-hook="cmps-review-star-rating"]',
        ):
            el = elem.select_one(sel)
            if el:
                m = re.search(r"(\d+\.?\d*)\s*out\s*of", el.get_text(strip=True))
                if m:
                    return float(m.group(1))
                inner = el.select_one("span.a-icon-alt")
                if inner:
                    m = re.search(r"(\d+\.?\d*)", inner.get_text())
                    if m:
                        return float(m.group(1))
        return 0.0

    @staticmethod
    def _parse_helpful(elem) -> int:
        el = elem.select_one('[data-hook="helpful-vote-statement"]')
        if el:
            m = re.search(r"(\d+)", el.get_text(strip=True).replace(",", ""))
            if m:
                return int(m.group(1))
        return 0


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def get_scraper(url: str) -> BaseScraper:
    """Return the appropriate scraper for the given product URL."""
    url_lower = url.lower()
    if "trustpilot.com" in url_lower:
        logger.info("Selected TrustpilotScraper")
        return TrustpilotScraper()
    if "amazon." in url_lower:
        logger.info("Selected AmazonScraper")
        return AmazonScraper()
    raise ValueError(
        f"No scraper available for: {url}\n"
        "Supported sites:\n"
        "  - Trustpilot: https://www.trustpilot.com/review/<domain>\n"
        "  - Amazon:     https://www.amazon.com/dp/<ASIN>\n"
    )
