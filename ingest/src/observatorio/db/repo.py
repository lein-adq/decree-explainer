"""Postgres access for the ingest pipeline.

Every method runs in its own transaction, unless called inside `with repo.transaction():`,
where all of them share one connection and commit (or roll back) together.
"""

from contextlib import contextmanager, nullcontext
from importlib.resources import files
from typing import Literal

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from observatorio.models import Article, ExtractedText, ListingEntry, Reference, Resolution


class Repo:
    def __init__(self, dsn: str):
        self.dsn = dsn
        self._tx: psycopg.Connection | None = None

    def _connect(self):
        if self._tx is not None:
            return nullcontext(self._tx)
        return psycopg.connect(self.dsn, row_factory=dict_row)

    @contextmanager
    def transaction(self):
        with psycopg.connect(self.dsn, row_factory=dict_row) as conn:
            self._tx = conn
            try:
                yield
            finally:
                self._tx = None

    def apply_schema(self) -> None:
        sql = files("observatorio.db").joinpath("schema.sql").read_text(encoding="utf-8")
        with self._connect() as conn:
            conn.execute(sql)

    def known_gaceta_ids(self) -> set[int]:
        with self._connect() as conn:
            return {r["gaceta_id"] for r in conn.execute("select gaceta_id from norms")}

    def gaceta_ids_by_number(self) -> dict[tuple[str, int], int]:
        """(kind, number) -> gaceta_id of every stored norm."""
        with self._connect() as conn:
            return {(r["kind"], r["number"]): r["gaceta_id"]
                    for r in conn.execute("select kind, number, gaceta_id from norms")}

    def upsert_norm(self, e: ListingEntry) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                insert into norms (gaceta_id, kind, number, decree_date, published_date, edition, summary)
                values (%s, %s, %s, %s, %s, %s, %s)
                on conflict (gaceta_id) do update set
                    kind = excluded.kind, number = excluded.number,
                    decree_date = excluded.decree_date, published_date = excluded.published_date,
                    edition = excluded.edition, summary = excluded.summary
                """,
                (e.gaceta_id, e.kind, e.number, e.decree_date, e.published_date, e.edition, e.summary),
            )

    def set_text_status(self, gaceta_id: int, status: Literal["pending", "ok", "unreadable"]) -> None:
        with self._connect() as conn:
            conn.execute("update norms set text_status = %s where gaceta_id = %s", (status, gaceta_id))

    def save_text(self, gaceta_id: int, t: ExtractedText) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                insert into norm_texts (gaceta_id, raw_text, method, page_count)
                values (%s, %s, %s, %s)
                on conflict (gaceta_id) do update set
                    raw_text = excluded.raw_text, method = excluded.method,
                    page_count = excluded.page_count, fetched_at = now()
                """,
                (gaceta_id, t.text, t.method, t.page_count),
            )

    def replace_articles(self, gaceta_id: int, arts: list[Article]) -> None:
        with self._connect() as conn:
            conn.execute("delete from articles where gaceta_id = %s", (gaceta_id,))
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    insert into articles (gaceta_id, key, kind, number, heading, chapter, text, ordinal)
                    values (%s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    [(gaceta_id, a.key, a.kind, a.number, a.heading, a.chapter, a.text, a.ordinal) for a in arts],
                )

    def get_articles(self, gaceta_id: int) -> list[Article]:
        with self._connect() as conn:
            rows = conn.execute(
                "select key, kind, number, heading, chapter, text, ordinal from articles "
                "where gaceta_id = %s order by ordinal",
                (gaceta_id,),
            ).fetchall()
        return [Article(**r) for r in rows]

    def replace_references(self, gaceta_id: int, items: list[tuple[Reference, Resolution]]) -> None:
        with self._connect() as conn:
            conn.execute("delete from norm_references where origin_gaceta_id = %s", (gaceta_id,))
            with conn.cursor() as cur:
                cur.executemany(
                    """
                    insert into norm_references (
                        origin_gaceta_id, origin_article_key, target_kind, target_number, target_date,
                        target_article, target_paragraph, target_inciso, relation, raw,
                        resolution_status, resolved_gaceta_id, resolved_cited_norm_id, article_found)
                    values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    [
                        (gaceta_id, r.origin_article_key, r.target_kind, r.target_number, r.target_date,
                         r.target_article, r.target_paragraph, r.target_inciso, r.relation, r.raw,
                         s.status, s.gaceta_id, s.cited_norm_id, s.article_found)
                        for r, s in items
                    ],
                )

    def get_norm(self, kind: str, number: int) -> dict | None:
        with self._connect() as conn:
            return conn.execute(
                "select * from norms where kind = %s and number = %s", (kind, number)
            ).fetchone()

    def save_cited_norm(self, kind: str, number: str, title: str, text: str, source: str, url: str) -> int:
        with self._connect() as conn:
            row = conn.execute(
                """
                insert into cited_norms (kind, number, title, text, source, url)
                values (%s, %s, %s, %s, %s, %s)
                on conflict (kind, number) do update set
                    title = excluded.title, text = excluded.text, source = excluded.source,
                    url = excluded.url, fetched_at = now()
                returning id
                """,
                (kind, number, title, text, source, url),
            ).fetchone()
        return row["id"]

    def find_cited_norm(self, kind: str, number: str) -> dict | None:
        with self._connect() as conn:
            return conn.execute(
                "select * from cited_norms where kind = %s and number = %s", (kind, number)
            ).fetchone()

    def save_ficha(
        self, gaceta_id: int, ficha: dict, *, model: str, prompt_version: str,
        status: Literal["verificada", "pendiente"], errors: list[str],
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                insert into fichas (gaceta_id, ficha, model, prompt_version, status, validation_errors)
                values (%s, %s, %s, %s, %s, %s)
                on conflict (gaceta_id) do update set
                    ficha = excluded.ficha, model = excluded.model,
                    prompt_version = excluded.prompt_version, status = excluded.status,
                    validation_errors = excluded.validation_errors, generated_at = now()
                """,
                (gaceta_id, Jsonb(ficha), model, prompt_version, status, Jsonb(errors)),
            )

    def ds_without_verified_ficha(self) -> list[int]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                select n.gaceta_id from norms n
                left join fichas f on f.gaceta_id = n.gaceta_id
                where n.kind = 'DS' and (f.status is null or f.status <> 'verificada')
                order by n.number
                """
            ).fetchall()
        return [r["gaceta_id"] for r in rows]

    def counts(self) -> dict[str, int]:
        with self._connect() as conn:
            return conn.execute(
                """
                select
                  (select count(*) from norms) as norms,
                  (select count(*) from fichas f join norms n using (gaceta_id)
                     where n.kind = 'DS' and f.status = 'verificada') as ds_verified,
                  (select count(*) from fichas f join norms n using (gaceta_id)
                     where n.kind = 'DS' and f.status = 'pendiente') as ds_pending,
                  (select count(*) from norms where text_status = 'unreadable') as unreadable,
                  (select count(*) from norm_references
                     where resolution_status = 'sin_resolver') as unresolved_references
                """
            ).fetchone()

    def database_size_bytes(self) -> int:
        with self._connect() as conn:
            return conn.execute("select pg_database_size(current_database()) as size").fetchone()["size"]

    def norm_state(self, gaceta_id: int) -> dict | None:
        """text_status of the norm and the status of its ficha (None if it has none)."""
        with self._connect() as conn:
            return conn.execute(
                """
                select n.kind, n.text_status, f.status as ficha_status from norms n
                left join fichas f using (gaceta_id) where n.gaceta_id = %s
                """,
                (gaceta_id,),
            ).fetchone()

    def incomplete_entries(self) -> list[ListingEntry]:
        """Norms left pending by a failed run, and DS whose ficha is not verified."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                select n.gaceta_id, n.kind, n.number, n.decree_date, n.published_date, n.edition, n.summary
                from norms n left join fichas f using (gaceta_id)
                where n.text_status = 'pending'
                   or (n.kind = 'DS' and n.text_status = 'ok' and (f.status is null or f.status <> 'verificada'))
                order by n.number
                """
            ).fetchall()
        return [ListingEntry(**r) for r in rows]

    def verified_fichas(self) -> list[dict]:
        with self._connect() as conn:
            return conn.execute(
                "select gaceta_id, ficha from fichas where status = 'verificada' order by gaceta_id"
            ).fetchall()
