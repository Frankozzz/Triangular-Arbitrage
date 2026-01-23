"""SQLAlchemy database models for persistent storage."""

from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    """Base class for all database models."""
    pass


class ListingDB(Base):
    """Database model for property listings."""

    __tablename__ = "listings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    listing_id = Column(String(100), unique=True, nullable=False, index=True)
    url = Column(String(500), nullable=False)
    title = Column(String(500), nullable=False)

    # Pricing
    price_uf = Column(Numeric(12, 2))
    price_clp = Column(Integer)
    price_original_currency = Column(String(10), default="UF")
    gastos_comunes_clp = Column(Integer)
    contribuciones_clp = Column(Integer)

    # Location
    address = Column(String(500))
    comuna = Column(String(100), index=True)
    city = Column(String(100))
    region = Column(String(100))
    latitude = Column(Float)
    longitude = Column(Float)

    # Property classification
    property_type = Column(String(50), default="apartment")
    operation_type = Column(String(50), default="sale")
    condition = Column(String(50), default="unknown")

    # Dimensions
    bedrooms = Column(Integer)
    bathrooms = Column(Integer)
    usable_area_m2 = Column(Numeric(10, 2))
    total_area_m2 = Column(Numeric(10, 2))
    terrace_area_m2 = Column(Numeric(10, 2))

    # Building info
    floor = Column(Integer)
    total_floors = Column(Integer)
    orientation = Column(String(20))
    year_built = Column(Integer)
    building_name = Column(String(200))

    # Parking & storage
    parking_spots = Column(Integer)
    has_bodega = Column(Boolean)
    bodega_area_m2 = Column(Numeric(10, 2))

    # Amenities
    has_elevator = Column(Boolean)
    has_pool = Column(Boolean)
    has_gym = Column(Boolean)
    has_security = Column(Boolean)
    has_quincho = Column(Boolean)
    has_sauna = Column(Boolean)
    has_playground = Column(Boolean)
    has_rooftop = Column(Boolean)
    has_laundry_room = Column(Boolean)
    is_furnished = Column(Boolean)
    has_air_conditioning = Column(Boolean)
    has_heating = Column(Boolean)
    amenities_raw = Column(JSON, default=list)

    # Description
    description_raw = Column(Text)
    description_cleaned = Column(Text)

    # Broker info
    broker_name = Column(String(200))
    broker_agency = Column(String(200))
    broker_phone = Column(String(50))
    is_owner_sale = Column(Boolean)

    # Media
    photos_count = Column(Integer)
    photo_urls = Column(JSON, default=list)
    has_video = Column(Boolean)
    has_virtual_tour = Column(Boolean)

    # Timestamps & market info
    publication_date = Column(DateTime)
    days_on_market = Column(Integer)
    last_price_change_date = Column(DateTime)
    previous_price_uf = Column(Numeric(12, 2))

    # Enrichment
    nearest_metro_station = Column(String(100))
    distance_to_metro_m = Column(Integer)
    walk_score = Column(Integer)

    # Computed fields (denormalized for query performance)
    uf_per_m2_usable = Column(Numeric(10, 2))
    uf_per_m2_total = Column(Numeric(10, 2))

    # Scraping metadata
    scraped_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    raw_html_path = Column(String(500))
    extraction_version = Column(String(20), default="1.0")
    is_active = Column(Boolean, default=True, index=True)

    # Relationships
    snapshots = relationship("ListingSnapshotDB", back_populates="listing", cascade="all, delete-orphan")
    scoring_results = relationship("ScoringResultDB", back_populates="listing", cascade="all, delete-orphan")

    # Indexes for common queries
    __table_args__ = (
        Index("ix_listings_comuna_price", "comuna", "price_uf"),
        Index("ix_listings_comuna_bedrooms", "comuna", "bedrooms"),
        Index("ix_listings_uf_per_m2", "uf_per_m2_usable"),
        Index("ix_listings_active_comuna", "is_active", "comuna"),
    )

    def update_computed_fields(self):
        """Update denormalized computed fields."""
        if self.price_uf and self.usable_area_m2 and self.usable_area_m2 > 0:
            self.uf_per_m2_usable = round(float(self.price_uf) / float(self.usable_area_m2), 2)
        if self.price_uf and self.total_area_m2 and self.total_area_m2 > 0:
            self.uf_per_m2_total = round(float(self.price_uf) / float(self.total_area_m2), 2)


class ListingSnapshotDB(Base):
    """Database model for listing snapshots (change tracking)."""

    __tablename__ = "listing_snapshots"

    id = Column(Integer, primary_key=True, autoincrement=True)
    listing_id = Column(String(100), ForeignKey("listings.listing_id"), nullable=False, index=True)
    snapshot_date = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Tracked fields
    price_uf = Column(Numeric(12, 2))
    price_clp = Column(Integer)
    days_on_market = Column(Integer)
    is_active = Column(Boolean, default=True)
    uf_per_m2_usable = Column(Numeric(10, 2))

    # Relationship
    listing = relationship("ListingDB", back_populates="snapshots")

    __table_args__ = (
        Index("ix_snapshots_listing_date", "listing_id", "snapshot_date"),
    )


class ScoringResultDB(Base):
    """Database model for scoring results."""

    __tablename__ = "scoring_results"

    id = Column(Integer, primary_key=True, autoincrement=True)
    listing_id = Column(String(100), ForeignKey("listings.listing_id"), nullable=False, index=True)
    scored_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Strategy scores (stored as JSON for flexibility)
    cheapest_absolute_score = Column(Float)
    cheapest_absolute_reasons = Column(JSON)

    lowest_uf_per_m2_score = Column(Float)
    lowest_uf_per_m2_reasons = Column(JSON)

    renovation_value_add_score = Column(Float)
    renovation_value_add_reasons = Column(JSON)

    best_rental_yield_score = Column(Float)
    best_rental_yield_reasons = Column(JSON)

    best_liquidity_score = Column(Float)
    best_liquidity_reasons = Column(JSON)

    underpriced_vs_comps_score = Column(Float)
    underpriced_vs_comps_reasons = Column(JSON)

    # Composite
    composite_score = Column(Float, index=True)
    composite_rank = Column(Integer)

    # Key metrics
    estimated_monthly_rent_clp = Column(Integer)
    gross_yield_percent = Column(Numeric(6, 2))
    net_yield_percent = Column(Numeric(6, 2))
    renovation_budget_estimate_clp = Column(Integer)
    underpriced_percent = Column(Numeric(6, 2))

    # Full results as JSON (for detailed analysis)
    full_results_json = Column(JSON)

    # Relationship
    listing = relationship("ListingDB", back_populates="scoring_results")

    __table_args__ = (
        Index("ix_scoring_listing_date", "listing_id", "scored_at"),
        Index("ix_scoring_composite", "composite_score", "scored_at"),
    )


class CrawlJobDB(Base):
    """Database model for tracking crawl jobs."""

    __tablename__ = "crawl_jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(String(100), unique=True, nullable=False, index=True)
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime)
    status = Column(String(50), default="running")  # running, completed, failed, cancelled

    # Job parameters
    search_params = Column(JSON)  # Filters used for this crawl
    target_comunas = Column(JSON)  # List of comunas targeted

    # Statistics
    pages_crawled = Column(Integer, default=0)
    listings_found = Column(Integer, default=0)
    listings_new = Column(Integer, default=0)
    listings_updated = Column(Integer, default=0)
    errors_count = Column(Integer, default=0)

    # Checkpointing
    last_page_crawled = Column(Integer)
    checkpoint_data = Column(JSON)  # For resuming interrupted jobs

    __table_args__ = (
        Index("ix_crawl_jobs_status_started", "status", "started_at"),
    )


class CompsStatisticsDB(Base):
    """Database model for comparable statistics by comuna/typology."""

    __tablename__ = "comps_statistics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    computed_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Grouping
    comuna = Column(String(100), nullable=False, index=True)
    bedrooms = Column(Integer)  # NULL means "all"
    bathrooms = Column(Integer)  # NULL means "all"
    area_min_m2 = Column(Numeric(10, 2))
    area_max_m2 = Column(Numeric(10, 2))

    # Statistics
    median_uf_per_m2 = Column(Numeric(10, 2))
    mean_uf_per_m2 = Column(Numeric(10, 2))
    std_uf_per_m2 = Column(Numeric(10, 2))
    q25_uf_per_m2 = Column(Numeric(10, 2))
    q75_uf_per_m2 = Column(Numeric(10, 2))
    min_uf_per_m2 = Column(Numeric(10, 2))
    max_uf_per_m2 = Column(Numeric(10, 2))
    listing_count = Column(Integer, default=0)

    __table_args__ = (
        UniqueConstraint(
            "comuna", "bedrooms", "bathrooms", "area_min_m2", "area_max_m2",
            name="uq_comps_group"
        ),
        Index("ix_comps_comuna_beds", "comuna", "bedrooms"),
    )
