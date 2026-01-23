"""Application settings and configuration management."""

from decimal import Decimal
from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings


class CrawlerSettings(BaseModel):
    """Crawler configuration."""

    base_url: str = "https://www.portalinmobiliario.com"
    search_path: str = "/venta/departamento"

    # Rate limiting
    requests_per_second: float = 0.5  # 1 request every 2 seconds
    burst_size: int = 1
    jitter_range: tuple[float, float] = (0.5, 1.5)

    # Retries
    max_retries: int = 3
    retry_base_delay: float = 2.0
    retry_max_delay: float = 60.0

    # Pagination
    max_pages_per_search: int = 50
    results_per_page: int = 50

    # Checkpointing
    checkpoint_interval: int = 10  # Save checkpoint every N pages
    checkpoint_dir: Path = Path("data/checkpoints")

    # HTML storage
    store_raw_html: bool = False
    raw_html_dir: Path = Path("data/raw_html")


class ScrapingSettings(BaseModel):
    """Scraping/parsing configuration."""

    # Timeouts
    request_timeout: float = 30.0

    # User agent
    user_agent: str = (
        "PropertyScraperBot/1.0 (Educational/Research; "
        "respects robots.txt; contact@example.com)"
    )

    # Extraction
    extraction_version: str = "1.0"

    # Default comunas to scrape (can be overridden per job)
    default_comunas: list[str] = Field(default_factory=lambda: [
        "Providencia",
        "Las Condes",
        "Vitacura",
        "Ñuñoa",
        "Santiago",
        "La Reina",
        "Lo Barnechea",
        "Macul",
        "La Florida",
        "Peñalolén",
    ])

    # Search filters
    default_min_price_uf: Optional[int] = None
    default_max_price_uf: Optional[int] = None
    default_min_bedrooms: Optional[int] = None
    default_max_bedrooms: Optional[int] = None
    default_min_area_m2: Optional[int] = None
    default_max_area_m2: Optional[int] = None


class ScoringSettings(BaseModel):
    """Scoring engine configuration."""

    # Strategy weights (must sum to 1.0 or will be normalized)
    strategy_weights: dict[str, float] = Field(default_factory=lambda: {
        "cheapest_absolute": 1.0,
        "lowest_uf_per_m2": 1.5,
        "renovation_value_add": 1.2,
        "best_rental_yield": 1.5,
        "best_liquidity": 1.0,
        "underpriced_vs_comps": 2.0,
    })

    # Rental yield estimation
    default_rent_yield_percent: Decimal = Decimal("4.5")  # Annual gross yield
    rent_uf_per_m2_by_comuna: dict[str, Decimal] = Field(default_factory=lambda: {
        "Providencia": Decimal("0.30"),
        "Las Condes": Decimal("0.32"),
        "Vitacura": Decimal("0.35"),
        "Ñuñoa": Decimal("0.26"),
        "Santiago": Decimal("0.24"),
        "La Reina": Decimal("0.28"),
        "Lo Barnechea": Decimal("0.33"),
        "Macul": Decimal("0.22"),
        "La Florida": Decimal("0.20"),
        "Peñalolén": Decimal("0.19"),
    })
    default_rent_uf_per_m2: Decimal = Decimal("0.25")

    # Renovation costs (CLP per m²)
    renovation_cost_by_condition: dict[str, int] = Field(default_factory=lambda: {
        "to_remodel": 450000,
        "fair": 250000,
        "good": 100000,
        "excellent": 0,
        "new": 0,
        "unknown": 150000,
    })

    # Location scoring
    high_demand_comunas: list[str] = Field(default_factory=lambda: [
        "Providencia", "Las Condes", "Vitacura", "Ñuñoa",
        "Santiago", "La Reina", "Lo Barnechea"
    ])
    metro_proximity_bonus_meters: int = 500

    # Underpriced detection
    underpriced_threshold_percent: Decimal = Decimal("15")
    comp_area_tolerance_percent: Decimal = Decimal("20")


class DatabaseSettings(BaseModel):
    """Database configuration."""

    # SQLite (default for development)
    sqlite_path: Path = Path("data/property_scraper.db")

    # PostgreSQL (for production)
    postgres_host: Optional[str] = None
    postgres_port: int = 5432
    postgres_db: str = "property_scraper"
    postgres_user: Optional[str] = None
    postgres_password: Optional[str] = None

    # Connection settings
    pool_size: int = 5
    pool_max_overflow: int = 10

    @property
    def database_url(self) -> str:
        """Get database URL based on configuration."""
        if self.postgres_host and self.postgres_user:
            return (
                f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
                f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
            )
        return f"sqlite+aiosqlite:///{self.sqlite_path}"

    @property
    def sync_database_url(self) -> str:
        """Get synchronous database URL for migrations."""
        if self.postgres_host and self.postgres_user:
            return (
                f"postgresql://{self.postgres_user}:{self.postgres_password}"
                f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
            )
        return f"sqlite:///{self.sqlite_path}"


class ExportSettings(BaseModel):
    """Export configuration."""

    output_dir: Path = Path("data/exports")
    default_format: str = "csv"  # csv, parquet, json

    # CSV settings
    csv_delimiter: str = ","
    csv_quoting: int = 1  # QUOTE_MINIMAL

    # Parquet settings
    parquet_compression: str = "snappy"


class Settings(BaseSettings):
    """Main application settings."""

    # Environment
    env: str = "development"
    debug: bool = False
    log_level: str = "INFO"
    log_file: Optional[Path] = None

    # Data directory
    data_dir: Path = Path("data")

    # Sub-configurations
    crawler: CrawlerSettings = Field(default_factory=CrawlerSettings)
    scraping: ScrapingSettings = Field(default_factory=ScrapingSettings)
    scoring: ScoringSettings = Field(default_factory=ScoringSettings)
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    export: ExportSettings = Field(default_factory=ExportSettings)

    model_config = {
        "env_prefix": "PROPERTY_SCRAPER_",
        "env_nested_delimiter": "__",
    }

    def ensure_directories(self) -> None:
        """Create necessary directories."""
        dirs = [
            self.data_dir,
            self.crawler.checkpoint_dir,
            self.crawler.raw_html_dir,
            self.export.output_dir,
            self.database.sqlite_path.parent,
        ]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)


# Global settings instance
_settings: Optional[Settings] = None


def load_config(config_path: Optional[Path] = None) -> Settings:
    """Load configuration from YAML file and environment.

    Args:
        config_path: Path to YAML config file (optional)

    Returns:
        Settings instance
    """
    global _settings

    config_data = {}

    # Load from YAML if provided
    if config_path and config_path.exists():
        with open(config_path) as f:
            config_data = yaml.safe_load(f) or {}

    # Create settings (environment variables take precedence)
    _settings = Settings(**config_data)
    _settings.ensure_directories()

    return _settings


def get_settings() -> Settings:
    """Get current settings instance.

    Returns:
        Settings instance

    Raises:
        RuntimeError: If settings not initialized
    """
    global _settings

    if _settings is None:
        _settings = load_config()

    return _settings


def save_config(settings: Settings, config_path: Path) -> None:
    """Save configuration to YAML file.

    Args:
        settings: Settings instance
        config_path: Path to save YAML file
    """
    config_path.parent.mkdir(parents=True, exist_ok=True)

    # Convert to dict, handling Path and Decimal objects
    def convert_value(v):
        if isinstance(v, Path):
            return str(v)
        if isinstance(v, Decimal):
            return float(v)
        if isinstance(v, dict):
            return {k: convert_value(val) for k, val in v.items()}
        if isinstance(v, list):
            return [convert_value(item) for item in v]
        return v

    config_dict = convert_value(settings.model_dump())

    with open(config_path, "w") as f:
        yaml.dump(config_dict, f, default_flow_style=False, sort_keys=False)
