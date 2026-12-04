from datetime import date

import psycopg
import pytest

from observatorio.models import Article, ExtractedText, ListingEntry, Reference, Resolution


def entry(gaceta_id=405061, kind="DS", number=5780, summary="Autoriza algo."):
    return ListingEntry(
        gaceta_id=gaceta_id,
        kind=kind,
        number=number,
        decree_date=date(2026, 12, 1),
        published_date=date(2026, 12, 2),
        edition="2136NEC",
        summary=summary,
    )


def art(key, ordinal, text="Texto."):
    return Article(
        key=key, kind="articulo", number=key.removeprefix("art-"), heading=None,
        chapter=None, text=text, ordinal=ordinal,
    )


def ref(number="789", relation="modifica"):
    return Reference(
        origin_article_key="art-1", target_kind="DS", target_number=number,
        target_date=None, target_article="art-18", target_paragraph=None,
        target_inciso=None, relation=relation, raw=f"Decreto Supremo N° {number}",
    )


UNRESOLVED = Resolution(status="sin_resolver", gaceta_id=None, cited_norm_id=None, article_found=None)


def test_upsert_norm_is_idempotent(repo, pg_dsn):
    repo.upsert_norm(entry())
    repo.upsert_norm(entry(summary="Resumen corregido."))
    with psycopg.connect(pg_dsn) as conn:
        rows = conn.execute("select summary from norms").fetchall()
    assert rows == [("Resumen corregido.",)]


def test_known_gaceta_ids(repo):
    repo.upsert_norm(entry(gaceta_id=1, number=5503))
    repo.upsert_norm(entry(gaceta_id=2, kind="DP", number=5504))
    assert repo.known_gaceta_ids() == {1, 2}


def test_replace_articles_roundtrip(repo):
    repo.upsert_norm(entry())
    arts = [art("art-2", 1), art("art-1", 0)]
    repo.replace_articles(405061, arts)
    repo.replace_articles(405061, arts)
    assert [a.key for a in repo.get_articles(405061)] == ["art-1", "art-2"]
    assert repo.get_articles(405061)[0] == art("art-1", 0)


def test_replace_references_replaces_not_appends(repo, pg_dsn):
    repo.upsert_norm(entry())
    repo.replace_references(405061, [(ref("789"), UNRESOLVED), (ref("2739"), UNRESOLVED)])
    repo.replace_references(405061, [(ref("1000", "deroga"), UNRESOLVED)])
    with psycopg.connect(pg_dsn) as conn:
        rows = conn.execute(
            "select target_number, relation, resolution_status from norm_references"
        ).fetchall()
    assert rows == [("1000", "deroga", "sin_resolver")]


def test_save_ficha_overwrites_and_keeps_status(repo, pg_dsn):
    repo.upsert_norm(entry())
    repo.save_ficha(405061, {"v": 1}, model="m1", prompt_version="1.0", status="pendiente", errors=["x"])
    repo.save_ficha(405061, {"v": 2}, model="m2", prompt_version="1.0", status="verificada", errors=[])
    with psycopg.connect(pg_dsn) as conn:
        rows = conn.execute("select ficha, model, status, validation_errors from fichas").fetchall()
    assert rows == [({"v": 2}, "m2", "verificada", [])]
    assert repo.ds_without_verified_ficha() == []


def test_ds_without_verified_ficha_ignores_dp(repo):
    repo.upsert_norm(entry(gaceta_id=1, kind="DS", number=5503))
    repo.upsert_norm(entry(gaceta_id=2, kind="DP", number=5504))
    assert repo.ds_without_verified_ficha() == [1]


def test_cited_norm_unique_by_kind_number(repo):
    first = repo.save_cited_norm("LEY", "2042", "Ley 2042", "Texto", "lexivox", "https://x")
    second = repo.save_cited_norm("LEY", "2042", "Ley 2042", "Texto nuevo", "lexivox", "https://x")
    assert first == second
    assert repo.find_cited_norm("LEY", "2042")["text"] == "Texto nuevo"
    assert repo.find_cited_norm("LEY", "9999") is None


def test_get_norm_and_save_text(repo):
    repo.upsert_norm(entry())
    repo.save_text(405061, ExtractedText(text="DECRETO SUPREMO", method="pdf", page_count=2))
    repo.set_text_status(405061, "ok")
    norm = repo.get_norm("DS", 5780)
    assert norm["gaceta_id"] == 405061 and norm["text_status"] == "ok"
    assert repo.get_norm("DS", 1) is None


def test_database_size_bytes_is_positive(repo):
    assert repo.database_size_bytes() > 0


def test_counts(repo):
    repo.upsert_norm(entry(gaceta_id=1, number=5503))
    repo.set_text_status(1, "unreadable")
    repo.replace_references(1, [(ref(), UNRESOLVED)])
    c = repo.counts()
    assert c["norms"] == 1 and c["unreadable"] == 1 and c["unresolved_references"] == 1
    assert c["ds_verified"] == 0 and c["ds_pending"] == 0
