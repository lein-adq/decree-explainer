"""Run the whole chain for each decree: fetch, read, structure, reference, resolve, explain, save."""

from __future__ import annotations

import os
import sys
import traceback

from observatorio.analysis.changes import compute_changes
from observatorio.analysis.generate import generate_ficha
from observatorio.analysis.schema import Ficha
from observatorio.analysis.validate import load_blocklist, validate_ficha
from observatorio.db.repo import Repo
from observatorio.extract.text import UnreadablePdf, extract_text
from observatorio.gaceta.discover import DiscoveryError, discover
from observatorio.llm import LLM, QuotaExhausted
from observatorio.models import ListingEntry
from observatorio.parse.references import extract_references
from observatorio.parse.structure import parse_structure
from observatorio.parse.verify_references import verify_references
from observatorio.resolve.resolver import resolve
from observatorio.resolve.sources import NormSource


# Daily sees a few new norms per day; 4 listing pages (200 norms) covers weeks of downtime.
# More than that means the archive is empty or far behind: that is a backfill, not a daily run,
# and walking the whole listing (~28,000 norms) would call the AI for every decree.
DAILY_MAX_PAGES = 4


def _is_complete(state: dict | None) -> bool:
    if state is None:
        return False
    if state["text_status"] == "unreadable":
        return True
    if state["text_status"] != "ok":
        return False
    return state["kind"] != "DS" or state["ficha_status"] == "verificada"


def process_entry(entry: ListingEntry, *, client, repo: Repo, llm: LLM, sources: list[NormSource]) -> None:
    """Process one norm. Network and AI work happen first; everything is then saved in one transaction.

    The listing row is saved up front so a norm that fails midway stays visible as 'pending'
    and the next run retries it.
    """
    if _is_complete(repo.norm_state(entry.gaceta_id)):
        return
    repo.upsert_norm(entry)

    try:
        extracted = extract_text(client.pdf(entry.gaceta_id))
    except UnreadablePdf:
        repo.set_text_status(entry.gaceta_id, "unreadable")
        return

    articles = parse_structure(extracted.text)
    refs = extract_references(articles)
    if entry.kind == "DS" and refs:
        refs = verify_references(refs, articles, llm)
    items = [(r, resolve(r, repo, sources)) for r in refs]

    generation = None
    if entry.kind == "DS":
        changes = compute_changes(articles, items, repo)
        generation = generate_ficha(entry, articles, llm)
        ficha = generation.ficha.model_copy(update={"changes": changes}) if generation.ficha else None

    with repo.transaction():
        repo.save_text(entry.gaceta_id, extracted)
        repo.replace_articles(entry.gaceta_id, articles)
        repo.replace_references(entry.gaceta_id, items)
        if generation is not None:
            repo.save_ficha(
                entry.gaceta_id, ficha.model_dump(mode="json") if ficha else {},
                model=getattr(llm, "model", "unknown"), prompt_version=generation.prompt_version,
                status=generation.status, errors=generation.errors,
            )
        repo.set_text_status(entry.gaceta_id, "ok")


def _drop_republications(entries: list[ListingEntry], repo: Repo) -> list[ListingEntry]:
    """The Gaceta sometimes lists a decree twice (regular edition and a special edition with the
    annexes) under two gaceta_ids. Keep one per (kind, number): the stored one, else the first published."""
    stored = repo.gaceta_ids_by_number()
    kept: dict[tuple[str, int], ListingEntry] = {}
    for e in sorted(entries, key=lambda e: e.gaceta_id):
        key = (e.kind, e.number)
        if key in stored and stored[key] != e.gaceta_id:
            continue
        kept.setdefault(key, e)
    return list(kept.values())


def _process_all(entries: list[ListingEntry], **deps) -> int:
    code = 0
    quota_out = False
    entries = _drop_republications(entries, deps["repo"])
    for entry in sorted(entries, key=lambda e: (e.number, e.gaceta_id)):  # oldest first
        if quota_out and entry.kind == "DS":
            # Saved as a listing row only, so discovery treats it as known and the next run retries it.
            try:
                if not _is_complete(deps["repo"].norm_state(entry.gaceta_id)):
                    deps["repo"].upsert_norm(entry)
            except Exception as exc:
                code = 1
                print(f"FALLO {entry.kind} {entry.number}: {type(exc).__name__}: {exc}", file=sys.stderr)
            continue
        try:
            process_entry(entry, **deps)
            print(f"ok {entry.kind} {entry.number}")
        except QuotaExhausted:
            quota_out = True
            print(f"Cuota diaria de IA agotada en {entry.kind} {entry.number}: "
                  "los decretos supremos restantes quedan para la próxima ejecución.")
        except Exception as exc:  # one bad norm must not stop the others
            code = 1
            print(f"FALLO {entry.kind} {entry.number}: {type(exc).__name__}: {exc}", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
    return code


def _discover(client, **kw) -> list[ListingEntry] | None:
    try:
        return discover(client, **kw)
    except DiscoveryError as exc:
        print(f"FALLO descubrimiento: {exc}. Si el archivo está vacío o muy atrasado, use "
              f"`python -m observatorio backfill --from-number N`.", file=sys.stderr)
        return None
    except Exception as exc:
        print(f"FALLO descubrimiento: {type(exc).__name__}: {exc}", file=sys.stderr)
        return None


def _print_dry_run(entries: list[ListingEntry]) -> int:
    print(f"{len(entries)} normas por procesar")
    for e in sorted(entries, key=lambda e: e.number):
        print(f"  {e.kind} {e.number} ({e.decree_date.isoformat()}) gaceta_id={e.gaceta_id}")
    return 0


def run_daily(*, client, repo: Repo, llm: LLM, sources: list[NormSource], dry_run: bool = False) -> int:
    found = _discover(client, known_ids=repo.known_gaceta_ids(), max_pages=DAILY_MAX_PAGES)
    if found is None:
        return 1
    if dry_run:
        return _print_dry_run(found)
    retry = [e for e in repo.incomplete_entries() if e.gaceta_id not in {f.gaceta_id for f in found}]
    return _process_all(found + retry, client=client, repo=repo, llm=llm, sources=sources)


def run_backfill(*, from_number: int = 5503, client, repo: Repo, llm: LLM, sources: list[NormSource],
                 dry_run: bool = False) -> int:
    found = _discover(client, known_ids=set(), min_number=from_number)
    if found is None:
        return 1
    if dry_run:
        return _print_dry_run(found)
    return _process_all(found, client=client, repo=repo, llm=llm, sources=sources)


def status(repo: Repo, *, reverify: bool = False) -> int:
    c = repo.counts()
    print(f"normas: {c['norms']}")
    print(f"DS con ficha verificada: {c['ds_verified']}")
    print(f"DS con ficha pendiente: {c['ds_pending']}")
    print(f"ilegibles: {c['unreadable']}")
    print(f"referencias sin resolver: {c['unresolved_references']}")

    limit_mb = float(os.environ.get("DB_SIZE_LIMIT_MB") or 1024)
    size_mb = repo.database_size_bytes() / (1024 * 1024)
    pct = size_mb / limit_mb * 100
    print(f"tamaño de la base: {size_mb:.1f} MB de {limit_mb:.0f} MB ({pct:.0f} %)")
    if pct > 80:
        print(f"AVISO: base al {pct:.0f} % del límite")

    if not reverify:
        return 0
    code, blocklist = 0, load_blocklist()
    for row in repo.verified_fichas():
        result = validate_ficha(Ficha.model_validate(row["ficha"]), repo.get_articles(row["gaceta_id"]),
                                blocklist=blocklist)
        if not result.ok:
            code = 1
            print(f"FICHA INVÁLIDA gaceta_id={row['gaceta_id']}:")
            for err in result.errors:
                print(f"  - {err}")
    print("reverificación: " + ("todas las fichas verificadas siguen válidas" if code == 0 else "hay fichas inválidas"))
    return code
