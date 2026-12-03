import pytest

from observatorio.cli import build_parser, load_dotenv, main


def test_parser_accepts_documented_commands():
    p = build_parser()
    assert p.parse_args(["backfill", "--from-number", "5600", "--dry-run"]).from_number == 5600
    assert p.parse_args(["daily", "--dry-run"]).dry_run is True
    assert p.parse_args(["status", "--reverify"]).reverify is True
    with pytest.raises(SystemExit):
        p.parse_args(["status", "--dry-run"])


def test_status_runs_against_database(pg_dsn, monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", pg_dsn)
    assert main(["status"]) == 0
    assert "normas: 0" in capsys.readouterr().out


def test_missing_database_url_exits_with_message(monkeypatch, tmp_path):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match="DATABASE_URL"):
        main(["status"])


def test_dotenv_does_not_override_real_env(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("# c\nOBS_A=from_file\nOBS_B=file_b\nOBS_EMPTY=\n")
    monkeypatch.setenv("OBS_A", "real")
    monkeypatch.delenv("OBS_B", raising=False)
    load_dotenv(tmp_path / ".env")
    import os
    assert (os.environ["OBS_A"], os.environ["OBS_B"], "OBS_EMPTY" in os.environ) == ("real", "file_b", False)
    monkeypatch.delenv("OBS_B")
