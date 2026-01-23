"""Pydantic models for property listings with maximal schema."""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, HttpUrl, computed_field


class PropertyType(str, Enum):
    """Property type enumeration."""
    APARTMENT = "apartment"
    HOUSE = "house"
    STUDIO = "studio"
    PENTHOUSE = "penthouse"
    DUPLEX = "duplex"
    LOFT = "loft"
    OTHER = "other"


class OperationType(str, Enum):
    """Operation type enumeration."""
    SALE = "sale"
    RENT = "rent"
    RENT_TEMPORARY = "rent_temporary"


class PropertyCondition(str, Enum):
    """Property condition enumeration."""
    NEW = "new"
    EXCELLENT = "excellent"
    GOOD = "good"
    FAIR = "fair"
    TO_REMODEL = "to_remodel"
    IN_CONSTRUCTION = "in_construction"
    UNKNOWN = "unknown"


class ListingBase(BaseModel):
    """Base listing model with all captured fields."""

    # Core identifiers
    listing_id: str = Field(..., description="Unique listing ID from the portal")
    url: HttpUrl = Field(..., description="Full listing URL")
    title: str = Field(..., description="Listing title")

    # Pricing
    price_uf: Optional[Decimal] = Field(None, description="Price in UF (Unidad de Fomento)")
    price_clp: Optional[int] = Field(None, description="Price in Chilean Pesos")
    price_original_currency: str = Field("UF", description="Original currency of the listing")
    gastos_comunes_clp: Optional[int] = Field(None, description="Monthly common expenses in CLP")
    contribuciones_clp: Optional[int] = Field(None, description="Property tax (contribuciones) in CLP")

    # Location
    address: Optional[str] = Field(None, description="Street address if available")
    comuna: Optional[str] = Field(None, description="Comuna (district)")
    city: Optional[str] = Field(None, description="City name")
    region: Optional[str] = Field(None, description="Region name")
    latitude: Optional[float] = Field(None, description="Latitude coordinate")
    longitude: Optional[float] = Field(None, description="Longitude coordinate")

    # Property classification
    property_type: PropertyType = Field(PropertyType.APARTMENT, description="Type of property")
    operation_type: OperationType = Field(OperationType.SALE, description="Sale or rent")
    condition: PropertyCondition = Field(PropertyCondition.UNKNOWN, description="Property condition")

    # Dimensions
    bedrooms: Optional[int] = Field(None, ge=0, description="Number of bedrooms")
    bathrooms: Optional[int] = Field(None, ge=0, description="Number of bathrooms")
    usable_area_m2: Optional[Decimal] = Field(None, gt=0, description="Usable area in m²")
    total_area_m2: Optional[Decimal] = Field(None, gt=0, description="Total area in m²")
    terrace_area_m2: Optional[Decimal] = Field(None, ge=0, description="Terrace area in m²")

    # Building info
    floor: Optional[int] = Field(None, description="Floor number (0 for ground)")
    total_floors: Optional[int] = Field(None, ge=1, description="Total floors in building")
    orientation: Optional[str] = Field(None, description="Cardinal orientation (N, S, E, W, etc.)")
    year_built: Optional[int] = Field(None, ge=1900, le=2030, description="Year the building was constructed")
    building_name: Optional[str] = Field(None, description="Name of building/condo")

    # Parking & storage
    parking_spots: Optional[int] = Field(None, ge=0, description="Number of parking spots")
    has_bodega: Optional[bool] = Field(None, description="Has storage unit (bodega)")
    bodega_area_m2: Optional[Decimal] = Field(None, ge=0, description="Storage area in m²")

    # Amenities (boolean flags)
    has_elevator: Optional[bool] = Field(None, description="Building has elevator")
    has_pool: Optional[bool] = Field(None, description="Building has pool")
    has_gym: Optional[bool] = Field(None, description="Building has gym")
    has_security: Optional[bool] = Field(None, description="Building has security/doorman")
    has_quincho: Optional[bool] = Field(None, description="Has BBQ area (quincho)")
    has_sauna: Optional[bool] = Field(None, description="Building has sauna")
    has_playground: Optional[bool] = Field(None, description="Building has playground")
    has_rooftop: Optional[bool] = Field(None, description="Building has rooftop access")
    has_laundry_room: Optional[bool] = Field(None, description="Building has shared laundry")
    is_furnished: Optional[bool] = Field(None, description="Property is furnished")
    has_air_conditioning: Optional[bool] = Field(None, description="Has air conditioning")
    has_heating: Optional[bool] = Field(None, description="Has heating system")
    amenities_raw: Optional[list[str]] = Field(default_factory=list, description="Raw list of amenities")

    # Description
    description_raw: Optional[str] = Field(None, description="Raw description text")
    description_cleaned: Optional[str] = Field(None, description="Cleaned/normalized description")

    # Broker/seller info
    broker_name: Optional[str] = Field(None, description="Broker or seller name")
    broker_agency: Optional[str] = Field(None, description="Real estate agency name")
    broker_phone: Optional[str] = Field(None, description="Contact phone")
    is_owner_sale: Optional[bool] = Field(None, description="Direct owner sale (no broker)")

    # Media
    photos_count: Optional[int] = Field(None, ge=0, description="Number of photos")
    photo_urls: list[str] = Field(default_factory=list, description="List of photo URLs")
    has_video: Optional[bool] = Field(None, description="Listing has video tour")
    has_virtual_tour: Optional[bool] = Field(None, description="Listing has virtual tour")

    # Timestamps & market info
    publication_date: Optional[datetime] = Field(None, description="When listing was published")
    days_on_market: Optional[int] = Field(None, ge=0, description="Days since publication")
    last_price_change_date: Optional[datetime] = Field(None, description="Date of last price change")
    previous_price_uf: Optional[Decimal] = Field(None, description="Previous price if changed")

    # Enrichment data (derived from external sources)
    nearest_metro_station: Optional[str] = Field(None, description="Nearest metro station name")
    distance_to_metro_m: Optional[int] = Field(None, description="Distance to metro in meters")
    walk_score: Optional[int] = Field(None, ge=0, le=100, description="Walkability score")

    # Scraping metadata
    scraped_at: datetime = Field(default_factory=datetime.utcnow, description="When data was scraped")
    raw_html_path: Optional[str] = Field(None, description="Path to stored raw HTML")
    extraction_version: str = Field("1.0", description="Parser version used")

    model_config = {"from_attributes": True}


class Listing(ListingBase):
    """Full listing model with computed fields."""

    @computed_field
    @property
    def uf_per_m2_usable(self) -> Optional[Decimal]:
        """Calculate UF per usable m²."""
        if self.price_uf and self.usable_area_m2 and self.usable_area_m2 > 0:
            return round(self.price_uf / self.usable_area_m2, 2)
        return None

    @computed_field
    @property
    def uf_per_m2_total(self) -> Optional[Decimal]:
        """Calculate UF per total m²."""
        if self.price_uf and self.total_area_m2 and self.total_area_m2 > 0:
            return round(self.price_uf / self.total_area_m2, 2)
        return None

    @computed_field
    @property
    def is_potentially_underpriced(self) -> bool:
        """Flag if listing might be underpriced (simple heuristic)."""
        if self.uf_per_m2_usable is None:
            return False
        # Very simple heuristic - will be refined by scoring engine
        return self.uf_per_m2_usable < Decimal("50")

    @computed_field
    @property
    def renovation_keywords_found(self) -> bool:
        """Check if description suggests renovation opportunity."""
        if not self.description_raw:
            return False
        keywords = [
            "remodelar", "renovar", "pintar", "mejorar", "potencial",
            "oportunidad", "proyecto", "arreglar", "actualizar",
            "original", "antiguo", "clásico", "retro"
        ]
        desc_lower = self.description_raw.lower()
        return any(kw in desc_lower for kw in keywords)


class ListingCreate(ListingBase):
    """Model for creating a new listing."""
    pass


class ListingUpdate(BaseModel):
    """Model for updating listing fields."""

    price_uf: Optional[Decimal] = None
    price_clp: Optional[int] = None
    gastos_comunes_clp: Optional[int] = None
    condition: Optional[PropertyCondition] = None
    description_raw: Optional[str] = None
    description_cleaned: Optional[str] = None
    days_on_market: Optional[int] = None
    photos_count: Optional[int] = None
    photo_urls: Optional[list[str]] = None
    scraped_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ListingSnapshot(BaseModel):
    """Snapshot of listing at a point in time for change tracking."""

    id: Optional[int] = None
    listing_id: str
    snapshot_date: datetime = Field(default_factory=datetime.utcnow)

    # Fields that commonly change
    price_uf: Optional[Decimal] = None
    price_clp: Optional[int] = None
    days_on_market: Optional[int] = None
    is_active: bool = True

    # Computed at snapshot time
    uf_per_m2_usable: Optional[Decimal] = None

    model_config = {"from_attributes": True}


class ComparableGroup(BaseModel):
    """Group of comparable listings for analysis."""

    comuna: str
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    area_range_m2: tuple[Decimal, Decimal]

    median_uf_per_m2: Optional[Decimal] = None
    mean_uf_per_m2: Optional[Decimal] = None
    std_uf_per_m2: Optional[Decimal] = None
    q25_uf_per_m2: Optional[Decimal] = None
    q75_uf_per_m2: Optional[Decimal] = None
    listing_count: int = 0

    model_config = {"from_attributes": True}
