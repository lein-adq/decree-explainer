"""Reachability probe: can this machine read the Gaceta listing?

Prints `OK total_items=<n> first=<kind> <number>` and exits 0, or prints the
failing status and URL and exits 1. Used from GitHub Actions (Task 3 gate).
"""

import sys

from observatorio.gaceta.client import GacetaClient, SourceUnavailable
from observatorio.gaceta.listing import ListingFormatError, parse_listing


def main() -> int:
    try:
        page = parse_listing(GacetaClient().listing_page(1))
    except SourceUnavailable as exc:
        print(f"FAIL status={exc.status} url={exc.url}")
        return 1
    except ListingFormatError as exc:
        print(f"FAIL format: {exc}")
        return 1
    first = page.entries[0]
    print(f"OK total_items={page.total_items} first={first.kind} {first.number}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
