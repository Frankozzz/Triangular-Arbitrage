"""Tests for scoring engine and strategies."""

from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from property_scraper.models.database import ListingDB, CompsStatisticsDB
from property_scraper.models.scoring import InvestmentStrategy
from property_scraper.scoring.strategies import (
    ScoringContext,
    CheapestAbsoluteStrategy,
    LowestUFPerM2Strategy,
    RenovationValueAddStrategy,
    BestRentalYieldStrategy,
    BestLiquidityStrategy,
    UnderpricedVsCompsStrategy,
)


def create_mock_listing(**kwargs) -> ListingDB:
    """Create a mock listing with specified attributes."""
    listing = MagicMock(spec=ListingDB)
    defaults = {
        "listing_id": "MLC-123456",
        "url": "https://example.com/MLC-123456",
        "title": "Test Listing",
        "price_uf": Decimal("4000"),
        "price_clp": 151200000,
        "comuna": "Providencia",
        "bedrooms": 2,
        "bathrooms": 1,
        "usable_area_m2": Decimal("60"),
        "total_area_m2": Decimal("70"),
        "uf_per_m2_usable": Decimal("66.67"),
        "condition": "good",
        "year_built": 2010,
        "parking_spots": 1,
        "has_bodega": True,
        "has_elevator": True,
        "has_gym": True,
        "has_security": True,
        "has_pool": False,
        "is_furnished": False,
        "gastos_comunes_clp": 100000,
        "days_on_market": 30,
        "distance_to_metro_m": None,
        "description_raw": "Nice apartment in great location",
    }
    defaults.update(kwargs)
    for key, value in defaults.items():
        setattr(listing, key, value)
    return listing


def create_mock_comps(**kwargs) -> CompsStatisticsDB:
    """Create mock comparable statistics."""
    comps = MagicMock(spec=CompsStatisticsDB)
    defaults = {
        "comuna": "Providencia",
        "median_uf_per_m2": Decimal("70"),
        "mean_uf_per_m2": Decimal("72"),
        "q25_uf_per_m2": Decimal("60"),
        "q75_uf_per_m2": Decimal("85"),
        "listing_count": 50,
    }
    defaults.update(kwargs)
    for key, value in defaults.items():
        setattr(comps, key, value)
    return comps


class TestCheapestAbsoluteStrategy:
    """Tests for CheapestAbsoluteStrategy."""

    def test_very_cheap_listing(self):
        """Test scoring a very cheap listing."""
        strategy = CheapestAbsoluteStrategy()
        listing = create_mock_listing(price_uf=Decimal("1200"))
        context = ScoringContext(listing=listing)

        score = strategy.score(context)

        assert score.strategy == InvestmentStrategy.CHEAPEST_ABSOLUTE
        assert score.score >= 80  # Should be high for cheap price
        assert len(score.reasons) > 0

    def test_expensive_listing(self):
        """Test scoring an expensive listing."""
        strategy = CheapestAbsoluteStrategy()
        listing = create_mock_listing(price_uf=Decimal("20000"))
        context = ScoringContext(listing=listing)

        score = strategy.score(context)

        assert score.score <= 30  # Should be low for expensive price

    def test_no_price(self):
        """Test listing with no price."""
        strategy = CheapestAbsoluteStrategy()
        listing = create_mock_listing(price_uf=None)
        context = ScoringContext(listing=listing)

        score = strategy.score(context)

        assert score.score == 0


class TestLowestUFPerM2Strategy:
    """Tests for LowestUFPerM2Strategy."""

    def test_low_uf_per_m2(self):
        """Test listing with low UF/m²."""
        strategy = LowestUFPerM2Strategy()
        listing = create_mock_listing(
            price_uf=Decimal("2000"),
            usable_area_m2=Decimal("60"),
            uf_per_m2_usable=Decimal("33.33"),
        )
        context = ScoringContext(listing=listing)

        score = strategy.score(context)

        assert score.score >= 90  # Very low UF/m²
        assert score.uf_per_m2 is not None

    def test_with_comps_below_median(self):
        """Test scoring with comps - below median."""
        strategy = LowestUFPerM2Strategy()
        listing = create_mock_listing(
            uf_per_m2_usable=Decimal("55"),  # Below median of 70
        )
        comps = create_mock_comps()
        context = ScoringContext(listing=listing, comps_stats=comps)

        score = strategy.score(context)

        # Should get bonus for being below median
        assert any("below" in r.description.lower() or "median" in r.description.lower()
                   for r in score.reasons)


class TestRenovationValueAddStrategy:
    """Tests for RenovationValueAddStrategy."""

    def test_to_remodel_condition(self):
        """Test listing marked as 'to remodel'."""
        strategy = RenovationValueAddStrategy()
        listing = create_mock_listing(condition="to_remodel")
        context = ScoringContext(listing=listing)

        score = strategy.score(context)

        assert score.score >= 70
        assert any("remodel" in r.description.lower() for r in score.reasons)

    def test_old_building(self):
        """Test old building detection."""
        strategy = RenovationValueAddStrategy()
        listing = create_mock_listing(year_built=1975)
        context = ScoringContext(listing=listing)

        score = strategy.score(context)

        assert any("years old" in r.description.lower() for r in score.reasons)
        assert score.renovation_budget_estimate_clp is not None

    def test_renovation_keywords(self):
        """Test renovation keyword detection."""
        strategy = RenovationValueAddStrategy()
        listing = create_mock_listing(
            description_raw="Gran potencial para remodelar"
        )
        context = ScoringContext(listing=listing)

        score = strategy.score(context)

        assert any("keyword" in r.feature.lower() for r in score.reasons)


class TestBestRentalYieldStrategy:
    """Tests for BestRentalYieldStrategy."""

    def test_good_yield_listing(self):
        """Test listing with good rental yield potential."""
        strategy = BestRentalYieldStrategy()
        listing = create_mock_listing(
            price_uf=Decimal("3000"),
            usable_area_m2=Decimal("50"),
            bedrooms=2,
            comuna="Providencia",
        )
        context = ScoringContext(listing=listing)

        score = strategy.score(context)

        assert score.estimated_monthly_rent_clp is not None
        assert score.gross_yield_percent is not None
        assert score.net_yield_percent is not None

    def test_missing_data(self):
        """Test listing with missing data."""
        strategy = BestRentalYieldStrategy()
        listing = create_mock_listing(price_uf=None)
        context = ScoringContext(listing=listing)

        score = strategy.score(context)

        assert score.score == 0


class TestBestLiquidityStrategy:
    """Tests for BestLiquidityStrategy."""

    def test_high_demand_location(self):
        """Test listing in high-demand location."""
        strategy = BestLiquidityStrategy()
        listing = create_mock_listing(
            comuna="Providencia",
            bedrooms=2,
            usable_area_m2=Decimal("65"),
            price_uf=Decimal("4500"),
            parking_spots=1,
        )
        context = ScoringContext(listing=listing)

        score = strategy.score(context)

        assert score.score >= 60  # Good liquidity score
        assert any("location" in r.feature.lower() for r in score.reasons)

    def test_metro_proximity(self):
        """Test metro proximity bonus."""
        strategy = BestLiquidityStrategy()
        listing = create_mock_listing(distance_to_metro_m=300)
        context = ScoringContext(listing=listing)

        score = strategy.score(context)

        assert any("metro" in r.feature.lower() for r in score.reasons)

    def test_days_on_market_penalty(self):
        """Test days on market penalty."""
        strategy = BestLiquidityStrategy()
        listing = create_mock_listing(days_on_market=200)
        context = ScoringContext(listing=listing)

        score = strategy.score(context)

        assert any("market" in r.description.lower() and r.contribution < 0
                   for r in score.reasons)


class TestUnderpricedVsCompsStrategy:
    """Tests for UnderpricedVsCompsStrategy."""

    def test_underpriced_listing(self):
        """Test listing priced below comps."""
        strategy = UnderpricedVsCompsStrategy()
        listing = create_mock_listing(
            uf_per_m2_usable=Decimal("50"),  # Well below median of 70
        )
        comps = create_mock_comps(median_uf_per_m2=Decimal("70"))
        context = ScoringContext(listing=listing, comps_stats=comps)

        score = strategy.score(context)

        assert score.score >= 70
        assert score.underpriced_percent is not None
        assert float(score.underpriced_percent) > 0  # Positive = underpriced

    def test_overpriced_listing(self):
        """Test listing priced above comps."""
        strategy = UnderpricedVsCompsStrategy()
        listing = create_mock_listing(
            uf_per_m2_usable=Decimal("100"),  # Above median of 70
        )
        comps = create_mock_comps(median_uf_per_m2=Decimal("70"))
        context = ScoringContext(listing=listing, comps_stats=comps)

        score = strategy.score(context)

        assert score.score <= 40
        assert score.underpriced_percent is not None
        assert float(score.underpriced_percent) < 0  # Negative = overpriced

    def test_no_comps(self):
        """Test listing with no comparable data."""
        strategy = UnderpricedVsCompsStrategy()
        listing = create_mock_listing()
        context = ScoringContext(listing=listing, comps_stats=None)

        score = strategy.score(context)

        assert score.score == 50  # Neutral when no comps


class TestScoringContext:
    """Tests for ScoringContext."""

    def test_uf_per_m2_property(self):
        """Test uf_per_m2 property caching."""
        listing = create_mock_listing(uf_per_m2_usable=Decimal("65"))
        context = ScoringContext(listing=listing)

        # First access
        uf_m2 = context.uf_per_m2
        assert uf_m2 == 65.0

        # Should be cached
        assert context._uf_per_m2 == 65.0
