"""Tests for normalizer module."""

from decimal import Decimal

import pytest

from property_scraper.normalizer.cleaner import (
    TextCleaner,
    clean_description,
    normalize_listing,
    detect_renovation_opportunity,
)
from property_scraper.models.listing import ListingCreate, PropertyCondition


class TestTextCleaner:
    """Tests for TextCleaner class."""

    def test_normalize_unicode(self):
        """Test unicode normalization."""
        text = "Depto en Ñuñoa"
        result = TextCleaner.normalize_unicode(text)
        assert "Ñ" in result

    def test_clean_whitespace(self):
        """Test whitespace cleaning."""
        text = "  Multiple   spaces\n\n\nand newlines  "
        result = TextCleaner.clean_whitespace(text)
        assert result == "Multiple spaces and newlines"

    def test_remove_html_entities(self):
        """Test HTML entity removal."""
        text = "Price: $100&nbsp;UF &amp; more"
        result = TextCleaner.remove_html_entities(text)
        assert result == "Price: $100 UF & more"

    def test_clean_text_combined(self):
        """Test combined text cleaning."""
        text = "  Hello&nbsp;World  \n\n Test  "
        result = TextCleaner.clean_text(text)
        assert result == "Hello World Test"

    def test_clean_text_none(self):
        """Test cleaning None input."""
        assert TextCleaner.clean_text(None) is None
        assert TextCleaner.clean_text("") is None

    def test_normalize_comuna(self):
        """Test comuna normalization."""
        assert TextCleaner.normalize_comuna("stgo centro") == "Santiago"
        assert TextCleaner.normalize_comuna("PROVIDENCIA") == "Providencia"
        assert TextCleaner.normalize_comuna("nunoa") == "Ñuñoa"
        assert TextCleaner.normalize_comuna("las condes") == "Las Condes"

    def test_extract_number(self):
        """Test number extraction."""
        assert TextCleaner.extract_number("3 dormitorios") == 3
        assert TextCleaner.extract_number("65.5 m²", allow_decimal=True) == 65.5
        assert TextCleaner.extract_number("no numbers") is None


class TestCleanDescription:
    """Tests for clean_description function."""

    def test_clean_description_basic(self):
        """Test basic description cleaning."""
        text = "Beautiful apartment!!!!\n\n\n\nGreat views???"
        result = clean_description(text)
        assert result == "Beautiful apartment!\n\nGreat views?"

    def test_clean_description_phone_redaction(self):
        """Test phone number redaction."""
        text = "Contact: +56 9 1234 5678 or 9876 5432"
        result = clean_description(text)
        assert "[teléfono]" in result
        assert "1234" not in result

    def test_clean_description_email_redaction(self):
        """Test email redaction."""
        text = "Email me at agent@realestate.cl for info"
        result = clean_description(text)
        assert "[email]" in result
        assert "@" not in result

    def test_clean_description_none(self):
        """Test cleaning None input."""
        assert clean_description(None) is None


class TestNormalizeListing:
    """Tests for normalize_listing function."""

    def test_normalize_listing_basic(self):
        """Test basic listing normalization."""
        listing = ListingCreate(
            listing_id="MLC-123",
            url="https://example.com/MLC-123",
            title="  Test  Apartment  ",
            comuna="stgo centro",
            description_raw="Great location!!!",
        )
        result = normalize_listing(listing)

        assert result.title == "Test Apartment"
        assert result.comuna == "Santiago"
        assert result.description_cleaned == "Great location!"

    def test_normalize_listing_validates_ranges(self):
        """Test that normalization validates numeric ranges."""
        listing = ListingCreate(
            listing_id="MLC-123",
            url="https://example.com/MLC-123",
            title="Test",
            bedrooms=25,  # Should be capped
            usable_area_m2=Decimal("5"),  # Too small, should be None
        )
        result = normalize_listing(listing)

        assert result.bedrooms == 20  # Capped
        assert result.usable_area_m2 is None  # Invalidated


class TestDetectRenovationOpportunity:
    """Tests for detect_renovation_opportunity function."""

    def test_detect_renovation_by_condition(self):
        """Test detection based on condition."""
        listing = ListingCreate(
            listing_id="MLC-123",
            url="https://example.com/MLC-123",
            title="Test",
            condition=PropertyCondition.TO_REMODEL,
        )
        is_opportunity, reasons = detect_renovation_opportunity(listing)

        assert is_opportunity is True
        assert any("remodel" in r.lower() for r in reasons)

    def test_detect_renovation_by_age(self):
        """Test detection based on building age."""
        listing = ListingCreate(
            listing_id="MLC-123",
            url="https://example.com/MLC-123",
            title="Test",
            year_built=1975,
        )
        is_opportunity, reasons = detect_renovation_opportunity(listing)

        assert is_opportunity is True
        assert any("years old" in r for r in reasons)

    def test_detect_renovation_by_keywords(self):
        """Test detection based on description keywords."""
        listing = ListingCreate(
            listing_id="MLC-123",
            url="https://example.com/MLC-123",
            title="Test",
            description_raw="Excelente oportunidad para remodelar",
        )
        is_opportunity, reasons = detect_renovation_opportunity(listing)

        assert is_opportunity is True
        assert any("remodelar" in r for r in reasons)

    def test_no_renovation_signals(self):
        """Test listing with no renovation signals."""
        listing = ListingCreate(
            listing_id="MLC-123",
            url="https://example.com/MLC-123",
            title="Test",
            condition=PropertyCondition.NEW,
            year_built=2023,
            photos_count=20,
            description_raw="Beautiful new apartment",
        )
        is_opportunity, reasons = detect_renovation_opportunity(listing)

        assert is_opportunity is False
