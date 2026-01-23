"""Robots.txt compliance checker."""

import asyncio
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx

from property_scraper.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class RobotsChecker:
    """Checks robots.txt compliance before crawling.

    Implements respectful crawling by:
    1. Fetching and parsing robots.txt
    2. Checking if URLs are allowed for our user-agent
    3. Respecting crawl-delay directives
    """

    user_agent: str = "PropertyScraperBot"
    cache_duration_seconds: int = 3600  # 1 hour cache

    _parsers: dict[str, RobotFileParser] = field(default_factory=dict, init=False)
    _last_fetch: dict[str, float] = field(default_factory=dict, init=False)
    _crawl_delays: dict[str, Optional[float]] = field(default_factory=dict, init=False)
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock, init=False)

    async def is_allowed(self, url: str) -> bool:
        """Check if URL is allowed according to robots.txt.

        Args:
            url: URL to check

        Returns:
            True if crawling is allowed, False otherwise
        """
        parsed = urlparse(url)
        base_url = f"{parsed.scheme}://{parsed.netloc}"

        async with self._lock:
            # Ensure we have robots.txt for this domain
            if base_url not in self._parsers or self._is_cache_expired(base_url):
                await self._fetch_robots_txt(base_url)

            parser = self._parsers.get(base_url)
            if parser is None:
                # If we couldn't fetch robots.txt, allow by default
                logger.debug(f"No robots.txt available for {base_url}, allowing")
                return True

            # Check if URL is allowed
            allowed = parser.can_fetch(self.user_agent, url)
            if not allowed:
                logger.info(f"URL blocked by robots.txt: {url}")
            return allowed

    def get_crawl_delay(self, url: str) -> Optional[float]:
        """Get crawl-delay directive for the domain.

        Args:
            url: URL to get crawl delay for

        Returns:
            Crawl delay in seconds, or None if not specified
        """
        parsed = urlparse(url)
        base_url = f"{parsed.scheme}://{parsed.netloc}"
        return self._crawl_delays.get(base_url)

    async def _fetch_robots_txt(self, base_url: str) -> None:
        """Fetch and parse robots.txt for a domain.

        Args:
            base_url: Base URL (scheme + netloc)
        """
        robots_url = urljoin(base_url, "/robots.txt")
        logger.debug(f"Fetching robots.txt from {robots_url}")

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(robots_url)

                if response.status_code == 200:
                    parser = RobotFileParser()
                    parser.set_url(robots_url)
                    parser.parse(response.text.splitlines())

                    self._parsers[base_url] = parser
                    self._last_fetch[base_url] = asyncio.get_event_loop().time()

                    # Try to get crawl-delay
                    crawl_delay = parser.crawl_delay(self.user_agent)
                    if crawl_delay:
                        self._crawl_delays[base_url] = float(crawl_delay)
                        logger.info(
                            f"Crawl-delay for {base_url}: {crawl_delay}s"
                        )
                    else:
                        self._crawl_delays[base_url] = None

                    logger.debug(f"Parsed robots.txt for {base_url}")
                else:
                    logger.warning(
                        f"Could not fetch robots.txt from {robots_url}: "
                        f"status {response.status_code}"
                    )
                    # No robots.txt means no restrictions
                    self._parsers[base_url] = None
                    self._crawl_delays[base_url] = None

        except httpx.HTTPError as e:
            logger.warning(f"Error fetching robots.txt from {robots_url}: {e}")
            self._parsers[base_url] = None
            self._crawl_delays[base_url] = None

    def _is_cache_expired(self, base_url: str) -> bool:
        """Check if cached robots.txt is expired.

        Args:
            base_url: Base URL to check

        Returns:
            True if cache is expired
        """
        if base_url not in self._last_fetch:
            return True

        elapsed = asyncio.get_event_loop().time() - self._last_fetch[base_url]
        return elapsed > self.cache_duration_seconds


@dataclass
class CrawlPermission:
    """Result of checking crawl permission for a URL."""

    url: str
    allowed: bool
    reason: str
    crawl_delay: Optional[float] = None


async def check_crawl_permission(
    url: str,
    checker: Optional[RobotsChecker] = None
) -> CrawlPermission:
    """Convenience function to check crawl permission for a URL.

    Args:
        url: URL to check
        checker: Optional RobotsChecker instance

    Returns:
        CrawlPermission with result details
    """
    if checker is None:
        checker = RobotsChecker()

    allowed = await checker.is_allowed(url)
    crawl_delay = checker.get_crawl_delay(url)

    if allowed:
        reason = "Allowed by robots.txt"
    else:
        reason = "Blocked by robots.txt"

    return CrawlPermission(
        url=url,
        allowed=allowed,
        reason=reason,
        crawl_delay=crawl_delay,
    )
