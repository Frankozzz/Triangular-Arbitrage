"""Pytest configuration and fixtures for property scraper tests."""

import asyncio
from pathlib import Path
from typing import AsyncGenerator

import pytest
import pytest_asyncio

# Set up test configuration before importing property_scraper
import os
os.environ["PROPERTY_SCRAPER_ENV"] = "test"
os.environ["PROPERTY_SCRAPER_DATA_DIR"] = "/tmp/property_scraper_test"


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def temp_data_dir(tmp_path):
    """Create temporary data directory for tests."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    return data_dir


@pytest.fixture
def sample_html():
    """Sample HTML for parser tests."""
    return """
    <!DOCTYPE html>
    <html>
    <head><title>Test Listing</title></head>
    <body>
        <h1 class="ui-pdp-title">Beautiful 2BR Apartment in Providencia</h1>
        <div class="ui-pdp-price">
            <span class="andes-money-amount__fraction">4.500</span>
            <span class="andes-money-amount__currency-symbol">UF</span>
        </div>
        <div class="ui-pdp-media__title">Providencia, Santiago</div>
        <div class="ui-pdp-description__content">
            Hermoso departamento de 2 dormitorios y 1 baño.
            65 m² útiles. Estacionamiento incluido.
        </div>
    </body>
    </html>
    """


@pytest.fixture
def sample_listing_data():
    """Sample listing data for tests."""
    return {
        "listing_id": "MLC-123456789",
        "url": "https://www.portalinmobiliario.com/MLC-123456789",
        "title": "Departamento 2D 1B en Providencia",
        "price_uf": "4500",
        "comuna": "Providencia",
        "bedrooms": 2,
        "bathrooms": 1,
        "usable_area_m2": "65",
        "parking_spots": 1,
    }


@pytest.fixture
def mock_settings(monkeypatch, temp_data_dir):
    """Mock settings for tests."""
    from property_scraper.config import Settings, load_config

    # Create test settings
    test_settings = Settings(
        env="test",
        data_dir=temp_data_dir,
    )
    test_settings.database.sqlite_path = temp_data_dir / "test.db"
    test_settings.export.output_dir = temp_data_dir / "exports"
    test_settings.crawler.checkpoint_dir = temp_data_dir / "checkpoints"
    test_settings.crawler.raw_html_dir = temp_data_dir / "raw_html"
    test_settings.ensure_directories()

    # Patch get_settings to return test settings
    def _get_test_settings():
        return test_settings

    monkeypatch.setattr(
        "property_scraper.config.settings.get_settings",
        _get_test_settings
    )

    return test_settings


@pytest_asyncio.fixture
async def db_session(mock_settings):
    """Create test database session."""
    from property_scraper.storage import init_database, close_database

    db_manager = await init_database(create_tables=True)

    async with db_manager.session() as session:
        yield session

    await close_database()
