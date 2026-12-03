"""Find decrees in the listing that are not yet in the archive."""

from observatorio.gaceta.listing import parse_listing
from observatorio.models import ListingEntry


class DiscoveryError(Exception):
    """The walk could not finish safely (page guard reached)."""


def discover(
    client, *, known_ids: set[int], min_number: int | None = None, max_pages: int = 600
) -> list[ListingEntry]:
    """Walk listing pages from newest; return unseen entries, newest first.

    Stops at the first page holding a known id (keeping only the entries before
    it), at a page where every entry is below `min_number`, or at the last page.
    Any fetch or format error propagates, so callers never see a partial result.
    """
    found: list[ListingEntry] = []
    for page_number in range(1, max_pages + 1):
        page = parse_listing(client.listing_page(page_number))
        for entry in page.entries:
            if entry.gaceta_id in known_ids:
                return found
            if min_number is None or entry.number >= min_number:
                found.append(entry)
        if min_number is not None and all(e.number < min_number for e in page.entries):
            return found
        if page.page >= page.total_pages:
            return found
    raise DiscoveryError(f"Reached max_pages={max_pages} without finding a stopping point")
