"""Ayudas de aprendizaje: pistas, solución, habilidades, notas y modo (RF-08..RF-12, RF-15)."""

from pathlib import Path

import pytest
import yaml

from devforge import check
from devforge.cli import main
from devforge.evidence import attempts_for, connect, hints_for, mastered_skills, solution_views_for
from devforge.aids import read_pack_text
from devforge.packs.models import Challenge
from devforge.runner import RunOutcome
from devforge.workspace import WorkspaceError

CHALLENGE = "modules/depuracion/challenges/demo-01-suma"
REPO = Path(__file__).resolve().parent.parent
HINTS = "<!-- licencia -->\n## Uno\n\nprimera\n\n## Dos\n\n```\n## no es un nivel\n```\n\n## Tres\n\ntercera\n"


@pytest.fixture
def work(demo_pack: Path, devforge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Copia de trabajo de demo-01-suma con pistas, solución, plantilla de notas y prerrequisito."""
    folder = demo_pack / CHALLENGE
    (folder / "HINTS.md").write_text(HINTS, encoding="utf-8")
    (folder / "SOLUTION.md").write_text("la solucion\n", encoding="utf-8")
    (folder / "NOTAS.plantilla.md").write_text("# Notas\n## Qué aprendí\n", encoding="utf-8")
    manifest = folder / "challenge.yaml"
    data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
    data.update(
        skills=["lectura-de-tracebacks", "depurar"], prerequisites=["bucles"],
        notes_template="NOTAS.plantilla.md",
    )
    manifest.write_text(yaml.safe_dump(data), encoding="utf-8")
    assert main(["pack", "add", str(demo_pack)]) == 0
    base = tmp_path / "work"
    base.mkdir()
    monkeypatch.chdir(base)
    assert main(["start", "demo-01-suma"]) == 0
    monkeypatch.chdir(base / "demo-01-suma")
    return base / "demo-01-suma"


def _fake_check(monkeypatch: pytest.MonkeyPatch, passed: int, failed: int) -> None:
    monkeypatch.setattr(
        check, "run_isolated",
        lambda *a, **k: RunOutcome(passed, failed, 0.1, code_hash="h"),
    )


def test_rf08_hint_two_is_refused_until_hint_one_and_both_are_recorded(
    work: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["hint", "2"]) == 1
    captured = capsys.readouterr()
    assert "devforge hint 1" in captured.err
    assert "segunda" not in captured.out
    assert main(["hint", "1"]) == 0
    assert "primera" in capsys.readouterr().out
    assert main(["hint", "2"]) == 0
    out = capsys.readouterr().out
    assert "## no es un nivel" in out  # un encabezado dentro de un bloque de código no abre nivel
    assert main(["hint", "3"]) == 0
    assert "tercera" in capsys.readouterr().out
    conn = connect()
    try:
        assert [h.nivel for h in hints_for(conn, "demo-01-suma")] == [1, 2, 3]
    finally:
        conn.close()


def test_rf08_hint_errors_say_what_to_do(work: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["hint", "0"]) == 1
    assert "mayor o igual que 1" in capsys.readouterr().err
    assert main(["hint", "4"]) == 1
    assert "3 niveles" in capsys.readouterr().err


def test_rf08_hint_without_hints_file_or_marker(
    work: Path, demo_pack: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = demo_pack / CHALLENGE / "challenge.yaml"
    data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
    del data["hints_file"]
    manifest.write_text(yaml.safe_dump(data), encoding="utf-8")
    assert main(["hint", "1"]) == 1
    assert "no tiene pistas" in capsys.readouterr().err
    monkeypatch.chdir(work.parent)
    assert main(["hint", "1"]) == 1
    assert ".devforge.yaml" in capsys.readouterr().err


def test_rf08_attempt_records_highest_hint_opened(
    work: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_check(monkeypatch, 0, 1)
    assert main(["hint", "1"]) == 0
    assert main(["hint", "2"]) == 0
    assert main(["check"]) == 1
    conn = connect()
    try:
        assert attempts_for(conn, "demo-01-suma")[0].pistas_usadas == 2
    finally:
        conn.close()


def test_rf11_solution_without_confirmation_prints_nothing_and_fails(
    work: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["solution"]) == 1
    captured = capsys.readouterr()
    assert "la solucion" not in captured.out
    assert "--confirmar" in captured.err
    conn = connect()
    try:
        assert solution_views_for(conn, "demo-01-suma") == []
    finally:
        conn.close()


def test_rf11_confirmation_flag_shows_solution_and_records_it(
    work: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["solution", "--confirmar"]) == 0
    assert "la solucion" in capsys.readouterr().out
    conn = connect()
    try:
        views = solution_views_for(conn, "demo-01-suma")
    finally:
        conn.close()
    assert [v.confirmada for v in views] == [True]


class _Tty:
    def __init__(self, answer: str) -> None:
        self._answer = answer

    def isatty(self) -> bool:
        return True

    def readline(self) -> str:
        return self._answer + "\n"


@pytest.mark.parametrize(("answer", "shown"), [("s", True), ("", False), ("n", False)])
def test_rf11_interactive_prompt_defaults_to_no(
    work: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch,
    answer: str, shown: bool,
) -> None:
    monkeypatch.setattr("sys.stdin", _Tty(answer))
    assert (main(["solution"]) == 0) is shown
    assert ("la solucion" in capsys.readouterr().out) is shown


def test_rf11_after_passing_solution_is_shown_without_asking(
    work: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_check(monkeypatch, 2, 0)
    assert main(["check"]) == 0
    capsys.readouterr()
    assert main(["solution"]) == 0
    assert "la solucion" in capsys.readouterr().out


def test_rf10_passing_marks_challenge_skills_and_progress_lists_them(
    work: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _fake_check(monkeypatch, 0, 1)
    assert main(["check"]) == 1
    conn = connect()
    try:
        assert mastered_skills(conn) == []
    finally:
        conn.close()
    _fake_check(monkeypatch, 3, 0)
    assert main(["check"]) == 0
    capsys.readouterr()
    assert main(["progress"]) == 0
    out = capsys.readouterr().out
    assert "  - depurar" in out
    assert "  - lectura-de-tracebacks" in out
    conn = connect()
    try:
        row = conn.execute(
            "SELECT origen FROM habilidades WHERE habilidad = 'depurar'"
        ).fetchone()
    finally:
        conn.close()
    assert row[0] == "demo-01-suma"


def test_rf10_skill_mark_adds_one_manually(work: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["skill", "mark", "bucles"]) == 0
    assert "marcada" in capsys.readouterr().out
    assert main(["skill", "mark", "bucles"]) == 0
    assert "ya estaba" in capsys.readouterr().out
    assert main(["progress"]) == 0
    assert "  - bucles" in capsys.readouterr().out


def test_rf09_start_warns_about_unmastered_prerequisites_and_still_starts(
    work: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(work.parent)
    (work.parent / "otra").mkdir()
    monkeypatch.chdir(work.parent / "otra")
    capsys.readouterr()
    assert main(["start", "demo-01-suma"]) == 0
    captured = capsys.readouterr()
    assert "bucles" in captured.err
    assert (work.parent / "otra" / "demo-01-suma" / ".devforge.yaml").is_file()
    assert main(["skill", "mark", "bucles"]) == 0
    (work.parent / "tercera").mkdir()
    monkeypatch.chdir(work.parent / "tercera")
    capsys.readouterr()
    assert main(["start", "demo-01-suma"]) == 0
    assert "Aviso" not in capsys.readouterr().err


def test_rf12_start_creates_notes_from_template_but_not_the_template(work: Path) -> None:
    assert (work / "NOTAS.md").read_text(encoding="utf-8") == "# Notas\n## Qué aprendí\n"
    assert not (work / "NOTAS.plantilla.md").exists()


@pytest.mark.parametrize("mode", ["practica", "evaluacion"])
def test_rf15_mode_is_stored_with_the_attempt(
    work: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    _fake_check(monkeypatch, 1, 0)
    assert main(["check", "--modo", mode]) == 0
    conn = connect()
    try:
        assert attempts_for(conn, "demo-01-suma")[-1].modo == mode
    finally:
        conn.close()


def test_rf15_default_mode_is_practica_and_unknown_mode_is_rejected(
    work: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _fake_check(monkeypatch, 1, 0)
    assert main(["check"]) == 0
    conn = connect()
    try:
        assert attempts_for(conn, "demo-01-suma")[-1].modo == "practica"
    finally:
        conn.close()
    with pytest.raises(SystemExit) as exc:
        main(["check", "--modo", "examen"])
    assert exc.value.code == 2


def test_rnf04_pack_file_escaping_the_challenge_is_refused(tmp_path: Path) -> None:
    folder = tmp_path / "reto"
    folder.mkdir()
    (tmp_path / "secreto.md").write_text("## Fuera\n", encoding="utf-8")
    (folder / "enlace.md").symlink_to(tmp_path / "secreto.md")
    challenge = Challenge(
        id="x", title="x", track="t", module="m", level=("junior",), run="r", skills=(), path=folder
    )
    for rel in ("../secreto.md", "/etc/passwd", "enlace.md"):
        with pytest.raises(WorkspaceError):
            read_pack_text(challenge, rel)


def test_rf08_rf09_rf11_rf12_real_ventas_pack(
    devforge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["pack", "add", str(REPO / "packs" / "python-core")]) == 0
    base = tmp_path / "ventas"
    base.mkdir()
    monkeypatch.chdir(base)
    capsys.readouterr()
    assert main(["start", "python-01-ventas"]) == 0
    captured = capsys.readouterr()
    assert "python-basico" in captured.err and "terminal-basica" in captured.err
    monkeypatch.chdir(base / "python-01-ventas")
    notes = (base / "python-01-ventas" / "NOTAS.md").read_text(encoding="utf-8")
    assert "## Qué aprendí" in notes
    assert main(["hint", "2"]) == 1
    capsys.readouterr()
    for level, text in ((1, "Pista 1"), (2, "Pista 2"), (3, "Pista 3")):
        assert main(["hint", str(level)]) == 0
        out = capsys.readouterr().out
        assert text in out
        assert f"Pista {level + 1}" not in out
    assert main(["hint", "4"]) == 1
    capsys.readouterr()
    assert main(["solution"]) == 1
    assert "def " not in capsys.readouterr().out
    assert main(["solution", "--confirmar"]) == 0
    assert "def " in capsys.readouterr().out
