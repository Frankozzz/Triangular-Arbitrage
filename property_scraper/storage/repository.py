"""Repository classes for database operations."""

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Optional

from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from property_scraper.models.database import (
    CompsStatisticsDB,
    ListingDB,
    ListingSnapshotDB,
    ScoringResultDB,
)
from property_scraper.models.listing import ListingCreate, ListingSnapshot
from property_scraper.models.scoring import ScoringResult
from property_scraper.utils.logging import get_logger

logger = get_logger(__name__)


class ListingRepository:
    """Repository for listing operations."""

    def __init__(self, session: AsyncSession):
        """Initialize repository.

        Args:
            session: Async database session
        """
        self.session = session

    async def create(self, listing: ListingCreate) -> ListingDB:
        """Create a new listing.

        Args:
            listing: Listing data

        Returns:
            Created listing
        """
        db_listing = ListingDB(**listing.model_dump())
        db_listing.update_computed_fields()

        self.session.add(db_listing)
        await self.session.flush()

        logger.debug(f"Created listing: {listing.listing_id}")
        return db_listing

    async def get_by_id(self, listing_id: str) -> Optional[ListingDB]:
        """Get listing by ID.

        Args:
            listing_id: Listing ID

        Returns:
            Listing or None
        """
        result = await self.session.execute(
            select(ListingDB).where(ListingDB.listing_id == listing_id)
        )
        return result.scalar_one_or_none()

    async def get_by_ids(self, listing_ids: list[str]) -> list[ListingDB]:
        """Get multiple listings by IDs.

        Args:
            listing_ids: List of listing IDs

        Returns:
            List of listings
        """
        result = await self.session.execute(
            select(ListingDB).where(ListingDB.listing_id.in_(listing_ids))
        )
        return list(result.scalars().all())

    async def update(self, listing_id: str, data: dict) -> Optional[ListingDB]:
        """Update a listing.

        Args:
            listing_id: Listing ID
            data: Fields to update

        Returns:
            Updated listing or None
        """
        db_listing = await self.get_by_id(listing_id)
        if not db_listing:
            return None

        for key, value in data.items():
            if hasattr(db_listing, key):
                setattr(db_listing, key, value)

        db_listing.update_computed_fields()
        db_listing.updated_at = datetime.utcnow()

        await self.session.flush()
        return db_listing

    async def upsert(self, listing: ListingCreate) -> tuple[ListingDB, bool]:
        """Insert or update a listing.

        Args:
            listing: Listing data

        Returns:
            Tuple of (listing, is_new)
        """
        existing = await self.get_by_id(listing.listing_id)

        if existing:
            # Update existing
            data = listing.model_dump(exclude={"listing_id"})
            await self.update(listing.listing_id, data)
            return existing, False
        else:
            # Create new
            new_listing = await self.create(listing)
            return new_listing, True

    async def delete(self, listing_id: str) -> bool:
        """Delete a listing.

        Args:
            listing_id: Listing ID

        Returns:
            True if deleted
        """
        result = await self.session.execute(
            delete(ListingDB).where(ListingDB.listing_id == listing_id)
        )
        return result.rowcount > 0

    async def list_active(
        self,
        comuna: Optional[str] = None,
        min_price_uf: Optional[Decimal] = None,
        max_price_uf: Optional[Decimal] = None,
        min_bedrooms: Optional[int] = None,
        max_bedrooms: Optional[int] = None,
        min_area_m2: Optional[Decimal] = None,
        max_area_m2: Optional[Decimal] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[ListingDB]:
        """List active listings with optional filters.

        Args:
            comuna: Filter by comuna
            min_price_uf: Minimum price in UF
            max_price_uf: Maximum price in UF
            min_bedrooms: Minimum bedrooms
            max_bedrooms: Maximum bedrooms
            min_area_m2: Minimum area
            max_area_m2: Maximum area
            limit: Maximum results
            offset: Result offset

        Returns:
            List of listings
        """
        query = select(ListingDB).where(ListingDB.is_active == True)

        if comuna:
            query = query.where(ListingDB.comuna == comuna)
        if min_price_uf:
            query = query.where(ListingDB.price_uf >= min_price_uf)
        if max_price_uf:
            query = query.where(ListingDB.price_uf <= max_price_uf)
        if min_bedrooms:
            query = query.where(ListingDB.bedrooms >= min_bedrooms)
        if max_bedrooms:
            query = query.where(ListingDB.bedrooms <= max_bedrooms)
        if min_area_m2:
            query = query.where(ListingDB.usable_area_m2 >= min_area_m2)
        if max_area_m2:
            query = query.where(ListingDB.usable_area_m2 <= max_area_m2)

        query = query.order_by(ListingDB.scraped_at.desc())
        query = query.limit(limit).offset(offset)

        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def count_active(self, comuna: Optional[str] = None) -> int:
        """Count active listings.

        Args:
            comuna: Optional comuna filter

        Returns:
            Count of active listings
        """
        query = select(func.count()).select_from(ListingDB).where(ListingDB.is_active == True)

        if comuna:
            query = query.where(ListingDB.comuna == comuna)

        result = await self.session.execute(query)
        return result.scalar() or 0

    async def get_comunas(self) -> list[str]:
        """Get list of unique comunas.

        Returns:
            List of comuna names
        """
        query = (
            select(ListingDB.comuna)
            .where(ListingDB.is_active == True)
            .where(ListingDB.comuna.isnot(None))
            .distinct()
            .order_by(ListingDB.comuna)
        )

        result = await self.session.execute(query)
        return [row[0] for row in result.all()]

    async def mark_inactive_older_than(self, days: int) -> int:
        """Mark listings as inactive if not updated recently.

        Args:
            days: Number of days threshold

        Returns:
            Number of listings marked inactive
        """
        cutoff = datetime.utcnow() - timedelta(days=days)

        result = await self.session.execute(
            update(ListingDB)
            .where(and_(
                ListingDB.is_active == True,
                ListingDB.updated_at < cutoff,
            ))
            .values(is_active=False)
        )

        return result.rowcount

    async def create_snapshot(self, listing: ListingDB) -> ListingSnapshotDB:
        """Create a snapshot of listing state.

        Args:
            listing: Listing to snapshot

        Returns:
            Created snapshot
        """
        snapshot = ListingSnapshotDB(
            listing_id=listing.listing_id,
            price_uf=listing.price_uf,
            price_clp=listing.price_clp,
            days_on_market=listing.days_on_market,
            is_active=listing.is_active,
            uf_per_m2_usable=listing.uf_per_m2_usable,
        )

        self.session.add(snapshot)
        await self.session.flush()

        return snapshot

    async def get_snapshots(
        self,
        listing_id: str,
        limit: int = 100,
    ) -> list[ListingSnapshotDB]:
        """Get snapshots for a listing.

        Args:
            listing_id: Listing ID
            limit: Maximum snapshots

        Returns:
            List of snapshots
        """
        result = await self.session.execute(
            select(ListingSnapshotDB)
            .where(ListingSnapshotDB.listing_id == listing_id)
            .order_by(ListingSnapshotDB.snapshot_date.desc())
            .limit(limit)
        )
        return list(result.scalars().all())


class ScoringRepository:
    """Repository for scoring results."""

    def __init__(self, session: AsyncSession):
        """Initialize repository.

        Args:
            session: Async database session
        """
        self.session = session

    async def save_result(self, result: ScoringResult) -> ScoringResultDB:
        """Save a scoring result.

        Args:
            result: Scoring result

        Returns:
            Saved database record
        """
        db_result = ScoringResultDB(
            listing_id=result.listing_id,
            scored_at=result.scored_at,
            composite_score=result.composite_score,
            composite_rank=result.composite_rank,
            full_results_json=result.model_dump(mode="json"),
        )

        # Save individual strategy scores
        if result.cheapest_absolute:
            db_result.cheapest_absolute_score = result.cheapest_absolute.score
            db_result.cheapest_absolute_reasons = [r.model_dump() for r in result.cheapest_absolute.reasons]

        if result.lowest_uf_per_m2:
            db_result.lowest_uf_per_m2_score = result.lowest_uf_per_m2.score
            db_result.lowest_uf_per_m2_reasons = [r.model_dump() for r in result.lowest_uf_per_m2.reasons]

        if result.renovation_value_add:
            db_result.renovation_value_add_score = result.renovation_value_add.score
            db_result.renovation_value_add_reasons = [r.model_dump() for r in result.renovation_value_add.reasons]

        if result.best_rental_yield:
            db_result.best_rental_yield_score = result.best_rental_yield.score
            db_result.best_rental_yield_reasons = [r.model_dump() for r in result.best_rental_yield.reasons]
            db_result.estimated_monthly_rent_clp = result.best_rental_yield.estimated_monthly_rent_clp
            db_result.gross_yield_percent = result.best_rental_yield.gross_yield_percent

        if result.best_liquidity:
            db_result.best_liquidity_score = result.best_liquidity.score
            db_result.best_liquidity_reasons = [r.model_dump() for r in result.best_liquidity.reasons]

        if result.underpriced_vs_comps:
            db_result.underpriced_vs_comps_score = result.underpriced_vs_comps.score
            db_result.underpriced_vs_comps_reasons = [r.model_dump() for r in result.underpriced_vs_comps.reasons]
            db_result.underpriced_percent = result.underpriced_vs_comps.underpriced_percent

        self.session.add(db_result)
        await self.session.flush()

        return db_result

    async def get_latest(self, listing_id: str) -> Optional[ScoringResultDB]:
        """Get latest scoring result for a listing.

        Args:
            listing_id: Listing ID

        Returns:
            Latest scoring result or None
        """
        result = await self.session.execute(
            select(ScoringResultDB)
            .where(ScoringResultDB.listing_id == listing_id)
            .order_by(ScoringResultDB.scored_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_top_by_strategy(
        self,
        strategy: str,
        limit: int = 50,
        comuna: Optional[str] = None,
    ) -> list[tuple[ScoringResultDB, ListingDB]]:
        """Get top listings by strategy score.

        Args:
            strategy: Strategy name
            limit: Maximum results
            comuna: Optional comuna filter

        Returns:
            List of (scoring_result, listing) tuples
        """
        # Map strategy to column
        score_column_map = {
            "cheapest_absolute": ScoringResultDB.cheapest_absolute_score,
            "lowest_uf_per_m2": ScoringResultDB.lowest_uf_per_m2_score,
            "renovation_value_add": ScoringResultDB.renovation_value_add_score,
            "best_rental_yield": ScoringResultDB.best_rental_yield_score,
            "best_liquidity": ScoringResultDB.best_liquidity_score,
            "underpriced_vs_comps": ScoringResultDB.underpriced_vs_comps_score,
        }

        score_column = score_column_map.get(strategy)
        if not score_column:
            return []

        query = (
            select(ScoringResultDB, ListingDB)
            .join(ListingDB, ScoringResultDB.listing_id == ListingDB.listing_id)
            .where(ListingDB.is_active == True)
            .where(score_column.isnot(None))
        )

        if comuna:
            query = query.where(ListingDB.comuna == comuna)

        query = query.order_by(score_column.desc()).limit(limit)

        result = await self.session.execute(query)
        return list(result.all())

    async def get_top_composite(
        self,
        limit: int = 50,
        comuna: Optional[str] = None,
    ) -> list[tuple[ScoringResultDB, ListingDB]]:
        """Get top listings by composite score.

        Args:
            limit: Maximum results
            comuna: Optional comuna filter

        Returns:
            List of (scoring_result, listing) tuples
        """
        query = (
            select(ScoringResultDB, ListingDB)
            .join(ListingDB, ScoringResultDB.listing_id == ListingDB.listing_id)
            .where(ListingDB.is_active == True)
            .where(ScoringResultDB.composite_score.isnot(None))
        )

        if comuna:
            query = query.where(ListingDB.comuna == comuna)

        query = query.order_by(ScoringResultDB.composite_score.desc()).limit(limit)

        result = await self.session.execute(query)
        return list(result.all())


class CompsRepository:
    """Repository for comparable statistics."""

    def __init__(self, session: AsyncSession):
        """Initialize repository.

        Args:
            session: Async database session
        """
        self.session = session

    async def compute_stats(
        self,
        comuna: str,
        bedrooms: Optional[int] = None,
    ) -> Optional[CompsStatisticsDB]:
        """Compute comparable statistics for a comuna/typology.

        Args:
            comuna: Comuna name
            bedrooms: Optional bedroom filter

        Returns:
            Computed statistics or None
        """
        # Build query for active listings in comuna
        query = select(
            func.count().label("count"),
            func.avg(ListingDB.uf_per_m2_usable).label("mean"),
            func.min(ListingDB.uf_per_m2_usable).label("min"),
            func.max(ListingDB.uf_per_m2_usable).label("max"),
        ).where(and_(
            ListingDB.is_active == True,
            ListingDB.comuna == comuna,
            ListingDB.uf_per_m2_usable.isnot(None),
        ))

        if bedrooms is not None:
            query = query.where(ListingDB.bedrooms == bedrooms)

        result = await self.session.execute(query)
        row = result.one()

        if not row.count or row.count < 3:
            return None

        # Compute median and quartiles using window functions
        # For simplicity, fetch all values and compute in Python
        values_query = (
            select(ListingDB.uf_per_m2_usable)
            .where(and_(
                ListingDB.is_active == True,
                ListingDB.comuna == comuna,
                ListingDB.uf_per_m2_usable.isnot(None),
            ))
        )

        if bedrooms is not None:
            values_query = values_query.where(ListingDB.bedrooms == bedrooms)

        values_result = await self.session.execute(values_query)
        values = sorted([float(r[0]) for r in values_result.all()])

        n = len(values)
        median = values[n // 2] if n % 2 else (values[n // 2 - 1] + values[n // 2]) / 2
        q25 = values[n // 4]
        q75 = values[3 * n // 4]

        # Compute std dev
        mean = row.mean
        variance = sum((v - mean) ** 2 for v in values) / n
        std = variance ** 0.5

        # Create or update stats record
        stats = CompsStatisticsDB(
            comuna=comuna,
            bedrooms=bedrooms,
            computed_at=datetime.utcnow(),
            median_uf_per_m2=Decimal(str(round(median, 2))),
            mean_uf_per_m2=Decimal(str(round(mean, 2))),
            std_uf_per_m2=Decimal(str(round(std, 2))),
            q25_uf_per_m2=Decimal(str(round(q25, 2))),
            q75_uf_per_m2=Decimal(str(round(q75, 2))),
            min_uf_per_m2=Decimal(str(round(row.min, 2))),
            max_uf_per_m2=Decimal(str(round(row.max, 2))),
            listing_count=row.count,
        )

        self.session.add(stats)
        await self.session.flush()

        return stats

    async def get_stats(
        self,
        comuna: str,
        bedrooms: Optional[int] = None,
        max_age_hours: int = 24,
    ) -> Optional[CompsStatisticsDB]:
        """Get comparable statistics, computing if stale.

        Args:
            comuna: Comuna name
            bedrooms: Optional bedroom filter
            max_age_hours: Maximum age of stats in hours

        Returns:
            Statistics or None
        """
        cutoff = datetime.utcnow() - timedelta(hours=max_age_hours)

        query = (
            select(CompsStatisticsDB)
            .where(and_(
                CompsStatisticsDB.comuna == comuna,
                CompsStatisticsDB.computed_at >= cutoff,
            ))
        )

        if bedrooms is not None:
            query = query.where(CompsStatisticsDB.bedrooms == bedrooms)
        else:
            query = query.where(CompsStatisticsDB.bedrooms.is_(None))

        result = await self.session.execute(query)
        stats = result.scalar_one_or_none()

        if stats:
            return stats

        # Compute fresh stats
        return await self.compute_stats(comuna, bedrooms)
