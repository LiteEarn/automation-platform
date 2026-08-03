"""Render a promotion (and its product) into a Telegram message.

User-provided fields (title, store, source) are HTML-escaped so that the
message never injects markup into the configured ``parse_mode``.
"""

from __future__ import annotations

from html import escape

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion


def _fmt_price(value: float | None, currency: str) -> str:
    if value is None:
        return ""
    symbol = {"BRL": "R$", "USD": "$", "EUR": "€"}.get(currency, "")
    return f"{symbol} {value:,.2f}".strip()


class PromotionMessageFormatter:
    """Format a promotion into a concise Telegram post."""

    def format(
        self,
        promotion: Promotion,
        product: Product | None = None,
        affiliate_url: str = "",
    ) -> str:
        """Build the message text for a promotion.

        Args:
            promotion: The promotion to render.
            product: Optional product to enrich the title and add a link.
            affiliate_url: Optional monetized affiliate URL; when provided it
                is rendered as the clickable buy link instead of the deal URL.

        Returns:
            The message body as a single string.
        """
        lines: list[str] = []

        title = (product.title if product else "") or promotion.promotion_url
        if title:
            lines.append(f"<b>{escape(title)}</b>")

        price = _fmt_price(promotion.current_price, promotion.currency)
        original = _fmt_price(promotion.original_price, promotion.currency)
        discount = promotion.discount_percentage

        price_bits = []
        if price:
            price_bits.append(price)
        if discount is not None:
            price_bits.append(f"-{discount:.0f}%")
        if original:
            price_bits.append(f"de {original}")
        if price_bits:
            lines.append(" · ".join(price_bits))

        store = product.store if product else ""
        if store:
            lines.append(escape(store))

        url = promotion.promotion_url
        if url:
            lines.append(url)

        if affiliate_url:
            lines.append(f'<a href="{escape(affiliate_url)}">Comprar</a>')

        return "\n".join(lines)
