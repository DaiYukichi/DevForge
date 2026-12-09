"""Pruebas de `devforge check --local` (RF-05, RF-06, RNF-03, RNF-08). No necesitan Docker ni pytest."""

import os
import sys
import time
from pathlib import Path
from typing import Any

import pytest

from devforge import check as check_module
from devforge import runner
from devforge.check import run_check
from devforge.cli import main
from devforge.evidence import attempts_for, connect
from devforge.packs.errors import PackError
from devforge.packs.loader import load_pack

PACK_YAML = """schema_version: 1
id: local-fixtures
name: Fixtures locales
language: shell
image: devforge/local-fixtures:1
{allow}license:
  code: AGPL-3.0-or-later
  content: CC-BY-SA-4.0
status: activo
last_reviewed: 2026-12-08
requires: []
conflicts: []
modules:
  - local
"""

CHALLENGE_YAML = """schema_version: 1
id: {id}
title: Reto {id}
track: shell
module: local
level: [junior]
run: {run}
skills: [local]
"""

REPORT = (
    "printf '<testsuite tests=\"2\" failures=\"{failures}\"><testcase name=\"a\"/>"
    "<testcase name=\"b\">{failure}</testcase></testsuite>' > \"$DEVFORGE_JUNIT\""
)
RUNS = {
    "local-ok": "echo SALIDA-DEL-RETO; " + REPORT.format(failures=0, failure=""),
    "local-fail": REPORT.format(failures=1, failure="<failure/>"),
    "local-sleep": "sleep 300 & echo $! > \"$DEVFORGE_TEST_PIDFILE\"; sleep 300",
    "local-missing": "devforge-no-such-command-xyz",
    "local-mode": (
        "ls -ld . .. ../out > \"$DEVFORGE_TEST_MODEFILE\" 2>&1; "
        + REPORT.format(failures=0, failure="")
    ),
}


def make_pack(root: Path, allow: str) -> Path:
    pack = root / "pack"
    (pack / "modules" / "local" / "challenges").mkdir(parents=True)
    (pack / "pack.yaml").write_text(PACK_YAML.format(allow=allow), encoding="utf-8")
    for cid, run in RUNS.items():
        folder = pack / "modules" / "local" / "challenges" / cid
        folder.mkdir()
        quoted = "'" + run.replace("'", "''") + "'"
        (folder / "challenge.yaml").write_text(
            CHALLENGE_YAML.format(id=cid, run=quoted), encoding="utf-8"
        )
    return pack


def start(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, allow: str, cid: str) -> Path:
    pack = make_pack(tmp_path, allow)
    assert main(["pack", "add", str(pack)]) == 0
    work_root = tmp_path / "ws"
    work_root.mkdir()
    monkeypatch.chdir(work_root)
    assert main(["start", cid]) == 0
    monkeypatch.chdir(work_root / cid)
    return work_root / cid


def attempts(cid: str) -> list[Any]:
    conn = connect()
    try:
        return attempts_for(conn, cid)
    finally:
        conn.close()


class Recorder:
    """Sustituye stdout/stderr y guarda el orden global de lo escrito."""

    def __init__(self, log: list[tuple[str, str]], name: str) -> None:
        self.log, self.name = log, name

    def write(self, text: str) -> int:
        self.log.append((self.name, text))
        return len(text)

    def flush(self) -> None:
        pass


def record_streams(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    log: list[tuple[str, str]] = []
    monkeypatch.setattr(sys, "stdout", Recorder(log, "out"))
    monkeypatch.setattr(sys, "stderr", Recorder(log, "err"))
    return log


@pytest.fixture
def no_docker(monkeypatch: pytest.MonkeyPatch) -> None:
    real = runner.shutil.which
    monkeypatch.setattr(
        runner.shutil, "which", lambda name, *a, **k: None if name == "docker" else real(name, *a, **k)
    )


def test_rf05_local_runs_without_docker_and_records_the_attempt(
    devforge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    no_docker: None, capsys: pytest.CaptureFixture[str],
) -> None:
    start(tmp_path, monkeypatch, "allow_local: true\n", "local-ok")
    assert run_check(local=True) == 0
    out = capsys.readouterr()
    assert "SALIDA-DEL-RETO" in out.out
    assert "2 aprobados, 0 fallidos" in out.out
    [attempt] = attempts("local-ok")
    assert (attempt.aprobados, attempt.fallidos, attempt.modo) == (2, 0, "practica")
    assert attempt.hash_codigo


def test_rf05_local_failing_tests_exit_1_and_are_recorded(
    devforge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, no_docker: None,
) -> None:
    start(tmp_path, monkeypatch, "allow_local: true\n", "local-fail")
    assert run_check(local=True) == 1
    [attempt] = attempts("local-fail")
    assert (attempt.aprobados, attempt.fallidos) == (1, 1)


def test_rnf03_local_warning_on_stderr_before_anything_on_every_run(
    devforge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    start(tmp_path, monkeypatch, "allow_local: true\n", "local-ok")
    for name, value in (
        ("DEVFORGE_CHECK_TIMEOUT", "30"), ("NO_COLOR", "1"), ("DEVFORGE_QUIET", "1"),
        ("DEVFORGE_NO_WARN", "1"), ("CI", "1"), ("TERM", "dumb"),
    ):
        monkeypatch.setenv(name, value)
    real = check_module.run_local
    seen: list[str] = []

    def spy(*args: Any, **kwargs: Any) -> Any:
        seen.append("".join(t for s, t in log if s == "err"))  # lo escrito antes de copiar nada
        return real(*args, **kwargs)

    monkeypatch.setattr(check_module, "run_local", spy)
    for _ in range(2):
        log = record_streams(monkeypatch)
        assert run_check(local=True, timeout=30) == 0
        stderr = [t for s, t in log if s == "err"]
        assert len(stderr) == 1 and "SIN AISLAMIENTO" in stderr[0] and "Docker" in stderr[0]
        first_out = next(i for i, (s, t) in enumerate(log) if s == "out")
        first_err = next(i for i, (s, t) in enumerate(log) if s == "err")
        assert first_err < first_out  # el aviso va antes que cualquier salida, incl. la del comando
        assert any("SALIDA-DEL-RETO" in t for s, t in log if s == "out")
    assert all("SIN AISLAMIENTO" in text for text in seen) and len(seen) == 2


@pytest.mark.parametrize("allow", ["", "allow_local: false\n"])
def test_rf05_pack_without_allow_local_is_refused_and_nothing_runs(
    devforge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str], allow: str,
) -> None:
    start(tmp_path, monkeypatch, allow, "local-ok")
    capsys.readouterr()

    def boom(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("no debe ejecutarse nada")

    monkeypatch.setattr(check_module, "run_local", boom)
    monkeypatch.setattr(check_module, "run_isolated", boom)
    assert run_check(local=True) == 1
    out = capsys.readouterr()
    assert "no permite" in out.err and "allow_local" in out.err
    assert "SIN AISLAMIENTO" not in out.err and out.out == ""
    assert attempts("local-ok") == []


def test_rf05_validator_default_false_and_non_bool_rejected(tmp_path: Path) -> None:
    default = make_pack(tmp_path / "a", "")
    assert load_pack(default).allow_local is False
    assert load_pack(make_pack(tmp_path / "b", "allow_local: true\n")).allow_local is True
    for bad in (
        "allow_local: yes please\n", "allow_local: 1\n", "allow_local: [true]\n",
        "allow_local: yes\n", "allow_local: on\n", "allow_local: On\n", "allow_local: 'true'\n",
    ):
        with pytest.raises(PackError) as err:
            load_pack(make_pack(tmp_path / f"c{abs(hash(bad))}", bad))
        assert "allow_local" in str(err.value) and "true" in str(err.value)
    for good, value in (("True", True), ("FALSE", False)):
        pack = load_pack(make_pack(tmp_path / f"g{good}", f"allow_local: {good}\n"))
        assert pack.allow_local is value


def test_rf05_duplicate_yaml_key_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(PackError) as err:
        load_pack(make_pack(tmp_path, "allow_local: false\nallow_local: true\n"))
    assert "allow_local" in str(err.value) and "repetida" in str(err.value)


def test_rf05_timeout_kills_the_whole_process_group_and_records_failed(
    devforge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    no_docker: None, capsys: pytest.CaptureFixture[str],
) -> None:
    pidfile = tmp_path / "child.pid"
    monkeypatch.setenv("DEVFORGE_TEST_PIDFILE", str(pidfile))
    start(tmp_path, monkeypatch, "allow_local: true\n", "local-sleep")
    started = time.monotonic()
    assert run_check(local=True, timeout=2) == 1
    assert time.monotonic() - started < 20
    assert "Se agotó el tiempo" in capsys.readouterr().out
    [attempt] = attempts("local-sleep")
    assert (attempt.aprobados, attempt.fallidos) == (0, 1)
    child = int(pidfile.read_text())
    for _ in range(50):
        try:
            os.kill(child, 0)
        except ProcessLookupError:
            break
        time.sleep(0.1)
    else:
        os.kill(child, 9)
        pytest.fail("el proceso hijo en segundo plano sobrevivió al tiempo máximo")


def test_rf05_command_not_found_gives_a_clear_message_and_records_nothing(
    devforge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    no_docker: None, capsys: pytest.CaptureFixture[str],
) -> None:
    start(tmp_path, monkeypatch, "allow_local: true\n", "local-missing")
    assert run_check(local=True) == 1
    err = capsys.readouterr().err
    assert "No se encontró un programa" in err and "documentación del pack" in err
    for word in ("python", "pytest", "pip"):
        assert word not in err.lower()  # el motor no nombra ningún lenguaje (RF-02, L5)
    assert attempts("local-missing") == []


def test_rnf03_local_run_folder_not_world_writable(
    devforge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, no_docker: None,
) -> None:
    modefile = tmp_path / "modes.txt"
    monkeypatch.setenv("DEVFORGE_TEST_MODEFILE", str(modefile))
    # Con el uid de reserva (root), el código antiguo habría dejado las carpetas en 0777 (H1).
    monkeypatch.setattr(runner, "container_user", lambda: f"{runner.FALLBACK_UID}:{runner.FALLBACK_UID}")
    start(tmp_path, monkeypatch, "allow_local: true\n", "local-mode")
    assert run_check(local=True) == 0
    lines = modefile.read_text().splitlines()
    assert len(lines) == 3
    for line in lines:
        mode = line.split()[0]
        assert mode[5] == "-" and mode[8] == "-", line  # sin escritura para grupo ni otros


def test_rnf03_local_run_folder_keeps_container_permissions_for_docker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(runner, "container_user", lambda: f"{runner.FALLBACK_UID}:{runner.FALLBACK_UID}")
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "a.txt").write_text("x", encoding="utf-8")
    challenge = load_pack(make_pack(tmp_path / "p", "allow_local: true\n")).challenges[0]
    with runner.run_folder(workspace, challenge, ".marker") as (work, out, _):
        assert work.stat().st_mode & 0o777 == 0o777 and out.stat().st_mode & 0o777 == 0o777
    with runner.run_folder(workspace, challenge, ".marker", for_container=False) as (work, out, _):
        assert work.stat().st_mode & 0o022 == 0 and out.stat().st_mode & 0o022 == 0


@pytest.mark.parametrize("allow", ["allow_local: true\n", "allow_local: false\n"])
def test_rnf03_local_refused_as_root_and_nothing_runs(
    devforge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str], allow: str,
) -> None:
    start(tmp_path, monkeypatch, allow, "local-ok")
    capsys.readouterr()

    def boom(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("no debe ejecutarse nada")

    monkeypatch.setattr(check_module, "run_local", boom)
    monkeypatch.setattr(check_module.os, "geteuid", lambda: 0)
    assert run_check(local=True) == 1
    out = capsys.readouterr()
    assert "SIN AISLAMIENTO" not in out.err and out.out == ""
    if "true" in allow:
        assert "root" in out.err and "Docker" in out.err
    else:
        assert "no permite" in out.err  # primero se rechaza por allow_local
    assert attempts("local-ok") == []


def test_rf05_interrupt_right_after_popen_still_kills_the_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_thread = runner.threading.Thread
    real_kill = runner._kill_group
    groups: list[int] = []

    class Boom(real_thread):  # type: ignore[misc,valid-type]
        def start(self) -> None:
            raise KeyboardInterrupt  # justo después de Popen (L4)

    def spy(pgid: int) -> None:
        groups.append(pgid)
        real_kill(pgid)

    monkeypatch.setattr(runner.threading, "Thread", Boom)
    monkeypatch.setattr(runner, "_kill_group", spy)
    with pytest.raises(KeyboardInterrupt):
        runner.run_command_local("sleep 300", tmp_path, tmp_path, 30)
    assert groups and groups[0] > 1
    with pytest.raises(ProcessLookupError):  # el grupo ya no existe
        os.killpg(groups[0], 0)


def test_rf05_plain_check_without_docker_suggests_local_only_when_allowed(
    devforge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    no_docker: None, capsys: pytest.CaptureFixture[str],
) -> None:
    start(tmp_path, monkeypatch,"allow_local: true\n", "local-ok")
    assert run_check() == 1
    err = capsys.readouterr().err
    assert "Docker no está instalado" in err and "devforge check --local" in err


def test_rf05_plain_check_without_docker_does_not_suggest_local_when_not_allowed(
    devforge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
    no_docker: None, capsys: pytest.CaptureFixture[str],
) -> None:
    start(tmp_path, monkeypatch, "", "local-ok")
    assert run_check() == 1
    err = capsys.readouterr().err
    assert "Docker no está instalado" in err and "--local" not in err
