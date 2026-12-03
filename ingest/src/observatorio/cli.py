"""python -m observatorio daily|backfill|status"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import httpx

from observatorio.db.repo import Repo
from observatorio.gaceta.client import GacetaClient
from observatorio.llm import AnthropicLLM
from observatorio.pipeline import run_backfill, run_daily, status
from observatorio.resolve.sources import GacetaSearchSource, LexivoxSource


def load_dotenv(path: Path) -> None:
    """Minimal .env reader: KEY=VALUE lines; real environment variables win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        if value.strip():
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _user_agent() -> str:
    contact = os.environ.get("CONTACT_URL", "").strip()
    return f"ObservatorioDecretosBot/1.0 (+{contact})" if contact else "ObservatorioDecretosBot/1.0"


def _repo() -> Repo:
    dsn = os.environ.get("DATABASE_URL")
    if not dsn:
        raise SystemExit("Falta DATABASE_URL (ver .env.example)")
    repo = Repo(dsn)
    repo.apply_schema()
    return repo


def _deps(dry_run: bool) -> dict:
    client = GacetaClient(user_agent=_user_agent())
    lexivox = httpx.Client(timeout=60, follow_redirects=True, headers={"User-Agent": _user_agent()})
    return {
        "client": client,
        "repo": _repo(),
        "llm": None if dry_run else AnthropicLLM(),
        "sources": [GacetaSearchSource(client), LexivoxSource(lexivox)],
        "dry_run": dry_run,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="observatorio")
    sub = parser.add_subparsers(dest="command", required=True)
    daily = sub.add_parser("daily", help="procesa las normas nuevas y reintenta las incompletas")
    daily.add_argument("--dry-run", action="store_true", help="solo descubre e imprime")
    backfill = sub.add_parser("backfill", help="carga inicial desde un número de DS")
    backfill.add_argument("--from-number", type=int, default=5503)
    backfill.add_argument("--dry-run", action="store_true", help="solo descubre e imprime")
    st = sub.add_parser("status", help="conteos y tamaño de la base")
    st.add_argument("--reverify", action="store_true", help="vuelve a validar las fichas verificadas")
    return parser


def main(argv: list[str] | None = None) -> int:
    load_dotenv(Path.cwd() / ".env")
    args = build_parser().parse_args(argv)
    if args.command == "status":
        return status(_repo(), reverify=args.reverify)
    if args.command == "daily":
        return run_daily(**_deps(args.dry_run))
    return run_backfill(from_number=args.from_number, **_deps(args.dry_run))
