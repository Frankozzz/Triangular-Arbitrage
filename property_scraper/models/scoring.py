"""Scoring and strategy models for investment analysis."""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class InvestmentStrategy(str, Enum):
    """Available investment strategies."""
    CHEAPEST_ABSOLUTE = "cheapest_absolute"
    LOWEST_UF_PER_M2 = "lowest_uf_per_m2"
    RENOVATION_VALUE_ADD = "renovation_value_add"
    BEST_RENTAL_YIELD = "best_rental_yield"
    BEST_LIQUIDITY = "best_liquidity"
    UNDERPRICED_VS_COMPS = "underpriced_vs_comps"


class ScoreReason(BaseModel):
    """Individual reason contributing to a score."""

    feature: str = Field(..., description="Feature name that contributed to score")
    description: str = Field(..., description="Human-readable explanation")
    contribution: float = Field(..., description="Points contributed (can be negative)")
    raw_value: Optional[str] = Field(None, description="The actual value of the feature")

    model_config = {"from_attributes": True}


class StrategyScore(BaseModel):
    """Score for a single strategy on a single listing."""

    strategy: InvestmentStrategy
    score: float = Field(..., ge=0, le=100, description="Score from 0-100")
    rank: Optional[int] = Field(None, ge=1, description="Rank within strategy results")
    reasons: list[ScoreReason] = Field(default_factory=list, description="Top contributing factors")

    # Strategy-specific computed metrics
    uf_per_m2: Optional[Decimal] = None
    estimated_monthly_rent_clp: Optional[int] = None
    gross_yield_percent: Optional[Decimal] = None
    net_yield_percent: Optional[Decimal] = None
    renovation_budget_estimate_clp: Optional[int] = None
    margin_after_costs_percent: Optional[Decimal] = None
    underpriced_percent: Optional[Decimal] = Field(
        None, description="How much below median comps (negative if above)"
    )

    model_config = {"from_attributes": True}


class ScoringResult(BaseModel):
    """Complete scoring result for a listing across all strategies."""

    id: Optional[int] = None
    listing_id: str
    scored_at: datetime = Field(default_factory=datetime.utcnow)

    # Individual strategy scores
    cheapest_absolute: Optional[StrategyScore] = None
    lowest_uf_per_m2: Optional[StrategyScore] = None
    renovation_value_add: Optional[StrategyScore] = None
    best_rental_yield: Optional[StrategyScore] = None
    best_liquidity: Optional[StrategyScore] = None
    underpriced_vs_comps: Optional[StrategyScore] = None

    # Aggregate score
    composite_score: Optional[float] = Field(None, description="Weighted average across strategies")
    composite_rank: Optional[int] = Field(None, description="Overall rank")

    # Key metrics summary
    summary_metrics: dict = Field(default_factory=dict, description="Key metrics for quick reference")

    model_config = {"from_attributes": True}

    def get_strategy_score(self, strategy: InvestmentStrategy) -> Optional[StrategyScore]:
        """Get score for a specific strategy."""
        strategy_map = {
            InvestmentStrategy.CHEAPEST_ABSOLUTE: self.cheapest_absolute,
            InvestmentStrategy.LOWEST_UF_PER_M2: self.lowest_uf_per_m2,
            InvestmentStrategy.RENOVATION_VALUE_ADD: self.renovation_value_add,
            InvestmentStrategy.BEST_RENTAL_YIELD: self.best_rental_yield,
            InvestmentStrategy.BEST_LIQUIDITY: self.best_liquidity,
            InvestmentStrategy.UNDERPRICED_VS_COMPS: self.underpriced_vs_comps,
        }
        return strategy_map.get(strategy)

    def get_top_strategies(self, n: int = 3) -> list[tuple[InvestmentStrategy, float]]:
        """Get top N strategies by score."""
        scores = []
        for strategy in InvestmentStrategy:
            strategy_score = self.get_strategy_score(strategy)
            if strategy_score:
                scores.append((strategy, strategy_score.score))
        scores.sort(key=lambda x: x[1], reverse=True)
        return scores[:n]


class StrategyConfig(BaseModel):
    """Configuration for a scoring strategy."""

    strategy: InvestmentStrategy
    enabled: bool = True
    weight: float = Field(1.0, ge=0, le=10, description="Weight in composite score")

    # Strategy-specific parameters
    params: dict = Field(default_factory=dict, description="Strategy-specific parameters")

    model_config = {"from_attributes": True}


class ScoringConfig(BaseModel):
    """Global scoring configuration."""

    strategies: list[StrategyConfig] = Field(default_factory=list)

    # Rental yield estimation parameters
    rent_estimation_method: str = Field("heuristic", description="Method for rent estimation")
    rent_uf_per_m2_by_comuna: dict[str, Decimal] = Field(
        default_factory=dict,
        description="Average monthly rent UF/m² by comuna"
    )

    # Renovation cost parameters
    renovation_cost_clp_per_m2_by_condition: dict[str, int] = Field(
        default_factory=lambda: {
            "to_remodel": 450000,  # Heavy renovation
            "fair": 250000,  # Moderate updates
            "good": 100000,  # Light refresh
            "excellent": 0,
            "new": 0,
        },
        description="Renovation cost estimate per m² by condition"
    )

    # Location scoring parameters
    high_demand_comunas: list[str] = Field(
        default_factory=lambda: [
            "Providencia", "Las Condes", "Vitacura", "Ñuñoa",
            "Santiago Centro", "La Reina", "Lo Barnechea"
        ],
        description="High-demand comunas for liquidity scoring"
    )

    metro_proximity_bonus_meters: int = Field(
        500, description="Distance in meters to get metro proximity bonus"
    )

    # Underpriced detection parameters
    underpriced_threshold_percent: Decimal = Field(
        Decimal("15"), description="Percent below median to flag as underpriced"
    )

    model_config = {"from_attributes": True}


class RankedListing(BaseModel):
    """A listing with its rank and score for display."""

    rank: int
    listing_id: str
    url: str
    title: str
    comuna: Optional[str]
    price_uf: Optional[Decimal]
    usable_area_m2: Optional[Decimal]
    bedrooms: Optional[int]
    bathrooms: Optional[int]

    strategy: InvestmentStrategy
    score: float
    top_reasons: list[str] = Field(default_factory=list, description="Top 5 reasons for rank")

    # Key metrics for this strategy
    uf_per_m2: Optional[Decimal] = None
    estimated_rent_clp: Optional[int] = None
    gross_yield_percent: Optional[Decimal] = None
    underpriced_percent: Optional[Decimal] = None

    model_config = {"from_attributes": True}


class StrategyRanking(BaseModel):
    """Ranking results for a single strategy."""

    strategy: InvestmentStrategy
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    total_listings_scored: int
    top_n: int

    rankings: list[RankedListing] = Field(default_factory=list)

    # Distribution stats
    score_mean: Optional[float] = None
    score_std: Optional[float] = None
    score_min: Optional[float] = None
    score_max: Optional[float] = None

    model_config = {"from_attributes": True}
