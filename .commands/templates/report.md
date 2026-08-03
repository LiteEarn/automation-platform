# Report: Story-006 — Affiliate Link Generator

**Type:** Implementation / Story

## Summary
Added an affiliate link generator that resolves a monetized URL for a product —
preferring an existing active link, falling back to any stored link, and finally
generating a new one via the affiliate engine. The resolved URL is embedded as a
clickable "Comprar" buy link in Telegram promotion posts, threaded through the
publisher, formatter, scheduler, and CLI (`telegram promo` / `telegram schedule`),
and persisted on the post model and its DB column.

## Work performed
- Commit `29716e7` (`feature/affiliate-link-generator`, pushed)
- New `app/affiliate/services/link_generator.py` — `AffiliateLinkGenerator`
- `app/telegram/services/publisher.py`, `message_formatter.py`, `scheduler.py` —
  `affiliate_url` threading (HTML-escaped)
- `app/telegram/models/promotion_post.py`, `app/persistence/models.py`,
  `app/persistence/repositories_telegram.py` — `affiliate_url` persistence
- `app/cli.py` — `_resolve_affiliate_url(product)` wired into promo/schedule
- `README.md` — module + folder tree updates
- Tests: new `test_affiliate_link_generator.py` (7); extended formatter,
  publisher, scheduler, repository, and CLI tests (9)

## Tests
- **Command run:** `python -m pytest tests/ -q`
- **Result:** 397 passed
- **Coverage:** 78%

## Metrics
- Tests added: 16
- Story status: ✅ DONE

## Next Story
Story-007 — Commission Tracker, from roadmap.md

## Notes / risks
- `telegram_posts.affiliate_url` is additive in the model, but `create_all` does
  not ALTER pre-existing tables; existing dev DBs need recreation or a manual
  migration (consistent with the repo's MVP create_all pattern).
