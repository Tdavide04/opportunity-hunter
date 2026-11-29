"""Completes Listings from their item page, for adapters whose list page lacks shipping and description (Vinted).

- New Listings: one item page each (prices, description, platform), so a description can match or exclude them.
- Listings a profile wants whose shipping is still unknown: one item page for the total cost (ADR-0011).
Both share one budget of item pages per list page; Listings neither new nor wanted cost no request."""
import logging
from collections.abc import Collection
from typing import Any

from opportunity_hunter.adapter import DetailsSource, ItemPricing, PermanentMarketplaceError, PricingSource, TransientMarketplaceError
from opportunity_hunter.db.models import Listing, SearchProfile
from opportunity_hunter.hunter.matching import match

logger = logging.getLogger(__name__)


def complete_details(source: DetailsSource, params: dict[str, Any], created: list[Listing], profiles: list[SearchProfile], limit: int) -> set[str]:
    """Read the item page of new Listings, those a profile already wants first, at most `limit` pages.

    shortcut: new Listings beyond the limit keep the list page data only; raise the limit if baselines of large
    queries leave too many without a description. A transient error ends the round, a permanent one skips that
    Listing. Returns the External IDs whose page was requested.
    """
    wanted = [lst for lst in created if any(match(lst, p).matched for p in profiles)]
    ordered = wanted + [lst for lst in created if lst not in wanted]
    requested: set[str] = set()
    for listing in ordered[:limit]:
        requested.add(listing.external_id)
        log = {"marketplace": listing.marketplace, "external_id": listing.external_id}
        try:
            details = source.item_details(params, listing.external_id)
        except TransientMarketplaceError as exc:
            logger.warning("item details stopped", extra={"event": "details_stopped", "reason": str(exc), **log})
            break
        except PermanentMarketplaceError as exc:
            logger.warning("item details failed", extra={"event": "details_failed", "status": exc.status, "reason": str(exc), **log})
            continue
        apply_pricing(listing, details.pricing)
        if details.description:
            listing.description = details.description
        listing.attributes = details.attributes
    return requested


def complete_pricing(
    source: PricingSource, params: dict[str, Any], listings: list[Listing], profiles: list[SearchProfile], limit: int,
    already_read: Collection[str] = (),
) -> int:
    """Price the Listings with unknown shipping that match at least one profile, at most `limit` item pages.

    shortcut: a Listing beyond the limit or whose page fails stays unknown until it changes again; add a backlog
    pass if baselines of large queries leave too many unknown. A transient error ends the round (the Marketplace
    is struggling); a permanent one skips that Listing. Returns the item pages requested.
    """
    requested = 0
    for listing in listings:
        if requested >= limit:
            break
        if listing.external_id in already_read or listing.shipping_status != "unknown" or not any(match(listing, profile).matched for profile in profiles):
            continue
        requested += 1
        log = {"marketplace": listing.marketplace, "external_id": listing.external_id}
        try:
            apply_pricing(listing, source.item_pricing(params, listing.external_id))
        except TransientMarketplaceError as exc:
            logger.warning("item pricing stopped", extra={"event": "pricing_stopped", "reason": str(exc), **log})
            break
        except PermanentMarketplaceError as exc:
            logger.warning("item pricing failed", extra={"event": "pricing_failed", "status": exc.status, "reason": str(exc), **log})
    return requested


def apply_pricing(listing: Listing, pricing: ItemPricing) -> None:
    """Copy shipping and fees onto the Listing; amounts in another currency than its price are not comparable."""
    if pricing.currency is not None and pricing.currency != listing.currency:
        return
    if pricing.shipping_status != "unknown":
        listing.shipping_status = pricing.shipping_status
        listing.shipping_amount = pricing.shipping_amount
    if pricing.fees_amount is not None:
        listing.fees_amount = pricing.fees_amount
