# Automation Platform Roadmap

## 🎯 MVP Goal

**Publish affiliate promotions automatically to a Telegram channel and
generate the first affiliate commission.**

------------------------------------------------------------------------

# Epic 1 --- Data Acquisition Foundation ✅

## Story-001 --- Deals Collector ✅

-   Collect promotions from Promobit, Pelando and Gatry
-   Normalize data
-   Persist Products and Promotions
-   CLI commands
-   Automated tests

## Story-002 --- Canonical URL Resolution ✅

-   Resolve final store URLs
-   Remove tracking parameters
-   Detect aggregator URLs
-   TTL cache
-   Retry with exponential backoff
-   Metrics
-   Strategy Pattern
-   Automated tests

------------------------------------------------------------------------

# Epic 2 --- Data Quality ✅

## Story-003 --- Quality Engine ✅

-   Independent validators
-   Weighted scoring engine
-   Quality reports
-   Persistence
-   Metrics
-   CLI
-   Automated tests

------------------------------------------------------------------------

# Epic 3 --- Monetization MVP 🚧

## Story-004 --- Telegram Publisher

**Status:** Next

Deliverables: - Telegram Bot API integration - Publish messages and
photos - Marketplace-specific templates - Inline keyboard with affiliate
link - Health check - Unit tests

**Business milestone:** First promotion published automatically.

------------------------------------------------------------------------

## Story-005 --- Publication History

Create Publication entity: - channel - product - promotion -
affiliate_link - telegram_message_id - status - published_at -
retry_count - error

Purpose: - Prevent duplicate publications - Audit trail - Retry
support - Future analytics

------------------------------------------------------------------------

## Story-006 --- Publication Rules

Simple configurable rules: - Minimum quality score - Minimum discount -
Allowed stores - Allowed categories

Only approved promotions can be published.

------------------------------------------------------------------------

## Story-007 --- Scheduler

Execute the complete pipeline automatically on a configurable schedule.

------------------------------------------------------------------------

# 🎯 MVP Complete

Pipeline:

Collector → Canonical URL Resolver → Quality Engine → Affiliate Engine →
Telegram Publisher

**Business objective:** Generate the first affiliate commission.

------------------------------------------------------------------------

# Epic 4 --- Growth

## Story-008 --- Merchant Engine

Merchant entity and marketplace configuration.

## Story-009 --- Rules Engine

Advanced publication and business rules.

## Story-010 --- Media Engine

Generate social media assets.

## Story-011 --- AI Engine

Generate captions, titles, hashtags and CTAs.

## Story-012 --- Instagram Publisher

## Story-013 --- Threads Publisher

## Story-014 --- Facebook Publisher

## Story-015 --- WhatsApp Publisher

------------------------------------------------------------------------

# Epic 5 --- Analytics

## Story-016 --- Dashboard

## Story-017 --- Quality Analytics

## Story-018 --- Publication Analytics

## Story-019 --- Affiliate Analytics

------------------------------------------------------------------------

# Epic 6 --- Intelligence

## Story-020 --- Price History

## Story-021 --- Lowest Price Detection

## Story-022 --- Trend Detection

## Story-023 --- Promotion Ranking

## Story-024 --- Recommendation Engine

------------------------------------------------------------------------

# Roadmap Summary

  Epic               Status
  ------------------ ----------------
  Data Acquisition   ✅ Completed
  Data Quality       ✅ Completed
  Monetization MVP   🚧 In Progress
  Growth             ⏳ Planned
  Analytics          ⏳ Planned
  Intelligence       ⏳ Planned

------------------------------------------------------------------------

# Business Milestones

1.  🎯 First promotion published automatically.
2.  💰 First affiliate commission.
3.  📈 First R\$100 in affiliate revenue.
4.  🚀 First 1,000 Telegram subscribers.
5.  🤖 First automatic Instagram publication.
