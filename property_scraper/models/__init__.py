"""Data models for property listings."""

from property_scraper.models.listing import (
    Listing,
    ListingCreate,
    ListingUpdate,
    ListingSnapshot,
    PropertyType,
    OperationType,
    PropertyCondition,
)
from property_scraper.models.scoring import (
    StrategyScore,
    ScoringResult,
    ScoreReason,
    InvestmentStrategy,
)
from property_scraper.models.database import (
    Base,
    ListingDB,
    ListingSnapshotDB,
    ScoringResultDB,
)

__all__ = [
    "Listing",
    "ListingCreate",
    "ListingUpdate",
    "ListingSnapshot",
    "PropertyType",
    "OperationType",
    "PropertyCondition",
    "StrategyScore",
    "ScoringResult",
    "ScoreReason",
    "InvestmentStrategy",
    "Base",
    "ListingDB",
    "ListingSnapshotDB",
    "ScoringResultDB",
]
