"""HTTP client with rate limiting, retries, and polite crawling."""

import asyncio
import random
import time
from dataclasses import dataclass, field
from typing import Any, Optional

import httpx

from property_scraper.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class RateLimiter:
    """Token bucket rate limiter for polite crawling."""

    requests_per_second: float = 0.5  # Default: 1 request per 2 seconds
    burst_size: int = 1
    jitter_range: tuple[float, float] = (0.5, 1.5)  # Random multiplier range

    _tokens: float = field(default=1.0, init=False)
    _last_update: float = field(default_factory=time.monotonic, init=False)
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock, init=False)

    async def acquire(self) -> None:
        """Acquire permission to make a request, waiting if necessary."""
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_update
            self._tokens = min(
                self.burst_size,
                self._tokens + elapsed * self.requests_per_second
            )
            self._last_update = now

            if self._tokens < 1:
                wait_time = (1 - self._tokens) / self.requests_per_second
                # Add jitter
                jitter = random.uniform(*self.jitter_range)
                wait_time *= jitter
                logger.debug(f"Rate limiting: waiting {wait_time:.2f}s")
                await asyncio.sleep(wait_time)
                self._tokens = 0
            else:
                self._tokens -= 1
                # Still add small jitter between requests
                jitter_delay = random.uniform(0.1, 0.5)
                await asyncio.sleep(jitter_delay)


@dataclass
class RetryConfig:
    """Configuration for retry behavior."""

    max_retries: int = 3
    base_delay: float = 2.0
    max_delay: float = 60.0
    exponential_base: float = 2.0
    retry_status_codes: tuple[int, ...] = (429, 500, 502, 503, 504)


class HTTPClient:
    """HTTP client with rate limiting, retries, and respectful crawling behavior."""

    DEFAULT_HEADERS = {
        "User-Agent": (
            "PropertyScraperBot/1.0 (Educational/Research; "
            "respects robots.txt; contact@example.com)"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "es-CL,es;q=0.9,en;q=0.8",
        "Accept-Encoding": "gzip, deflate",
        "Connection": "keep-alive",
    }

    def __init__(
        self,
        rate_limiter: Optional[RateLimiter] = None,
        retry_config: Optional[RetryConfig] = None,
        timeout: float = 30.0,
        headers: Optional[dict[str, str]] = None,
    ):
        """Initialize HTTP client.

        Args:
            rate_limiter: Rate limiter instance (default: 1 req/2s)
            retry_config: Retry configuration
            timeout: Request timeout in seconds
            headers: Additional headers to include
        """
        self.rate_limiter = rate_limiter or RateLimiter()
        self.retry_config = retry_config or RetryConfig()
        self.timeout = timeout
        self.headers = {**self.DEFAULT_HEADERS, **(headers or {})}
        self._client: Optional[httpx.AsyncClient] = None

        # Statistics
        self.stats = {
            "requests_made": 0,
            "requests_succeeded": 0,
            "requests_failed": 0,
            "retries_performed": 0,
            "rate_limit_waits": 0,
        }

    async def __aenter__(self) -> "HTTPClient":
        """Async context manager entry."""
        self._client = httpx.AsyncClient(
            timeout=self.timeout,
            headers=self.headers,
            follow_redirects=True,
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        if self._client:
            await self._client.aclose()
            self._client = None

    async def get(
        self,
        url: str,
        params: Optional[dict[str, Any]] = None,
        headers: Optional[dict[str, str]] = None,
    ) -> httpx.Response:
        """Make a GET request with rate limiting and retries.

        Args:
            url: URL to fetch
            params: Query parameters
            headers: Additional headers

        Returns:
            HTTP response

        Raises:
            httpx.HTTPError: If all retries fail
        """
        if not self._client:
            raise RuntimeError("HTTPClient must be used as async context manager")

        last_exception: Optional[Exception] = None
        merged_headers = {**self.headers, **(headers or {})}

        for attempt in range(self.retry_config.max_retries + 1):
            try:
                # Respect rate limits
                await self.rate_limiter.acquire()
                self.stats["requests_made"] += 1

                logger.debug(f"Fetching: {url} (attempt {attempt + 1})")
                response = await self._client.get(
                    url,
                    params=params,
                    headers=merged_headers,
                )

                # Check for rate limiting or server errors
                if response.status_code in self.retry_config.retry_status_codes:
                    if response.status_code == 429:
                        self.stats["rate_limit_waits"] += 1
                        # Try to get retry-after header
                        retry_after = response.headers.get("Retry-After")
                        if retry_after:
                            wait_time = float(retry_after)
                        else:
                            wait_time = self._calculate_backoff(attempt)
                        logger.warning(
                            f"Rate limited (429), waiting {wait_time:.1f}s"
                        )
                    else:
                        wait_time = self._calculate_backoff(attempt)
                        logger.warning(
                            f"Server error ({response.status_code}), "
                            f"waiting {wait_time:.1f}s"
                        )

                    if attempt < self.retry_config.max_retries:
                        self.stats["retries_performed"] += 1
                        await asyncio.sleep(wait_time)
                        continue

                response.raise_for_status()
                self.stats["requests_succeeded"] += 1
                return response

            except httpx.HTTPError as e:
                last_exception = e
                self.stats["requests_failed"] += 1

                if attempt < self.retry_config.max_retries:
                    wait_time = self._calculate_backoff(attempt)
                    logger.warning(
                        f"Request failed ({e}), retrying in {wait_time:.1f}s"
                    )
                    self.stats["retries_performed"] += 1
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"Request failed after all retries: {url}")

        raise last_exception or httpx.HTTPError("Unknown error")

    def _calculate_backoff(self, attempt: int) -> float:
        """Calculate exponential backoff delay with jitter.

        Args:
            attempt: Current attempt number (0-indexed)

        Returns:
            Delay in seconds
        """
        delay = self.retry_config.base_delay * (
            self.retry_config.exponential_base ** attempt
        )
        delay = min(delay, self.retry_config.max_delay)
        # Add jitter (±20%)
        jitter = random.uniform(0.8, 1.2)
        return delay * jitter

    async def get_text(
        self,
        url: str,
        params: Optional[dict[str, Any]] = None,
    ) -> str:
        """Fetch URL and return response text.

        Args:
            url: URL to fetch
            params: Query parameters

        Returns:
            Response body as text
        """
        response = await self.get(url, params=params)
        return response.text

    async def get_html(
        self,
        url: str,
        params: Optional[dict[str, Any]] = None,
    ) -> str:
        """Fetch URL and return HTML content.

        Args:
            url: URL to fetch
            params: Query parameters

        Returns:
            HTML content
        """
        return await self.get_text(url, params=params)

    def get_stats(self) -> dict[str, int]:
        """Get request statistics.

        Returns:
            Dictionary of statistics
        """
        return dict(self.stats)

    def reset_stats(self) -> None:
        """Reset request statistics."""
        self.stats = {
            "requests_made": 0,
            "requests_succeeded": 0,
            "requests_failed": 0,
            "retries_performed": 0,
            "rate_limit_waits": 0,
        }
