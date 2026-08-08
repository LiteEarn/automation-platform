"""CLI entry point for the Automation Platform.

Usage::

    python -m app.cli collect
    python -m app.cli stats
    python -m app.cli products
    python -m app.cli promotions
    python -m app.cli sources
    python -m app.cli clean
    python -m app.cli affiliate generate --product-id 123
    python -m app.cli affiliate generate --all
    python -m app.cli affiliate generate --missing
    python -m app.cli affiliate generate --missing --provider amazon
    python -m app.cli affiliate list
    python -m app.cli affiliate providers
    python -m app.cli affiliate stats
    python -m app.cli affiliate health
    python -m app.cli affiliate detect https://amazon.com.br/dp/B0TEST
    python -m app.cli affiliate validate
    python -m app.cli affiliate validate --provider amazon
    python -m app.cli quality run
    python -m app.cli quality run --limit 50
    python -m app.cli quality run --product-id 123
    python -m app.cli quality stats
    python -m app.cli quality report --product-id 123
    python -m app.cli quality product 123
    python -m app.cli telegram promo 123
    python -m app.cli telegram promo 123 --chat-id "@channel"
    python -m app.cli telegram schedule 123 --at "2026-08-02 18:00"
    python -m app.cli telegram send-due
    python -m app.cli telegram status
    python -m app.cli telegram history
    python -m app.cli telegram history --post-id 3
    python -m app.cli telegram history --promotion-id 5
    python -m app.cli telegram scheduler run
    python -m app.cli telegram scheduler run --iterations 3 --interval 5
    python -m app.cli commission add amazon --product-id 123 --amount 5.50
    python -m app.cli commission add amazon --product-id 123 --amount 5.50 --status confirmed
    python -m app.cli commission list
    python -m app.cli commission list --provider amazon
    python -m app.cli commission status 1 paid
    python -m app.cli commission stats
"""

from __future__ import annotations

import typer
from loguru import logger
from rich.console import Console
from rich.table import Table

from app.core.config import get_settings
from app.core.logger import setup_logger
from app.persistence.database import init_db
from app.persistence.repositories import SQLAlchemyProductRepository, SQLAlchemyPromotionRepository
from app.services.collector_service import CollectorService

app = typer.Typer(
    name="automation",
    help="Automation Platform -- Deals Collector CLI",
    no_args_is_help=True,
)
console = Console()


def _build_service() -> CollectorService:
    """Create a CollectorService wired to the SQLite database."""
    settings = get_settings()
    setup_logger(settings.logging.level)
    init_db()
    product_repo = SQLAlchemyProductRepository()
    promotion_repo = SQLAlchemyPromotionRepository()
    return CollectorService(settings, product_repo, promotion_repo)


def _build_affiliate_service():
    """Create an AffiliateService wired to the SQLite database."""
    from app.persistence.repositories_affiliate import (
        SQLAlchemyAffiliateLinkRepository,
        SQLAlchemyAffiliateProgramRepository,
    )
    from app.affiliate.services.affiliate_service import AffiliateService
    from app.affiliate.services.provider_factory import build_default_factory

    init_db()
    program_repo = SQLAlchemyAffiliateProgramRepository()
    link_repo = SQLAlchemyAffiliateLinkRepository()
    factory = build_default_factory()

    # Wire providers with credentials from DB
    settings = get_settings()
    for provider_name, pcfg in settings.affiliate.providers.items():
        if pcfg.enabled:
            program = program_repo.find_by_provider(provider_name)
            if not program:
                from app.affiliate.models.affiliate_program import AffiliateProgram, ProgramStatus
                program_repo.save(AffiliateProgram(
                    provider=provider_name,
                    name=provider_name.title(),
                    enabled=True,
                    api_key=pcfg.api_key,
                    api_secret=pcfg.api_secret,
                    configuration=pcfg.configuration,
                    status=ProgramStatus.ACTIVE,
                ))
            else:
                try:
                    factory.create(
                        provider_name,
                        api_key=program.api_key,
                        api_secret=program.api_secret,
                        configuration=program.configuration,
                    )
                except Exception:
                    pass

    return AffiliateService(program_repo, link_repo, factory)


# ---------- Original commands ----------

@app.command()
def collect() -> None:
    """Run all enabled collectors and persist the results."""
    console.print("\n[bold cyan]Collecting promotions...[/]\n")

    service = _build_service()
    stats = service.run()

    for cs in stats.collector_stats:
        status = str(cs.collected)
        console.print(f"  {cs.source.capitalize():.<20} {status}")

    console.print()
    console.print(f"  {'Products created':.<20} {stats.total_products_created}")
    console.print(f"  {'Existing products':.<20} {stats.total_existing_products}")
    console.print(f"  {'New promotions':.<20} {stats.total_new_promotions}")
    console.print(f"  {'Duplicates':.<20} {stats.total_duplicates}")
    console.print(f"  {'Execution time':.<20} {stats.execution_time:.1f}s")
    console.print()
    console.print("[bold green]Finished successfully.[/]\n")


@app.command()
def stats() -> None:
    """Show database statistics."""
    init_db()
    product_repo = SQLAlchemyProductRepository()
    promotion_repo = SQLAlchemyPromotionRepository()

    table = Table(title="Database Statistics", show_header=True)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green", justify="right")
    table.add_row("Total Products", str(product_repo.count()))
    table.add_row("Total Promotions", str(promotion_repo.count()))

    by_source = promotion_repo.count_by_source()
    for source, count in sorted(by_source.items()):
        table.add_row(f"Promotions ({source})", str(count))

    console.print(table)


@app.command()
def products() -> None:
    """List all stored products."""
    init_db()
    repo = SQLAlchemyProductRepository()
    items = repo.find_all()

    if not items:
        console.print("[yellow]No products found.[/]")
        return

    table = Table(title=f"Products ({len(items)})", show_header=True)
    table.add_column("ID", style="dim", justify="right")
    table.add_column("Title", max_width=50)
    table.add_column("Store", style="cyan")
    table.add_column("Brand", style="magenta")

    for p in items:
        table.add_row(str(p.id), p.title[:50], p.store, p.brand)

    console.print(table)


@app.command()
def promotions() -> None:
    """List the most recent promotions."""
    init_db()
    repo = SQLAlchemyPromotionRepository()
    items = repo.find_latest(limit=30)

    if not items:
        console.print("[yellow]No promotions found.[/]")
        return

    table = Table(title=f"Latest Promotions ({len(items)})", show_header=True)
    table.add_column("ID", style="dim", justify="right")
    table.add_column("Source", style="cyan")
    table.add_column("Price", style="green", justify="right")
    table.add_column("URL", max_width=60)

    for p in items:
        price_str = f"R$ {p.current_price:.2f}" if p.current_price else "---"
        table.add_row(str(p.id), p.source, price_str, p.promotion_url[:60])

    console.print(table)


@app.command()
def sources() -> None:
    """Show promotion counts grouped by source."""
    init_db()
    repo = SQLAlchemyPromotionRepository()
    data = repo.count_by_source()

    if not data:
        console.print("[yellow]No data found.[/]")
        return

    table = Table(title="Promotions by Source", show_header=True)
    table.add_column("Source", style="cyan")
    table.add_column("Count", style="green", justify="right")

    for source, count in sorted(data.items()):
        table.add_row(source, str(count))

    console.print(table)


@app.command()
def clean() -> None:
    """Remove expired promotions and orphaned products."""
    from app.persistence.models import ProductModel, PromotionModel
    from app.persistence.database import get_session

    init_db()
    with get_session() as session:
        try:
            expired = (
                session.query(PromotionModel)
                .filter(PromotionModel.status == "expired")
                .delete(synchronize_session="fetch")
            )

            orphan_ids = [
                row[0]
                for row in session.query(ProductModel.id)
                .filter(~ProductModel.promotions.any())
                .all()
            ]
            if orphan_ids:
                session.query(ProductModel).filter(ProductModel.id.in_(orphan_ids)).delete(
                    synchronize_session="fetch"
                )

            session.commit()
            console.print(f"[green]Removed {expired} expired promotions and {len(orphan_ids)} orphaned products.[/]")
        except Exception as exc:
            session.rollback()
            console.print(f"[red]Error during clean: {exc}[/]")


# ---------- Affiliate commands ----------

affiliate_app = typer.Typer(help="Affiliate link generation and management")
app.add_typer(affiliate_app, name="affiliate")


def _build_affiliate_service():
    """Create an AffiliateService wired to the SQLite database."""
    from app.persistence.repositories import SQLAlchemyProductRepository
    from app.persistence.repositories_affiliate import (
        SQLAlchemyAffiliateLinkRepository,
        SQLAlchemyAffiliateProgramRepository,
    )
    from app.affiliate.services.affiliate_service import AffiliateService
    from app.affiliate.services.provider_factory import build_default_factory
    from app.affiliate.services.stats_service import AffiliateStatsService

    init_db()
    program_repo = SQLAlchemyAffiliateProgramRepository()
    link_repo = SQLAlchemyAffiliateLinkRepository()
    factory = build_default_factory()
    stats = AffiliateStatsService()

    settings = get_settings()
    from app.affiliate.models.affiliate_program import AffiliateProgram, ProgramStatus
    for provider_name, pcfg in settings.affiliate.providers.items():
        if pcfg.enabled:
            program = program_repo.find_by_provider(provider_name)
            if not program:
                program_repo.save(AffiliateProgram(
                    provider=provider_name,
                    name=provider_name.title(),
                    enabled=True,
                    api_key=pcfg.api_key,
                    api_secret=pcfg.api_secret,
                    configuration=pcfg.configuration,
                    status=ProgramStatus.ACTIVE,
                ))
            else:
                if program.api_key != pcfg.api_key or program.configuration != pcfg.configuration:
                    program.api_key = pcfg.api_key
                    program.api_secret = pcfg.api_secret
                    program.configuration = pcfg.configuration
                    program_repo.update(program)
            try:
                factory.create(
                    provider_name,
                    api_key=pcfg.api_key,
                    api_secret=pcfg.api_secret,
                    configuration=pcfg.configuration,
                )
            except Exception:
                pass

    return AffiliateService(program_repo, link_repo, factory, stats)


def _load_all_products():
    """Load all products from the database."""
    from app.persistence.repositories import SQLAlchemyProductRepository
    init_db()
    repo = SQLAlchemyProductRepository()
    return repo.find_all()


def _find_product_by_id(product_id: int):
    """Find a single product by ID."""
    from app.persistence.repositories import SQLAlchemyProductRepository
    init_db()
    repo = SQLAlchemyProductRepository()
    for p in repo.find_all():
        if p.id == product_id:
            return p
    return None


@affiliate_app.command()
def generate(
    product_id: int = typer.Option(None, "--product-id", help="Generate links for a specific product"),
    provider: str = typer.Option("", "--provider", help="Target a single provider (e.g. amazon)"),
    providers: str = typer.Option("", help="Comma-separated provider names"),
    campaign: str = typer.Option("", help="Campaign identifier"),
    sub_id: str = typer.Option("", help="Sub-tracking identifier"),
    all_products: bool = typer.Option(False, "--all", help="Generate links for all products"),
    missing: bool = typer.Option(False, "--missing", help="Only generate for products missing links"),
) -> None:
    """Generate affiliate links for products.

    Examples:
        automation affiliate generate --product-id 123
        automation affiliate generate --product-id 123 --provider amazon
        automation affiliate generate --all
        automation affiliate generate --missing
        automation affiliate generate --missing --provider shopee
    """
    service = _build_affiliate_service()
    provider_list = [p.strip() for p in (provider or providers).split(",") if p.strip()] or None

    if product_id is not None:
        product = _find_product_by_id(product_id)
        if product is None:
            console.print(f"[red]Product {product_id} not found.[/]")
            raise typer.Exit(code=1)

        console.print(f"\n[bold cyan]Generating links for product {product_id}...[/]\n")
        links = service.generate_links(product, providers=provider_list, campaign=campaign, sub_id=sub_id)
        _display_links_table(f"Affiliate Links for Product {product_id}", links)
        return

    if all_products or missing:
        products = _load_all_products()
        if not products:
            console.print("[yellow]No products found in database.[/]")
            return

        if missing:
            console.print(f"\n[bold cyan]Generating missing links for {len(products)} products...[/]\n")
            stats = service.generate_missing(products, provider_list, campaign, sub_id)
        else:
            console.print(f"\n[bold cyan]Generating links for {len(products)} products...[/]\n")
            stats = service.generate_for_all(products, provider_list, campaign, sub_id)

        _display_generation_stats(stats)
        return

    console.print("[yellow]Specify --product-id, --all, or --missing.[/]")
    console.print("Usage: automation affiliate generate --product-id 123")
    console.print("       automation affiliate generate --all")
    console.print("       automation affiliate generate --missing")


@affiliate_app.command(name="list")
def list_links(
    provider_filter: str = typer.Option("", "--provider", help="Filter by provider name"),
) -> None:
    """List stored affiliate links."""
    from app.persistence.repositories_affiliate import SQLAlchemyAffiliateLinkRepository

    init_db()
    repo = SQLAlchemyAffiliateLinkRepository()

    if provider_filter:
        links = repo.find_by_provider(provider_filter)
    else:
        links = repo.find_all()

    _display_links_table(f"Affiliate Links ({len(links)})", links)


@affiliate_app.command()
def providers() -> None:
    """List available affiliate providers."""
    from app.affiliate.services.provider_factory import build_default_factory
    from app.affiliate.providers.url_detector import URLDetector

    factory = build_default_factory()
    detector = URLDetector()
    available = factory.get_available()

    table = Table(title="Registered Providers", show_header=True)
    table.add_column("Provider", style="cyan")
    table.add_column("Status", style="green")
    table.add_column("URL Patterns")

    for name in available:
        patterns = detector.get_patterns(name)
        pattern_str = ", ".join(p.replace(r"(?:www\.)?", "") for p in patterns[:3])
        if len(patterns) > 3:
            pattern_str += f" (+{len(patterns) - 3} more)"
        table.add_row(name, "registered", pattern_str)

    console.print(table)


@affiliate_app.command()
def stats() -> None:
    """Show affiliate link statistics."""
    from app.persistence.repositories_affiliate import SQLAlchemyAffiliateLinkRepository, SQLAlchemyAffiliateProgramRepository

    init_db()
    link_repo = SQLAlchemyAffiliateLinkRepository()
    program_repo = SQLAlchemyAffiliateProgramRepository()

    total = link_repo.count()
    by_provider = link_repo.count_by_provider()
    programs = program_repo.find_all()
    enabled = [p for p in programs if p.enabled]

    table = Table(title="Affiliate Statistics", show_header=True)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green", justify="right")
    table.add_row("Total Links", str(total))
    table.add_row("Total Programs", str(len(programs)))
    table.add_row("Enabled Programs", str(len(enabled)))

    for prov, count in sorted(by_provider.items()):
        table.add_row(f"Links ({prov})", str(count))

    console.print(table)


@affiliate_app.command()
def health() -> None:
    """Check health status of all affiliate providers."""
    from app.affiliate.services.provider_factory import build_default_factory
    from app.affiliate.services.health_service import HealthCheckService
    from app.persistence.repositories_affiliate import SQLAlchemyAffiliateProgramRepository

    init_db()
    factory = build_default_factory()
    program_repo = SQLAlchemyAffiliateProgramRepository()

    # Wire providers with credentials
    settings = get_settings()
    for provider_name, pcfg in settings.affiliate.providers.items():
        if pcfg.enabled:
            program = program_repo.find_by_provider(provider_name)
            if program:
                try:
                    factory.create(
                        provider_name,
                        api_key=program.api_key,
                        api_secret=program.api_secret,
                        configuration=program.configuration,
                    )
                except Exception:
                    pass

    health_service = HealthCheckService(factory)
    report = health_service.check_all()

    table = Table(title="Provider Health", show_header=True)
    table.add_column("Provider", style="cyan")
    table.add_column("Status")
    table.add_column("Credentials")
    table.add_column("Latency", justify="right")
    table.add_column("Error")

    for ph in report.providers:
        status_style = "green" if ph.is_healthy else ("yellow" if ph.status == "no_credentials" else "red")
        status_text = ph.status
        cred_text = "valid" if ph.credentials_valid else "invalid"
        latency_text = f"{ph.latency_ms:.0f}ms" if ph.latency_ms > 0 else "-"
        error_text = ph.error[:40] if ph.error else ""

        table.add_row(ph.provider, f"[{status_style}]{status_text}[/]", cred_text, latency_text, error_text)

    console.print(table)
    console.print(f"\n  {report.healthy_count}/{report.total_count} providers healthy\n")


@affiliate_app.command()
def detect(
    url: str = typer.Argument(help="URL to detect provider for"),
) -> None:
    """Detect which affiliate provider matches a URL."""
    from app.affiliate.providers.url_detector import URLDetector
    from app.affiliate.providers.link_resolver import LinkResolver

    detector = URLDetector()
    resolver = LinkResolver()

    provider = detector.detect(url)
    is_short = resolver.is_short_url(url)

    table = Table(title="URL Detection", show_header=True)
    table.add_column("Property", style="cyan")
    table.add_column("Value")

    table.add_row("URL", url[:80])
    table.add_row("Provider", provider or "unknown")
    table.add_row("Short URL", "yes" if is_short else "no")

    if is_short:
        resolved = resolver.resolve(url)
        table.add_row("Resolved URL", resolved[:80])

    console.print(table)


@affiliate_app.command()
def validate(
    provider: str = typer.Option("", "--provider", help="Validate only a specific provider"),
    link_id: int = typer.Option(None, "--link-id", help="Validate a specific link by ID"),
) -> None:
    """Validate affiliate links by checking HTTP status and affiliate params.

    Makes HTTP HEAD requests to each link, follows redirects, and verifies
    that affiliate tracking parameters are present in the final URL.

    Examples:
        automation affiliate validate
        automation affiliate validate --provider amazon
        automation affiliate validate --link-id 42
    """
    from app.persistence.repositories_affiliate import SQLAlchemyAffiliateLinkRepository
    from app.affiliate.services.validation_service import ValidationService

    init_db()
    link_repo = SQLAlchemyAffiliateLinkRepository()

    if link_id:
        link = link_repo.find_by_product(link_id)
        if not link:
            console.print(f"[red]Link {link_id} not found.[/]")
            raise typer.Exit(code=1)
        links = link
    else:
        if provider:
            links = link_repo.find_by_provider(provider)
        else:
            links = link_repo.find_all()

    if not links:
        console.print("[yellow]No affiliate links found to validate.[/]")
        return

    console.print(f"\n[bold cyan]Validating {len(links)} affiliate links...[/]\n")

    validation_service = ValidationService(timeout=10.0, max_workers=10)
    providers_filter = [provider] if provider else None
    report = validation_service.validate_all(links, providers=providers_filter)

    _display_validation_report(report)


def _display_validation_report(report) -> None:
    """Display validation results grouped by provider."""
    from rich.panel import Panel

    by_provider = report.by_provider

    table = Table(title="Validation Results by Provider", show_header=True)
    table.add_column("Provider", style="cyan")
    table.add_column("Total", justify="right")
    table.add_column("Valid", justify="right", style="green")
    table.add_column("Broken", justify="right", style="red")
    table.add_column("Missing Param", justify="right", style="yellow")

    for prov_name, results in sorted(by_provider.items()):
        total = len(results)
        valid = sum(1 for r in results if r.is_valid)
        broken = sum(1 for r in results if r.is_broken)
        missing = sum(1 for r in results if not r.param_present and not r.is_broken)
        table.add_row(
            prov_name,
            str(total),
            str(valid),
            str(broken) if broken else "-",
            str(missing) if missing else "-",
        )

    console.print(table)
    console.print()

    console.print(f"  {'Total links':.<25} {report.total}")
    console.print(f"  {'Valid':.<25} [green]{report.valid_count}[/]")
    console.print(f"  {'Broken':.<25} [red]{report.broken_count}[/]" if report.broken_count else f"  {'Broken':.<25} 0")
    console.print(f"  {'Missing param':.<25} [yellow]{report.missing_param_count}[/]" if report.missing_param_count else f"  {'Missing param':.<25} 0")
    console.print()

    if report.broken_count > 0 or report.missing_param_count > 0:
        console.print("[bold]Issues found:[/]")
        for r in report.results:
            if r.is_broken:
                console.print(f"  [red]BROKEN[/] link {r.link_id} ({r.provider}): {r.error}")
            elif not r.param_present:
                console.print(f"  [yellow]NO PARAM[/] link {r.link_id} ({r.provider}): param not in final URL")

    console.print("[bold green]Validation complete.[/]\n")


def _display_links_table(title: str, links: list) -> None:
    """Display a table of affiliate links."""
    if not links:
        console.print("[yellow]No affiliate links found.[/]")
        return

    table = Table(title=title, show_header=True)
    table.add_column("ID", style="dim", justify="right")
    table.add_column("Product", justify="right")
    table.add_column("Provider", style="cyan")
    table.add_column("Campaign", style="magenta")
    table.add_column("URL", max_width=50)

    for link in links:
        table.add_row(
            str(link.id), str(link.product_id), link.provider,
            link.campaign or "-", link.affiliate_url[:50],
        )

    console.print(table)


def _display_generation_stats(stats) -> None:
    """Display generation statistics."""
    console.print()
    console.print(f"  {'Products processed':.<25} {stats.products_processed}")
    console.print(f"  {'Products skipped':.<25} {stats.products_skipped}")
    console.print(f"  {'Links created':.<25} {stats.links_created}")
    console.print(f"  {'Cache hits':.<25} {stats.cache_hits}")
    console.print(f"  {'Errors':.<25} {stats.errors}")
    console.print(f"  {'Execution time':.<25} {stats.execution_time:.2f}s")
    console.print()

    if stats.provider_stats:
        table = Table(title="Provider Breakdown", show_header=True)
        table.add_column("Provider", style="cyan")
        table.add_column("Links", justify="right")
        table.add_column("Cache Hits", justify="right")
        table.add_column("Errors", justify="right")
        table.add_column("Avg Time", justify="right")

        for name, ps in stats.provider_stats.items():
            table.add_row(
                name, str(ps.links_generated), str(ps.cache_hits),
                str(ps.errors), f"{ps.avg_time:.4f}s",
            )
        console.print(table)

    console.print("[bold green]Finished successfully.[/]\n")


# ---------- Quality commands ----------

quality_app = typer.Typer(help="Quality engine: validate products and promotions")
app.add_typer(quality_app, name="quality")


def _build_quality_service():
    """Create a QualityEngine wired to the SQLite database."""
    from app.persistence.repositories import (
        SQLAlchemyProductRepository,
        SQLAlchemyPromotionRepository,
    )
    from app.persistence.repositories_quality import SQLAlchemyQualityReportRepository
    from app.quality.engine import QualityEngine
    from app.quality.scoring import ScoringEngine
    from app.quality.stats import QualityStatsService
    from app.quality.validators import build_default_validators

    init_db()
    settings = get_settings()
    product_repo = SQLAlchemyProductRepository()
    promotion_repo = SQLAlchemyPromotionRepository()
    report_repo = SQLAlchemyQualityReportRepository()

    validators = build_default_validators(
        product_repo=product_repo,
        promotion_repo=promotion_repo,
    )
    scoring = ScoringEngine(weights=settings.quality.weights)
    stats = QualityStatsService()
    engine = QualityEngine(
        validators,
        scoring,
        report_repo=report_repo,
        minimum_score=settings.quality.minimum_score,
        engine_version=settings.quality.engine_version,
        stats_service=stats,
    )
    return engine, product_repo, promotion_repo


def _index_promotions(promotions):
    """Map product id to its most recent promotion (by collected_at)."""
    from app.domain.entities.promotion import Promotion

    by_product: dict[int, Promotion] = {}
    for promo in promotions:
        current = by_product.get(promo.product_id)
        if current is None or promo.collected_at > current.collected_at:
            by_product[promo.product_id] = promo
    return by_product


@quality_app.command()
def run(
    limit: int = typer.Option(None, "--limit", help="Validate at most N products"),
    product_id: int = typer.Option(None, "--product-id", help="Validate a single product by ID"),
) -> None:
    """Validate all products and persist quality reports.

    Examples:
        automation quality run
        automation quality run --limit 50
        automation quality run --product-id 123
    """
    engine, product_repo, promotion_repo = _build_quality_service()

    if product_id is not None:
        products = [p for p in product_repo.find_all() if p.id == product_id]
        if not products:
            console.print(f"[red]Product {product_id} not found.[/]")
            raise typer.Exit(code=1)
    else:
        products = product_repo.find_all()
        if limit is not None and limit > 0:
            products = products[:limit]

    if not products:
        console.print("[yellow]No products found to validate.[/]")
        return

    promotions = _index_promotions(promotion_repo.find_all())
    console.print(f"\n[bold cyan]Validating {len(products)} products...[/]\n")

    stats = engine.run(products, promotions_by_product=promotions)
    _display_quality_run_summary(stats)


@quality_app.command()
def stats() -> None:
    """Show quality statistics aggregated from stored reports."""
    from app.persistence.repositories_quality import SQLAlchemyQualityReportRepository

    init_db()
    repo = SQLAlchemyQualityReportRepository()
    reports = repo.find_all()

    if not reports:
        console.print("[yellow]No quality reports found. Run 'automation quality run' first.[/]")
        return

    total = len(reports)
    scores = [r.overall_score for r in reports]
    by_status = repo.count_by_status()
    passed = sum(1 for r in reports if r.passes)
    failed = total - passed

    table = Table(title="Quality Statistics", show_header=True)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green", justify="right")
    table.add_row("Total Reports", str(total))
    table.add_row("Average Score", f"{sum(scores) / total:.2f}")
    table.add_row("Highest Score", f"{max(scores):.2f}")
    table.add_row("Lowest Score", f"{min(scores):.2f}")
    table.add_row("Passing", str(passed))
    table.add_row("Failing", str(failed))

    for status, count in sorted(by_status.items()):
        table.add_row(f"Reports ({status})", str(count))

    console.print(table)


@quality_app.command(name="report")
def report(product_id: int = typer.Option(..., "--product-id", help="Product ID to inspect")) -> None:
    """Show the latest stored quality report for a product.

    Examples:
        automation quality report --product-id 123
    """
    from app.persistence.repositories_quality import SQLAlchemyQualityReportRepository

    init_db()
    repo = SQLAlchemyQualityReportRepository()
    latest = repo.find_latest_by_product(product_id)

    if latest is None:
        console.print(f"[yellow]No quality report found for product {product_id}.[/]")
        return

    _display_single_report(latest)


@quality_app.command()
def product(product_id: int = typer.Argument(help="Product ID to validate live")) -> None:
    """Validate a single product live and show its report.

    Examples:
        automation quality product 123
    """
    engine, product_repo, promotion_repo = _build_quality_service()

    products = [p for p in product_repo.find_all() if p.id == product_id]
    if not products:
        console.print(f"[red]Product {product_id} not found.[/]")
        raise typer.Exit(code=1)

    promotions = _index_promotions(promotion_repo.find_all())
    report = engine.validate(products[0], promotions.get(product_id))
    _display_single_report(report)


def _display_quality_run_summary(stats) -> None:
    """Display a quality validation run summary."""
    console.print()
    console.print(f"  {'Products validated':.<25} {stats.products_validated}")
    console.print(f"  {'Average score':.<25} {stats.average_score}")
    console.print(f"  {'Highest score':.<25} {stats.highest_score}")
    console.print(f"  {'Lowest score':.<25} {stats.lowest_score}")
    console.print(f"  {'Passing':.<25} [green]{stats.passed_count}[/]")
    if stats.failed_count:
        console.print(f"  {'Failing':.<25} [red]{stats.failed_count}[/]")
    else:
        console.print(f"  {'Failing':.<25} 0")
    console.print(f"  {'Issues':.<25} {stats.issues_count}")
    console.print(f"  {'Warnings':.<25} {stats.warnings_count}")
    console.print(f"  {'Execution time':.<25} {stats.validation_time_ms / 1000:.2f}s")
    console.print()

    if stats.validator_metrics:
        table = Table(title="Validator Metrics", show_header=True)
        table.add_column("Validator", style="cyan")
        table.add_column("Executions", justify="right")
        table.add_column("Avg Time (ms)", justify="right")
        table.add_column("Failures", justify="right")

        for name, metric in sorted(stats.validator_metrics.items()):
            table.add_row(name, str(metric.executions), f"{metric.avg_time_ms:.2f}", str(metric.failures))

        console.print(table)

    console.print("[bold green]Quality validation complete.[/]\n")


def _display_single_report(report) -> None:
    """Display a single quality report."""
    status_color = {
        "excellent": "green",
        "good": "green",
        "fair": "yellow",
        "poor": "red",
        "invalid": "red",
    }.get(report.status.value, "white")
    pass_text = "[green]PASS[/]" if report.passes else "[red]FAIL[/]"

    table = Table(title=f"Quality Report — Product {report.product_id}", show_header=True)
    table.add_column("Property", style="cyan")
    table.add_column("Value")
    table.add_row("Overall Score", f"{report.overall_score:.2f} / 100")
    table.add_row("Status", f"[{status_color}]{report.status.value}[/]")
    table.add_row("Minimum", f"{report.minimum_score:.2f}")
    table.add_row("Result", pass_text)
    table.add_row("Engine Version", report.engine_version)
    table.add_row("Validated At", report.validated_at.strftime("%Y-%m-%d %H:%M:%S UTC"))
    console.print(table)

    if report.issues:
        console.print("\n[bold red]Issues:[/]")
        for issue in report.issues:
            console.print(f"  [red]•[/] {issue}")

    if report.warnings:
        console.print("\n[bold yellow]Warnings:[/]")
        for warning in report.warnings:
            console.print(f"  [yellow]•[/] {warning}")

    if report.checks:
        check_table = Table(title="Validator Breakdown", show_header=True)
        check_table.add_column("Validator", style="cyan")
        check_table.add_column("Score", justify="right")
        check_table.add_column("Passed")
        check_table.add_column("Message")
        for check in report.checks:
            passed = "[green]yes[/]" if check.passed else "[red]no[/]"
            check_table.add_row(check.validator, f"{check.score:.2f}", passed, check.message or "-")
        console.print("\n")
        console.print(check_table)

    console.print()


# ---------- Telegram commands ----------

telegram_app = typer.Typer(help="Telegram Publisher: send and schedule promotion posts")
app.add_typer(telegram_app, name="telegram")

scheduler_app = typer.Typer(help="Promo Scheduler: automated dispatch of due posts")
telegram_app.add_typer(scheduler_app, name="scheduler")

commission_app = typer.Typer(help="Commission Tracker: record and report affiliate commissions")
app.add_typer(commission_app, name="commission")


def _build_telegram_service():
    """Create the Telegram publisher/scheduler wired to the database.

    Uses a real HTTP bot when ``telegram.enabled`` is true and a bot token is
    configured; otherwise falls back to a fake (dry-run) bot so the CLI never
    crashes on an unconfigured setup.
    """
    from app.persistence.repositories_telegram import (
        SQLAlchemyPostRepository,
        SQLAlchemyPublicationEventRepository,
    )
    from app.telegram.providers.fake import FakeTelegramBot
    from app.telegram.providers.requests_bot import HTTPTelegramBot
    from app.telegram.services.publication_history import PublicationHistoryService
    from app.telegram.services.publication_rules import PublicationRulesService
    from app.telegram.services.publisher import TelegramPublisherService
    from app.telegram.services.scheduler import PromoScheduler

    init_db()
    settings = get_settings()
    cfg = settings.telegram
    post_repo = SQLAlchemyPostRepository()

    if cfg.enabled and cfg.bot_token:
        bot = HTTPTelegramBot(
            cfg.bot_token,
            timeout=cfg.request_timeout,
            max_retries=cfg.max_retries,
        )
    else:
        bot = FakeTelegramBot()
        logger.warning(
            "Telegram not configured (telegram.enabled=false or empty bot_token); "
            "using a fake dry-run bot"
        )

    history = None
    if cfg.history.enabled:
        history = PublicationHistoryService(SQLAlchemyPublicationEventRepository())

    rules = None
    if cfg.rules.enabled:
        rules = PublicationRulesService(
            min_quality_score=cfg.rules.min_quality_score,
            min_discount_percentage=cfg.rules.min_discount_percentage,
            allowed_stores=cfg.rules.allowed_stores,
            allowed_categories=cfg.rules.allowed_categories,
        )

    publisher = TelegramPublisherService(
        bot,
        post_repo,
        chat_id=cfg.chat_id,
        parse_mode=cfg.parse_mode,
        history=history,
        rules=rules,
    )
    scheduler = PromoScheduler(publisher)
    return publisher, scheduler


def _build_commission_service():
    """Create a CommissionTracker wired to the SQLite database."""
    from app.affiliate.services.commission_tracker import CommissionTracker
    from app.persistence.repositories_affiliate import SQLAlchemyAffiliateCommissionRepository

    init_db()
    repo = SQLAlchemyAffiliateCommissionRepository()
    return CommissionTracker(repo, default_currency=get_settings().commission.default_currency)


def _load_promotion_with_product(promotion_id: int):
    """Load a promotion and its product by promotion id, or ``(None, None)``."""
    from app.persistence.repositories import (
        SQLAlchemyProductRepository,
        SQLAlchemyPromotionRepository,
    )

    init_db()
    promo_repo = SQLAlchemyPromotionRepository()
    product_repo = SQLAlchemyProductRepository()

    promotion = next((p for p in promo_repo.find_all() if p.id == promotion_id), None)
    if promotion is None:
        return None, None
    product = next((p for p in product_repo.find_all() if p.id == promotion.product_id), None)
    return promotion, product


def _resolve_affiliate_url(product) -> str:
    """Resolve the monetized affiliate URL for a product, or ``""`` when none."""
    if product is None:
        return ""
    from app.affiliate.services.link_generator import AffiliateLinkGenerator

    service = _build_affiliate_service()
    generator = AffiliateLinkGenerator(
        service,
        campaign=get_settings().affiliate.default_campaign,
    )
    return generator.resolve_affiliate_url(product)


def _load_latest_quality_score(product) -> float | None:
    """Load the latest quality score for a product, or ``None``."""
    if product is None:
        return None
    from app.persistence.repositories_quality import SQLAlchemyQualityReportRepository

    report = SQLAlchemyQualityReportRepository().find_latest_by_product(product.id)
    return report.overall_score if report else None


def _parse_scheduled_at(value: str) -> datetime:
    """Parse an ``--at`` value (``YYYY-MM-DD[ HH:MM[:SS]]``) into an aware UTC datetime."""
    from datetime import datetime, timezone

    text = value.strip().replace("T", " ")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        raise ValueError(
            f'Invalid --at value {value!r}; use "YYYY-MM-DD[ HH:MM[:SS]]" (UTC when no tz)'
        ) from None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


@telegram_app.command("promo")
def telegram_promo(
    promotion_id: int = typer.Argument(help="Promotion ID to post"),
    chat_id: str = typer.Option("", "--chat-id", help="Target chat/channel (overrides config)"),
) -> None:
    """Send a promotion post to Telegram immediately.

    Examples:
        automation telegram promo 123
        automation telegram promo 123 --chat-id "@channel"
    """
    from app.telegram.services.publication_rules import PublicationRejectedError

    publisher, _ = _build_telegram_service()
    promotion, product = _load_promotion_with_product(promotion_id)
    if promotion is None:
        console.print(f"[red]Promotion {promotion_id} not found.[/]")
        raise typer.Exit(code=1)

    console.print(f"\n[bold cyan]Publishing promotion {promotion_id} to Telegram...[/]\n")
    quality_score = _load_latest_quality_score(product)
    try:
        post = publisher.publish(
            promotion,
            product=product,
            chat_id=chat_id,
            affiliate_url=_resolve_affiliate_url(product),
            quality_score=quality_score,
        )
    except PublicationRejectedError as exc:
        console.print(f"[red]Publication rejected:[/]")
        for reason in exc.decision.reasons:
            console.print(f"  - {reason}")
        raise typer.Exit(code=1)
    _display_post_result(post)


@telegram_app.command("schedule")
def telegram_schedule(
    promotion_id: int = typer.Argument(help="Promotion ID to schedule"),
    at: str = typer.Option("", "--at", help='Send time "YYYY-MM-DD[ HH:MM[:SS]]" (UTC when no tz)'),
    chat_id: str = typer.Option("", "--chat-id", help="Target chat/channel (overrides config)"),
) -> None:
    """Queue a promotion post to be sent later.

    Examples:
        automation telegram schedule 123 --at "2026-08-02 18:00"
        automation telegram schedule 123
    """
    from app.telegram.services.publication_rules import PublicationRejectedError

    promotion, product = _load_promotion_with_product(promotion_id)
    if promotion is None:
        console.print(f"[red]Promotion {promotion_id} not found.[/]")
        raise typer.Exit(code=1)

    try:
        scheduled_at = _parse_scheduled_at(at) if at else None
    except ValueError as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(code=1) from exc
    console.print(f"\n[bold cyan]Scheduling promotion {promotion_id}...[/]\n")

    _, scheduler = _build_telegram_service()
    quality_score = _load_latest_quality_score(product)
    try:
        post = scheduler.queue(
            promotion,
            product=product,
            chat_id=chat_id,
            scheduled_at=scheduled_at,
            affiliate_url=_resolve_affiliate_url(product),
            quality_score=quality_score,
        )
    except PublicationRejectedError as exc:
        console.print(f"[red]Publication rejected:[/]")
        for reason in exc.decision.reasons:
            console.print(f"  - {reason}")
        raise typer.Exit(code=1)
    _display_post_result(post)


@telegram_app.command("send-due")
def telegram_send_due() -> None:
    """Send every queued promotion post that is due."""
    _, scheduler = _build_telegram_service()
    console.print("\n[bold cyan]Dispatching due Telegram posts...[/]\n")
    dispatched = scheduler.dispatch_due()

    if not dispatched:
        console.print("[yellow]No due posts to dispatch.[/]")
        return

    for post in dispatched:
        _display_post_result(post)
    console.print(f"\n[bold green]Dispatched {len(dispatched)} post(s).[/]\n")


@telegram_app.command("status")
def telegram_status() -> None:
    """Show the tracked status of Telegram posts."""
    from app.persistence.repositories_telegram import SQLAlchemyPostRepository

    init_db()
    repo = SQLAlchemyPostRepository()
    counts = repo.count_by_status()
    total = repo.count()

    table = Table(title=f"Telegram Posts ({total})", show_header=True)
    table.add_column("Status", style="cyan")
    table.add_column("Count", style="green", justify="right")

    for status in ("queued", "sending", "sent", "failed"):
        table.add_row(status, str(counts.get(status, 0)))

    console.print(table)


@telegram_app.command("history")
def telegram_history(
    post_id: int = typer.Option(0, "--post-id", help="Show the history for a specific post"),
    promotion_id: int = typer.Option(0, "--promotion-id", help="Show the history for a promotion"),
    limit: int = typer.Option(20, "--limit", help="Max recent events to show (default 20)"),
) -> None:
    """Show the publication history event log.

    Examples:
        automation telegram history
        automation telegram history --post-id 3
        automation telegram history --promotion-id 5
    """
    from app.persistence.repositories_telegram import SQLAlchemyPublicationEventRepository
    from app.telegram.services.publication_history import PublicationHistoryService

    init_db()
    service = PublicationHistoryService(SQLAlchemyPublicationEventRepository())

    if post_id:
        events = service.history_for_post(post_id)
        title = f"Publication History — post {post_id}"
    elif promotion_id:
        events = service.history_for_promotion(promotion_id)
        title = f"Publication History — promotion {promotion_id}"
    else:
        events = service.recent(limit=limit)
        title = f"Publication History (recent {len(events)})"

    if not events:
        console.print("[yellow]No publication history recorded.[/]")
        return

    table = Table(title=title, show_header=True)
    table.add_column("ID", style="dim", justify="right")
    table.add_column("Post", justify="right")
    table.add_column("Promo", justify="right")
    table.add_column("Status", style="cyan")
    table.add_column("Detail", style="dim")
    table.add_column("When", style="dim")

    for event in events:
        table.add_row(
            str(event.id),
            str(event.post_id),
            str(event.promotion_id),
            event.status.value,
            event.detail,
            event.created_at.strftime("%Y-%m-%d %H:%M UTC"),
        )
    console.print(table)


@telegram_app.command("rules")
def telegram_rules_show() -> None:
    """Show the configured publication rules (Story-009).

    Examples:
        automation telegram rules
    """
    cfg = get_settings().telegram.rules
    table = Table(title="Publication Rules", show_header=True)
    table.add_column("Rule", style="cyan")
    table.add_column("Value", style="green")
    table.add_row("enabled", str(cfg.enabled))
    table.add_row("min quality score", f"{cfg.min_quality_score:g}")
    table.add_row("min discount %", f"{cfg.min_discount_percentage:g}")
    table.add_row("allowed stores", ", ".join(cfg.allowed_stores) or "(any)")
    table.add_row("allowed categories", ", ".join(cfg.allowed_categories) or "(any)")
    console.print(table)


@telegram_app.command("rules-check")
def telegram_rules_check(
    promotion_id: int = typer.Argument(help="Promotion ID to evaluate"),
) -> None:
    """Evaluate a promotion against the configured publication rules.

    Examples:
        automation telegram rules-check 123
    """
    from app.telegram.services.publication_rules import PublicationRulesService

    cfg = get_settings().telegram.rules
    if not cfg.enabled:
        console.print("[yellow]Publication rules are disabled.[/]")
        raise typer.Exit(code=1)

    rules = PublicationRulesService(
        min_quality_score=cfg.min_quality_score,
        min_discount_percentage=cfg.min_discount_percentage,
        allowed_stores=cfg.allowed_stores,
        allowed_categories=cfg.allowed_categories,
    )
    promotion, product = _load_promotion_with_product(promotion_id)
    if promotion is None:
        console.print(f"[red]Promotion {promotion_id} not found.[/]")
        raise typer.Exit(code=1)

    quality_score = _load_latest_quality_score(product)
    decision = rules.evaluate(promotion, product=product, quality_score=quality_score)

    if decision.approved:
        console.print(f"[green]Approved: promotion {promotion_id} can be published.[/]")
        return

    console.print(f"[red]Rejected: promotion {promotion_id} cannot be published.[/]")
    for reason in decision.reasons:
        console.print(f"  - {reason}")
    raise typer.Exit(code=1)


@scheduler_app.command("run")
def telegram_scheduler_run(
    iterations: int | None = typer.Option(
        None, "--iterations", help="Run N dispatch ticks then exit (default: until interrupted)"
    ),
    interval: float | None = typer.Option(
        None, "--interval", help="Seconds between dispatch ticks (default: from config)"
    ),
) -> None:
    """Run the automated dispatch loop for due Telegram posts.

    Example:
        automation telegram scheduler run
        automation telegram scheduler run --iterations 3 --interval 5
    """
    from app.telegram.services.dispatcher import PromoDispatcher

    _, scheduler = _build_telegram_service()
    scfg = get_settings().telegram.scheduler
    interval_seconds = interval if interval is not None else scfg.interval_seconds
    max_iterations = iterations if iterations is not None else scfg.max_iterations

    if not scfg.enabled:
        console.print(
            "[yellow]Note: telegram.scheduler.enabled is false — set it true "
            "in config.yaml to enable automated scheduling.[/]\n"
        )

    if max_iterations is not None:
        console.print(
            f"\n[bold cyan]Dispatching due posts {max_iterations} time(s) "
            f"every {interval_seconds:g}s...[/]\n"
        )
    else:
        console.print(
            f"\n[bold cyan]Promo Scheduler running — dispatching due posts "
            f"every {interval_seconds:g}s. Press Ctrl+C to stop.[/]\n"
        )

    try:
        dispatcher = PromoDispatcher(scheduler, interval_seconds=interval_seconds)
    except ValueError as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(code=1) from exc

    try:
        ticks = dispatcher.run(max_iterations=max_iterations)
    except KeyboardInterrupt:
        console.print("\n[yellow]Promo Scheduler stopped by user.[/]")
        raise typer.Exit(code=0)

    console.print(f"\n[bold green]Promo Scheduler finished {ticks} dispatch tick(s).[/]")


# ---------- Commission commands ----------

@commission_app.command("add")
def commission_add(
    provider: str = typer.Argument(help="Affiliate provider (e.g. amazon)"),
    product_id: int = typer.Option(..., "--product-id", help="Product that earned the commission"),
    amount: float = typer.Option(..., "--amount", help="Commission amount"),
    affiliate_link_id: int = typer.Option(None, "--affiliate-link-id", help="Affiliate link id"),
    promotion_id: int = typer.Option(None, "--promotion-id", help="Promotion id"),
    post_id: int = typer.Option(None, "--post-id", help="Telegram post id"),
    currency: str = typer.Option("", "--currency", help="Currency (defaults to config)"),
    reference: str = typer.Option("", "--reference", help="Provider transaction reference (dedupe key)"),
    status: str = typer.Option("pending", "--status", help="pending|confirmed|paid|voided"),
) -> None:
    """Record an affiliate commission.

    Examples:
        automation commission add amazon --product-id 123 --amount 5.50
        automation commission add amazon --product-id 123 --amount 5.50 --status confirmed
    """
    from app.affiliate.models.affiliate_commission import CommissionStatus

    try:
        parsed_status = CommissionStatus(status.lower())
    except ValueError:
        console.print(f"[red]Invalid status {status!r}; use pending|confirmed|paid|voided.[/]")
        raise typer.Exit(code=1)

    tracker = _build_commission_service()
    commission = tracker.record(
        product_id=product_id,
        provider=provider,
        amount=amount,
        affiliate_link_id=affiliate_link_id,
        promotion_id=promotion_id,
        post_id=post_id,
        currency=currency,
        status=parsed_status,
        reference=reference,
    )
    console.print(
        f"\n[green]Recorded[/] commission #{commission.id} — {commission.provider} "
        f"{commission.amount:.2f} {commission.currency} ({commission.status.value})."
    )


@commission_app.command("list")
def commission_list(
    provider: str = typer.Option("", "--provider", help="Filter by provider"),
    status: str = typer.Option("", "--status", help="Filter by status"),
) -> None:
    """List recorded commissions.

    Examples:
        automation commission list
        automation commission list --provider amazon
    """
    tracker = _build_commission_service()
    commissions = tracker.list(provider=provider, status=status)

    if not commissions:
        console.print("[yellow]No commissions recorded.[/]")
        return

    table = Table(title=f"Affiliate Commissions ({len(commissions)})", show_header=True)
    table.add_column("ID", style="dim", justify="right")
    table.add_column("Provider", style="cyan")
    table.add_column("Product", justify="right")
    table.add_column("Amount", style="green", justify="right")
    table.add_column("Currency")
    table.add_column("Status")
    table.add_column("Reference", style="dim")

    for c in commissions:
        table.add_row(
            str(c.id),
            c.provider,
            str(c.product_id),
            f"{c.amount:.2f}",
            c.currency,
            c.status.value,
            c.reference,
        )
    console.print(table)


@commission_app.command("status")
def commission_status(
    commission_id: int = typer.Argument(help="Commission id"),
    status: str = typer.Argument(help="pending|confirmed|paid|voided"),
) -> None:
    """Update a commission's status.

    Example:
        automation commission status 1 paid
    """
    from app.affiliate.models.affiliate_commission import CommissionStatus

    try:
        parsed_status = CommissionStatus(status.lower())
    except ValueError:
        console.print(f"[red]Invalid status {status!r}; use pending|confirmed|paid|voided.[/]")
        raise typer.Exit(code=1)

    tracker = _build_commission_service()
    try:
        commission = tracker.update_status(commission_id, parsed_status)
    except ValueError as exc:
        console.print(f"[red]{exc}[/]")
        raise typer.Exit(code=1) from exc
    console.print(
        f"\n[green]Updated[/] commission #{commission.id} — status is now {commission.status.value}."
    )


@commission_app.command("stats")
def commission_stats() -> None:
    """Show a summary of recorded commissions.

    Example:
        automation commission stats
    """
    tracker = _build_commission_service()
    summary = tracker.summary()

    table = Table(title="Commission Tracker", show_header=True)
    table.add_column("Status", style="cyan")
    table.add_column("Count", style="green", justify="right")

    for status in ("pending", "confirmed", "paid", "voided"):
        table.add_row(status, str(summary["by_status"].get(status, 0)))
    table.add_row("Total", str(summary["total"]))
    console.print(table)
    console.print(f"\n[bold]Confirmed + paid total: {summary['total_confirmed']:.2f} [/]")


def _display_post_result(post) -> None:
    """Display the outcome of a single Telegram post."""
    if post.status.value == "sent":
        console.print(f"[green]Sent[/] post {post.id} to {post.chat_id} (message {post.telegram_message_id}).")
    elif post.status.value == "queued":
        when = post.scheduled_at.strftime("%Y-%m-%d %H:%M UTC") if post.scheduled_at else "when due"
        console.print(f"[yellow]Queued[/] post {post.id} for {post.chat_id} ({when}).")
    else:
        console.print(f"[red]Failed[/] post {post.id} to {post.chat_id}: {post.error}")


if __name__ == "__main__":
    app()
