"""Tests for the promotion message formatter."""

from app.domain.entities.product import Product
from app.domain.entities.promotion import Promotion
from app.telegram.services.message_formatter import PromotionMessageFormatter


def _make_promotion(**overrides) -> Promotion:
    defaults = {
        "id": 7,
        "product_id": 3,
        "source": "promobit",
        "promotion_url": "https://promobit.com/ofertas/7",
        "current_price": 99.9,
        "original_price": 199.0,
        "discount_percentage": 50.0,
        "currency": "BRL",
    }
    defaults.update(overrides)
    return Promotion(**defaults)


def _make_product(**overrides) -> Product:
    defaults = {
        "id": 3,
        "title": "Smartphone <Pro>",
        "store": "Amazon",
        "product_url": "https://amazon.com.br/dp/B0TEST",
    }
    defaults.update(overrides)
    return Product(**defaults)


class TestPromotionMessageFormatter:
    def test_full_message(self) -> None:
        formatter = PromotionMessageFormatter()
        text = formatter.format(_make_promotion(), _make_product())

        assert "<b>Smartphone &lt;Pro&gt;</b>" in text
        assert "R$ 99.90" in text
        assert "-50%" in text
        assert "de R$ 199.00" in text
        assert "Amazon" in text
        assert "https://promobit.com/ofertas/7" in text

    def test_escapes_html_in_title_and_store(self) -> None:
        formatter = PromotionMessageFormatter()
        promo = _make_promotion()
        product = _make_product(title="<script>alert(1)</script>", store="A&B <Shop>")
        text = formatter.format(promo, product)

        assert "<script>" not in text
        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in text
        assert "A&amp;B &lt;Shop&gt;" in text

    def test_without_product_uses_promotion_url_as_title(self) -> None:
        formatter = PromotionMessageFormatter()
        text = formatter.format(_make_promotion(), None)

        assert "https://promobit.com/ofertas/7" in text
        assert "R$ 99.90" in text

    def test_no_price_fields(self) -> None:
        formatter = PromotionMessageFormatter()
        promo = _make_promotion(
            current_price=None,
            original_price=None,
            discount_percentage=None,
        )
        text = formatter.format(promo, _make_product())
        assert "R$" not in text
        assert "Amazon" in text

    def test_usd_currency(self) -> None:
        formatter = PromotionMessageFormatter()
        promo = _make_promotion(
            current_price=9.99,
            original_price=None,
            discount_percentage=None,
            currency="USD",
        )
        text = formatter.format(promo, None)
        assert "$ 9.99" in text

    def test_affiliate_url_renders_buy_anchor(self) -> None:
        formatter = PromotionMessageFormatter()
        text = formatter.format(
            _make_promotion(),
            _make_product(),
            affiliate_url="https://amazon.com.br/dp/B0TEST?tag=auto-20&x=1",
        )

        assert '<a href="https://amazon.com.br/dp/B0TEST?tag=auto-20&amp;x=1">Comprar</a>' in text
        assert "https://promobit.com/ofertas/7" in text

    def test_affiliate_url_is_html_escaped(self) -> None:
        formatter = PromotionMessageFormatter()
        text = formatter.format(
            _make_promotion(),
            None,
            affiliate_url='https://example.com/?a=1&b="x"',
        )

        assert 'href="https://example.com/?a=1&amp;b=&quot;x&quot;"' in text

    def test_without_affiliate_url_keeps_previous_format(self) -> None:
        formatter = PromotionMessageFormatter()
        text = formatter.format(_make_promotion(), _make_product())

        assert "<a href=" not in text
        assert "Comprar" not in text
