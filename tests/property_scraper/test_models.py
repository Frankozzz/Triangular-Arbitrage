"""Tests for data models."""

from decimal import Decimal

import pytest

from property_scraper.models.listing import (
    Listing,
    ListingCreate,
    PropertyCondition,
    PropertyType,
    OperationType,
)
from property_scraper.models.scoring import (
    InvestmentStrategy,
    ScoreReason,
    StrategyScore,
    ScoringResult,
)


class TestListingModels:
    """Tests for listing models."""

    def test_listing_create_minimal(self):
        """Test creating listing with minimal fields."""
        listing = ListingCreate(
            listing_id="MLC-123456",
            url="https://example.com/MLC-123456",
            title="Test Apartment",
        )
        assert listing.listing_id == "MLC-123456"
        assert listing.property_type == PropertyType.APARTMENT
        assert listing.operation_type == OperationType.SALE

    def test_listing_create_full(self):
        """Test creating listing with all fields."""
        listing = ListingCreate(
            listing_id="MLC-789012",
            url="https://example.com/MLC-789012",
            title="Beautiful 2BR Apartment",
            price_uf=Decimal("5000"),
            price_clp=189000000,
            comuna="Providencia",
            bedrooms=2,
            bathrooms=2,
            usable_area_m2=Decimal("65"),
            parking_spots=1,
            has_bodega=True,
            condition=PropertyCondition.GOOD,
        )
        assert listing.price_uf == Decimal("5000")
        assert listing.comuna == "Providencia"
        assert listing.bedrooms == 2
        assert listing.condition == PropertyCondition.GOOD

    def test_listing_computed_fields(self):
        """Test computed fields in Listing model."""
        listing = Listing(
            listing_id="MLC-111111",
            url="https://example.com/MLC-111111",
            title="Test",
            price_uf=Decimal("4000"),
            usable_area_m2=Decimal("80"),
            total_area_m2=Decimal("100"),
        )
        assert listing.uf_per_m2_usable == Decimal("50")
        assert listing.uf_per_m2_total == Decimal("40")

    def test_listing_renovation_keywords(self):
        """Test renovation keyword detection."""
        listing = Listing(
            listing_id="MLC-222222",
            url="https://example.com/MLC-222222",
            title="Test",
            description_raw="Departamento para remodelar con gran potencial",
        )
        assert listing.renovation_keywords_found is True

        listing2 = Listing(
            listing_id="MLC-333333",
            url="https://example.com/MLC-333333",
            title="Test",
            description_raw="Hermoso departamento nuevo a estrenar",
        )
        assert listing2.renovation_keywords_found is False


class TestScoringModels:
    """Tests for scoring models."""

    def test_score_reason(self):
        """Test ScoreReason model."""
        reason = ScoreReason(
            feature="price",
            description="Low price for the area",
            contribution=25.5,
            raw_value="3500 UF",
        )
        assert reason.feature == "price"
        assert reason.contribution == 25.5

    def test_strategy_score(self):
        """Test StrategyScore model."""
        score = StrategyScore(
            strategy=InvestmentStrategy.CHEAPEST_ABSOLUTE,
            score=85.5,
            reasons=[
                ScoreReason(
                    feature="price",
                    description="Below average",
                    contribution=40,
                ),
            ],
            uf_per_m2=Decimal("45"),
        )
        assert score.strategy == InvestmentStrategy.CHEAPEST_ABSOLUTE
        assert score.score == 85.5
        assert len(score.reasons) == 1

    def test_scoring_result(self):
        """Test ScoringResult model."""
        result = ScoringResult(
            listing_id="MLC-444444",
            cheapest_absolute=StrategyScore(
                strategy=InvestmentStrategy.CHEAPEST_ABSOLUTE,
                score=80,
                reasons=[],
            ),
            lowest_uf_per_m2=StrategyScore(
                strategy=InvestmentStrategy.LOWEST_UF_PER_M2,
                score=75,
                reasons=[],
            ),
            composite_score=77.5,
        )

        assert result.listing_id == "MLC-444444"
        assert result.composite_score == 77.5

        # Test get_strategy_score
        cheap_score = result.get_strategy_score(InvestmentStrategy.CHEAPEST_ABSOLUTE)
        assert cheap_score is not None
        assert cheap_score.score == 80

        # Test get_top_strategies
        top = result.get_top_strategies(2)
        assert len(top) == 2
        assert top[0][0] == InvestmentStrategy.CHEAPEST_ABSOLUTE


class TestInvestmentStrategy:
    """Tests for InvestmentStrategy enum."""

    def test_all_strategies_exist(self):
        """Test that all expected strategies are defined."""
        expected = [
            "cheapest_absolute",
            "lowest_uf_per_m2",
            "renovation_value_add",
            "best_rental_yield",
            "best_liquidity",
            "underpriced_vs_comps",
        ]
        actual = [s.value for s in InvestmentStrategy]
        assert actual == expected

    def test_strategy_from_string(self):
        """Test creating strategy from string value."""
        strategy = InvestmentStrategy("cheapest_absolute")
        assert strategy == InvestmentStrategy.CHEAPEST_ABSOLUTE
