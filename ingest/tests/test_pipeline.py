from pathlib import Path

import pytest

from listing_builder import listing_html, make_entry
from observatorio.extract.text import extract_text
from observatorio.gaceta.client import SourceUnavailable
from observatorio.llm import LLMError, QuotaExhausted
from observatorio.parse.structure import parse_structure
from observatorio.pipeline import process_entry, run_backfill, run_daily, status

FIXTURES = Path(__file__).parent / "fixtures"
PDF = (FIXTURES / "ds_sample.pdf").read_bytes()
ARTICLES = parse_structure(extract_text(PDF).text)
ART = next(a for a in ARTICLES if a.key == "art-unico")
FRAGMENT = " ".join(ART.text.split())[:40]


class FakeClient:
    def __init__(self, entries, *, unreadable=(), failing_pdf=(), fail_listing=False):
        self.entries = sorted(entries, key=lambda e: -e.number)  # listing is newest first
        self.unreadable, self.failing_pdf, self.fail_listing = set(unreadable), set(failing_pdf), fail_listing
        self.pdf_calls: list[int] = []

    def listing_page(self, page):
        if self.fail_listing:
            raise SourceUnavailable("https://gaceta/listing", 503)
        return listing_html(self.entries, 1, 1)

    def pdf(self, gaceta_id):
        self.pdf_calls.append(gaceta_id)
        if gaceta_id in self.failing_pdf:
            raise SourceUnavailable(f"https://gaceta/pdf/{gaceta_id}", 500)
        return b"not a pdf" if gaceta_id in self.unreadable else PDF


class ScriptedLLM:
    model = "fake-model"

    def __init__(self, fail=False, quota_after=None):
        self.fail = fail
        self.quota_after = quota_after  # number of successful calls before the daily quota runs out
        self.calls = 0
        self.ficha_calls = 0
        self.verify_calls = 0

    def complete_json(self, *, system, user, schema, max_tokens=4096):
        if self.fail:
            raise LLMError("boom")
        if self.quota_after is not None and self.calls >= self.quota_after:
            raise QuotaExhausted("4006: daily free allocation used up")
        self.calls += 1
        if "verdicts" in schema["properties"]:
            self.verify_calls += 1
            return {"verdicts": []}
        self.ficha_calls += 1
        claim = {"text": "Modifica la capacitación.", "citations": [{"article_key": "art-unico", "fragment": FRAGMENT}]}
        return {"what_it_says": [claim],
                "purpose_and_mechanisms": {"purpose": None, "character": None, "scope": None, "executor": None,
                                           "term": None, "legal_framework": []},
                "affected": [], "in_force": None, "needs_regulation": [], "scenarios": [],
                "limits": ["El texto no indica costos."]}


class NoSource:
    def fetch(self, kind, number, date):
        return None


def run(fn, client, repo, llm=None, **kw):
    return fn(client=client, repo=repo, llm=llm or ScriptedLLM(), sources=[NoSource()], **kw)


def table(repo, sql):
    with repo._connect() as conn:
        return conn.execute(sql).fetchall()


def test_ds_happy_path_persists_everything(repo):
    entry = make_entry(5780)
    llm = ScriptedLLM()
    process_entry(entry, client=FakeClient([entry]), repo=repo, llm=llm, sources=[NoSource()])
    (norm,) = table(repo, "select * from norms")
    assert norm["text_status"] == "ok"
    assert table(repo, "select method from norm_texts")[0]["method"] in ("pdf", "ocr")
    assert [a.key for a in repo.get_articles(entry.gaceta_id)] == [a.key for a in ARTICLES]
    refs = table(repo, "select * from norm_references")
    assert refs and all(r["resolution_status"] == "sin_resolver" for r in refs)
    (ficha,) = table(repo, "select * from fichas")
    assert (ficha["status"], ficha["model"], ficha["prompt_version"]) == ("verificada", "fake-model", "1.0")
    assert ficha["ficha"]["changes"] == []  # every reference is sin_resolver here
    assert llm.ficha_calls == 1 and llm.verify_calls >= 1


def test_dp_never_calls_llm(repo):
    entry = make_entry(5781, kind="DP")
    llm = ScriptedLLM(fail=True)
    process_entry(entry, client=FakeClient([entry]), repo=repo, llm=llm, sources=[NoSource()])
    assert table(repo, "select text_status from norms")[0]["text_status"] == "ok"
    assert table(repo, "select * from fichas") == []
    assert repo.get_articles(entry.gaceta_id)


def test_unreadable_pdf_saved_without_ficha_and_run_continues(repo):
    a, b = make_entry(10), make_entry(11)
    code = run(run_daily, FakeClient([a, b], unreadable={a.gaceta_id}), repo)
    assert code == 0
    rows = {r["number"]: r["text_status"] for r in table(repo, "select number, text_status from norms")}
    assert rows == {10: "unreadable", 11: "ok"}
    assert [r["gaceta_id"] for r in table(repo, "select gaceta_id from fichas")] == [b.gaceta_id]


def test_rerun_is_idempotent_and_skips_verified_ficha_llm_call(repo):
    entries = [make_entry(5780)]
    assert run(run_backfill, FakeClient(entries), repo, from_number=5000) == 0
    snapshot = table(repo, "select gaceta_id, status, generated_at from fichas")
    llm = ScriptedLLM(fail=True)
    client = FakeClient(entries)
    assert run(run_backfill, client, repo, llm=llm, from_number=5000) == 0
    assert table(repo, "select gaceta_id, status, generated_at from fichas") == snapshot
    assert client.pdf_calls == []
    assert len(table(repo, "select * from norms")) == 1


def test_one_failing_entry_does_not_block_others_and_exit_code_is_1(repo):
    a, b, c = make_entry(20), make_entry(21), make_entry(22)
    code = run(run_daily, FakeClient([a, b, c], failing_pdf={b.gaceta_id}), repo)
    assert code == 1
    rows = {r["number"]: r["text_status"] for r in table(repo, "select number, text_status from norms")}
    assert rows == {20: "ok", 21: "pending", 22: "ok"}


def test_daily_retries_incomplete_norm_left_by_a_failed_run(repo):
    a, b = make_entry(30), make_entry(31)
    assert run(run_daily, FakeClient([a, b], failing_pdf={a.gaceta_id}), repo) == 1
    client = FakeClient([a, b])
    assert run(run_daily, client, repo) == 0
    assert client.pdf_calls == [a.gaceta_id]
    assert {r["text_status"] for r in table(repo, "select text_status from norms")} == {"ok"}


def test_llm_failure_keeps_norm_without_partial_writes(repo):
    entry = make_entry(40)
    assert run(run_daily, FakeClient([entry]), repo, llm=ScriptedLLM(fail=True)) == 1
    assert table(repo, "select text_status from norms")[0]["text_status"] == "pending"
    assert table(repo, "select * from articles") == [] and table(repo, "select * from norm_texts") == []


def test_discovery_failure_writes_nothing_and_exits_1(repo):
    assert run(run_daily, FakeClient([make_entry(1)], fail_listing=True), repo) == 1
    assert table(repo, "select * from norms") == []


def test_processes_oldest_first(repo):
    entries = [make_entry(n) for n in (52, 50, 51)]
    client = FakeClient(entries)
    assert run(run_daily, client, repo) == 0
    assert client.pdf_calls == [make_entry(n).gaceta_id for n in (50, 51, 52)]


def test_backfill_respects_from_number(repo):
    client = FakeClient([make_entry(n) for n in (98, 99, 100, 101)])
    assert run(run_backfill, client, repo, from_number=100) == 0
    assert sorted(r["number"] for r in table(repo, "select number from norms")) == [100, 101]


def test_dry_run_writes_nothing(repo, capsys):
    client = FakeClient([make_entry(60), make_entry(61)])
    assert run(run_backfill, client, repo, from_number=1, dry_run=True) == 0
    assert run(run_daily, client, repo, dry_run=True) == 0
    assert table(repo, "select * from norms") == [] and client.pdf_calls == []
    assert "2" in capsys.readouterr().out


def test_status_reverify_fails_when_stored_citation_no_longer_matches(repo, capsys):
    entry = make_entry(5780)
    process_entry(entry, client=FakeClient([entry]), repo=repo, llm=ScriptedLLM(), sources=[NoSource()])
    assert status(repo, reverify=True) == 0
    with repo._connect() as conn:
        conn.execute("update articles set text = 'Texto cambiado.' where key = 'art-unico'")
    assert status(repo, reverify=True) == 1
    assert "art-unico" in capsys.readouterr().out


def test_status_prints_counts(repo, capsys):
    run(run_daily, FakeClient([make_entry(70), make_entry(71, kind="DP")]), repo)
    assert status(repo) == 0
    out = capsys.readouterr().out
    assert "normas: 2" in out and "DS con ficha verificada: 1" in out


def test_status_warns_above_80_percent_of_db_size_limit(repo, capsys, monkeypatch):
    monkeypatch.setenv("DB_SIZE_LIMIT_MB", "1")
    status(repo)
    assert "AVISO: base al" in capsys.readouterr().out
    monkeypatch.setenv("DB_SIZE_LIMIT_MB", "1000000")
    status(repo)
    assert "AVISO" not in capsys.readouterr().out


class ManyPagesClient(FakeClient):
    """A listing with many pages, as the real Gaceta has (~566 pages)."""

    def __init__(self):
        super().__init__([])
        self.pages_requested: list[int] = []

    def listing_page(self, page):
        self.pages_requested.append(page)
        return listing_html([make_entry(100_000 - page * 10 - i) for i in range(10)], page, 500)


def test_daily_on_empty_archive_stops_early_instead_of_walking_whole_listing(repo, capsys):
    client = ManyPagesClient()
    assert run(run_daily, client, repo, llm=ScriptedLLM(fail=True)) == 1
    assert len(client.pages_requested) <= 5
    assert table(repo, "select * from norms") == [] and client.pdf_calls == []
    assert "backfill" in capsys.readouterr().err


def test_daily_ai_quota_used_up_leaves_remaining_ds_for_tomorrow_and_exits_0(repo, capsys):
    ds1, ds2, ds3 = make_entry(50), make_entry(51), make_entry(52)
    dp = make_entry(53, kind="DP")
    llm = ScriptedLLM(quota_after=4)  # the first DS: three reference checks and one ficha
    code = run(run_daily, FakeClient([ds1, ds2, ds3, dp]), repo, llm=llm)
    assert code == 0
    states = {r["number"]: r["text_status"] for r in table(repo, "select number, text_status from norms")}
    assert states == {50: "ok", 51: "pending", 52: "pending", 53: "ok"}
    assert llm.calls == 4  # no AI call is attempted for 52 once the quota is known to be gone
    assert "cuota" in capsys.readouterr().out.lower()
    # the next day, with fresh quota, the two pending DS are picked up again
    assert run(run_daily, FakeClient([ds1, ds2, ds3, dp]), repo) == 0
    assert {r["text_status"] for r in table(repo, "select text_status from norms")} == {"ok"}


def test_decree_published_twice_is_kept_once(repo):
    # Seen in the Actions backfill: DS 5643 and DS 5753 appear twice in the Gaceta listing
    # (regular edition and a special edition with the annexes), with different gaceta_ids.
    first, again = make_entry(5643, gaceta_id=281262), make_entry(5643, gaceta_id=281267)
    other = make_entry(5644)
    client = FakeClient([first, again, other])
    assert run(run_backfill, client, repo, from_number=5600) == 0
    rows = table(repo, "select gaceta_id, number from norms order by number")
    assert [(r["gaceta_id"], r["number"]) for r in rows] == [(281262, 5643), (other.gaceta_id, 5644)]
    assert again.gaceta_id not in client.pdf_calls
    # a later run that sees only the republication does not touch the stored decree
    assert run(run_daily, FakeClient([again, first, other]), repo) == 0
    assert len(table(repo, "select * from norms")) == 2


def test_quota_out_run_keeps_going_when_a_skipped_listing_row_cannot_be_saved(repo, monkeypatch):
    ds1, ds2, ds3, ds4 = make_entry(80), make_entry(81), make_entry(82), make_entry(83)
    real = repo.upsert_norm

    def flaky(entry):
        if entry.number == 82:  # 81 uses up the quota; 82 and 83 are only saved as listing rows
            raise RuntimeError("db hiccup")
        real(entry)

    monkeypatch.setattr(repo, "upsert_norm", flaky)
    code = run(run_backfill, FakeClient([ds1, ds2, ds3, ds4]), repo, llm=ScriptedLLM(quota_after=4), from_number=80)
    assert code == 1  # the failed save is reported...
    assert {r["number"] for r in table(repo, "select number from norms")} == {80, 81, 83}  # ...and the run went on
