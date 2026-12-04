"""Capture live test fixtures from the Gaceta Oficial de Bolivia.

Run from a machine that can reach the Gaceta:
    python ingest/scripts/capture_fixtures.py

Writes ingest/tests/fixtures/listing_page1.html, listing_page2.html,
ds_sample.pdf and ds_sample.html (the HTML text view of the same decree).

Values observed on 2026-12-02 (for reference; tests assert on the captured files):
first entry gaceta_id=405061, kind="DP", number=5787, published_date=2026-12-02,
edition="2136NEC", decree_date=2026-12-01; total_items=28270, total_pages=566.
"""

import os
import re
import sys
import time
from pathlib import Path

import httpx

BASE = "https://gacetaoficialdebolivia.gob.bo"
OUT = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
UA = "ObservatorioDecretosBot/1.0" + (f" (+{os.environ['CONTACT_URL']})" if os.environ.get("CONTACT_URL") else "")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with httpx.Client(headers={"User-Agent": UA}, timeout=60, follow_redirects=True) as http:
        def get(path: str) -> httpx.Response:
            r = http.get(BASE + path)
            r.raise_for_status()
            time.sleep(2)
            return r

        page1 = get("/normas/listadonor/11").text
        (OUT / "listing_page1.html").write_text(page1, encoding="utf-8")
        (OUT / "listing_page2.html").write_text(get("/normas/listadonor/11/page:2").text, encoding="utf-8")

        m = re.search(r"Decreto Supremo N° \d+.*?/normas/verGratis_gob/(\d+)", page1, re.S)
        if not m:
            print("No Decreto Supremo on page 1", file=sys.stderr)
            return 1
        ds_id = m.group(1)
        (OUT / "ds_sample.pdf").write_bytes(get(f"/normas/descargarNrms/{ds_id}").content)
        (OUT / "ds_sample.html").write_text(get(f"/normas/verGratis_gob/{ds_id}").text, encoding="utf-8")
        print(f"captured listing pages 1-2 and DS gaceta_id={ds_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
