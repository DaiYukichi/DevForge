import re
import sqlite3
from pathlib import Path

import pytest

from devforge.cli import main
from devforge.evidence import connect, db_path, mark_skill, record_attempt
from devforge.messages import load_catalog


@pytest.fixture(autouse=True)
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("DEVFORGE_HOME", str(tmp_path))
    return tmp_path


def test_rf07_progress_shows_attempts_time_and_state_per_challenge_and_module(
    capsys: pytest.CaptureFixture[str],
) -> None:
    conn = connect()
    record_attempt(conn, "python-01-ventas", "depuracion", 30.0, 1, 2, "h1")
    record_attempt(conn, "python-01-ventas", "depuracion", 35.0, 3, 0, "h2")
    record_attempt(conn, "python-02-otro", "depuracion", 45.0, 0, 3, "h3")
    conn.close()

    assert main(["progress"]) == 0
    out = capsys.readouterr().out
    assert "depuracion" in out
    assert "python-01-ventas: intentos 2 · tiempo 1 min 05 s · superado" in out
    assert "python-02-otro: intentos 1 · tiempo 45 s · en curso" in out


def test_rf07_progress_empty_says_what_to_do(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["progress"]) == 0
    out = capsys.readouterr().out
    assert "devforge start" in out
    assert "devforge check" in out


def test_rf10_progress_lists_mastered_skills(capsys: pytest.CaptureFixture[str]) -> None:
    conn = connect()
    mark_skill(conn, "bucles")
    mark_skill(conn, "funciones")
    conn.close()

    assert main(["progress"]) == 0
    out = capsys.readouterr().out
    assert "Habilidades dominadas" in out
    assert "- bucles" in out
    assert "- funciones" in out


def test_rnf10_progress_refuses_unknown_schema_version(
    capsys: pytest.CaptureFixture[str],
) -> None:
    connect().close()
    raw = sqlite3.connect(db_path())
    raw.execute("PRAGMA user_version = 99")
    raw.close()

    assert main(["progress"]) == 1
    captured = capsys.readouterr()
    assert "99" in captured.err
    assert "Actualiza DevForge" in captured.err
    assert "Traceback" not in captured.err
    assert captured.out == ""


def test_rnf09_progress_messages_are_in_catalog() -> None:
    catalog = load_catalog()
    keys = [k for k in catalog if k.startswith("progress.")]
    assert len(keys) >= 10
    source = Path(__file__).resolve().parents[1] / "src" / "devforge" / "progress.py"
    used = set(re.findall(r'"(progress\.[a-z_.]+)"', source.read_text(encoding="utf-8")))
    assert used
    assert used <= set(keys)
