"""Main CLI application using Typer."""

import asyncio
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from property_scraper import __version__
from property_scraper.config import get_settings, load_config, save_config
from property_scraper.models.scoring import InvestmentStrategy
from property_scraper.utils.logging import setup_logging

app = typer.Typer(
    name="property-scraper",
    help="PortalInmobiliario Property Scraper & Investment Deal Finder",
    add_completion=False,
)

console = Console()


def version_callback(value: bool):
    """Show version and exit."""
    if value:
        console.print(f"Property Scraper v{__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        None, "--version", "-v", callback=version_callback, is_eager=True,
        help="Show version and exit"
    ),
    config: Optional[Path] = typer.Option(
        None, "--config", "-c",
        help="Path to config file"
    ),
    verbose: bool = typer.Option(
        False, "--verbose",
        help="Enable verbose output"
    ),
):
    """Property Scraper CLI - Find investment opportunities."""
    # Load config
    load_config(config)

    # Setup logging
    log_level = "DEBUG" if verbose else get_settings().log_level
    setup_logging(level=log_level)


# ============================================================================
# Crawl Commands
# ============================================================================

@app.command()
def crawl(
    comunas: Optional[list[str]] = typer.Option(
        None, "--comuna", "-c",
        help="Comunas to crawl (can specify multiple)"
    ),
    max_pages: int = typer.Option(
        10, "--max-pages", "-p",
        help="Maximum pages per comuna"
    ),
    min_price: Optional[int] = typer.Option(
        None, "--min-price",
        help="Minimum price in UF"
    ),
    max_price: Optional[int] = typer.Option(
        None, "--max-price",
        help="Maximum price in UF"
    ),
    resume: Optional[str] = typer.Option(
        None, "--resume",
        help="Job ID to resume"
    ),
):
    """Crawl search pages to discover listings."""
    from property_scraper.crawler import ListingDiscovery
    from property_scraper.storage import init_database

    async def run():
        # Initialize database
        await init_database()

        settings = get_settings()
        target_comunas = comunas or settings.scraping.default_comunas

        console.print(f"[bold]Starting crawl for {len(target_comunas)} comunas[/bold]")

        results = []
        async with ListingDiscovery() as discovery:
            async for result in discovery.discover_listings(
                comunas=target_comunas,
                min_price_uf=min_price,
                max_price_uf=max_price,
                max_pages_per_comuna=max_pages,
                resume_job_id=resume,
            ):
                results.append(result)
                if len(results) % 50 == 0:
                    console.print(f"  Found {len(results)} listings...")

            stats = discovery.get_job_stats()

        console.print(f"\n[green]Crawl complete![/green]")
        console.print(f"  Listings discovered: {len(results)}")
        if stats:
            console.print(f"  Pages crawled: {stats['pages_crawled']}")
            console.print(f"  Errors: {stats['errors_count']}")

    asyncio.run(run())


@app.command()
def scrape(
    listing_ids: Optional[list[str]] = typer.Option(
        None, "--id",
        help="Specific listing IDs to scrape"
    ),
    limit: int = typer.Option(
        100, "--limit", "-l",
        help="Maximum listings to scrape"
    ),
    store_html: bool = typer.Option(
        False, "--store-html",
        help="Store raw HTML files"
    ),
):
    """Scrape individual listing pages for detailed data."""
    from property_scraper.parser import ListingExtractor
    from property_scraper.normalizer import normalize_listing
    from property_scraper.storage import init_database, get_db_manager
    from property_scraper.storage.repository import ListingRepository

    async def run():
        await init_database()
        db_manager = get_db_manager()

        console.print("[bold]Starting listing scrape[/bold]")

        # If specific IDs provided, scrape those
        if listing_ids:
            urls = [f"https://www.portalinmobiliario.com/{lid}" for lid in listing_ids]
        else:
            # Get listings from database that need scraping
            # For now, just show message
            console.print("[yellow]No listing IDs provided. Use --id to specify listings.[/yellow]")
            return

        extracted = 0
        errors = 0

        async with ListingExtractor(store_raw_html=store_html) as extractor:
            for url in urls[:limit]:
                result = await extractor.extract(url)
                if result.success and result.listing:
                    normalized = normalize_listing(result.listing)
                    async with db_manager.session() as session:
                        repo = ListingRepository(session)
                        await repo.upsert(normalized)
                    extracted += 1
                    console.print(f"  [green]✓[/green] {result.listing_id}")
                else:
                    errors += 1
                    console.print(f"  [red]✗[/red] {result.listing_id}: {result.errors}")

        console.print(f"\n[green]Scrape complete![/green]")
        console.print(f"  Extracted: {extracted}")
        console.print(f"  Errors: {errors}")

    asyncio.run(run())


# ============================================================================
# Score Commands
# ============================================================================

@app.command()
def score(
    comuna: Optional[str] = typer.Option(
        None, "--comuna", "-c",
        help="Filter by comuna"
    ),
    strategies: Optional[list[str]] = typer.Option(
        None, "--strategy", "-s",
        help="Strategies to run (default: all)"
    ),
    save: bool = typer.Option(
        True, "--save/--no-save",
        help="Save results to database"
    ),
):
    """Score listings using investment strategies."""
    from property_scraper.scoring.engine import ScoringEngine
    from property_scraper.storage import init_database

    async def run():
        await init_database()

        enabled = None
        if strategies:
            enabled = [InvestmentStrategy(s) for s in strategies]
            console.print(f"[bold]Scoring with strategies: {', '.join(strategies)}[/bold]")
        else:
            console.print("[bold]Scoring with all strategies[/bold]")

        if comuna:
            console.print(f"  Filtering by comuna: {comuna}")

        engine = ScoringEngine(enabled_strategies=enabled)
        results = await engine.score_all_listings(
            comuna=comuna,
            save_results=save,
        )

        console.print(f"\n[green]Scoring complete![/green]")
        console.print(f"  Listings scored: {len(results)}")

        # Show top composite scores
        if results:
            sorted_results = sorted(results, key=lambda r: r.composite_score or 0, reverse=True)
            console.print("\n[bold]Top 5 by composite score:[/bold]")
            for r in sorted_results[:5]:
                console.print(f"  {r.listing_id}: {r.composite_score:.1f}")

    asyncio.run(run())


# ============================================================================
# Rankings Commands
# ============================================================================

@app.command()
def rankings(
    strategy: str = typer.Argument(
        ...,
        help="Strategy to rank by (cheapest_absolute, lowest_uf_per_m2, renovation_value_add, best_rental_yield, best_liquidity, underpriced_vs_comps)"
    ),
    top_n: int = typer.Option(
        20, "--top", "-n",
        help="Number of top results"
    ),
    comuna: Optional[str] = typer.Option(
        None, "--comuna", "-c",
        help="Filter by comuna"
    ),
):
    """Show top ranked listings for a strategy."""
    from property_scraper.scoring.engine import ScoringEngine
    from property_scraper.storage import init_database

    async def run():
        await init_database()

        try:
            strategy_enum = InvestmentStrategy(strategy)
        except ValueError:
            console.print(f"[red]Invalid strategy: {strategy}[/red]")
            console.print("Valid strategies: " + ", ".join(s.value for s in InvestmentStrategy))
            raise typer.Exit(1)

        engine = ScoringEngine()
        ranking = await engine.get_rankings(
            strategy=strategy_enum,
            top_n=top_n,
            comuna=comuna,
        )

        # Display results in a table
        table = Table(title=f"Top {top_n} - {strategy}")
        table.add_column("Rank", style="cyan", width=4)
        table.add_column("ID", width=12)
        table.add_column("Comuna", width=12)
        table.add_column("Price (UF)", justify="right", width=10)
        table.add_column("Area", justify="right", width=8)
        table.add_column("UF/m²", justify="right", width=8)
        table.add_column("Score", justify="right", width=6)
        table.add_column("Top Reason", width=35)

        for r in ranking.rankings:
            table.add_row(
                str(r.rank),
                r.listing_id,
                r.comuna or "-",
                f"{r.price_uf:,.0f}" if r.price_uf else "-",
                f"{r.usable_area_m2:.0f}" if r.usable_area_m2 else "-",
                f"{r.uf_per_m2:.1f}" if r.uf_per_m2 else "-",
                f"{r.score:.0f}",
                r.top_reasons[0] if r.top_reasons else "-",
            )

        console.print(table)
        console.print(f"\nTotal scored: {ranking.total_listings_scored}")

    asyncio.run(run())


# ============================================================================
# Export Commands
# ============================================================================

@app.command("export")
def export_data(
    what: str = typer.Argument(
        "listings",
        help="What to export: listings or rankings"
    ),
    strategy: Optional[str] = typer.Option(
        None, "--strategy", "-s",
        help="Strategy for rankings export"
    ),
    format: str = typer.Option(
        "csv", "--format", "-f",
        help="Export format: csv, json, parquet"
    ),
    output: Optional[str] = typer.Option(
        None, "--output", "-o",
        help="Output filename (without extension)"
    ),
    comuna: Optional[str] = typer.Option(
        None, "--comuna", "-c",
        help="Filter by comuna"
    ),
    top_n: int = typer.Option(
        100, "--top", "-n",
        help="Number of top results for rankings"
    ),
):
    """Export data to file."""
    from property_scraper.exporter import export_listings, export_rankings, export_all_rankings
    from property_scraper.storage import init_database

    async def run():
        await init_database()

        if what == "listings":
            filename = output or "listings_export"
            path = await export_listings(
                filename=filename,
                format=format,
                comuna=comuna,
            )
            console.print(f"[green]Exported listings to:[/green] {path}")

        elif what == "rankings":
            if strategy:
                filename = output or "rankings_export"
                path = await export_rankings(
                    strategy=strategy,
                    filename=filename,
                    format=format,
                    top_n=top_n,
                    comuna=comuna,
                )
                console.print(f"[green]Exported rankings to:[/green] {path}")
            else:
                filename = output or "rankings_export"
                paths = await export_all_rankings(
                    filename=filename,
                    format=format,
                    top_n=top_n,
                    comuna=comuna,
                )
                console.print(f"[green]Exported {len(paths)} ranking files[/green]")
                for p in paths:
                    console.print(f"  {p}")
        else:
            console.print(f"[red]Unknown export type: {what}[/red]")
            raise typer.Exit(1)

    asyncio.run(run())


# ============================================================================
# Database Commands
# ============================================================================

@app.command("db-init")
def db_init():
    """Initialize the database."""
    from property_scraper.storage import init_database

    async def run():
        await init_database(create_tables=True)
        console.print("[green]Database initialized![/green]")

    asyncio.run(run())


@app.command("db-stats")
def db_stats():
    """Show database statistics."""
    from property_scraper.storage import init_database, get_db_manager
    from property_scraper.storage.repository import ListingRepository

    async def run():
        await init_database()
        db_manager = get_db_manager()

        async with db_manager.session() as session:
            repo = ListingRepository(session)
            total = await repo.count_active()
            comunas = await repo.get_comunas()

        console.print("[bold]Database Statistics[/bold]")
        console.print(f"  Active listings: {total}")
        console.print(f"  Comunas: {len(comunas)}")
        if comunas:
            console.print(f"  Comunas list: {', '.join(comunas[:10])}")
            if len(comunas) > 10:
                console.print(f"    ... and {len(comunas) - 10} more")

    asyncio.run(run())


# ============================================================================
# Config Commands
# ============================================================================

@app.command("config-show")
def config_show():
    """Show current configuration."""
    settings = get_settings()

    console.print("[bold]Current Configuration[/bold]")
    console.print(f"\n[cyan]Environment:[/cyan] {settings.env}")
    console.print(f"[cyan]Data directory:[/cyan] {settings.data_dir}")

    console.print("\n[cyan]Crawler:[/cyan]")
    console.print(f"  Base URL: {settings.crawler.base_url}")
    console.print(f"  Rate limit: {settings.crawler.requests_per_second} req/s")
    console.print(f"  Max pages: {settings.crawler.max_pages_per_search}")

    console.print("\n[cyan]Scraping:[/cyan]")
    console.print(f"  Default comunas: {', '.join(settings.scraping.default_comunas[:5])}...")

    console.print("\n[cyan]Scoring:[/cyan]")
    console.print(f"  High-demand comunas: {', '.join(settings.scoring.high_demand_comunas[:5])}...")

    console.print("\n[cyan]Database:[/cyan]")
    db_url = settings.database.database_url
    if "password" in db_url:
        db_url = db_url.split("@")[0].split("://")[0] + "://***@" + db_url.split("@")[1]
    console.print(f"  URL: {db_url}")

    console.print("\n[cyan]Export:[/cyan]")
    console.print(f"  Output dir: {settings.export.output_dir}")
    console.print(f"  Default format: {settings.export.default_format}")


@app.command("config-save")
def config_save_cmd(
    output: Path = typer.Option(
        Path("config.yaml"), "--output", "-o",
        help="Output path for config file"
    ),
):
    """Save current configuration to file."""
    settings = get_settings()
    save_config(settings, output)
    console.print(f"[green]Configuration saved to:[/green] {output}")


# ============================================================================
# Daily Job Command
# ============================================================================

@app.command("daily")
def daily_job(
    comunas: Optional[list[str]] = typer.Option(
        None, "--comuna", "-c",
        help="Comunas to process"
    ),
    max_pages: int = typer.Option(
        5, "--max-pages", "-p",
        help="Maximum pages per comuna"
    ),
    export_format: str = typer.Option(
        "csv", "--format", "-f",
        help="Export format"
    ),
):
    """Run complete daily job: crawl, score, export."""
    from datetime import datetime
    from property_scraper.crawler import ListingDiscovery
    from property_scraper.scoring.engine import ScoringEngine
    from property_scraper.exporter import export_all_rankings
    from property_scraper.storage import init_database

    async def run():
        await init_database()
        settings = get_settings()
        target_comunas = comunas or settings.scraping.default_comunas

        today = datetime.now().strftime("%Y%m%d")

        console.print("[bold]Starting daily job[/bold]")
        console.print(f"  Date: {today}")
        console.print(f"  Comunas: {len(target_comunas)}")

        # Step 1: Crawl
        console.print("\n[cyan]Step 1: Crawling listings...[/cyan]")
        discovered = 0
        async with ListingDiscovery() as discovery:
            async for _ in discovery.discover_listings(
                comunas=target_comunas,
                max_pages_per_comuna=max_pages,
            ):
                discovered += 1
        console.print(f"  Discovered: {discovered} listings")

        # Step 2: Score
        console.print("\n[cyan]Step 2: Scoring listings...[/cyan]")
        engine = ScoringEngine()
        results = await engine.score_all_listings(save_results=True)
        console.print(f"  Scored: {len(results)} listings")

        # Step 3: Export
        console.print("\n[cyan]Step 3: Exporting rankings...[/cyan]")
        paths = await export_all_rankings(
            filename=f"rankings_{today}",
            format=export_format,
        )
        console.print(f"  Exported: {len(paths)} files")

        console.print("\n[green]Daily job complete![/green]")

    asyncio.run(run())


def cli():
    """Entry point for the CLI."""
    app()


if __name__ == "__main__":
    cli()
