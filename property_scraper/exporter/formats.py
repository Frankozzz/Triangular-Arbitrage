"""Export formats implementation."""

import csv
import json
from abc import ABC, abstractmethod
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional

from property_scraper.config import get_settings
from property_scraper.models.database import ListingDB
from property_scraper.models.scoring import InvestmentStrategy, RankedListing, StrategyRanking
from property_scraper.storage.database import get_db_manager
from property_scraper.storage.repository import ListingRepository, ScoringRepository
from property_scraper.utils.logging import get_logger

logger = get_logger(__name__)


def json_serializer(obj: Any) -> Any:
    """Custom JSON serializer for special types."""
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, Path):
        return str(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


class Exporter(ABC):
    """Base class for exporters."""

    def __init__(self, output_dir: Optional[Path] = None):
        """Initialize exporter.

        Args:
            output_dir: Output directory (default: from settings)
        """
        self.settings = get_settings()
        self.output_dir = output_dir or self.settings.export.output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @abstractmethod
    def export_listings(
        self,
        listings: list[ListingDB],
        filename: str,
    ) -> Path:
        """Export listings to file.

        Args:
            listings: List of listings to export
            filename: Output filename (without extension)

        Returns:
            Path to exported file
        """
        pass

    @abstractmethod
    def export_rankings(
        self,
        rankings: list[RankedListing],
        strategy: InvestmentStrategy,
        filename: str,
    ) -> Path:
        """Export rankings to file.

        Args:
            rankings: List of ranked listings
            strategy: Strategy used for ranking
            filename: Output filename (without extension)

        Returns:
            Path to exported file
        """
        pass

    def _listing_to_dict(self, listing: ListingDB) -> dict:
        """Convert listing to dictionary for export."""
        return {
            "listing_id": listing.listing_id,
            "url": listing.url,
            "title": listing.title,
            "price_uf": float(listing.price_uf) if listing.price_uf else None,
            "price_clp": listing.price_clp,
            "comuna": listing.comuna,
            "address": listing.address,
            "bedrooms": listing.bedrooms,
            "bathrooms": listing.bathrooms,
            "usable_area_m2": float(listing.usable_area_m2) if listing.usable_area_m2 else None,
            "total_area_m2": float(listing.total_area_m2) if listing.total_area_m2 else None,
            "uf_per_m2": float(listing.uf_per_m2_usable) if listing.uf_per_m2_usable else None,
            "parking_spots": listing.parking_spots,
            "has_bodega": listing.has_bodega,
            "floor": listing.floor,
            "year_built": listing.year_built,
            "condition": listing.condition,
            "has_elevator": listing.has_elevator,
            "has_pool": listing.has_pool,
            "has_gym": listing.has_gym,
            "has_security": listing.has_security,
            "gastos_comunes_clp": listing.gastos_comunes_clp,
            "broker_name": listing.broker_name,
            "broker_agency": listing.broker_agency,
            "photos_count": listing.photos_count,
            "days_on_market": listing.days_on_market,
            "publication_date": listing.publication_date.isoformat() if listing.publication_date else None,
            "scraped_at": listing.scraped_at.isoformat() if listing.scraped_at else None,
            "is_active": listing.is_active,
        }

    def _ranking_to_dict(self, ranking: RankedListing) -> dict:
        """Convert ranked listing to dictionary for export."""
        return {
            "rank": ranking.rank,
            "listing_id": ranking.listing_id,
            "url": ranking.url,
            "title": ranking.title,
            "comuna": ranking.comuna,
            "price_uf": float(ranking.price_uf) if ranking.price_uf else None,
            "usable_area_m2": float(ranking.usable_area_m2) if ranking.usable_area_m2 else None,
            "bedrooms": ranking.bedrooms,
            "bathrooms": ranking.bathrooms,
            "score": ranking.score,
            "uf_per_m2": float(ranking.uf_per_m2) if ranking.uf_per_m2 else None,
            "estimated_rent_clp": ranking.estimated_rent_clp,
            "gross_yield_percent": float(ranking.gross_yield_percent) if ranking.gross_yield_percent else None,
            "underpriced_percent": float(ranking.underpriced_percent) if ranking.underpriced_percent else None,
            "top_reasons": "; ".join(ranking.top_reasons) if ranking.top_reasons else "",
        }


class CSVExporter(Exporter):
    """Export data to CSV format."""

    def export_listings(
        self,
        listings: list[ListingDB],
        filename: str,
    ) -> Path:
        """Export listings to CSV."""
        output_path = self.output_dir / f"{filename}.csv"

        if not listings:
            logger.warning("No listings to export")
            return output_path

        # Convert to dictionaries
        rows = [self._listing_to_dict(l) for l in listings]

        # Write CSV
        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=rows[0].keys(),
                delimiter=self.settings.export.csv_delimiter,
            )
            writer.writeheader()
            writer.writerows(rows)

        logger.info(f"Exported {len(rows)} listings to {output_path}")
        return output_path

    def export_rankings(
        self,
        rankings: list[RankedListing],
        strategy: InvestmentStrategy,
        filename: str,
    ) -> Path:
        """Export rankings to CSV."""
        output_path = self.output_dir / f"{filename}_{strategy.value}.csv"

        if not rankings:
            logger.warning(f"No rankings to export for {strategy.value}")
            return output_path

        rows = [self._ranking_to_dict(r) for r in rankings]

        with open(output_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=rows[0].keys(),
                delimiter=self.settings.export.csv_delimiter,
            )
            writer.writeheader()
            writer.writerows(rows)

        logger.info(f"Exported {len(rows)} rankings to {output_path}")
        return output_path


class JSONExporter(Exporter):
    """Export data to JSON format."""

    def export_listings(
        self,
        listings: list[ListingDB],
        filename: str,
    ) -> Path:
        """Export listings to JSON."""
        output_path = self.output_dir / f"{filename}.json"

        rows = [self._listing_to_dict(l) for l in listings]

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "exported_at": datetime.utcnow().isoformat(),
                    "count": len(rows),
                    "listings": rows,
                },
                f,
                indent=2,
                default=json_serializer,
                ensure_ascii=False,
            )

        logger.info(f"Exported {len(rows)} listings to {output_path}")
        return output_path

    def export_rankings(
        self,
        rankings: list[RankedListing],
        strategy: InvestmentStrategy,
        filename: str,
    ) -> Path:
        """Export rankings to JSON."""
        output_path = self.output_dir / f"{filename}_{strategy.value}.json"

        rows = [self._ranking_to_dict(r) for r in rankings]

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "exported_at": datetime.utcnow().isoformat(),
                    "strategy": strategy.value,
                    "count": len(rows),
                    "rankings": rows,
                },
                f,
                indent=2,
                default=json_serializer,
                ensure_ascii=False,
            )

        logger.info(f"Exported {len(rows)} rankings to {output_path}")
        return output_path


class ParquetExporter(Exporter):
    """Export data to Parquet format."""

    def export_listings(
        self,
        listings: list[ListingDB],
        filename: str,
    ) -> Path:
        """Export listings to Parquet."""
        output_path = self.output_dir / f"{filename}.parquet"

        try:
            import pandas as pd
        except ImportError:
            logger.error("pandas required for Parquet export. Install with: pip install pandas pyarrow")
            raise

        rows = [self._listing_to_dict(l) for l in listings]
        df = pd.DataFrame(rows)

        df.to_parquet(
            output_path,
            compression=self.settings.export.parquet_compression,
            index=False,
        )

        logger.info(f"Exported {len(rows)} listings to {output_path}")
        return output_path

    def export_rankings(
        self,
        rankings: list[RankedListing],
        strategy: InvestmentStrategy,
        filename: str,
    ) -> Path:
        """Export rankings to Parquet."""
        output_path = self.output_dir / f"{filename}_{strategy.value}.parquet"

        try:
            import pandas as pd
        except ImportError:
            logger.error("pandas required for Parquet export")
            raise

        rows = [self._ranking_to_dict(r) for r in rankings]
        df = pd.DataFrame(rows)

        df.to_parquet(
            output_path,
            compression=self.settings.export.parquet_compression,
            index=False,
        )

        logger.info(f"Exported {len(rows)} rankings to {output_path}")
        return output_path


def get_exporter(format: str = "csv") -> Exporter:
    """Get exporter for the specified format.

    Args:
        format: Export format (csv, json, parquet)

    Returns:
        Exporter instance
    """
    exporters = {
        "csv": CSVExporter,
        "json": JSONExporter,
        "parquet": ParquetExporter,
    }

    exporter_class = exporters.get(format.lower())
    if not exporter_class:
        raise ValueError(f"Unknown export format: {format}")

    return exporter_class()


async def export_listings(
    filename: str = "listings",
    format: str = "csv",
    comuna: Optional[str] = None,
) -> Path:
    """Export all active listings.

    Args:
        filename: Base filename
        format: Export format
        comuna: Optional comuna filter

    Returns:
        Path to exported file
    """
    db_manager = get_db_manager()

    async with db_manager.session() as session:
        repo = ListingRepository(session)
        listings = await repo.list_active(comuna=comuna, limit=10000)

    exporter = get_exporter(format)
    return exporter.export_listings(listings, filename)


async def export_rankings(
    strategy: str,
    filename: str = "rankings",
    format: str = "csv",
    top_n: int = 100,
    comuna: Optional[str] = None,
) -> Path:
    """Export rankings for a strategy.

    Args:
        strategy: Strategy name
        filename: Base filename
        format: Export format
        top_n: Number of top results
        comuna: Optional comuna filter

    Returns:
        Path to exported file
    """
    from property_scraper.scoring.engine import ScoringEngine

    strategy_enum = InvestmentStrategy(strategy)

    engine = ScoringEngine()
    ranking = await engine.get_rankings(
        strategy=strategy_enum,
        top_n=top_n,
        comuna=comuna,
    )

    exporter = get_exporter(format)
    return exporter.export_rankings(ranking.rankings, strategy_enum, filename)


async def export_all_rankings(
    filename: str = "rankings",
    format: str = "csv",
    top_n: int = 100,
    comuna: Optional[str] = None,
) -> list[Path]:
    """Export rankings for all strategies.

    Args:
        filename: Base filename
        format: Export format
        top_n: Number of top results per strategy
        comuna: Optional comuna filter

    Returns:
        List of paths to exported files
    """
    from property_scraper.scoring.engine import ScoringEngine

    engine = ScoringEngine()
    all_rankings = await engine.get_all_rankings(top_n=top_n, comuna=comuna)

    exporter = get_exporter(format)
    paths = []

    for strategy, ranking in all_rankings.items():
        path = exporter.export_rankings(ranking.rankings, strategy, filename)
        paths.append(path)

    return paths
