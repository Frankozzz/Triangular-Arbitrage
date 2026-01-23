"""Search page crawler for discovering listing URLs."""

import asyncio
import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import AsyncIterator, Optional
from urllib.parse import urlencode, urljoin, urlparse

from bs4 import BeautifulSoup

from property_scraper.config import get_settings
from property_scraper.utils.http import HTTPClient, RateLimiter
from property_scraper.utils.logging import get_logger
from property_scraper.utils.robots import RobotsChecker

logger = get_logger(__name__)


@dataclass
class SearchParams:
    """Parameters for a property search."""

    # Location
    comuna: Optional[str] = None
    city: Optional[str] = None
    region: Optional[str] = None

    # Price range (in UF)
    min_price_uf: Optional[int] = None
    max_price_uf: Optional[int] = None

    # Property characteristics
    min_bedrooms: Optional[int] = None
    max_bedrooms: Optional[int] = None
    min_bathrooms: Optional[int] = None
    max_bathrooms: Optional[int] = None
    min_area_m2: Optional[int] = None
    max_area_m2: Optional[int] = None

    # Property type
    property_type: str = "departamento"  # departamento, casa, etc.
    operation_type: str = "venta"  # venta, arriendo

    # Sorting
    sort_by: str = "relevance"  # relevance, price_asc, price_desc, date

    def to_url_path(self) -> str:
        """Convert params to URL path format.

        Returns:
            URL path string
        """
        # Build path components
        # Format: /{operation}/{property_type}/{location}/{filters}
        parts = [self.operation_type, self.property_type]

        # Add location
        if self.comuna:
            # Normalize comuna name for URL
            comuna_slug = self._normalize_slug(self.comuna)
            parts.append(comuna_slug)
        elif self.city:
            city_slug = self._normalize_slug(self.city)
            parts.append(city_slug)
        elif self.region:
            region_slug = self._normalize_slug(self.region)
            parts.append(region_slug)

        # Add filters as path segments
        filters = []

        if self.min_bedrooms is not None:
            filters.append(f"{self.min_bedrooms}-dormitorios")
        if self.min_bathrooms is not None:
            filters.append(f"{self.min_bathrooms}-banos")

        # Price range
        if self.min_price_uf is not None and self.max_price_uf is not None:
            filters.append(f"{self.min_price_uf}-{self.max_price_uf}-uf")
        elif self.min_price_uf is not None:
            filters.append(f"{self.min_price_uf}-uf-o-mas")
        elif self.max_price_uf is not None:
            filters.append(f"hasta-{self.max_price_uf}-uf")

        # Area range
        if self.min_area_m2 is not None:
            filters.append(f"{self.min_area_m2}-m2-o-mas")

        path = "/" + "/".join(parts)
        if filters:
            path += "/" + "/".join(filters)

        return path

    def to_query_params(self, page: int = 1) -> dict[str, str]:
        """Convert to URL query parameters.

        Args:
            page: Page number (1-indexed)

        Returns:
            Dictionary of query parameters
        """
        params = {}

        # Pagination
        if page > 1:
            offset = (page - 1) * 50  # Default 50 results per page
            params["Desde"] = str(offset)

        # Sorting
        sort_map = {
            "relevance": "",
            "price_asc": "precio_asc",
            "price_desc": "precio_desc",
            "date": "publicado_desc",
        }
        if self.sort_by in sort_map and sort_map[self.sort_by]:
            params["orden"] = sort_map[self.sort_by]

        return params

    @staticmethod
    def _normalize_slug(text: str) -> str:
        """Normalize text to URL slug format.

        Args:
            text: Text to normalize

        Returns:
            URL-safe slug
        """
        # Convert to lowercase and replace special chars
        slug = text.lower()
        # Replace accented characters
        replacements = {
            "á": "a", "é": "e", "í": "i", "ó": "o", "ú": "u",
            "ñ": "n", "ü": "u",
        }
        for old, new in replacements.items():
            slug = slug.replace(old, new)
        # Replace spaces and special chars with hyphens
        slug = re.sub(r"[^a-z0-9]+", "-", slug)
        slug = slug.strip("-")
        return slug


@dataclass
class SearchResult:
    """Result from a search page."""

    listing_id: str
    url: str
    title: Optional[str] = None
    price_text: Optional[str] = None
    location_text: Optional[str] = None
    area_text: Optional[str] = None
    bedrooms_text: Optional[str] = None
    thumbnail_url: Optional[str] = None


@dataclass
class SearchPageResult:
    """Result from crawling a single search page."""

    page_number: int
    total_results: Optional[int]
    results: list[SearchResult]
    has_next_page: bool
    raw_html: Optional[str] = None


class SearchCrawler:
    """Crawls search result pages to discover listing URLs."""

    def __init__(
        self,
        http_client: Optional[HTTPClient] = None,
        robots_checker: Optional[RobotsChecker] = None,
    ):
        """Initialize search crawler.

        Args:
            http_client: HTTP client instance
            robots_checker: Robots.txt checker
        """
        self.settings = get_settings()
        self._http_client = http_client
        self._robots_checker = robots_checker or RobotsChecker()
        self._owns_client = http_client is None

    async def __aenter__(self) -> "SearchCrawler":
        """Async context manager entry."""
        if self._owns_client:
            rate_limiter = RateLimiter(
                requests_per_second=self.settings.crawler.requests_per_second,
                burst_size=self.settings.crawler.burst_size,
                jitter_range=self.settings.crawler.jitter_range,
            )
            self._http_client = HTTPClient(rate_limiter=rate_limiter)
            await self._http_client.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        if self._owns_client and self._http_client:
            await self._http_client.__aexit__(exc_type, exc_val, exc_tb)

    def build_search_url(self, params: SearchParams, page: int = 1) -> str:
        """Build full search URL from parameters.

        Args:
            params: Search parameters
            page: Page number

        Returns:
            Full search URL
        """
        base_url = self.settings.crawler.base_url
        path = params.to_url_path()
        query_params = params.to_query_params(page)

        url = urljoin(base_url, path)
        if query_params:
            url += "?" + urlencode(query_params)

        return url

    async def crawl_search_page(
        self,
        params: SearchParams,
        page: int = 1,
        store_html: bool = False,
    ) -> SearchPageResult:
        """Crawl a single search results page.

        Args:
            params: Search parameters
            page: Page number to crawl
            store_html: Whether to store raw HTML

        Returns:
            SearchPageResult with discovered listings
        """
        url = self.build_search_url(params, page)

        # Check robots.txt
        if not await self._robots_checker.is_allowed(url):
            logger.warning(f"URL blocked by robots.txt: {url}")
            return SearchPageResult(
                page_number=page,
                total_results=None,
                results=[],
                has_next_page=False,
            )

        logger.info(f"Crawling search page {page}: {url}")

        try:
            html = await self._http_client.get_html(url)
            return self._parse_search_page(html, page, store_html)
        except Exception as e:
            logger.error(f"Error crawling search page {page}: {e}")
            return SearchPageResult(
                page_number=page,
                total_results=None,
                results=[],
                has_next_page=False,
            )

    def _parse_search_page(
        self,
        html: str,
        page: int,
        store_html: bool,
    ) -> SearchPageResult:
        """Parse search results page HTML.

        Args:
            html: Raw HTML content
            page: Page number
            store_html: Whether to include raw HTML in result

        Returns:
            SearchPageResult with extracted listings
        """
        soup = BeautifulSoup(html, "html.parser")
        results = []

        # Try to find listing cards
        # portalinmobiliario uses various selectors, try multiple
        listing_selectors = [
            "li.ui-search-layout__item",
            "div.ui-search-result",
            "article.result-item",
            "[data-testid='result-item']",
        ]

        listing_elements = []
        for selector in listing_selectors:
            listing_elements = soup.select(selector)
            if listing_elements:
                logger.debug(f"Found {len(listing_elements)} listings with selector: {selector}")
                break

        # Also try to extract from embedded JSON/state
        json_results = self._extract_from_json_state(html)
        if json_results:
            results.extend(json_results)
            logger.debug(f"Extracted {len(json_results)} listings from JSON state")

        # Parse HTML listing elements
        for element in listing_elements:
            result = self._parse_listing_element(element)
            if result and result.listing_id not in {r.listing_id for r in results}:
                results.append(result)

        # Get total results count
        total_results = self._extract_total_results(soup, html)

        # Check for next page
        has_next_page = self._check_has_next_page(soup, page, total_results)

        return SearchPageResult(
            page_number=page,
            total_results=total_results,
            results=results,
            has_next_page=has_next_page,
            raw_html=html if store_html else None,
        )

    def _parse_listing_element(self, element) -> Optional[SearchResult]:
        """Parse a single listing element from search results.

        Args:
            element: BeautifulSoup element

        Returns:
            SearchResult or None if parsing fails
        """
        try:
            # Find link to listing
            link = element.select_one("a[href*='/MLC-']")
            if not link:
                link = element.select_one("a.ui-search-link")
            if not link:
                return None

            href = link.get("href", "")
            if not href:
                return None

            # Extract listing ID from URL (format: MLC-XXXXXXXX)
            listing_id_match = re.search(r"MLC-(\d+)", href)
            if not listing_id_match:
                return None

            listing_id = f"MLC-{listing_id_match.group(1)}"

            # Extract title
            title_elem = element.select_one("h2") or element.select_one(".ui-search-item__title")
            title = title_elem.get_text(strip=True) if title_elem else None

            # Extract price
            price_elem = element.select_one(".price-tag-amount") or element.select_one(".ui-search-price__second-line")
            price_text = price_elem.get_text(strip=True) if price_elem else None

            # Extract location
            location_elem = element.select_one(".ui-search-item__location") or element.select_one(".location")
            location_text = location_elem.get_text(strip=True) if location_elem else None

            # Extract area
            area_elem = element.select_one("[data-testid='area']") or element.find(string=re.compile(r"\d+\s*m²"))
            area_text = str(area_elem).strip() if area_elem else None

            # Extract bedrooms
            bed_elem = element.find(string=re.compile(r"\d+\s*(dorm|hab|rec)"))
            bedrooms_text = str(bed_elem).strip() if bed_elem else None

            # Extract thumbnail
            img = element.select_one("img")
            thumbnail_url = img.get("src") or img.get("data-src") if img else None

            return SearchResult(
                listing_id=listing_id,
                url=href,
                title=title,
                price_text=price_text,
                location_text=location_text,
                area_text=area_text,
                bedrooms_text=bedrooms_text,
                thumbnail_url=thumbnail_url,
            )
        except Exception as e:
            logger.debug(f"Error parsing listing element: {e}")
            return None

    def _extract_from_json_state(self, html: str) -> list[SearchResult]:
        """Extract listings from embedded JSON state data.

        Args:
            html: Raw HTML content

        Returns:
            List of SearchResult from JSON
        """
        results = []

        # Look for __PRELOADED_STATE__ or similar
        patterns = [
            r'__PRELOADED_STATE__\s*=\s*({.+?});?\s*</script>',
            r'window\.__INITIAL_STATE__\s*=\s*({.+?});?\s*</script>',
            r'"results"\s*:\s*(\[.+?\])',
        ]

        for pattern in patterns:
            match = re.search(pattern, html, re.DOTALL)
            if match:
                try:
                    data = json.loads(match.group(1))
                    results.extend(self._parse_json_listings(data))
                except json.JSONDecodeError:
                    continue

        return results

    def _parse_json_listings(self, data: dict | list) -> list[SearchResult]:
        """Parse listings from JSON data structure.

        Args:
            data: JSON data (dict or list)

        Returns:
            List of SearchResult
        """
        results = []

        # Handle list of results directly
        if isinstance(data, list):
            for item in data:
                result = self._json_item_to_result(item)
                if result:
                    results.append(result)
            return results

        # Handle nested structure
        if isinstance(data, dict):
            # Look for results array
            for key in ["results", "items", "listings", "data"]:
                if key in data and isinstance(data[key], list):
                    for item in data[key]:
                        result = self._json_item_to_result(item)
                        if result:
                            results.append(result)
                    break

        return results

    def _json_item_to_result(self, item: dict) -> Optional[SearchResult]:
        """Convert JSON item to SearchResult.

        Args:
            item: JSON dictionary

        Returns:
            SearchResult or None
        """
        if not isinstance(item, dict):
            return None

        # Extract listing ID
        listing_id = item.get("id") or item.get("item_id")
        if not listing_id:
            return None

        # Ensure MLC- prefix
        if not str(listing_id).startswith("MLC-"):
            listing_id = f"MLC-{listing_id}"

        # Extract URL
        url = item.get("permalink") or item.get("url") or ""

        return SearchResult(
            listing_id=listing_id,
            url=url,
            title=item.get("title"),
            price_text=str(item.get("price", {}).get("amount", "")) if isinstance(item.get("price"), dict) else str(item.get("price", "")),
            location_text=item.get("location", {}).get("city", {}).get("name") if isinstance(item.get("location"), dict) else None,
            thumbnail_url=item.get("thumbnail"),
        )

    def _extract_total_results(self, soup: BeautifulSoup, html: str) -> Optional[int]:
        """Extract total results count from page.

        Args:
            soup: Parsed HTML
            html: Raw HTML

        Returns:
            Total results count or None
        """
        # Try various selectors
        count_selectors = [
            ".ui-search-search-result__quantity-results",
            ".quantity-results",
            "[data-testid='results-count']",
        ]

        for selector in count_selectors:
            elem = soup.select_one(selector)
            if elem:
                text = elem.get_text()
                match = re.search(r"([\d.,]+)", text.replace(".", "").replace(",", ""))
                if match:
                    return int(match.group(1))

        # Try JSON
        match = re.search(r'"total"\s*:\s*(\d+)', html)
        if match:
            return int(match.group(1))

        return None

    def _check_has_next_page(
        self,
        soup: BeautifulSoup,
        current_page: int,
        total_results: Optional[int],
    ) -> bool:
        """Check if there's a next page of results.

        Args:
            soup: Parsed HTML
            current_page: Current page number
            total_results: Total results (if known)

        Returns:
            True if next page exists
        """
        # Check for next page link
        next_selectors = [
            "a.andes-pagination__link[title='Siguiente']",
            ".ui-search-pagination__arrow--next",
            "[data-testid='pagination-next']",
        ]

        for selector in next_selectors:
            if soup.select_one(selector):
                return True

        # Estimate based on total results
        if total_results:
            results_per_page = self.settings.crawler.results_per_page
            max_page = (total_results + results_per_page - 1) // results_per_page
            return current_page < max_page

        return False

    async def crawl_all_pages(
        self,
        params: SearchParams,
        max_pages: Optional[int] = None,
        checkpoint_callback: Optional[callable] = None,
    ) -> AsyncIterator[SearchResult]:
        """Crawl all pages of search results.

        Args:
            params: Search parameters
            max_pages: Maximum pages to crawl (None = no limit)
            checkpoint_callback: Optional callback for checkpointing

        Yields:
            SearchResult for each discovered listing
        """
        max_pages = max_pages or self.settings.crawler.max_pages_per_search
        seen_ids: set[str] = set()
        page = 1

        while page <= max_pages:
            result = await self.crawl_search_page(params, page)

            if not result.results:
                logger.info(f"No results on page {page}, stopping")
                break

            for listing in result.results:
                if listing.listing_id not in seen_ids:
                    seen_ids.add(listing.listing_id)
                    yield listing

            logger.info(
                f"Page {page}: found {len(result.results)} listings "
                f"(total unique: {len(seen_ids)})"
            )

            # Checkpoint
            if checkpoint_callback and page % self.settings.crawler.checkpoint_interval == 0:
                await checkpoint_callback(page, seen_ids)

            if not result.has_next_page:
                logger.info("No more pages, stopping")
                break

            page += 1

        logger.info(f"Crawl complete: {len(seen_ids)} unique listings from {page} pages")
