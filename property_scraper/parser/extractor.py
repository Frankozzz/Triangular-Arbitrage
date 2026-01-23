"""Listing page extractor for data extraction."""

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from property_scraper.config import get_settings
from property_scraper.models.listing import (
    Listing,
    ListingCreate,
    PropertyCondition,
    PropertyType,
    OperationType,
)
from property_scraper.parser.selectors import Selectors, SelectorGroup
from property_scraper.utils.currency import UFConverter
from property_scraper.utils.http import HTTPClient
from property_scraper.utils.logging import get_logger
from property_scraper.utils.robots import RobotsChecker

logger = get_logger(__name__)


@dataclass
class ExtractionResult:
    """Result of extracting data from a listing page."""

    listing_id: str
    url: str
    success: bool
    listing: Optional[ListingCreate] = None
    raw_html: Optional[str] = None
    json_data: Optional[dict] = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    extraction_time_ms: float = 0


class ListingExtractor:
    """Extracts structured data from listing pages."""

    def __init__(
        self,
        http_client: Optional[HTTPClient] = None,
        robots_checker: Optional[RobotsChecker] = None,
        store_raw_html: bool = False,
    ):
        """Initialize extractor.

        Args:
            http_client: HTTP client instance
            robots_checker: Robots.txt checker
            store_raw_html: Whether to store raw HTML
        """
        self.settings = get_settings()
        self._http_client = http_client
        self._robots_checker = robots_checker or RobotsChecker()
        self._owns_client = http_client is None
        self._store_raw_html = store_raw_html or self.settings.crawler.store_raw_html
        self._uf_converter = UFConverter()

    async def __aenter__(self) -> "ListingExtractor":
        """Async context manager entry."""
        if self._owns_client:
            from property_scraper.utils.http import RateLimiter
            rate_limiter = RateLimiter(
                requests_per_second=self.settings.crawler.requests_per_second,
            )
            self._http_client = HTTPClient(rate_limiter=rate_limiter)
            await self._http_client.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        if self._owns_client and self._http_client:
            await self._http_client.__aexit__(exc_type, exc_val, exc_tb)

    async def extract(self, url: str, listing_id: Optional[str] = None) -> ExtractionResult:
        """Extract data from a listing page.

        Args:
            url: Listing URL
            listing_id: Optional listing ID (extracted from URL if not provided)

        Returns:
            ExtractionResult with extracted data
        """
        start_time = datetime.utcnow()

        # Extract listing ID from URL if not provided
        if not listing_id:
            listing_id = self._extract_listing_id(url)

        result = ExtractionResult(
            listing_id=listing_id or "unknown",
            url=url,
            success=False,
        )

        # Check robots.txt
        if not await self._robots_checker.is_allowed(url):
            result.errors.append("URL blocked by robots.txt")
            return result

        try:
            # Fetch page
            html = await self._http_client.get_html(url)
            result.raw_html = html if self._store_raw_html else None

            # Parse HTML
            soup = BeautifulSoup(html, "html.parser")

            # Try to extract embedded JSON data
            json_data = self._extract_json_data(html)
            result.json_data = json_data

            # Extract all fields
            listing_data = self._extract_all_fields(soup, html, json_data, url, listing_id)

            # Create listing
            result.listing = ListingCreate(**listing_data)
            result.success = True

            # Store raw HTML if configured
            if self._store_raw_html:
                await self._store_html(listing_id, html)

        except Exception as e:
            logger.error(f"Error extracting listing {listing_id}: {e}")
            result.errors.append(str(e))

        result.extraction_time_ms = (datetime.utcnow() - start_time).total_seconds() * 1000
        return result

    def _extract_listing_id(self, url: str) -> Optional[str]:
        """Extract listing ID from URL.

        Args:
            url: Listing URL

        Returns:
            Listing ID or None
        """
        # Format: MLC-XXXXXXXX
        match = re.search(r"MLC-(\d+)", url)
        if match:
            return f"MLC-{match.group(1)}"
        return None

    def _extract_json_data(self, html: str) -> Optional[dict]:
        """Extract embedded JSON/state data from page.

        Args:
            html: Raw HTML

        Returns:
            Extracted JSON data or None
        """
        # Look for various embedded state patterns
        patterns = [
            r'__PRELOADED_STATE__\s*=\s*({.+?});?\s*</script>',
            r'window\.__INITIAL_STATE__\s*=\s*({.+?});?\s*</script>',
            r'<script[^>]*type="application/ld\+json"[^>]*>({.+?})</script>',
        ]

        for pattern in patterns:
            match = re.search(pattern, html, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(1))
                except json.JSONDecodeError:
                    continue

        return None

    def _extract_all_fields(
        self,
        soup: BeautifulSoup,
        html: str,
        json_data: Optional[dict],
        url: str,
        listing_id: str,
    ) -> dict:
        """Extract all fields from page.

        Args:
            soup: Parsed HTML
            html: Raw HTML
            json_data: Extracted JSON data
            url: Listing URL
            listing_id: Listing ID

        Returns:
            Dictionary of extracted fields
        """
        data = {
            "listing_id": listing_id,
            "url": url,
            "scraped_at": datetime.utcnow(),
            "extraction_version": self.settings.scraping.extraction_version,
        }

        # Title
        data["title"] = self._extract_with_selectors(
            soup, html, json_data, Selectors.TITLE
        ) or f"Listing {listing_id}"

        # Price
        price_text = self._extract_with_selectors(
            soup, html, json_data, Selectors.PRICE
        )
        currency_text = self._extract_with_selectors(
            soup, html, json_data, Selectors.PRICE_CURRENCY
        )
        self._parse_price(data, price_text, currency_text)

        # Gastos comunes
        gastos_text = self._extract_with_selectors(
            soup, html, json_data, Selectors.GASTOS_COMUNES
        )
        if gastos_text:
            data["gastos_comunes_clp"] = self._parse_number(gastos_text)

        # Location
        data["address"] = self._extract_with_selectors(
            soup, html, json_data, Selectors.ADDRESS
        )
        data["comuna"] = self._extract_with_selectors(
            soup, html, json_data, Selectors.COMUNA
        )

        # Geolocation
        lat_str = self._extract_with_selectors(
            soup, html, json_data, Selectors.LATITUDE
        )
        lng_str = self._extract_with_selectors(
            soup, html, json_data, Selectors.LONGITUDE
        )
        if lat_str:
            try:
                data["latitude"] = float(lat_str)
            except ValueError:
                pass
        if lng_str:
            try:
                data["longitude"] = float(lng_str)
            except ValueError:
                pass

        # Property characteristics
        data["bedrooms"] = self._parse_number(
            self._extract_with_selectors(soup, html, json_data, Selectors.BEDROOMS)
        )
        data["bathrooms"] = self._parse_number(
            self._extract_with_selectors(soup, html, json_data, Selectors.BATHROOMS)
        )

        # Areas
        usable_area = self._extract_with_selectors(
            soup, html, json_data, Selectors.USABLE_AREA
        )
        if usable_area:
            data["usable_area_m2"] = Decimal(str(self._parse_number(usable_area) or 0))

        total_area = self._extract_with_selectors(
            soup, html, json_data, Selectors.TOTAL_AREA
        )
        if total_area:
            data["total_area_m2"] = Decimal(str(self._parse_number(total_area) or 0))

        terrace_area = self._extract_with_selectors(
            soup, html, json_data, Selectors.TERRACE_AREA
        )
        if terrace_area:
            data["terrace_area_m2"] = Decimal(str(self._parse_number(terrace_area) or 0))

        # Building info
        data["floor"] = self._parse_number(
            self._extract_with_selectors(soup, html, json_data, Selectors.FLOOR)
        )
        data["total_floors"] = self._parse_number(
            self._extract_with_selectors(soup, html, json_data, Selectors.TOTAL_FLOORS)
        )
        data["year_built"] = self._parse_number(
            self._extract_with_selectors(soup, html, json_data, Selectors.YEAR_BUILT)
        )
        data["orientation"] = self._extract_with_selectors(
            soup, html, json_data, Selectors.ORIENTATION
        )

        # Parking and storage
        data["parking_spots"] = self._parse_number(
            self._extract_with_selectors(soup, html, json_data, Selectors.PARKING)
        )
        bodega_text = self._extract_with_selectors(
            soup, html, json_data, Selectors.BODEGA
        )
        if bodega_text:
            data["has_bodega"] = bodega_text.lower() in ["sí", "si", "yes", "incluida", "1"]

        # Condition
        condition_text = self._extract_with_selectors(
            soup, html, json_data, Selectors.CONDITION
        )
        data["condition"] = self._parse_condition(condition_text)

        # Description
        data["description_raw"] = self._extract_with_selectors(
            soup, html, json_data, Selectors.DESCRIPTION
        )

        # Broker info
        data["broker_name"] = self._extract_with_selectors(
            soup, html, json_data, Selectors.BROKER_NAME
        )
        data["broker_agency"] = self._extract_with_selectors(
            soup, html, json_data, Selectors.BROKER_AGENCY
        )

        # Photos
        photo_urls = self._extract_photo_urls(soup, json_data)
        data["photo_urls"] = photo_urls
        data["photos_count"] = len(photo_urls)

        # Amenities
        self._extract_amenities(data, soup, data.get("description_raw", ""))

        # Property and operation type (from URL or page)
        data["property_type"] = self._detect_property_type(url, data.get("title", ""))
        data["operation_type"] = self._detect_operation_type(url, data.get("title", ""))

        # Clean None values
        data = {k: v for k, v in data.items() if v is not None}

        return data

    def _extract_with_selectors(
        self,
        soup: BeautifulSoup,
        html: str,
        json_data: Optional[dict],
        selector_group: SelectorGroup,
    ) -> Optional[str]:
        """Extract value using a selector group with fallbacks.

        Args:
            soup: Parsed HTML
            html: Raw HTML
            json_data: JSON data
            selector_group: Group of selectors to try

        Returns:
            Extracted value or None
        """
        # Try CSS selectors
        for selector in selector_group.css_selectors:
            try:
                elem = soup.select_one(selector)
                if elem:
                    text = elem.get_text(strip=True)
                    if text:
                        return text
            except Exception:
                continue

        # Try regex patterns on HTML
        for pattern in selector_group.regex_patterns:
            try:
                match = re.search(pattern, html, re.IGNORECASE)
                if match:
                    return match.group(1)
            except Exception:
                continue

        # Try JSON paths
        if json_data:
            for json_path in selector_group.json_paths:
                try:
                    value = self._extract_json_path(json_data, json_path)
                    if value:
                        return str(value)
                except Exception:
                    continue

        return None

    def _extract_json_path(self, data: dict, path: str) -> Any:
        """Extract value from JSON using simple path notation.

        Args:
            data: JSON data
            path: Path like "$.price.amount"

        Returns:
            Extracted value or None
        """
        if not path.startswith("$."):
            return None

        keys = path[2:].split(".")
        current = data

        for key in keys:
            if "[" in key:
                # Handle array notation like "pictures[*]"
                base_key = key.split("[")[0]
                if base_key and base_key in current:
                    current = current[base_key]
                    if isinstance(current, list) and current:
                        return current[0] if "[*]" in key else current
            elif isinstance(current, dict) and key in current:
                current = current[key]
            else:
                return None

        return current

    def _parse_price(self, data: dict, price_text: Optional[str], currency_text: Optional[str]) -> None:
        """Parse price and currency into structured fields.

        Args:
            data: Data dictionary to update
            price_text: Price text
            currency_text: Currency indicator
        """
        if not price_text:
            return

        # Clean price text
        price_text = price_text.replace(".", "").replace(",", ".").strip()

        # Detect currency
        is_uf = "uf" in price_text.lower() or (currency_text and "uf" in currency_text.lower())

        # Extract numeric value
        match = re.search(r"([\d]+(?:\.\d+)?)", price_text)
        if match:
            try:
                amount = Decimal(match.group(1))
                if is_uf:
                    data["price_uf"] = amount
                    data["price_clp"] = self._uf_converter.uf_to_clp(amount)
                    data["price_original_currency"] = "UF"
                else:
                    data["price_clp"] = int(amount)
                    data["price_uf"] = self._uf_converter.clp_to_uf(int(amount))
                    data["price_original_currency"] = "CLP"
            except (ValueError, TypeError):
                pass

    def _parse_number(self, text: Optional[str]) -> Optional[int]:
        """Parse a number from text.

        Args:
            text: Text containing number

        Returns:
            Parsed integer or None
        """
        if not text:
            return None

        # Extract numeric portion
        match = re.search(r"(\d+)", text.replace(".", "").replace(",", ""))
        if match:
            try:
                return int(match.group(1))
            except ValueError:
                pass

        return None

    def _parse_condition(self, text: Optional[str]) -> PropertyCondition:
        """Parse property condition from text.

        Args:
            text: Condition text

        Returns:
            PropertyCondition enum value
        """
        if not text:
            return PropertyCondition.UNKNOWN

        text_lower = text.lower()

        condition_map = {
            "nuevo": PropertyCondition.NEW,
            "excelente": PropertyCondition.EXCELLENT,
            "bueno": PropertyCondition.GOOD,
            "regular": PropertyCondition.FAIR,
            "remodelar": PropertyCondition.TO_REMODEL,
            "construcción": PropertyCondition.IN_CONSTRUCTION,
        }

        for keyword, condition in condition_map.items():
            if keyword in text_lower:
                return condition

        return PropertyCondition.UNKNOWN

    def _extract_photo_urls(self, soup: BeautifulSoup, json_data: Optional[dict]) -> list[str]:
        """Extract photo URLs from page.

        Args:
            soup: Parsed HTML
            json_data: JSON data

        Returns:
            List of photo URLs
        """
        urls = []

        # Try JSON first
        if json_data:
            pictures = json_data.get("pictures", [])
            for pic in pictures:
                if isinstance(pic, dict):
                    url = pic.get("secure_url") or pic.get("url")
                    if url and url not in urls:
                        urls.append(url)

        # Try HTML selectors
        for selector in Selectors.PHOTO_URLS.css_selectors:
            for img in soup.select(selector):
                src = img.get("src") or img.get("data-src")
                if src and src not in urls and not src.startswith("data:"):
                    urls.append(src)

        return urls[:50]  # Limit to 50 photos

    def _extract_amenities(self, data: dict, soup: BeautifulSoup, description: str) -> None:
        """Extract amenities from page content.

        Args:
            data: Data dictionary to update
            soup: Parsed HTML
            description: Description text
        """
        # Combine all text for searching
        all_text = description.lower()

        # Add any amenity list text
        amenity_elems = soup.select(".ui-pdp-features, .amenities, [data-testid='amenities']")
        for elem in amenity_elems:
            all_text += " " + elem.get_text().lower()

        # Raw amenities list
        raw_amenities = []

        # Check each amenity
        for amenity_key, keywords in Selectors.AMENITIES_KEYWORDS.items():
            found = any(kw in all_text for kw in keywords)

            if amenity_key == "elevator":
                data["has_elevator"] = found
            elif amenity_key == "pool":
                data["has_pool"] = found
            elif amenity_key == "gym":
                data["has_gym"] = found
            elif amenity_key == "security":
                data["has_security"] = found
            elif amenity_key == "quincho":
                data["has_quincho"] = found
            elif amenity_key == "sauna":
                data["has_sauna"] = found
            elif amenity_key == "playground":
                data["has_playground"] = found
            elif amenity_key == "rooftop":
                data["has_rooftop"] = found
            elif amenity_key == "laundry":
                data["has_laundry_room"] = found
            elif amenity_key == "furnished":
                data["is_furnished"] = found
            elif amenity_key == "air_conditioning":
                data["has_air_conditioning"] = found
            elif amenity_key == "heating":
                data["has_heating"] = found

            if found:
                raw_amenities.append(amenity_key)

        data["amenities_raw"] = raw_amenities

    def _detect_property_type(self, url: str, title: str) -> PropertyType:
        """Detect property type from URL and title.

        Args:
            url: Listing URL
            title: Listing title

        Returns:
            PropertyType enum value
        """
        combined = (url + " " + title).lower()

        if "departamento" in combined or "depto" in combined:
            return PropertyType.APARTMENT
        if "casa" in combined:
            return PropertyType.HOUSE
        if "studio" in combined or "estudio" in combined:
            return PropertyType.STUDIO
        if "penthouse" in combined:
            return PropertyType.PENTHOUSE
        if "duplex" in combined:
            return PropertyType.DUPLEX
        if "loft" in combined:
            return PropertyType.LOFT

        return PropertyType.APARTMENT  # Default

    def _detect_operation_type(self, url: str, title: str) -> OperationType:
        """Detect operation type from URL and title.

        Args:
            url: Listing URL
            title: Listing title

        Returns:
            OperationType enum value
        """
        combined = (url + " " + title).lower()

        if "arriendo" in combined or "alquiler" in combined:
            if "temporal" in combined:
                return OperationType.RENT_TEMPORARY
            return OperationType.RENT

        return OperationType.SALE  # Default

    async def _store_html(self, listing_id: str, html: str) -> None:
        """Store raw HTML for debugging.

        Args:
            listing_id: Listing ID
            html: Raw HTML content
        """
        html_dir = self.settings.crawler.raw_html_dir
        html_dir.mkdir(parents=True, exist_ok=True)

        file_path = html_dir / f"{listing_id}.html"
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(html)

        logger.debug(f"Stored HTML to {file_path}")


async def extract_listings(
    urls: list[str],
    max_concurrent: int = 5,
) -> list[ExtractionResult]:
    """Extract data from multiple listing URLs.

    Args:
        urls: List of listing URLs
        max_concurrent: Maximum concurrent extractions

    Returns:
        List of ExtractionResults
    """
    results = []
    semaphore = asyncio.Semaphore(max_concurrent)

    async def extract_one(url: str) -> ExtractionResult:
        async with semaphore:
            async with ListingExtractor() as extractor:
                return await extractor.extract(url)

    tasks = [extract_one(url) for url in urls]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Convert exceptions to failed results
    final_results = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            final_results.append(ExtractionResult(
                listing_id="unknown",
                url=urls[i],
                success=False,
                errors=[str(result)],
            ))
        else:
            final_results.append(result)

    return final_results
