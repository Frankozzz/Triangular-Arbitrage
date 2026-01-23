"""Investment strategy implementations."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from property_scraper.config import get_settings
from property_scraper.models.database import CompsStatisticsDB, ListingDB
from property_scraper.models.listing import PropertyCondition
from property_scraper.models.scoring import (
    InvestmentStrategy,
    ScoreReason,
    StrategyScore,
)
from property_scraper.parser.selectors import Selectors
from property_scraper.utils.logging import get_logger

logger = get_logger(__name__)


@dataclass
class ScoringContext:
    """Context data for scoring a listing."""

    listing: ListingDB
    comps_stats: Optional[CompsStatisticsDB] = None
    all_listings: Optional[list[ListingDB]] = None

    # Cached computations
    _uf_per_m2: Optional[float] = None
    _estimated_rent_uf: Optional[float] = None

    @property
    def uf_per_m2(self) -> Optional[float]:
        """Get UF per m² (usable area)."""
        if self._uf_per_m2 is None and self.listing.uf_per_m2_usable:
            self._uf_per_m2 = float(self.listing.uf_per_m2_usable)
        return self._uf_per_m2


class BaseStrategy(ABC):
    """Base class for investment strategies."""

    strategy_type: InvestmentStrategy

    def __init__(self):
        """Initialize strategy."""
        self.settings = get_settings()

    @abstractmethod
    def score(self, context: ScoringContext) -> StrategyScore:
        """Score a listing for this strategy.

        Args:
            context: Scoring context with listing and comparables

        Returns:
            StrategyScore with score and reasons
        """
        pass

    def _clamp_score(self, score: float) -> float:
        """Clamp score to 0-100 range."""
        return max(0, min(100, score))


class CheapestAbsoluteStrategy(BaseStrategy):
    """Strategy: Find the cheapest properties (absolute price)."""

    strategy_type = InvestmentStrategy.CHEAPEST_ABSOLUTE

    def score(self, context: ScoringContext) -> StrategyScore:
        """Score based on absolute price (lower is better)."""
        listing = context.listing
        reasons = []

        if not listing.price_uf:
            return StrategyScore(
                strategy=self.strategy_type,
                score=0,
                reasons=[ScoreReason(
                    feature="price",
                    description="No price available",
                    contribution=0,
                )],
            )

        price = float(listing.price_uf)

        # Base score inversely proportional to price
        # Assume typical range 1000-20000 UF for apartments
        if price < 1500:
            base_score = 100
        elif price < 3000:
            base_score = 85
        elif price < 5000:
            base_score = 70
        elif price < 8000:
            base_score = 55
        elif price < 12000:
            base_score = 40
        elif price < 18000:
            base_score = 25
        else:
            base_score = 10

        reasons.append(ScoreReason(
            feature="absolute_price",
            description=f"Price is {price:,.0f} UF",
            contribution=base_score * 0.6,
            raw_value=f"{price:,.0f} UF",
        ))

        # Bonus for good value relative to size
        if listing.usable_area_m2 and listing.usable_area_m2 > 40:
            area_bonus = min(15, float(listing.usable_area_m2 - 40) / 4)
            base_score += area_bonus
            reasons.append(ScoreReason(
                feature="area_value",
                description=f"Good size at {listing.usable_area_m2}m² for the price",
                contribution=area_bonus,
                raw_value=f"{listing.usable_area_m2}m²",
            ))

        # Bonus for bedrooms
        if listing.bedrooms and listing.bedrooms >= 2:
            bed_bonus = min(10, (listing.bedrooms - 1) * 5)
            base_score += bed_bonus
            reasons.append(ScoreReason(
                feature="bedrooms",
                description=f"{listing.bedrooms} bedrooms at this price point",
                contribution=bed_bonus,
                raw_value=str(listing.bedrooms),
            ))

        # Penalty for high gastos comunes
        if listing.gastos_comunes_clp and listing.gastos_comunes_clp > 150000:
            penalty = min(15, (listing.gastos_comunes_clp - 150000) / 20000)
            base_score -= penalty
            reasons.append(ScoreReason(
                feature="gastos_comunes",
                description=f"High common expenses: ${listing.gastos_comunes_clp:,}",
                contribution=-penalty,
                raw_value=f"${listing.gastos_comunes_clp:,}",
            ))

        return StrategyScore(
            strategy=self.strategy_type,
            score=self._clamp_score(base_score),
            reasons=sorted(reasons, key=lambda r: abs(r.contribution), reverse=True)[:5],
            uf_per_m2=listing.uf_per_m2_usable,
        )


class LowestUFPerM2Strategy(BaseStrategy):
    """Strategy: Find properties with lowest price per m²."""

    strategy_type = InvestmentStrategy.LOWEST_UF_PER_M2

    def score(self, context: ScoringContext) -> StrategyScore:
        """Score based on UF/m² (lower is better)."""
        listing = context.listing
        reasons = []

        uf_per_m2 = context.uf_per_m2
        if not uf_per_m2:
            return StrategyScore(
                strategy=self.strategy_type,
                score=0,
                reasons=[ScoreReason(
                    feature="uf_per_m2",
                    description="Cannot calculate UF/m²",
                    contribution=0,
                )],
            )

        # Score based on UF/m² ranges
        # Lower is better - typical range 40-120 UF/m²
        if uf_per_m2 < 35:
            base_score = 100
        elif uf_per_m2 < 45:
            base_score = 90
        elif uf_per_m2 < 55:
            base_score = 75
        elif uf_per_m2 < 65:
            base_score = 60
        elif uf_per_m2 < 80:
            base_score = 45
        elif uf_per_m2 < 100:
            base_score = 30
        else:
            base_score = 15

        reasons.append(ScoreReason(
            feature="uf_per_m2",
            description=f"Price per m² is {uf_per_m2:.1f} UF",
            contribution=base_score * 0.7,
            raw_value=f"{uf_per_m2:.1f} UF/m²",
        ))

        # Compare to comuna median if available
        if context.comps_stats and context.comps_stats.median_uf_per_m2:
            median = float(context.comps_stats.median_uf_per_m2)
            diff_percent = ((median - uf_per_m2) / median) * 100

            if diff_percent > 20:
                bonus = 20
                desc = f"Significantly below comuna median ({diff_percent:.1f}% lower)"
            elif diff_percent > 10:
                bonus = 12
                desc = f"Below comuna median ({diff_percent:.1f}% lower)"
            elif diff_percent > 0:
                bonus = 5
                desc = f"Slightly below comuna median ({diff_percent:.1f}% lower)"
            elif diff_percent > -10:
                bonus = 0
                desc = f"Near comuna median"
            else:
                bonus = -10
                desc = f"Above comuna median ({-diff_percent:.1f}% higher)"

            base_score += bonus
            reasons.append(ScoreReason(
                feature="vs_comuna_median",
                description=desc,
                contribution=bonus,
                raw_value=f"{median:.1f} UF/m² median",
            ))

        # Bonus for desirable location at low UF/m²
        high_demand = self.settings.scoring.high_demand_comunas
        if listing.comuna and listing.comuna in high_demand:
            location_bonus = 10
            base_score += location_bonus
            reasons.append(ScoreReason(
                feature="high_demand_location",
                description=f"{listing.comuna} is a high-demand area",
                contribution=location_bonus,
                raw_value=listing.comuna,
            ))

        return StrategyScore(
            strategy=self.strategy_type,
            score=self._clamp_score(base_score),
            reasons=sorted(reasons, key=lambda r: abs(r.contribution), reverse=True)[:5],
            uf_per_m2=Decimal(str(round(uf_per_m2, 2))),
        )


class RenovationValueAddStrategy(BaseStrategy):
    """Strategy: Find properties with renovation/value-add potential."""

    strategy_type = InvestmentStrategy.RENOVATION_VALUE_ADD

    def score(self, context: ScoringContext) -> StrategyScore:
        """Score based on renovation potential."""
        listing = context.listing
        reasons = []
        base_score = 40  # Neutral starting point

        # Check condition
        if listing.condition == PropertyCondition.TO_REMODEL.value:
            base_score += 30
            reasons.append(ScoreReason(
                feature="condition",
                description="Marked as 'to remodel' - clear renovation candidate",
                contribution=30,
                raw_value="To Remodel",
            ))
        elif listing.condition == PropertyCondition.FAIR.value:
            base_score += 20
            reasons.append(ScoreReason(
                feature="condition",
                description="Fair condition - likely needs updates",
                contribution=20,
                raw_value="Fair",
            ))
        elif listing.condition in [PropertyCondition.GOOD.value, PropertyCondition.UNKNOWN.value]:
            base_score += 5
            reasons.append(ScoreReason(
                feature="condition",
                description="Good/unknown condition - may have hidden potential",
                contribution=5,
                raw_value=listing.condition,
            ))

        # Check year built
        if listing.year_built:
            import datetime
            age = datetime.datetime.now().year - listing.year_built
            if age > 40:
                age_bonus = 20
                desc = f"Building is {age} years old - likely outdated finishes"
            elif age > 25:
                age_bonus = 15
                desc = f"Building is {age} years old - may need updates"
            elif age > 15:
                age_bonus = 5
                desc = f"Building is {age} years old"
            else:
                age_bonus = -10
                desc = f"Relatively new building ({age} years)"

            base_score += age_bonus
            reasons.append(ScoreReason(
                feature="building_age",
                description=desc,
                contribution=age_bonus,
                raw_value=f"Built {listing.year_built}",
            ))

        # Check description for renovation keywords
        if listing.description_raw:
            desc_lower = listing.description_raw.lower()
            keywords_found = []

            for keyword in Selectors.RENOVATION_KEYWORDS:
                if keyword in desc_lower:
                    keywords_found.append(keyword)

            if keywords_found:
                keyword_bonus = min(15, len(keywords_found) * 5)
                base_score += keyword_bonus
                reasons.append(ScoreReason(
                    feature="description_keywords",
                    description=f"Found renovation keywords: {', '.join(keywords_found[:3])}",
                    contribution=keyword_bonus,
                    raw_value=", ".join(keywords_found),
                ))

        # Check if underpriced (good for renovation ROI)
        uf_per_m2 = context.uf_per_m2
        if uf_per_m2 and context.comps_stats and context.comps_stats.median_uf_per_m2:
            median = float(context.comps_stats.median_uf_per_m2)
            if uf_per_m2 < median * 0.85:
                underpriced_bonus = 15
                base_score += underpriced_bonus
                reasons.append(ScoreReason(
                    feature="underpriced",
                    description="Priced below market - good renovation ROI potential",
                    contribution=underpriced_bonus,
                    raw_value=f"{uf_per_m2:.1f} vs {median:.1f} UF/m²",
                ))

        # Bonus for good location (renovation makes more sense)
        high_demand = self.settings.scoring.high_demand_comunas
        if listing.comuna and listing.comuna in high_demand:
            location_bonus = 10
            base_score += location_bonus
            reasons.append(ScoreReason(
                feature="location",
                description=f"High-demand location ({listing.comuna}) improves renovation ROI",
                contribution=location_bonus,
                raw_value=listing.comuna,
            ))

        # Estimate renovation budget
        reno_cost_map = self.settings.scoring.renovation_cost_by_condition
        condition_key = listing.condition if listing.condition else "unknown"
        cost_per_m2 = reno_cost_map.get(condition_key, 150000)

        reno_budget = None
        if listing.usable_area_m2:
            reno_budget = int(float(listing.usable_area_m2) * cost_per_m2)

        return StrategyScore(
            strategy=self.strategy_type,
            score=self._clamp_score(base_score),
            reasons=sorted(reasons, key=lambda r: abs(r.contribution), reverse=True)[:5],
            uf_per_m2=listing.uf_per_m2_usable,
            renovation_budget_estimate_clp=reno_budget,
        )


class BestRentalYieldStrategy(BaseStrategy):
    """Strategy: Find properties with best rental yield potential."""

    strategy_type = InvestmentStrategy.BEST_RENTAL_YIELD

    def score(self, context: ScoringContext) -> StrategyScore:
        """Score based on estimated rental yield."""
        listing = context.listing
        reasons = []

        if not listing.price_uf or not listing.usable_area_m2:
            return StrategyScore(
                strategy=self.strategy_type,
                score=0,
                reasons=[ScoreReason(
                    feature="data",
                    description="Missing price or area data",
                    contribution=0,
                )],
            )

        # Estimate monthly rent
        rent_rates = self.settings.scoring.rent_uf_per_m2_by_comuna
        default_rate = self.settings.scoring.default_rent_uf_per_m2

        rent_rate = float(rent_rates.get(listing.comuna, default_rate))
        area = float(listing.usable_area_m2)
        price_uf = float(listing.price_uf)

        # Adjust rent rate based on bedrooms
        if listing.bedrooms:
            if listing.bedrooms == 1:
                rent_rate *= 1.1  # Studios/1BR have higher per-m² rent
            elif listing.bedrooms >= 3:
                rent_rate *= 0.9  # Larger units have lower per-m² rent

        estimated_monthly_rent_uf = area * rent_rate
        annual_rent_uf = estimated_monthly_rent_uf * 12

        # Calculate gross yield
        gross_yield = (annual_rent_uf / price_uf) * 100

        # Estimate net yield (after expenses)
        monthly_expenses = 0
        if listing.gastos_comunes_clp:
            # Convert to UF (approximate)
            monthly_expenses = listing.gastos_comunes_clp / 37800

        annual_expenses = monthly_expenses * 12
        # Add estimated maintenance, vacancy (10% of rent)
        annual_expenses += annual_rent_uf * 0.10

        net_annual = annual_rent_uf - annual_expenses
        net_yield = (net_annual / price_uf) * 100

        # Score based on gross yield
        if gross_yield > 7:
            base_score = 100
        elif gross_yield > 6:
            base_score = 85
        elif gross_yield > 5:
            base_score = 70
        elif gross_yield > 4.5:
            base_score = 55
        elif gross_yield > 4:
            base_score = 40
        elif gross_yield > 3.5:
            base_score = 25
        else:
            base_score = 10

        reasons.append(ScoreReason(
            feature="gross_yield",
            description=f"Estimated gross yield: {gross_yield:.2f}%",
            contribution=base_score * 0.6,
            raw_value=f"{gross_yield:.2f}%",
        ))

        reasons.append(ScoreReason(
            feature="net_yield",
            description=f"Estimated net yield: {net_yield:.2f}%",
            contribution=base_score * 0.2,
            raw_value=f"{net_yield:.2f}%",
        ))

        # Bonus for rental-friendly characteristics
        # Small/medium units rent faster
        if listing.bedrooms and listing.bedrooms in [1, 2]:
            bonus = 10
            base_score += bonus
            reasons.append(ScoreReason(
                feature="unit_size",
                description=f"{listing.bedrooms}BR units have high rental demand",
                contribution=bonus,
                raw_value=f"{listing.bedrooms} bedroom(s)",
            ))

        # Furnished units command premium
        if listing.is_furnished:
            bonus = 5
            base_score += bonus
            reasons.append(ScoreReason(
                feature="furnished",
                description="Furnished - can charge rental premium",
                contribution=bonus,
                raw_value="Yes",
            ))

        # Good amenities for renters
        renter_amenities = 0
        if listing.has_gym:
            renter_amenities += 1
        if listing.has_pool:
            renter_amenities += 1
        if listing.has_security:
            renter_amenities += 1

        if renter_amenities >= 2:
            bonus = 5
            base_score += bonus
            reasons.append(ScoreReason(
                feature="amenities",
                description="Good amenities for rental appeal",
                contribution=bonus,
                raw_value=f"{renter_amenities} key amenities",
            ))

        # Convert rent to CLP for display
        estimated_rent_clp = int(estimated_monthly_rent_uf * 37800)

        return StrategyScore(
            strategy=self.strategy_type,
            score=self._clamp_score(base_score),
            reasons=sorted(reasons, key=lambda r: abs(r.contribution), reverse=True)[:5],
            uf_per_m2=listing.uf_per_m2_usable,
            estimated_monthly_rent_clp=estimated_rent_clp,
            gross_yield_percent=Decimal(str(round(gross_yield, 2))),
            net_yield_percent=Decimal(str(round(net_yield, 2))),
        )


class BestLiquidityStrategy(BaseStrategy):
    """Strategy: Find properties that can sell quickly (high demand)."""

    strategy_type = InvestmentStrategy.BEST_LIQUIDITY

    def score(self, context: ScoringContext) -> StrategyScore:
        """Score based on expected liquidity/demand."""
        listing = context.listing
        reasons = []
        base_score = 50  # Neutral starting point

        # Location is key for liquidity
        high_demand = self.settings.scoring.high_demand_comunas
        if listing.comuna:
            if listing.comuna in high_demand[:3]:  # Top 3 comunas
                bonus = 25
                desc = f"Premium location ({listing.comuna})"
            elif listing.comuna in high_demand:
                bonus = 15
                desc = f"High-demand location ({listing.comuna})"
            else:
                bonus = 0
                desc = f"Standard location ({listing.comuna})"

            base_score += bonus
            reasons.append(ScoreReason(
                feature="location",
                description=desc,
                contribution=bonus,
                raw_value=listing.comuna,
            ))

        # Metro proximity (if available)
        if listing.distance_to_metro_m is not None:
            threshold = self.settings.scoring.metro_proximity_bonus_meters
            if listing.distance_to_metro_m <= threshold:
                bonus = 15
                base_score += bonus
                reasons.append(ScoreReason(
                    feature="metro",
                    description=f"Near metro ({listing.distance_to_metro_m}m)",
                    contribution=bonus,
                    raw_value=f"{listing.distance_to_metro_m}m",
                ))

        # Unit size sweet spot (2BR, 50-80m² most liquid)
        if listing.bedrooms == 2:
            bonus = 10
            base_score += bonus
            reasons.append(ScoreReason(
                feature="bedrooms",
                description="2BR units have highest demand",
                contribution=bonus,
                raw_value="2",
            ))
        elif listing.bedrooms in [1, 3]:
            bonus = 5
            base_score += bonus
            reasons.append(ScoreReason(
                feature="bedrooms",
                description=f"{listing.bedrooms}BR - good demand",
                contribution=bonus,
                raw_value=str(listing.bedrooms),
            ))

        # Area sweet spot
        if listing.usable_area_m2:
            area = float(listing.usable_area_m2)
            if 50 <= area <= 80:
                bonus = 10
                desc = f"Ideal size ({area:.0f}m²) for resale"
            elif 40 <= area <= 100:
                bonus = 5
                desc = f"Good size ({area:.0f}m²) for market"
            else:
                bonus = -5
                desc = f"Less standard size ({area:.0f}m²)"

            base_score += bonus
            reasons.append(ScoreReason(
                feature="area",
                description=desc,
                contribution=bonus,
                raw_value=f"{area:.0f}m²",
            ))

        # Price point liquidity (mid-range sells faster)
        if listing.price_uf:
            price = float(listing.price_uf)
            if 3000 <= price <= 6000:
                bonus = 10
                desc = "Price in high-demand range"
            elif 2000 <= price <= 8000:
                bonus = 5
                desc = "Price in accessible range"
            elif price > 15000:
                bonus = -10
                desc = "High price point limits buyers"
            else:
                bonus = 0
                desc = "Standard price point"

            base_score += bonus
            reasons.append(ScoreReason(
                feature="price_range",
                description=desc,
                contribution=bonus,
                raw_value=f"{price:,.0f} UF",
            ))

        # Key amenities for resale
        if listing.has_parking := (listing.parking_spots and listing.parking_spots > 0):
            bonus = 10
            base_score += bonus
            reasons.append(ScoreReason(
                feature="parking",
                description="Has parking - essential for resale",
                contribution=bonus,
                raw_value=f"{listing.parking_spots} spot(s)",
            ))

        if listing.has_bodega:
            bonus = 5
            base_score += bonus
            reasons.append(ScoreReason(
                feature="storage",
                description="Has storage (bodega)",
                contribution=bonus,
                raw_value="Yes",
            ))

        # Days on market penalty (if available)
        if listing.days_on_market is not None:
            if listing.days_on_market > 180:
                penalty = 15
                desc = "Long time on market (>180 days)"
            elif listing.days_on_market > 90:
                penalty = 8
                desc = "Extended time on market"
            elif listing.days_on_market < 14:
                penalty = -5  # Bonus for new listing
                desc = "Fresh listing"
            else:
                penalty = 0
                desc = "Normal market time"

            base_score -= penalty
            reasons.append(ScoreReason(
                feature="days_on_market",
                description=desc,
                contribution=-penalty,
                raw_value=f"{listing.days_on_market} days",
            ))

        return StrategyScore(
            strategy=self.strategy_type,
            score=self._clamp_score(base_score),
            reasons=sorted(reasons, key=lambda r: abs(r.contribution), reverse=True)[:5],
            uf_per_m2=listing.uf_per_m2_usable,
        )


class UnderpricedVsCompsStrategy(BaseStrategy):
    """Strategy: Find properties priced below comparable market values."""

    strategy_type = InvestmentStrategy.UNDERPRICED_VS_COMPS

    def score(self, context: ScoringContext) -> StrategyScore:
        """Score based on price vs comparable listings."""
        listing = context.listing
        reasons = []

        uf_per_m2 = context.uf_per_m2
        if not uf_per_m2:
            return StrategyScore(
                strategy=self.strategy_type,
                score=0,
                reasons=[ScoreReason(
                    feature="data",
                    description="Cannot calculate UF/m²",
                    contribution=0,
                )],
            )

        comps = context.comps_stats
        if not comps or not comps.median_uf_per_m2:
            # No comps available - neutral score
            return StrategyScore(
                strategy=self.strategy_type,
                score=50,
                reasons=[ScoreReason(
                    feature="comps",
                    description="No comparable data available for scoring",
                    contribution=0,
                )],
                uf_per_m2=Decimal(str(round(uf_per_m2, 2))),
            )

        median = float(comps.median_uf_per_m2)
        q25 = float(comps.q25_uf_per_m2) if comps.q25_uf_per_m2 else median * 0.85
        q75 = float(comps.q75_uf_per_m2) if comps.q75_uf_per_m2 else median * 1.15

        # Calculate how underpriced (negative = overpriced)
        diff_from_median = ((median - uf_per_m2) / median) * 100

        # Score based on position in distribution
        if uf_per_m2 < q25:
            # In bottom quartile - potentially great deal
            base_score = 85 + min(15, diff_from_median)
            desc = f"In bottom 25% of market ({uf_per_m2:.1f} vs Q25 {q25:.1f} UF/m²)"
        elif uf_per_m2 < median:
            # Below median - good deal
            base_score = 60 + (diff_from_median * 2)
            desc = f"Below median ({diff_from_median:.1f}% under)"
        elif uf_per_m2 < q75:
            # Above median but below Q75 - fair
            base_score = 40 - ((-diff_from_median) * 1.5)
            desc = f"Slightly above median ({-diff_from_median:.1f}% over)"
        else:
            # Above Q75 - overpriced
            base_score = 20 - min(20, (-diff_from_median))
            desc = f"In top 25% - premium pricing"

        reasons.append(ScoreReason(
            feature="vs_median",
            description=desc,
            contribution=base_score * 0.5,
            raw_value=f"{diff_from_median:+.1f}%",
        ))

        reasons.append(ScoreReason(
            feature="market_position",
            description=f"Market: {comps.listing_count} comps, median {median:.1f} UF/m²",
            contribution=0,
            raw_value=f"n={comps.listing_count}",
        ))

        # Additional factors that might explain "underpricing"
        # (Could be legitimate undervalue or there's a reason)

        # Check if condition might explain low price
        if listing.condition in [PropertyCondition.TO_REMODEL.value, PropertyCondition.FAIR.value]:
            adjustment = -10
            base_score += adjustment
            reasons.append(ScoreReason(
                feature="condition_discount",
                description="Lower price may reflect condition",
                contribution=adjustment,
                raw_value=listing.condition,
            ))

        # Bonus if underpriced AND in good location
        high_demand = self.settings.scoring.high_demand_comunas
        if listing.comuna in high_demand and diff_from_median > 10:
            bonus = 10
            base_score += bonus
            reasons.append(ScoreReason(
                feature="location_value",
                description=f"Underpriced in premium location ({listing.comuna})",
                contribution=bonus,
                raw_value=listing.comuna,
            ))

        # Compute underpriced percentage for output
        underpriced_pct = Decimal(str(round(diff_from_median, 2)))

        return StrategyScore(
            strategy=self.strategy_type,
            score=self._clamp_score(base_score),
            reasons=sorted(reasons, key=lambda r: abs(r.contribution), reverse=True)[:5],
            uf_per_m2=Decimal(str(round(uf_per_m2, 2))),
            underpriced_percent=underpriced_pct,
        )


# Strategy registry
STRATEGIES = {
    InvestmentStrategy.CHEAPEST_ABSOLUTE: CheapestAbsoluteStrategy,
    InvestmentStrategy.LOWEST_UF_PER_M2: LowestUFPerM2Strategy,
    InvestmentStrategy.RENOVATION_VALUE_ADD: RenovationValueAddStrategy,
    InvestmentStrategy.BEST_RENTAL_YIELD: BestRentalYieldStrategy,
    InvestmentStrategy.BEST_LIQUIDITY: BestLiquidityStrategy,
    InvestmentStrategy.UNDERPRICED_VS_COMPS: UnderpricedVsCompsStrategy,
}
