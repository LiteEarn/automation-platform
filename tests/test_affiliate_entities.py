"""Tests for affiliate domain entities."""

from datetime import datetime, timezone

from app.affiliate.models.affiliate_link import AffiliateLink, LinkStatus
from app.affiliate.models.affiliate_program import AffiliateProgram, ProgramStatus
from app.domain.entities.product import Product


class TestAffiliateProgram:
    def test_create_program(self):
        program = AffiliateProgram(
            provider="amazon",
            name="Amazon Associates",
            enabled=True,
            api_key="test-key",
            configuration={"tracking_tag": "test-20"},
        )
        assert program.provider == "amazon"
        assert program.name == "Amazon Associates"
        assert program.enabled is True
        assert program.api_key == "test-key"
        assert program.configuration == {"tracking_tag": "test-20"}
        assert program.status == ProgramStatus.ACTIVE

    def test_program_defaults(self):
        program = AffiliateProgram(provider="shopee", name="Shopee Affiliates")
        assert program.enabled is True
        assert program.api_key == ""
        assert program.api_secret == ""
        assert program.access_token == ""
        assert program.refresh_token == ""
        assert program.configuration == {}
        assert program.status == ProgramStatus.ACTIVE
        assert isinstance(program.created_at, datetime)

    def test_program_status_enum(self):
        assert ProgramStatus.ACTIVE.value == "active"
        assert ProgramStatus.INACTIVE.value == "inactive"
        assert ProgramStatus.PENDING.value == "pending"
        assert ProgramStatus.SUSPENDED.value == "suspended"

    def test_program_from_attributes(self):
        assert AffiliateProgram.model_config["from_attributes"] is True


class TestAffiliateLink:
    def test_create_link(self):
        link = AffiliateLink(
            product_id=1,
            provider="amazon",
            original_url="https://amazon.com/dp/B00TEST",
            affiliate_url="https://amazon.com/dp/B00TEST?tag=test-20",
            campaign="black_friday",
            sub_id="ig_stories",
        )
        assert link.product_id == 1
        assert link.provider == "amazon"
        assert link.campaign == "black_friday"
        assert link.sub_id == "ig_stories"
        assert link.status == LinkStatus.ACTIVE

    def test_link_defaults(self):
        link = AffiliateLink(
            product_id=1,
            provider="shopee",
            original_url="https://shopee.com/product/123",
            affiliate_url="https://shopee.com/product/123?affiliate_id=test",
        )
        assert link.campaign == ""
        assert link.sub_id == ""
        assert link.short_url == ""
        assert link.metadata == {}
        assert link.status == LinkStatus.ACTIVE
        assert isinstance(link.created_at, datetime)

    def test_link_status_enum(self):
        assert LinkStatus.ACTIVE.value == "active"
        assert LinkStatus.INACTIVE.value == "inactive"
        assert LinkStatus.EXPIRED.value == "expired"
        assert LinkStatus.BROKEN.value == "broken"

    def test_link_from_attributes(self):
        assert AffiliateLink.model_config["from_attributes"] is True
