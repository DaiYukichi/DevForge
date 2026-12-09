from __future__ import annotations

import ast
import os
import signal
import sqlite3
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from devforge.evidence import (
    SCHEMA_VERSION,
    Attempt,
    ChallengeProgress,
    Estado,
    EvidenceError,
    Hint,
    ModuleProgress,
    SolutionView,
    attempts_for,
    challenge_state,
    connect,
    db_path,
    hints_for,
    mark_skill,
    mastered_skills,
    progress_summary,
    record_attempt,
    record_hint,
    record_solution_view,
    solution_views_for,
    transaction,
)
from devforge.messages import load_catalog, msg

EVIDENCE_SRC = Path(__file__).resolve().parent.parent / "src" / "devforge" / "evidence"


@pytest.fixture
def isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    home = tmp_path / "devforge-home"
    monkeypatch.setenv("DEVFORGE_HOME", str(home))
    return home


def test_rf06_db_path_uses_devforge_home_and_creates_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    custom_home = tmp_path / "nested" / "home"
    monkeypatch.setenv("DEVFORGE_HOME", str(custom_home))
    assert db_path() == custom_home / "evidencia.db"
    assert not custom_home.exists()

    conn = connect()
    try:
        assert custom_home.is_dir()
        assert (custom_home / "evidencia.db").is_file()
    finally:
        conn.close()

    fake_user_home = tmp_path / "user-home"
    monkeypatch.delenv("DEVFORGE_HOME", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: fake_user_home))
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    assert db_path() == fake_user_home / ".local" / "share" / "devforge" / "evidencia.db"

    xdg = tmp_path / "xdg"
    monkeypatch.setenv("XDG_DATA_HOME", str(xdg))
    assert db_path() == xdg / "devforge" / "evidencia.db"

    monkeypatch.setenv("DEVFORGE_HOME", str(tmp_path / "explicit"))
    assert db_path() == tmp_path / "explicit" / "evidencia.db"


def test_rf06_three_checks_are_three_queryable_records(isolated_home: Path) -> None:
    t0 = datetime(2026, 12, 8, 12, 0, 0, tzinfo=UTC)
    conn = connect()
    try:
        a1 = record_attempt(
            conn,
            reto_id="python-01-ventas",
            modulo="tests-y-depuracion",
            duracion_s=1.25,
            aprobados=0,
            fallidos=5,
            hash_codigo="aaa111",
            now=t0,
        )
        a2 = record_attempt(
            conn,
            reto_id="python-01-ventas",
            modulo="tests-y-depuracion",
            duracion_s=2.5,
            aprobados=3,
            fallidos=2,
            hash_codigo="bbb222",
            now=t0 + timedelta(minutes=2),
        )
        a3 = record_attempt(
            conn,
            reto_id="python-01-ventas",
            modulo="tests-y-depuracion",
            duracion_s=0.75,
            aprobados=5,
            fallidos=0,
            hash_codigo="ccc333",
            now=t0 + timedelta(minutes=5),
        )
    finally:
        conn.close()

    conn2 = connect()
    try:
        rows = attempts_for(conn2, "python-01-ventas")
        assert rows == [a1, a2, a3]
        assert len(rows) == 3
        assert [r.id for r in rows] == sorted(r.id for r in rows)
        assert all(isinstance(r, Attempt) for r in rows)
        assert rows[0].fecha_hora == t0.isoformat()
        assert rows[0].duracion_s == 1.25
        assert rows[0].aprobados == 0
        assert rows[0].fallidos == 5
        assert rows[0].hash_codigo == "aaa111"
        assert rows[0].pistas_usadas == 0
        assert rows[0].modo == "practica"
        assert not rows[0].superado
        assert rows[2].superado
        assert mastered_skills(conn2) == []
    finally:
        conn2.close()


def test_rf06_invalid_attempt_inputs_raise_evidence_error(isolated_home: Path) -> None:
    conn = connect()
    try:
        with pytest.raises(EvidenceError):
            record_attempt(conn, "", "mod", 1.0, 1, 0, "abc")
        with pytest.raises(EvidenceError):
            record_attempt(conn, "reto-1", "   ", 1.0, 1, 0, "abc")
        with pytest.raises(EvidenceError):
            record_attempt(conn, "reto-1", "mod", -0.1, 1, 0, "abc")
        with pytest.raises(EvidenceError):
            record_attempt(conn, "reto-1", "mod", float("nan"), 1, 0, "abc")
        with pytest.raises(EvidenceError):
            record_attempt(conn, "reto-1", "mod", 1.0, -1, 0, "abc")
        with pytest.raises(EvidenceError):
            record_attempt(conn, "reto-1", "mod", 1.0, 0, -2, "abc")
        assert attempts_for(conn, "reto-1") == []
    finally:
        conn.close()


def test_rf07_state_moves_from_sin_empezar_to_en_curso_to_superado(isolated_home: Path) -> None:
    conn = connect()
    try:
        reto = "python-01-ventas"
        assert challenge_state(conn, reto) is Estado.SIN_EMPEZAR
        assert challenge_state(conn, reto) == "sin_empezar"

        # Failed-only attempt stays en_curso
        record_attempt(conn, reto, "tests-y-depuracion", 1.0, 0, 5, "h1")
        assert challenge_state(conn, reto) is Estado.EN_CURSO

        # Zero passed and zero failed is not superado
        record_attempt(conn, reto, "tests-y-depuracion", 0.5, 0, 0, "h2")
        assert challenge_state(conn, reto) is Estado.EN_CURSO

        # passed > 0 with failed > 0 is not superado
        record_attempt(conn, reto, "tests-y-depuracion", 1.5, 4, 1, "h3")
        assert challenge_state(conn, reto) is Estado.EN_CURSO

        # passed > 0 and failed == 0 moves to superado
        record_attempt(conn, reto, "tests-y-depuracion", 2.0, 5, 0, "h4")
        assert challenge_state(conn, reto) is Estado.SUPERADO

        # A later fail after a pass stays superado
        record_attempt(conn, reto, "tests-y-depuracion", 1.0, 2, 3, "h5")
        assert challenge_state(conn, reto) is Estado.SUPERADO
    finally:
        conn.close()


def test_rf07_progress_summary_grouping_sorting_and_hint_only_challenges(
    isolated_home: Path,
) -> None:
    t0 = datetime(2026, 12, 8, 10, 0, 0, tzinfo=UTC)
    conn = connect()
    try:
        assert progress_summary(conn) == []

        # Challenge whose module changes on latest attempt -> grouped under latest attempt's module
        record_attempt(conn, "reto-b", "modulo-z", 1.5, 0, 2, "h1", now=t0)
        record_attempt(
            conn, "reto-b", "modulo-a", 2.5, 3, 0, "h2", now=t0 + timedelta(seconds=10)
        )

        # Second challenge in modulo-a (earlier alphabetically than reto-b)
        record_attempt(conn, "reto-a", "modulo-a", 4.0, 1, 1, "h3", now=t0)

        # Challenge with only hints -> en_curso with 0 attempts
        record_hint(conn, "reto-pista", "modulo-b", 1, now=t0)

        # Challenge with only a solution view -> en_curso with 0 attempts
        record_solution_view(conn, "reto-sol", "modulo-b", confirmada=True, now=t0)

        assert challenge_state(conn, "reto-pista") is Estado.EN_CURSO
        assert challenge_state(conn, "reto-sol") is Estado.EN_CURSO

        summary = progress_summary(conn)
        assert summary == [
            ModuleProgress(
                modulo="modulo-a",
                challenges=[
                    ChallengeProgress(
                        reto_id="reto-a",
                        modulo="modulo-a",
                        intentos=1,
                        tiempo_total_s=4.0,
                        estado=Estado.EN_CURSO,
                    ),
                    ChallengeProgress(
                        reto_id="reto-b",
                        modulo="modulo-a",
                        intentos=2,
                        tiempo_total_s=4.0,
                        estado=Estado.SUPERADO,
                    ),
                ],
            ),
            ModuleProgress(
                modulo="modulo-b",
                challenges=[
                    ChallengeProgress(
                        reto_id="reto-pista",
                        modulo="modulo-b",
                        intentos=0,
                        tiempo_total_s=0.0,
                        estado=Estado.EN_CURSO,
                    ),
                    ChallengeProgress(
                        reto_id="reto-sol",
                        modulo="modulo-b",
                        intentos=0,
                        tiempo_total_s=0.0,
                        estado=Estado.EN_CURSO,
                    ),
                ],
            ),
        ]
    finally:
        conn.close()


def test_rf08_hints_stored_and_reflected_in_subsequent_attempts(isolated_home: Path) -> None:
    conn = connect()
    try:
        # Hints can be recorded before any attempt exists
        h1 = record_hint(conn, "python-01-ventas", "tests-y-depuracion", 1)
        h2 = record_hint(conn, "python-01-ventas", "tests-y-depuracion", 2)
        h3 = record_hint(conn, "python-01-ventas", "tests-y-depuracion", 1)

        stored = hints_for(conn, "python-01-ventas")
        assert stored == [h1, h2, h3]
        assert all(isinstance(h, Hint) for h in stored)

        # pistas_usadas equals max nivel (2), not count (3)
        attempt = record_attempt(conn, "python-01-ventas", "tests-y-depuracion", 1.0, 5, 0, "abc")
        assert attempt.pistas_usadas == 2

        with pytest.raises(EvidenceError):
            record_hint(conn, "python-01-ventas", "tests-y-depuracion", 0)
        with pytest.raises(EvidenceError):
            record_hint(conn, "python-01-ventas", "tests-y-depuracion", -1)
    finally:
        conn.close()


def test_rf10_skills_marked_idempotently_preserving_first_date(isolated_home: Path) -> None:
    t1 = datetime(2026, 12, 8, 9, 0, 0, tzinfo=UTC)
    t2 = datetime(2026, 12, 9, 9, 0, 0, tzinfo=UTC)
    conn = connect()
    try:
        assert mark_skill(conn, "depuracion-pytest", origen="python-01-ventas", now=t1) is True
        assert mark_skill(conn, "depuracion-pytest", origen="manual", now=t2) is False
        assert mark_skill(conn, "bucles", now=t2) is True

        assert mastered_skills(conn) == ["bucles", "depuracion-pytest"]

        row = conn.execute(
            "SELECT fecha_hora, origen FROM habilidades WHERE habilidad = ?",
            ("depuracion-pytest",),
        ).fetchone()
        assert row == (t1.isoformat(), "python-01-ventas")

        with pytest.raises(EvidenceError):
            mark_skill(conn, "")
        with pytest.raises(EvidenceError):
            mark_skill(conn, "listas", origen="  ")
    finally:
        conn.close()


def test_rf11_solution_views_are_stored(isolated_home: Path) -> None:
    conn = connect()
    try:
        v1 = record_solution_view(conn, "python-01-ventas", "tests-y-depuracion", confirmada=False)
        v2 = record_solution_view(conn, "python-01-ventas", "tests-y-depuracion", confirmada=True)
        views = solution_views_for(conn, "python-01-ventas")
        assert views == [v1, v2]
        assert all(isinstance(v, SolutionView) for v in views)
        assert views[0].confirmada is False
        assert views[1].confirmada is True
    finally:
        conn.close()


def test_rf15_mode_is_stored(isolated_home: Path) -> None:
    conn = connect()
    try:
        a_practica = record_attempt(
            conn, "python-01-ventas", "tests-y-depuracion", 1.0, 2, 1, "h1", modo="practica"
        )
        a_eval = record_attempt(
            conn, "python-01-ventas", "tests-y-depuracion", 1.2, 5, 0, "h2", modo="evaluacion"
        )
        assert a_practica.modo == "practica"
        assert a_eval.modo == "evaluacion"
        assert [a.modo for a in attempts_for(conn, "python-01-ventas")] == [
            "practica",
            "evaluacion",
        ]

        with pytest.raises(EvidenceError) as exc_info:
            record_attempt(
                conn, "python-01-ventas", "tests-y-depuracion", 1.0, 1, 0, "h3", modo="examen"
            )
        assert str(exc_info.value) == msg("evidence.error.invalid_mode", value="examen")
    finally:
        conn.close()


def test_rnf06_exception_inside_transaction_rolls_back(isolated_home: Path) -> None:
    conn = connect()
    try:
        for exc_type in (RuntimeError, KeyboardInterrupt):
            with pytest.raises(exc_type):
                with transaction(conn):
                    conn.execute(
                        """
                        INSERT INTO intentos (
                            reto_id, modulo, fecha_hora, duracion_s,
                            aprobados, fallidos, hash_codigo, pistas_usadas, modo
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            "python-01-ventas",
                            "tests-y-depuracion",
                            "2026-12-08T12:00:00+00:00",
                            1.0,
                            5,
                            0,
                            "abc",
                            0,
                            "practica",
                        ),
                    )
                    raise exc_type("interrupted")
            assert not conn.in_transaction
    finally:
        conn.close()

    reopened = connect()
    try:
        assert reopened.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert attempts_for(reopened, "python-01-ventas") == []
    finally:
        reopened.close()


def test_rnf06_killed_writer_leaves_database_readable(isolated_home: Path) -> None:
    conn = connect()
    try:
        committed = record_attempt(
            conn, "python-01-ventas", "tests-y-depuracion", 2.0, 1, 4, "committed-hash"
        )
    finally:
        conn.close()

    writer_script = (
        "import time\n"
        "from devforge.evidence import connect, transaction\n"
        "conn = connect()\n"
        "with transaction(conn):\n"
        "    for i in range(5):\n"
        "        conn.execute(\n"
        "            'INSERT INTO intentos (reto_id, modulo, fecha_hora, duracion_s, '\n"
        "            'aprobados, fallidos, hash_codigo, pistas_usadas, modo) '\n"
        "            'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',\n"
        "            ('python-01-ventas', 'tests-y-depuracion', '2026-12-08T12:00:00+00:00',\n"
        "             1.0, 5, 0, f'uncommitted-{i}', 0, 'practica'),\n"
        "        )\n"
        "    print('READY', flush=True)\n"
        "    time.sleep(60)\n"
    )
    env = os.environ.copy()
    env["DEVFORGE_HOME"] = str(isolated_home)
    proc = subprocess.Popen(
        [sys.executable, "-I", "-c", writer_script],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )
    try:
        assert proc.stdout is not None
        ready_line = proc.stdout.readline()
        assert ready_line.strip() == "READY", (
            f"writer did not become ready; stderr={proc.stderr.read() if proc.stderr else ''}"
        )
        proc.send_signal(signal.SIGKILL)
        proc.wait(timeout=5)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)

    reopened = connect()
    try:
        assert reopened.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        rows = attempts_for(reopened, "python-01-ventas")
        assert rows == [committed]
    finally:
        reopened.close()


def test_rnf06_reader_does_not_see_half_a_write(isolated_home: Path) -> None:
    writer = connect()
    reader = connect()
    try:
        mode = writer.execute("PRAGMA journal_mode").fetchone()
        assert mode is not None
        assert str(mode[0]).lower() == "wal"

        committed = record_attempt(
            writer, "python-01-ventas", "tests-y-depuracion", 1.0, 1, 2, "first"
        )

        with transaction(writer):
            writer.execute(
                """
                INSERT INTO intentos (
                    reto_id, modulo, fecha_hora, duracion_s,
                    aprobados, fallidos, hash_codigo, pistas_usadas, modo
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "python-01-ventas",
                    "tests-y-depuracion",
                    "2026-12-08T12:05:00+00:00",
                    3.0,
                    5,
                    0,
                    "uncommitted",
                    0,
                    "practica",
                ),
            )
            # Reader on second connection sees only committed data
            assert attempts_for(reader, "python-01-ventas") == [committed]
            assert challenge_state(reader, "python-01-ventas") is Estado.EN_CURSO

        # After commit, reader sees the new row
        after = attempts_for(reader, "python-01-ventas")
        assert len(after) == 2
        assert after[1].hash_codigo == "uncommitted"
        assert challenge_state(reader, "python-01-ventas") is Estado.SUPERADO
    finally:
        reader.close()
        writer.close()


def test_rnf10_unknown_schema_version_is_refused(tmp_path: Path) -> None:
    db_file = tmp_path / "future.db"
    raw = sqlite3.connect(db_file)
    try:
        raw.execute("PRAGMA user_version = 99")
        raw.commit()
    finally:
        raw.close()

    bytes_before = db_file.read_bytes()
    files_before = sorted(p.name for p in tmp_path.iterdir())

    with pytest.raises(EvidenceError) as exc_info:
        connect(db_file)

    expected = msg("evidence.error.schema_unsupported", found=99, supported=SCHEMA_VERSION)
    assert str(exc_info.value) == expected
    assert "99" in str(exc_info.value)
    assert db_file.read_bytes() == bytes_before
    assert sorted(p.name for p in tmp_path.iterdir()) == files_before


def test_rnf10_forward_migration_from_v0(tmp_path: Path) -> None:
    db_file = tmp_path / "fresh.db"
    conn = connect(db_file)
    try:
        version_row = conn.execute("PRAGMA user_version").fetchone()
        assert version_row == (SCHEMA_VERSION,)
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        assert {"intentos", "pistas", "soluciones_vistas", "habilidades"}.issubset(tables)
        indexes = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            ).fetchall()
        }
        assert "idx_intentos_reto_id" in indexes
    finally:
        conn.close()

    # Reopening an already migrated DB is idempotent
    conn2 = connect(db_file)
    try:
        assert conn2.execute("PRAGMA user_version").fetchone() == (SCHEMA_VERSION,)
    finally:
        conn2.close()


def test_rnf05_no_network_imports() -> None:
    forbidden = {"socket", "urllib", "http", "requests"}
    files = list(EVIDENCE_SRC.rglob("*.py"))
    assert files
    found: list[tuple[Path, str]] = []
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if root in forbidden:
                        found.append((path, alias.name))
            elif isinstance(node, ast.ImportFrom) and node.module:
                root = node.module.split(".")[0]
                if root in forbidden:
                    found.append((path, node.module))
    assert not found, found


def test_rnf09_evidence_messages_are_in_catalog() -> None:
    catalog = load_catalog()
    used_keys: set[str] = set()
    for path in EVIDENCE_SRC.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "msg"
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                used_keys.add(node.args[0].value)

    assert used_keys
    assert all(k.startswith("evidence.") for k in used_keys)
    assert used_keys.issubset(catalog)

    sample_params: dict[str, dict[str, object]] = {
        "evidence.error.schema_unsupported": {"found": 99, "supported": 1},
        "evidence.error.invalid_id": {"value": ""},
        "evidence.error.invalid_module": {"value": ""},
        "evidence.error.invalid_duration": {"value": -1},
        "evidence.error.invalid_counts": {"aprobados": -1, "fallidos": 0},
        "evidence.error.invalid_mode": {"value": "otro"},
        "evidence.error.invalid_hint_level": {"value": 0},
        "evidence.error.invalid_skill": {"value": ""},
        "evidence.error.invalid_origin": {"value": ""},
    }
    for key in sorted(used_keys):
        rendered = msg(key, **sample_params[key])
        assert rendered.strip()
