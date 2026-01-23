# PortalInmobiliario Property Scraper & Investment Deal Finder

A production-ready application that collects, normalizes, and ranks apartment listings from portalinmobiliario.cl to identify the best investment opportunities.

## Features

- **Respectful Crawling**: Honors robots.txt, implements rate limiting, retries with backoff
- **Rich Data Extraction**: Captures 50+ fields per listing with multiple fallback selectors
- **6 Investment Strategies**:
  1. Cheapest Absolute Price
  2. Lowest UF per m²
  3. Renovation Value-Add Potential
  4. Best Rental Yield
  5. Best Liquidity (High Demand)
  6. Underpriced vs Comparables
- **Explainable Rankings**: Each score includes top contributing factors
- **Multiple Export Formats**: CSV, JSON, Parquet
- **Checkpointing**: Resume interrupted crawls

## Installation

```bash
# Install dependencies
pip install -r requirements.txt

# Initialize database
python -m property_scraper.cli db-init
```

## Quick Start

```bash
# Run complete daily job (crawl, score, export)
python -m property_scraper.cli daily --comuna Providencia --comuna "Las Condes" --max-pages 5

# Or step by step:

# 1. Discover listings
python -m property_scraper.cli crawl --comuna Providencia --max-pages 10

# 2. Score listings
python -m property_scraper.cli score

# 3. View rankings
python -m property_scraper.cli rankings underpriced_vs_comps --top 20

# 4. Export results
python -m property_scraper.cli export rankings --format csv
```

## CLI Commands

### Crawling

```bash
# Crawl multiple comunas
property-scraper crawl --comuna Providencia --comuna Ñuñoa --max-pages 10

# Resume interrupted job
property-scraper crawl --resume <job_id>

# With price filters
property-scraper crawl --min-price 2000 --max-price 8000
```

### Scoring

```bash
# Score all listings
property-scraper score

# Score specific comuna
property-scraper score --comuna Providencia

# Score with specific strategies only
property-scraper score --strategy cheapest_absolute --strategy best_rental_yield
```

### Rankings

```bash
# View top deals by strategy
property-scraper rankings cheapest_absolute --top 20
property-scraper rankings lowest_uf_per_m2 --top 50 --comuna Providencia
property-scraper rankings best_rental_yield
property-scraper rankings underpriced_vs_comps
```

### Export

```bash
# Export all listings
property-scraper export listings --format csv

# Export rankings
property-scraper export rankings --strategy best_rental_yield --format json

# Export all rankings
property-scraper export rankings --format parquet
```

### Database

```bash
# Initialize database
property-scraper db-init

# View statistics
property-scraper db-stats
```

### Configuration

```bash
# Show current config
property-scraper config-show

# Save config to file
property-scraper config-save --output my_config.yaml

# Use custom config
property-scraper --config my_config.yaml crawl
```

## Investment Strategies Explained

### 1. Cheapest Absolute (`cheapest_absolute`)
Finds the lowest-priced properties. Good for budget-conscious investors or first-time buyers.

### 2. Lowest UF/m² (`lowest_uf_per_m2`)
Identifies properties with the best price per square meter, a key metric for value assessment.

### 3. Renovation Value-Add (`renovation_value_add`)
Detects properties with renovation potential based on:
- Condition marked as "to remodel" or "fair"
- Building age (older buildings score higher)
- Keywords in description (remodelar, potencial, etc.)
- Low price vs area

### 4. Best Rental Yield (`best_rental_yield`)
Estimates rental potential using:
- Average rent per m² by comuna
- Unit characteristics (1-2BR score higher)
- Amenities attractive to renters
Calculates both gross and net yields.

### 5. Best Liquidity (`best_liquidity`)
Identifies properties likely to sell quickly:
- High-demand comunas (Providencia, Las Condes, etc.)
- Metro proximity
- Ideal unit size (2BR, 50-80m²)
- Mid-range price point
- Parking availability

### 6. Underpriced vs Comps (`underpriced_vs_comps`)
Compares each listing against comparable properties in the same comuna to find deals priced below market:
- Calculates median UF/m² for similar properties
- Scores listings below median highly
- Adjusts for condition that might explain lower prices

## Configuration

Create a `config.yaml` file to customize settings:

```yaml
env: production
log_level: INFO

crawler:
  requests_per_second: 0.5
  max_pages_per_search: 50

scraping:
  default_comunas:
    - Providencia
    - Las Condes
    - Ñuñoa
    - Santiago

scoring:
  high_demand_comunas:
    - Providencia
    - Las Condes
    - Vitacura
  rent_uf_per_m2_by_comuna:
    Providencia: 0.30
    Las Condes: 0.32
    Ñuñoa: 0.26

database:
  sqlite_path: data/property_scraper.db
  # For PostgreSQL:
  # postgres_host: localhost
  # postgres_db: property_scraper
  # postgres_user: user
  # postgres_password: pass
```

## Data Schema

Each listing captures:
- **Identification**: listing_id, url, title
- **Pricing**: price_uf, price_clp, gastos_comunes, contribuciones
- **Location**: address, comuna, city, region, lat/lng
- **Property**: type, operation, condition, year_built
- **Size**: bedrooms, bathrooms, usable_area_m2, total_area_m2
- **Building**: floor, total_floors, orientation, building_name
- **Amenities**: elevator, pool, gym, security, quincho, etc.
- **Parking**: parking_spots, has_bodega
- **Media**: photos_count, photo_urls
- **Market**: publication_date, days_on_market

## Project Structure

```
property_scraper/
├── cli/           # Typer CLI application
├── config/        # YAML-based configuration
├── crawler/       # Search page discovery
├── exporter/      # CSV/JSON/Parquet export
├── models/        # Pydantic + SQLAlchemy models
├── normalizer/    # Data cleaning
├── parser/        # Listing page extraction
├── scoring/       # Investment strategies
├── storage/       # Database layer
└── utils/         # HTTP client, logging, currency
```

## Compliance

This scraper:
- Respects robots.txt directives
- Implements polite rate limiting (default: 1 request per 2 seconds)
- Uses exponential backoff on errors
- Identifies itself via User-Agent
- Does not bypass authentication or paywalls

## License

Apache 2.0
