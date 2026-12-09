# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Ejecución aislada de los tests de un reto con la CLI de Docker (RF-04, RNF-02, RNF-03, RF-13).

El motor no conoce el lenguaje del reto: ejecuta el comando `run` del reto dentro de un
contenedor sin red y lee el informe JUnit XML que ese comando escribe en `$DEVFORGE_JUNIT`.
El código del usuario y del pack solo se ejecuta dentro del contenedor.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from devforge.messages import msg
from devforge.packs.models import Challenge, Pack

ENV_TIMEOUT = "DEVFORGE_CHECK_TIMEOUT"
DEFAULT_TIMEOUT_S = 60.0
MAX_REPORT_BYTES = 5 * 1024 * 1024
FALLBACK_UID = 65534
CONTAINER_WORK = "/devforge/work"
CONTAINER_OUT = "/devforge/out"
CONTAINER_REPORT = CONTAINER_OUT + "/report.xml"
REPORT_NAME = "report.xml"
DAEMON_TIMEOUT_S = 30


class RunnerError(Exception):
    """La ejecución aislada no pudo hacerse. El texto ya viene del catálogo."""


@dataclass(frozen=True)
class RunOutcome:
    """Resultado de una ejecución: recuento, tiempo dentro de `docker run` y causa de fallo."""

    passed: int
    failed: int
    docker_seconds: float
    timed_out: bool = False
    report_problem: str | None = None


def resolve_timeout(timeout: float | None = None) -> float:
    """Tiempo máximo en segundos: el argumento, o `DEVFORGE_CHECK_TIMEOUT`, o 60 s."""
    if timeout is not None:
        return timeout
    raw = os.environ.get(ENV_TIMEOUT)
    if raw:
        try:
            value = float(raw)
        except ValueError:
            raise RunnerError(msg("runner.error.bad_timeout", env=ENV_TIMEOUT, value=raw)) from None
        if value > 0:
            return value
        raise RunnerError(msg("runner.error.bad_timeout", env=ENV_TIMEOUT, value=raw))
    return DEFAULT_TIMEOUT_S


# --- Docker: disponibilidad e imagen -------------------------------------------------------------


def ensure_docker() -> None:
    """Comprueba que la CLI de Docker existe y que el servicio responde."""
    if shutil.which("docker") is None:
        raise RunnerError(msg("runner.error.no_docker"))
    try:
        result = subprocess.run(
            ["docker", "info"], capture_output=True, timeout=DAEMON_TIMEOUT_S, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        raise RunnerError(msg("runner.error.daemon_down")) from None
    if result.returncode != 0:
        raise RunnerError(msg("runner.error.daemon_down"))


def _image_exists(image: str) -> bool:
    result = subprocess.run(
        ["docker", "image", "inspect", image], capture_output=True, check=False
    )
    return result.returncode == 0


def ensure_image(pack: Pack) -> None:
    """Deja disponible la imagen del pack; la construye una vez si falta y el pack tiene `build`."""
    if _image_exists(pack.image):
        return
    if not pack.build:
        raise RunnerError(msg("runner.error.image_missing", image=pack.image, pack=pack.id))
    dockerfile = pack.root / pack.build
    sys.stdout.write(msg("runner.build.start", image=pack.image) + "\n")
    sys.stdout.flush()
    try:
        result = subprocess.run(
            ["docker", "build", "-t", pack.image, "-f", str(dockerfile), str(dockerfile.parent)],
            check=False,
        )
    except OSError as exc:
        raise RunnerError(msg("runner.error.build_failed", image=pack.image, detail=str(exc))) from exc
    if result.returncode != 0:
        raise RunnerError(
            msg("runner.error.build_failed", image=pack.image, detail=f"código {result.returncode}")
        )


# --- Carpeta de ejecución ------------------------------------------------------------------------


def iter_user_files(root: Path, skip: frozenset[str] = frozenset()) -> Iterator[tuple[str, Path]]:
    """Archivos regulares bajo `root` en orden estable; sin enlaces simbólicos ni nombres de `skip`."""
    for current, dirs, files in os.walk(root, followlinks=False):
        here = Path(current)
        dirs[:] = sorted(d for d in dirs if not (here / d).is_symlink())
        for name in sorted(files):
            path = here / name
            rel = path.relative_to(root).as_posix()
            if path.is_symlink() or rel in skip:
                continue
            yield rel, path


def _copy_files(source: Path, dest: Path, skip: frozenset[str] = frozenset()) -> None:
    for rel, path in iter_user_files(source, skip):
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)


def _remove(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def _copy_protected(challenge: Challenge, work: Path) -> None:
    """Sustituye los archivos protegidos por los del pack original (borra antes la versión del usuario)."""
    for entry in challenge.tests:
        source = challenge.path / entry
        target = work / entry
        _remove(target)
        if source.is_symlink():
            continue
        if source.is_dir():
            _copy_files(source, target)
        elif source.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)


def container_user() -> str:
    """`uid:gid` del usuario del host, o `65534:65534` si es root o no está disponible."""
    getuid = getattr(os, "getuid", None)
    getgid = getattr(os, "getgid", None)
    if getuid is None or getgid is None or getuid() == 0:
        return f"{FALLBACK_UID}:{FALLBACK_UID}"
    return f"{getuid()}:{getgid()}"


@contextmanager
def run_folder(workspace: Path, challenge: Challenge, marker_file: str) -> Iterator[tuple[Path, Path]]:
    """Carpeta temporal con `work/` (copia del usuario + tests originales) y `out/` vacía."""
    base = Path(tempfile.mkdtemp(prefix="devforge-run-")).resolve()
    try:
        work, out = base / "work", base / "out"
        work.mkdir()
        out.mkdir()
        _copy_files(workspace, work, frozenset({marker_file}))
        _copy_protected(challenge, work)
        if container_user().startswith(f"{FALLBACK_UID}:"):
            base.chmod(0o755)
            for folder in (work, out, *(p for p in work.rglob("*") if p.is_dir())):
                folder.chmod(0o777)
        yield work, out
    finally:
        shutil.rmtree(base, ignore_errors=True)


# --- Contenedor ----------------------------------------------------------------------------------


def build_run_argv(name: str, image: str, run_command: str, work: Path, out: Path) -> list[str]:
    """Argumentos de `docker run`: sin red, solo dos montajes, sin privilegios y con límites."""
    return [
        "docker", "run", "--rm", "--name", name,
        "--network", "none",
        "--mount", f"type=bind,source={work},target={CONTAINER_WORK}",
        "--mount", f"type=bind,source={out},target={CONTAINER_OUT}",
        "--workdir", CONTAINER_WORK,
        "-e", f"DEVFORGE_JUNIT={CONTAINER_REPORT}",
        "--user", container_user(),
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--pids-limit", "256",
        "--memory", "512m", "--memory-swap", "512m",
        "--cpus", "1",
        "--read-only", "--tmpfs", "/tmp",
        "--init",
        image, "/bin/sh", "-c", run_command,
    ]


def _pump(stream: object, sink_lock: threading.Lock) -> None:
    read = getattr(stream, "read1", None) or getattr(stream, "read")
    while True:
        chunk = read(4096)
        if not chunk:
            return
        with sink_lock:
            sys.stdout.write(chunk.decode("utf-8", errors="replace"))
            sys.stdout.flush()


def _kill_container(name: str) -> None:
    for argv in (["docker", "kill", name], ["docker", "rm", "-f", name]):
        try:
            subprocess.run(argv, capture_output=True, timeout=30, check=False)
        except (OSError, subprocess.TimeoutExpired):
            pass


def run_container(argv: list[str], name: str, timeout: float) -> tuple[bool, float]:
    """Ejecuta el contenedor mostrando su salida en vivo. Devuelve (agotó_el_tiempo, segundos)."""
    start = time.monotonic()
    try:
        proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    except OSError as exc:
        raise RunnerError(msg("runner.error.run_failed", detail=str(exc))) from exc
    assert proc.stdout is not None
    reader = threading.Thread(target=_pump, args=(proc.stdout, threading.Lock()), daemon=True)
    reader.start()
    timed_out = False
    try:
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_container(name)
            proc.kill()
            proc.wait()
    except BaseException:  # Ctrl-C u otro fallo: no dejar el contenedor vivo
        _kill_container(name)
        proc.kill()
        proc.wait()
        raise
    finally:
        reader.join(timeout=5)
    return timed_out, time.monotonic() - start


# --- Informe JUnit -------------------------------------------------------------------------------


def _attr(suite: ET.Element, attr: str) -> int | None:
    value = suite.get(attr)
    if value is None:
        return None
    try:
        return max(0, int(float(value)))
    except ValueError:
        return None


def _count(suite: ET.Element, attr: str, tags: tuple[str, ...]) -> int:
    value = _attr(suite, attr)
    if value is not None:
        return value
    return sum(1 for case in suite.iter("testcase") for child in case if child.tag in tags)


def parse_junit(path: Path) -> tuple[int, int]:
    """(aprobados, fallidos) de un informe JUnit XML escrito por código no confiable.

    Lanza `ValueError` con una clave de mensaje si falta, pesa demasiado o no es válido.
    """
    try:
        size = path.stat().st_size
    except OSError:
        raise ValueError("runner.report.missing") from None
    if size > MAX_REPORT_BYTES:
        raise ValueError("runner.report.too_big")
    try:
        data = path.read_bytes()
    except OSError:
        raise ValueError("runner.report.missing") from None
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise ValueError("runner.report.invalid")
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        raise ValueError("runner.report.invalid") from None
    if root.tag == "testsuite":
        suites = [root]
    elif root.tag == "testsuites":
        suites = [child for child in root if child.tag == "testsuite"]
    else:
        raise ValueError("runner.report.invalid")
    passed = failed = total = 0
    for suite in suites:
        tests = _attr(suite, "tests")
        count = tests if tests is not None else sum(1 for _ in suite.iter("testcase"))
        failures = _count(suite, "failures", ("failure",))
        errors = _count(suite, "errors", ("error",))
        skipped = _count(suite, "skipped", ("skipped",))
        total += count
        failed += failures + errors
        passed += max(0, count - failures - errors - skipped)
    if total == 0:
        raise ValueError("runner.report.empty")
    return passed, failed


# --- Orquestación --------------------------------------------------------------------------------


def run_isolated(
    pack: Pack,
    challenge: Challenge,
    workspace: Path,
    marker_file: str,
    timeout: float | None = None,
) -> RunOutcome:
    """Ejecuta los tests del reto sobre la copia de trabajo, en un contenedor aislado (RNF-03)."""
    limit = resolve_timeout(timeout)
    ensure_docker()
    ensure_image(pack)
    name = f"devforge-{uuid.uuid4().hex}"
    with run_folder(workspace, challenge, marker_file) as (work, out):
        argv = build_run_argv(name, pack.image, challenge.run, work, out)
        timed_out, docker_seconds = run_container(argv, name, limit)
        if timed_out:
            sys.stdout.write(msg("runner.timeout", seconds=f"{limit:g}") + "\n")
            return RunOutcome(0, 1, docker_seconds, timed_out=True)
        try:
            passed, failed = parse_junit(out / REPORT_NAME)
        except ValueError as exc:
            sys.stdout.write(msg(str(exc), max_mb=MAX_REPORT_BYTES // (1024 * 1024)) + "\n")
            return RunOutcome(0, 1, docker_seconds, report_problem=str(exc))
    return RunOutcome(passed, failed, docker_seconds)
