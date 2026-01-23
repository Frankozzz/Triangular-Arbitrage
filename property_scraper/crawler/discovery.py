"""Listing discovery and job management."""

import asyncio
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import AsyncIterator, Optional

from property_scraper.config import get_settings
from property_scraper.crawler.search import SearchCrawler, SearchParams, SearchResult
from property_scraper.utils.http import HTTPClient
from property_scraper.utils.logging import get_logger
from property_scraper.utils.robots import RobotsChecker

logger = get_logger(__name__)


@dataclass
class DiscoveryJob:
    """Represents a listing discovery job."""

    job_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    started_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    status: str = "pending"  # pending, running, completed, failed, cancelled

    # Job parameters
    comunas: list[str] = field(default_factory=list)
    search_params: Optional[SearchParams] = None

    # Statistics
    pages_crawled: int = 0
    listings_found: int = 0
    errors_count: int = 0

    # Checkpoint data
    current_comuna_index: int = 0
    current_page: int = 1
    discovered_ids: set[str] = field(default_factory=set)

    def to_checkpoint(self) -> dict:
        """Convert to checkpoint dictionary."""
        return {
            "job_id": self.job_id,
            "started_at": self.started_at.isoformat(),
            "status": self.status,
            "comunas": self.comunas,
            "pages_crawled": self.pages_crawled,
            "listings_found": self.listings_found,
            "errors_count": self.errors_count,
            "current_comuna_index": self.current_comuna_index,
            "current_page": self.current_page,
            "discovered_ids": list(self.discovered_ids),
        }

    @classmethod
    def from_checkpoint(cls, data: dict) -> "DiscoveryJob":
        """Create from checkpoint dictionary."""
        job = cls(
            job_id=data["job_id"],
            started_at=datetime.fromisoformat(data["started_at"]),
            status=data.get("status", "pending"),
            comunas=data.get("comunas", []),
            pages_crawled=data.get("pages_crawled", 0),
            listings_found=data.get("listings_found", 0),
            errors_count=data.get("errors_count", 0),
            current_comuna_index=data.get("current_comuna_index", 0),
            current_page=data.get("current_page", 1),
            discovered_ids=set(data.get("discovered_ids", [])),
        )
        return job


class ListingDiscovery:
    """Orchestrates listing discovery across multiple comunas and searches."""

    def __init__(
        self,
        http_client: Optional[HTTPClient] = None,
        robots_checker: Optional[RobotsChecker] = None,
    ):
        """Initialize listing discovery.

        Args:
            http_client: HTTP client instance
            robots_checker: Robots.txt checker
        """
        self.settings = get_settings()
        self._http_client = http_client
        self._robots_checker = robots_checker or RobotsChecker()
        self._owns_client = http_client is None
        self._current_job: Optional[DiscoveryJob] = None

    async def __aenter__(self) -> "ListingDiscovery":
        """Async context manager entry."""
        if self._owns_client:
            from property_scraper.utils.http import RateLimiter
            rate_limiter = RateLimiter(
                requests_per_second=self.settings.crawler.requests_per_second,
                burst_size=self.settings.crawler.burst_size,
            )
            self._http_client = HTTPClient(rate_limiter=rate_limiter)
            await self._http_client.__aenter__()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        if self._owns_client and self._http_client:
            await self._http_client.__aexit__(exc_type, exc_val, exc_tb)

    async def discover_listings(
        self,
        comunas: Optional[list[str]] = None,
        min_price_uf: Optional[int] = None,
        max_price_uf: Optional[int] = None,
        min_bedrooms: Optional[int] = None,
        max_bedrooms: Optional[int] = None,
        min_area_m2: Optional[int] = None,
        max_area_m2: Optional[int] = None,
        max_pages_per_comuna: Optional[int] = None,
        resume_job_id: Optional[str] = None,
    ) -> AsyncIterator[SearchResult]:
        """Discover listings across multiple comunas.

        Args:
            comunas: List of comunas to search (default: from config)
            min_price_uf: Minimum price filter
            max_price_uf: Maximum price filter
            min_bedrooms: Minimum bedrooms filter
            max_bedrooms: Maximum bedrooms filter
            min_area_m2: Minimum area filter
            max_area_m2: Maximum area filter
            max_pages_per_comuna: Max pages per comuna
            resume_job_id: Job ID to resume (for checkpointing)

        Yields:
            SearchResult for each discovered listing
        """
        # Use default comunas if not specified
        comunas = comunas or self.settings.scraping.default_comunas

        # Load or create job
        if resume_job_id:
            self._current_job = await self._load_job(resume_job_id)
            if self._current_job:
                logger.info(f"Resuming job {resume_job_id} from page {self._current_job.current_page}")

        if not self._current_job:
            self._current_job = DiscoveryJob(
                comunas=comunas,
            )

        self._current_job.status = "running"
        max_pages = max_pages_per_comuna or self.settings.crawler.max_pages_per_search

        try:
            # Iterate through comunas starting from checkpoint
            for i in range(self._current_job.current_comuna_index, len(comunas)):
                comuna = comunas[i]
                self._current_job.current_comuna_index = i

                logger.info(f"Discovering listings in {comuna} ({i + 1}/{len(comunas)})")

                # Build search params for this comuna
                params = SearchParams(
                    comuna=comuna,
                    min_price_uf=min_price_uf or self.settings.scraping.default_min_price_uf,
                    max_price_uf=max_price_uf or self.settings.scraping.default_max_price_uf,
                    min_bedrooms=min_bedrooms or self.settings.scraping.default_min_bedrooms,
                    max_bedrooms=max_bedrooms,
                    min_area_m2=min_area_m2 or self.settings.scraping.default_min_area_m2,
                    max_area_m2=max_area_m2,
                )

                # Start from checkpoint page if resuming same comuna
                start_page = self._current_job.current_page if i == self._current_job.current_comuna_index else 1

                async with SearchCrawler(self._http_client, self._robots_checker) as crawler:
                    page = start_page

                    while page <= max_pages:
                        self._current_job.current_page = page

                        try:
                            result = await crawler.crawl_search_page(params, page)
                            self._current_job.pages_crawled += 1

                            if not result.results:
                                break

                            for listing in result.results:
                                if listing.listing_id not in self._current_job.discovered_ids:
                                    self._current_job.discovered_ids.add(listing.listing_id)
                                    self._current_job.listings_found += 1
                                    yield listing

                            # Save checkpoint periodically
                            if page % self.settings.crawler.checkpoint_interval == 0:
                                await self._save_checkpoint()

                            if not result.has_next_page:
                                break

                            page += 1

                        except Exception as e:
                            logger.error(f"Error on page {page}: {e}")
                            self._current_job.errors_count += 1
                            # Continue to next page
                            page += 1

                # Reset page for next comuna
                self._current_job.current_page = 1

            # Mark job as completed
            self._current_job.status = "completed"
            self._current_job.completed_at = datetime.utcnow()
            await self._save_checkpoint()

            logger.info(
                f"Discovery complete: {self._current_job.listings_found} listings "
                f"from {self._current_job.pages_crawled} pages"
            )

        except Exception as e:
            self._current_job.status = "failed"
            await self._save_checkpoint()
            raise

    async def _save_checkpoint(self) -> None:
        """Save current job checkpoint."""
        if not self._current_job:
            return

        checkpoint_dir = self.settings.crawler.checkpoint_dir
        checkpoint_dir.mkdir(parents=True, exist_ok=True)

        checkpoint_path = checkpoint_dir / f"job_{self._current_job.job_id}.json"
        with open(checkpoint_path, "w") as f:
            json.dump(self._current_job.to_checkpoint(), f, indent=2)

        logger.debug(f"Saved checkpoint to {checkpoint_path}")

    async def _load_job(self, job_id: str) -> Optional[DiscoveryJob]:
        """Load job from checkpoint.

        Args:
            job_id: Job ID to load

        Returns:
            DiscoveryJob or None if not found
        """
        checkpoint_path = self.settings.crawler.checkpoint_dir / f"job_{job_id}.json"

        if not checkpoint_path.exists():
            logger.warning(f"Checkpoint not found: {checkpoint_path}")
            return None

        try:
            with open(checkpoint_path) as f:
                data = json.load(f)
            return DiscoveryJob.from_checkpoint(data)
        except Exception as e:
            logger.error(f"Error loading checkpoint: {e}")
            return None

    def get_job_stats(self) -> Optional[dict]:
        """Get current job statistics.

        Returns:
            Job statistics dictionary or None
        """
        if not self._current_job:
            return None

        return {
            "job_id": self._current_job.job_id,
            "status": self._current_job.status,
            "started_at": self._current_job.started_at.isoformat(),
            "pages_crawled": self._current_job.pages_crawled,
            "listings_found": self._current_job.listings_found,
            "errors_count": self._current_job.errors_count,
            "current_comuna": (
                self._current_job.comunas[self._current_job.current_comuna_index]
                if self._current_job.comunas
                else None
            ),
            "current_page": self._current_job.current_page,
        }


async def run_discovery(
    comunas: Optional[list[str]] = None,
    max_pages: int = 10,
    **filters,
) -> list[SearchResult]:
    """Convenience function to run discovery and collect results.

    Args:
        comunas: List of comunas to search
        max_pages: Max pages per comuna
        **filters: Additional search filters

    Returns:
        List of discovered SearchResults
    """
    results = []

    async with ListingDiscovery() as discovery:
        async for result in discovery.discover_listings(
            comunas=comunas,
            max_pages_per_comuna=max_pages,
            **filters,
        ):
            results.append(result)

    return results
