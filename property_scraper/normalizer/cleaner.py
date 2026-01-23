"""Data cleaning and normalization utilities."""

import re
import unicodedata
from decimal import Decimal
from typing import Optional

from property_scraper.models.listing import ListingCreate, PropertyCondition
from property_scraper.parser.selectors import Selectors
from property_scraper.utils.logging import get_logger

logger = get_logger(__name__)


class TextCleaner:
    """Text cleaning and normalization utilities."""

    # Chilean comuna name corrections
    COMUNA_CORRECTIONS = {
        "stgo centro": "Santiago",
        "santiago centro": "Santiago",
        "stgo": "Santiago",
        "prov": "Providencia",
        "provi": "Providencia",
        "las condes": "Las Condes",
        "nunoa": "Ñuñoa",
        "la florida": "La Florida",
        "penalolen": "Peñalolén",
        "lo barnechea": "Lo Barnechea",
        "la reina": "La Reina",
        "vitacura": "Vitacura",
        "san miguel": "San Miguel",
        "maipu": "Maipú",
        "puente alto": "Puente Alto",
    }

    @staticmethod
    def normalize_unicode(text: str) -> str:
        """Normalize unicode characters.

        Args:
            text: Input text

        Returns:
            Normalized text
        """
        if not text:
            return text
        # NFC normalization to composed form
        return unicodedata.normalize("NFC", text)

    @staticmethod
    def clean_whitespace(text: str) -> str:
        """Clean and normalize whitespace.

        Args:
            text: Input text

        Returns:
            Cleaned text
        """
        if not text:
            return text
        # Replace multiple spaces/newlines with single space
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    @staticmethod
    def remove_html_entities(text: str) -> str:
        """Remove HTML entities.

        Args:
            text: Input text

        Returns:
            Cleaned text
        """
        if not text:
            return text

        # Common HTML entities
        entities = {
            "&nbsp;": " ",
            "&amp;": "&",
            "&lt;": "<",
            "&gt;": ">",
            "&quot;": '"',
            "&#39;": "'",
            "&apos;": "'",
        }

        for entity, replacement in entities.items():
            text = text.replace(entity, replacement)

        # Remove any remaining HTML entities
        text = re.sub(r"&#?\w+;", "", text)
        return text

    @classmethod
    def clean_text(cls, text: Optional[str]) -> Optional[str]:
        """Apply all text cleaning operations.

        Args:
            text: Input text

        Returns:
            Cleaned text or None
        """
        if not text:
            return None

        text = cls.normalize_unicode(text)
        text = cls.remove_html_entities(text)
        text = cls.clean_whitespace(text)

        return text if text else None

    @classmethod
    def normalize_comuna(cls, comuna: Optional[str]) -> Optional[str]:
        """Normalize comuna name.

        Args:
            comuna: Raw comuna name

        Returns:
            Normalized comuna name
        """
        if not comuna:
            return None

        # Clean and normalize
        comuna = cls.clean_text(comuna)
        if not comuna:
            return None

        # Check corrections
        comuna_lower = comuna.lower().strip()
        if comuna_lower in cls.COMUNA_CORRECTIONS:
            return cls.COMUNA_CORRECTIONS[comuna_lower]

        # Title case with special handling
        # Keep "Lo" and "La" lowercase when in middle
        words = comuna.split()
        result = []
        for i, word in enumerate(words):
            if i > 0 and word.lower() in ["de", "del", "la", "las", "lo", "los"]:
                result.append(word.lower())
            else:
                result.append(word.capitalize())

        return " ".join(result)

    @staticmethod
    def extract_number(text: Optional[str], allow_decimal: bool = False) -> Optional[float]:
        """Extract a number from text.

        Args:
            text: Input text
            allow_decimal: Whether to allow decimal numbers

        Returns:
            Extracted number or None
        """
        if not text:
            return None

        # Clean text
        text = text.replace(".", "").replace(",", ".")

        if allow_decimal:
            match = re.search(r"(\d+(?:\.\d+)?)", text)
        else:
            match = re.search(r"(\d+)", text)

        if match:
            try:
                return float(match.group(1)) if allow_decimal else int(match.group(1))
            except ValueError:
                pass

        return None


def clean_description(text: Optional[str]) -> Optional[str]:
    """Clean and normalize description text.

    Args:
        text: Raw description

    Returns:
        Cleaned description
    """
    if not text:
        return None

    # Apply basic cleaning
    text = TextCleaner.clean_text(text)
    if not text:
        return None

    # Remove excessive punctuation
    text = re.sub(r"[!]{2,}", "!", text)
    text = re.sub(r"[?]{2,}", "?", text)
    text = re.sub(r"[.]{3,}", "...", text)

    # Remove phone numbers for privacy
    text = re.sub(r"\+?56\s*9?\s*\d{4}\s*\d{4}", "[teléfono]", text)
    text = re.sub(r"\d{4}[\s-]?\d{4}", "[teléfono]", text)

    # Remove email addresses for privacy
    text = re.sub(r"[\w.-]+@[\w.-]+\.\w+", "[email]", text)

    # Normalize line breaks
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def detect_renovation_opportunity(listing: ListingCreate) -> tuple[bool, list[str]]:
    """Detect if listing is a renovation opportunity.

    Args:
        listing: Listing to analyze

    Returns:
        Tuple of (is_opportunity, reasons)
    """
    reasons = []
    score = 0

    # Check condition
    if listing.condition == PropertyCondition.TO_REMODEL:
        score += 3
        reasons.append("Marked as 'to remodel'")
    elif listing.condition == PropertyCondition.FAIR:
        score += 2
        reasons.append("Condition marked as 'fair/regular'")

    # Check description for keywords
    if listing.description_raw:
        desc_lower = listing.description_raw.lower()
        for keyword in Selectors.RENOVATION_KEYWORDS:
            if keyword in desc_lower:
                score += 1
                reasons.append(f"Description mentions '{keyword}'")
                break  # Only count once

    # Check year built
    if listing.year_built:
        import datetime
        age = datetime.datetime.now().year - listing.year_built
        if age > 40:
            score += 2
            reasons.append(f"Building is {age} years old")
        elif age > 25:
            score += 1
            reasons.append(f"Building is {age} years old")

    # Check photos count (fewer photos might indicate less presentable state)
    if listing.photos_count is not None and listing.photos_count < 5:
        score += 1
        reasons.append("Few photos in listing")

    return score >= 2, reasons


def normalize_listing(listing: ListingCreate) -> ListingCreate:
    """Normalize all fields in a listing.

    Args:
        listing: Raw listing data

    Returns:
        Normalized listing
    """
    # Create copy of data
    data = listing.model_dump()

    # Clean text fields
    text_fields = [
        "title", "address", "description_raw",
        "broker_name", "broker_agency", "building_name",
    ]
    for field in text_fields:
        if field in data and data[field]:
            data[field] = TextCleaner.clean_text(data[field])

    # Normalize comuna
    if data.get("comuna"):
        data["comuna"] = TextCleaner.normalize_comuna(data["comuna"])

    # Clean description
    if data.get("description_raw"):
        data["description_cleaned"] = clean_description(data["description_raw"])

    # Validate numeric ranges
    if data.get("bedrooms") is not None:
        data["bedrooms"] = max(0, min(data["bedrooms"], 20))  # Cap at 20

    if data.get("bathrooms") is not None:
        data["bathrooms"] = max(0, min(data["bathrooms"], 20))

    if data.get("usable_area_m2") is not None:
        area = float(data["usable_area_m2"])
        if area < 10 or area > 2000:
            data["usable_area_m2"] = None  # Invalid

    if data.get("total_area_m2") is not None:
        area = float(data["total_area_m2"])
        if area < 10 or area > 5000:
            data["total_area_m2"] = None

    if data.get("year_built") is not None:
        import datetime
        year = data["year_built"]
        current_year = datetime.datetime.now().year
        if year < 1900 or year > current_year + 5:
            data["year_built"] = None

    if data.get("floor") is not None:
        floor = data["floor"]
        if floor < -5 or floor > 100:
            data["floor"] = None

    # Validate price (basic sanity check)
    if data.get("price_uf") is not None:
        price = float(data["price_uf"])
        if price < 100 or price > 500000:  # UF range for apartments
            logger.warning(f"Price {price} UF seems unusual for listing {data.get('listing_id')}")

    # Normalize orientation
    if data.get("orientation"):
        orientation = data["orientation"].upper().strip()
        orientation_map = {
            "NORTE": "N", "SUR": "S", "ESTE": "E", "OESTE": "O",
            "ORIENTE": "E", "PONIENTE": "O",
            "NORESTE": "NE", "NOROESTE": "NO", "SURESTE": "SE", "SUROESTE": "SO",
        }
        data["orientation"] = orientation_map.get(orientation, orientation)

    return ListingCreate(**data)


def compute_derived_fields(listing: ListingCreate) -> dict:
    """Compute derived/calculated fields.

    Args:
        listing: Normalized listing

    Returns:
        Dictionary of computed fields
    """
    computed = {}

    # UF per m²
    if listing.price_uf and listing.usable_area_m2:
        usable = float(listing.usable_area_m2)
        if usable > 0:
            computed["uf_per_m2_usable"] = round(float(listing.price_uf) / usable, 2)

    if listing.price_uf and listing.total_area_m2:
        total = float(listing.total_area_m2)
        if total > 0:
            computed["uf_per_m2_total"] = round(float(listing.price_uf) / total, 2)

    # Renovation opportunity
    is_reno, reno_reasons = detect_renovation_opportunity(listing)
    computed["is_renovation_candidate"] = is_reno
    computed["renovation_reasons"] = reno_reasons

    return computed
