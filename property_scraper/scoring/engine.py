"""Scoring engine that orchestrates strategy execution."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from property_scraper.config import get_settings
from property_scraper.models.database import CompsStatisticsDB, ListingDB
from property_scraper.models.scoring import (
    InvestmentStrategy,
    RankedListing,
    ScoringResult,
    StrategyRanking,
    StrategyScore,
)
from property_scraper.scoring.strategies import (
    STRATEGIES,
    BaseStrategy,
    ScoringContext,
)
from property_scraper.storage.database import DatabaseManager, get_db_manager
from property_scraper.storage.repository import CompsRepository, ListingRepository, ScoringRepository
from property_scraper.utils.logging import get_logger

logger = get_logger(__name__)


class ScoringEngine:
    """Orchestrates scoring across all investment strategies."""

    def __init__(
        self,
        db_manager: Optional[DatabaseManager] = None,
        enabled_strategies: Optional[list[InvestmentStrategy]] = None,
    ):
        """Initialize scoring engine.

        Args:
            db_manager: Database manager instance
            enabled_strategies: List of strategies to use (default: all)
        """
        self.settings = get_settings()
        self._db_manager = db_manager
        self.enabled_strategies = enabled_strategies or list(InvestmentStrategy)

        # Initialize strategy instances
        self._strategies: dict[InvestmentStrategy, BaseStrategy] = {}
        for strategy_type in self.enabled_strategies:
            if strategy_type in STRATEGIES:
                self._strategies[strategy_type] = STRATEGIES[strategy_type]()

        # Cache for comps stats
        self._comps_cache: dict[str, CompsStatisticsDB] = {}

    @property
    def db_manager(self) -> DatabaseManager:
        """Get database manager."""
        if self._db_manager is None:
            self._db_manager = get_db_manager()
        return self._db_manager

    async def score_listing(
        self,
        listing: ListingDB,
        comps_stats: Optional[CompsStatisticsDB] = None,
    ) -> ScoringResult:
        """Score a single listing across all strategies.

        Args:
            listing: Listing to score
            comps_stats: Optional pre-computed comparable statistics

        Returns:
            ScoringResult with all strategy scores
        """
        # Build scoring context
        context = ScoringContext(
            listing=listing,
            comps_stats=comps_stats,
        )

        # Score each strategy
        result = ScoringResult(
            listing_id=listing.listing_id,
            scored_at=datetime.utcnow(),
        )

        strategy_scores: list[StrategyScore] = []

        for strategy_type, strategy in self._strategies.items():
            try:
                score = strategy.score(context)
                strategy_scores.append(score)

                # Assign to result
                if strategy_type == InvestmentStrategy.CHEAPEST_ABSOLUTE:
                    result.cheapest_absolute = score
                elif strategy_type == InvestmentStrategy.LOWEST_UF_PER_M2:
                    result.lowest_uf_per_m2 = score
                elif strategy_type == InvestmentStrategy.RENOVATION_VALUE_ADD:
                    result.renovation_value_add = score
                elif strategy_type == InvestmentStrategy.BEST_RENTAL_YIELD:
                    result.best_rental_yield = score
                elif strategy_type == InvestmentStrategy.BEST_LIQUIDITY:
                    result.best_liquidity = score
                elif strategy_type == InvestmentStrategy.UNDERPRICED_VS_COMPS:
                    result.underpriced_vs_comps = score

            except Exception as e:
                logger.error(f"Error scoring {listing.listing_id} for {strategy_type}: {e}")

        # Compute composite score (weighted average)
        result.composite_score = self._compute_composite_score(strategy_scores)

        # Build summary metrics
        result.summary_metrics = self._build_summary_metrics(listing, result)

        return result

    def _compute_composite_score(self, scores: list[StrategyScore]) -> float:
        """Compute weighted composite score.

        Args:
            scores: List of strategy scores

        Returns:
            Weighted average score
        """
        weights = self.settings.scoring.strategy_weights
        total_weight = 0
        weighted_sum = 0

        for score in scores:
            strategy_name = score.strategy.value
            weight = weights.get(strategy_name, 1.0)
            weighted_sum += score.score * weight
            total_weight += weight

        if total_weight == 0:
            return 0

        return round(weighted_sum / total_weight, 2)

    def _build_summary_metrics(
        self,
        listing: ListingDB,
        result: ScoringResult,
    ) -> dict:
        """Build summary metrics for quick reference.

        Args:
            listing: The listing
            result: Scoring result

        Returns:
            Dictionary of key metrics
        """
        metrics = {
            "price_uf": float(listing.price_uf) if listing.price_uf else None,
            "usable_area_m2": float(listing.usable_area_m2) if listing.usable_area_m2 else None,
            "uf_per_m2": float(listing.uf_per_m2_usable) if listing.uf_per_m2_usable else None,
            "bedrooms": listing.bedrooms,
            "comuna": listing.comuna,
        }

        # Add strategy-specific metrics
        if result.best_rental_yield:
            metrics["gross_yield_percent"] = float(result.best_rental_yield.gross_yield_percent) if result.best_rental_yield.gross_yield_percent else None
            metrics["estimated_rent_clp"] = result.best_rental_yield.estimated_monthly_rent_clp

        if result.underpriced_vs_comps:
            metrics["underpriced_percent"] = float(result.underpriced_vs_comps.underpriced_percent) if result.underpriced_vs_comps.underpriced_percent else None

        if result.renovation_value_add:
            metrics["renovation_budget_clp"] = result.renovation_value_add.renovation_budget_estimate_clp

        return metrics

    async def score_all_listings(
        self,
        comuna: Optional[str] = None,
        batch_size: int = 100,
        save_results: bool = True,
    ) -> list[ScoringResult]:
        """Score all active listings.

        Args:
            comuna: Optional filter by comuna
            batch_size: Number of listings to process at once
            save_results: Whether to save results to database

        Returns:
            List of scoring results
        """
        results = []

        async with self.db_manager.session() as session:
            listing_repo = ListingRepository(session)
            comps_repo = CompsRepository(session)
            scoring_repo = ScoringRepository(session)

            # Get listings
            offset = 0
            while True:
                listings = await listing_repo.list_active(
                    comuna=comuna,
                    limit=batch_size,
                    offset=offset,
                )

                if not listings:
                    break

                logger.info(f"Scoring batch of {len(listings)} listings (offset {offset})")

                for listing in listings:
                    # Get comps for this listing's comuna
                    comps = await self._get_comps(
                        session, comps_repo, listing.comuna, listing.bedrooms
                    )

                    # Score
                    result = await self.score_listing(listing, comps)
                    results.append(result)

                    # Save if requested
                    if save_results:
                        await scoring_repo.save_result(result)

                offset += batch_size

        logger.info(f"Scored {len(results)} listings")
        return results

    async def _get_comps(
        self,
        session,
        comps_repo: CompsRepository,
        comuna: Optional[str],
        bedrooms: Optional[int],
    ) -> Optional[CompsStatisticsDB]:
        """Get comparable statistics with caching.

        Args:
            session: Database session
            comps_repo: Comps repository
            comuna: Comuna name
            bedrooms: Number of bedrooms

        Returns:
            CompsStatisticsDB or None
        """
        if not comuna:
            return None

        cache_key = f"{comuna}_{bedrooms or 'all'}"

        if cache_key not in self._comps_cache:
            self._comps_cache[cache_key] = await comps_repo.get_stats(
                comuna=comuna,
                bedrooms=bedrooms,
            )

        return self._comps_cache.get(cache_key)

    async def get_rankings(
        self,
        strategy: InvestmentStrategy,
        top_n: int = 50,
        comuna: Optional[str] = None,
    ) -> StrategyRanking:
        """Get top rankings for a strategy.

        Args:
            strategy: Strategy to rank by
            top_n: Number of top results
            comuna: Optional comuna filter

        Returns:
            StrategyRanking with ranked listings
        """
        async with self.db_manager.session() as session:
            scoring_repo = ScoringRepository(session)

            results = await scoring_repo.get_top_by_strategy(
                strategy=strategy.value,
                limit=top_n,
                comuna=comuna,
            )

            rankings = []
            scores = []

            for i, (scoring_result, listing) in enumerate(results, 1):
                # Get the specific strategy score
                score_value = getattr(scoring_result, f"{strategy.value}_score", 0)
                reasons_data = getattr(scoring_result, f"{strategy.value}_reasons", [])

                scores.append(score_value)

                # Build reason strings
                reason_strings = []
                if reasons_data:
                    for r in reasons_data[:5]:
                        if isinstance(r, dict):
                            reason_strings.append(r.get("description", ""))

                ranked = RankedListing(
                    rank=i,
                    listing_id=listing.listing_id,
                    url=listing.url,
                    title=listing.title,
                    comuna=listing.comuna,
                    price_uf=listing.price_uf,
                    usable_area_m2=listing.usable_area_m2,
                    bedrooms=listing.bedrooms,
                    bathrooms=listing.bathrooms,
                    strategy=strategy,
                    score=score_value,
                    top_reasons=reason_strings,
                    uf_per_m2=listing.uf_per_m2_usable,
                    estimated_rent_clp=scoring_result.estimated_monthly_rent_clp,
                    gross_yield_percent=scoring_result.gross_yield_percent,
                    underpriced_percent=scoring_result.underpriced_percent,
                )
                rankings.append(ranked)

            # Compute distribution stats
            if scores:
                import statistics
                ranking = StrategyRanking(
                    strategy=strategy,
                    total_listings_scored=len(results),
                    top_n=top_n,
                    rankings=rankings,
                    score_mean=statistics.mean(scores),
                    score_std=statistics.stdev(scores) if len(scores) > 1 else 0,
                    score_min=min(scores),
                    score_max=max(scores),
                )
            else:
                ranking = StrategyRanking(
                    strategy=strategy,
                    total_listings_scored=0,
                    top_n=top_n,
                    rankings=[],
                )

            return ranking

    async def get_all_rankings(
        self,
        top_n: int = 50,
        comuna: Optional[str] = None,
    ) -> dict[InvestmentStrategy, StrategyRanking]:
        """Get rankings for all strategies.

        Args:
            top_n: Number of top results per strategy
            comuna: Optional comuna filter

        Returns:
            Dictionary mapping strategy to ranking
        """
        rankings = {}

        for strategy in self.enabled_strategies:
            rankings[strategy] = await self.get_rankings(
                strategy=strategy,
                top_n=top_n,
                comuna=comuna,
            )

        return rankings

    def clear_comps_cache(self) -> None:
        """Clear the comps statistics cache."""
        self._comps_cache.clear()


async def run_scoring(
    comuna: Optional[str] = None,
    strategies: Optional[list[str]] = None,
) -> list[ScoringResult]:
    """Convenience function to run scoring.

    Args:
        comuna: Optional comuna filter
        strategies: Optional list of strategy names

    Returns:
        List of scoring results
    """
    enabled = None
    if strategies:
        enabled = [InvestmentStrategy(s) for s in strategies]

    engine = ScoringEngine(enabled_strategies=enabled)
    return await engine.score_all_listings(comuna=comuna)
