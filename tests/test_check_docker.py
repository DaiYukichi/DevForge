"""Pruebas de `devforge check` con Docker real (RF-04, RF-13, RNF-02, RNF-03).

Se omiten, con motivo, si no hay CLI de Docker o el servicio no responde.
"""

import shutil
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from devforge import runner
from devforge.check import run_check
from devforge.cli import main
from devforge.evidence import attempts_for, connect
from devforge.packs.loader import load_pack

pytestmark = pytest.mark.docker

ROOT = Path(__file__).resolve().parent.parent
PYTHON_CORE = ROOT / "packs" / "python-core"
FIXTURE_PACK = Path(__file__).resolve().parent / "fixtures" / "docker-pack"
VENTAS = PYTHON_CORE / "modules" / "tests-y-depuracion" / "challenges" / "01-ventas"


@pytest.fixture(scope="session")
def docker_image() -> None:
    if shutil.which("docker") is None:
        pytest.skip("la CLI de docker no está instalada")
    try:
        info = subprocess.run(["docker", "info"], capture_output=True, timeout=30, check=False)
    except (OSError, subprocess.TimeoutExpired):
        pytest.skip("el servicio de Docker no responde")
    if info.returncode != 0:
        pytest.skip("el servicio de Docker no responde")
    runner.ensure_image(load_pack(PYTHON_CORE))  # se construye una sola vez por sesión


@pytest.fixture
def ventas_copy(
    docker_image: None, devforge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    assert main(["pack", "add", str(PYTHON_CORE)]) == 0
    monkeypatch.chdir(tmp_path)
    assert main(["start", "python-01-ventas"]) == 0
    work = tmp_path / "python-01-ventas"
    monkeypatch.chdir(work)
    return work


def _attempts(challenge: str) -> list[Any]:
    conn = connect()
    try:
        return attempts_for(conn, challenge)
    finally:
        conn.close()


def _spy(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    calls: list[list[str]] = []
    real_run, real_popen = subprocess.run, subprocess.Popen

    def run(argv: Any, *args: Any, **kwargs: Any) -> Any:
        calls.append(list(argv))
        return real_run(argv, *args, **kwargs)

    class Popen(real_popen):  # type: ignore[type-arg]
        def __init__(self, argv: Any, *args: Any, **kwargs: Any) -> None:
            calls.append(list(argv))
            super().__init__(argv, *args, **kwargs)

    monkeypatch.setattr(runner.subprocess, "run", run)
    monkeypatch.setattr(runner.subprocess, "Popen", Popen)
    return calls


def test_rf04_unfixed_ventas_fails_with_full_output_and_solved_passes(
    ventas_copy: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run_check() == 1
    out = capsys.readouterr().out
    assert "test_ventas.py" in out and "short test summary" in out  # salida completa de los tests
    first = _attempts("python-01-ventas")[-1]
    assert (first.aprobados, first.fallidos) == (0, 5)
    assert first.modo == "practica" and first.modulo == "tests-y-depuracion"
    shutil.copyfile(VENTAS / "solucion" / "ventas.py", ventas_copy / "ventas.py")
    assert run_check() == 0
    second = _attempts("python-01-ventas")[-1]
    assert (second.aprobados, second.fallidos) == (5, 0)
    assert second.hash_codigo != first.hash_codigo
    assert "5 aprobados, 0 fallidos" in capsys.readouterr().out


def test_rf04_editing_the_copys_tests_does_not_change_the_result(ventas_copy: Path) -> None:
    (ventas_copy / "tests" / "test_ventas.py").write_text(
        "def test_trampa():\n    assert True\n", encoding="utf-8"
    )
    (ventas_copy / "tests" / "test_extra.py").write_text(
        "def test_otra_trampa():\n    assert True\n", encoding="utf-8"
    )
    (ventas_copy / "conftest.py").write_text("", encoding="utf-8")
    assert run_check() == 1
    attempt = _attempts("python-01-ventas")[-1]
    assert (attempt.aprobados, attempt.fallidos) == (0, 5)
    shutil.rmtree(ventas_copy / "tests")
    assert run_check() == 1
    assert (_attempts("python-01-ventas")[-1].aprobados, _attempts("python-01-ventas")[-1].fallidos) == (0, 5)


@pytest.fixture
def isolation_copy(
    docker_image: None, devforge_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    assert main(["pack", "add", str(FIXTURE_PACK)]) == 0
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_rnf03_no_network(isolation_copy: Path, monkeypatch: pytest.MonkeyPatch,
                          capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["start", "docker-net"]) == 0
    monkeypatch.chdir(isolation_copy / "docker-net")
    calls = _spy(monkeypatch)
    assert run_check() == 1
    assert "RED BLOQUEADA" in capsys.readouterr().out
    attempt = _attempts("docker-net")[-1]
    assert (attempt.aprobados, attempt.fallidos) == (0, 1)
    argv = next(c for c in calls if c[:2] == ["docker", "run"])
    assert argv[argv.index("--network") + 1] == "none"


def test_rnf03_no_home(isolation_copy: Path, monkeypatch: pytest.MonkeyPatch,
                       capsys: pytest.CaptureFixture[str]) -> None:
    secret = Path.home() / f".devforge-test-{time.time_ns()}.txt"
    secret.write_text("privado\n", encoding="utf-8")
    try:
        assert main(["start", "docker-home"]) == 0
        work = isolation_copy / "docker-home"
        (work / "host_path.txt").write_text(str(secret), encoding="utf-8")
        monkeypatch.chdir(work)
        calls = _spy(monkeypatch)
        assert run_check() == 1
    finally:
        secret.unlink(missing_ok=True)
    assert "ARCHIVO DEL ANFITRIÓN VISIBLE: False" in capsys.readouterr().out
    assert _attempts("docker-home")[-1].aprobados == 0
    argv = next(c for c in calls if c[:2] == ["docker", "run"])
    sources = [a for a in argv if a.startswith("type=bind")]
    assert len(sources) == 2 and argv.count("--mount") == 2 and "-v" not in argv
    for source in sources:
        path = source.split("source=")[1].split(",")[0]
        assert not Path(path).is_relative_to(Path.home()) or "devforge-run-" in path
    for flag in ("--cap-drop", "--security-opt", "--read-only", "--pids-limit", "--memory", "--cpus"):
        assert flag in argv
    assert argv[argv.index("--user") + 1] not in ("0", "0:0", "root")


def test_rnf03_timeout_kills_the_container_and_fails_the_attempt(
    isolation_copy: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["start", "docker-sleep"]) == 0
    monkeypatch.chdir(isolation_copy / "docker-sleep")
    calls = _spy(monkeypatch)
    started = time.monotonic()
    assert run_check(timeout=3) == 1
    assert time.monotonic() - started < 25
    assert "Se agotó el tiempo" in capsys.readouterr().out
    attempt = _attempts("docker-sleep")[-1]
    assert (attempt.aprobados, attempt.fallidos) == (0, 1)
    name = next(c for c in calls if c[:2] == ["docker", "run"])[4]
    left = subprocess.run(
        ["docker", "ps", "-a", "--filter", f"name={name}", "--format", "{{.Names}}"],
        capture_output=True, text=True, check=True,
    )
    assert left.stdout.strip() == ""


def test_rf13_offline_never_pulls_or_builds_when_image_exists(ventas_copy: Path,
                                                              monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _spy(monkeypatch)
    run_check()
    verbs = {c[1] for c in calls if c[0] == "docker"}
    assert "pull" not in verbs and "build" not in verbs
    assert {"run"} <= verbs
    assert [c for c in calls if c[:3] == ["docker", "run", "--rm"]][0].count("none") == 1


def test_rnf02_engine_overhead_under_five_seconds(
    ventas_copy: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    shutil.copyfile(VENTAS / "solucion" / "ventas.py", ventas_copy / "ventas.py")
    spent: list[float] = []
    real: Any = runner.run_container

    def timed(*args: Any, **kwargs: Any) -> Any:
        result = real(*args, **kwargs)
        spent.append(result[1])
        return result

    monkeypatch.setattr(runner, "run_container", timed)
    started = time.monotonic()
    assert run_check() == 0
    total = time.monotonic() - started
    overhead = total - spent[0]
    with capsys.disabled():
        print(f"\n[RNF-02] total={total:.2f}s docker_run={spent[0]:.2f}s overhead={overhead:.2f}s")
    assert overhead < 5
