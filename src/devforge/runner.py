# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Ejecución aislada de los tests de un reto con la CLI de Docker (RF-04, RNF-02, RNF-03, RF-13).

El motor no conoce el lenguaje del reto: ejecuta el comando `run` del reto dentro de un
contenedor sin red y lee el informe JUnit XML que ese comando escribe en `$DEVFORGE_JUNIT`.
El código del usuario y del pack solo se ejecuta dentro del contenedor.
"""

from __future__ import annotations

import hashlib
import math
import os
import shutil
import signal
import stat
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
from typing import NamedTuple

from devforge.messages import msg
from devforge.packs.models import Challenge, Pack

ENV_TIMEOUT = "DEVFORGE_CHECK_TIMEOUT"
DEFAULT_TIMEOUT_S = 60.0
MAX_REPORT_BYTES = 5 * 1024 * 1024
MAX_REPORT_TESTS = 100_000
MAX_FILE_BYTES = 64 * 1024 * 1024  # ulimit fsize del contenedor (en bytes)
HASH_CHUNK = 64 * 1024
FALLBACK_UID = 65534
CONTAINER_WORK = "/devforge/work"
CONTAINER_OUT = "/devforge/out"
CONTAINER_REPORT = CONTAINER_OUT + "/report.xml"
REPORT_NAME = "report.xml"
DAEMON_TIMEOUT_S = 30


class RunnerError(Exception):
    """La ejecución aislada no pudo hacerse. El texto ya viene del catálogo."""


class DockerUnavailableError(RunnerError):
    """Docker no está instalado o su servicio no responde."""


@dataclass(frozen=True)
class RunOutcome:
    """Resultado de una ejecución: recuento, tiempo dentro de `docker run` y causa de fallo."""

    passed: int
    failed: int
    docker_seconds: float
    timed_out: bool = False
    report_problem: str | None = None
    code_hash: str = ""


class RunFolder(NamedTuple):
    """Carpetas de una ejecución y hash del código del usuario tal como se copió."""

    work: Path
    out: Path
    code_hash: str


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
        raise DockerUnavailableError(msg("runner.error.no_docker"))
    try:
        result = subprocess.run(
            ["docker", "info"], capture_output=True, timeout=DAEMON_TIMEOUT_S, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        raise DockerUnavailableError(msg("runner.error.daemon_down")) from None
    if result.returncode != 0:
        raise DockerUnavailableError(msg("runner.error.daemon_down"))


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
            if rel in skip:
                continue
            try:
                mode = os.lstat(path).st_mode
            except FileNotFoundError:
                continue
            if not stat.S_ISREG(mode):  # sin enlaces, tuberías, sockets ni dispositivos
                continue
            yield rel, path


def tree_hash(root: Path, skip: frozenset[str] = frozenset()) -> str:
    """sha256 de rutas relativas ordenadas y contenidos de los archivos regulares bajo `root`."""
    digest = hashlib.sha256()
    for rel, path in iter_user_files(root, skip):
        with path.open("rb") as handle:
            size = os.fstat(handle.fileno()).st_size
            digest.update(os.fsencode(rel) + b"\0" + str(size).encode() + b"\0")
            while chunk := handle.read(HASH_CHUNK):
                digest.update(chunk)
    return digest.hexdigest()


def copy_regular_file(source: Path, target: Path) -> None:
    """Copia un archivo regular sin seguir un enlace simbólico puesto después del `lstat` (N3)."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    fd = os.open(source, flags)  # un enlace simbólico da ELOOP (OSError)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise OSError(f"no es un archivo regular: {source}")
        with os.fdopen(fd, "rb") as handle, target.open("wb") as out:
            fd = -1  # ahora `handle` es el dueño del descriptor
            shutil.copyfileobj(handle, out, HASH_CHUNK)
    finally:
        if fd >= 0:
            os.close(fd)


def _copy_files(source: Path, dest: Path, skip: frozenset[str] = frozenset()) -> None:
    for rel, path in iter_user_files(source, skip):
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_regular_file(path, target)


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


def _force_remove(base: Path) -> None:
    """Borra la carpeta de ejecución aunque el código del contenedor le quitara permisos (L5)."""
    stack = [base]
    while stack:
        folder = stack.pop()
        try:
            folder.chmod(folder.lstat().st_mode | stat.S_IRWXU)
            with os.scandir(folder) as entries:
                stack.extend(Path(e.path) for e in entries if e.is_dir(follow_symlinks=False))
        except OSError:
            continue
    shutil.rmtree(base, ignore_errors=True)


@contextmanager
def run_folder(
    workspace: Path, challenge: Challenge, marker_file: str, for_container: bool = True
) -> Iterator[RunFolder]:
    """Carpeta temporal con `work/` (copia del usuario + tests originales) y `out/` vacía.

    El hash se calcula sobre la copia, antes de poner los tests protegidos: el código que se
    prueba y el que se registra salen de la misma lectura (L4). Con `for_container=False`
    (ejecución local) se conservan los permisos 0700 de `mkdtemp`: nadie más puede escribir (H1).
    """
    try:
        base = Path(tempfile.mkdtemp(prefix="devforge-run-")).resolve()
    except OSError as exc:
        raise RunnerError(msg("runner.error.files_failed", detail=str(exc))) from exc
    try:
        try:
            work, out = base / "work", base / "out"
            work.mkdir()
            out.mkdir()
            _copy_files(workspace, work, frozenset({marker_file}))
            digest = tree_hash(work)
            _copy_protected(challenge, work)
            if for_container and container_user().startswith(f"{FALLBACK_UID}:"):
                base.chmod(0o755)
                for folder in (work, out, *(p for p in work.rglob("*") if p.is_dir())):
                    folder.chmod(0o777)
        except (OSError, UnicodeError) as exc:
            raise RunnerError(msg("runner.error.files_failed", detail=str(exc))) from exc
        yield RunFolder(work, out, digest)
    finally:
        _force_remove(base)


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
        "--ulimit", f"fsize={MAX_FILE_BYTES}", "--ulimit", "nofile=256:256",
        "--read-only", "--tmpfs", "/tmp:rw,size=64m",
        "--init",
        "--pull", "never",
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


def _attr(suite: ET.Element, attr: str) -> int:
    """Valor numérico de un atributo del informe; 0 si falta o no es un número.

    `inf`, `nan` o valores fuera de rango invalidan el informe (L2).
    """
    value = suite.get(attr)
    if value is None:
        return 0
    try:
        number = float(value)
    except ValueError:
        return 0
    if not math.isfinite(number) or number > MAX_REPORT_TESTS:
        raise ValueError("runner.report.invalid")
    return max(0, int(number))


def _read_report(path: Path) -> bytes:
    """Lee el informe sin seguir enlaces, solo si es un archivo regular y con tope de tamaño (M1)."""
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    try:
        fd = os.open(path, flags)
    except FileNotFoundError:
        raise ValueError("runner.report.missing") from None
    except OSError:  # enlace simbólico (ELOOP) u otro acceso que no corresponde a un informe
        raise ValueError("runner.report.invalid") from None
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("runner.report.invalid")
        chunks: list[bytes] = []
        remaining = MAX_REPORT_BYTES + 1
        while remaining > 0:
            try:
                chunk = os.read(fd, min(remaining, HASH_CHUNK))
            except OSError:
                raise ValueError("runner.report.invalid") from None
            if not chunk:
                break
            chunks.append(chunk)
            remaining -= len(chunk)
    finally:
        os.close(fd)
    data = b"".join(chunks)
    if len(data) > MAX_REPORT_BYTES:
        raise ValueError("runner.report.too_big")
    return data


def _suite_counts(suite: ET.Element) -> tuple[int, int, int]:
    """(aprobados, fallidos, total) de una suite: se cuentan los `<testcase>` si existen."""
    cases = list(suite.iter("testcase"))
    if cases:
        if len(cases) > MAX_REPORT_TESTS:
            raise ValueError("runner.report.invalid")
        failed = skipped = 0
        for case in cases:
            tags = {child.tag for child in case}
            if tags & {"failure", "error"}:
                failed += 1
            elif "skipped" in tags:
                skipped += 1
        return len(cases) - failed - skipped, failed, len(cases)
    count, failures, errors, skipped = (
        _attr(suite, name) for name in ("tests", "failures", "errors", "skipped")
    )
    return max(0, count - failures - errors - skipped), failures + errors, count


def parse_junit(path: Path) -> tuple[int, int]:
    """(aprobados, fallidos) de un informe JUnit XML escrito por código no confiable.

    Lanza `ValueError` con una clave de mensaje si falta, pesa demasiado o no es válido.
    """
    data = _read_report(path)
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
        suite_passed, suite_failed, suite_total = _suite_counts(suite)
        passed += suite_passed
        failed += suite_failed
        total += suite_total
    if max(passed, failed, total) > MAX_REPORT_TESTS:
        raise ValueError("runner.report.invalid")
    if total == 0:
        raise ValueError("runner.report.empty")
    return passed, failed


# --- Orquestación --------------------------------------------------------------------------------


@contextmanager
def sigterm_as_interrupt() -> Iterator[None]:
    """Durante la ejecución, SIGTERM actúa como Ctrl-C: mata el contenedor y borra la carpeta (N2)."""
    sigterm = getattr(signal, "SIGTERM", None)
    if sigterm is None or threading.current_thread() is not threading.main_thread():
        yield
        return

    def _raise(_signum: int, _frame: object) -> None:
        raise KeyboardInterrupt

    previous = signal.signal(sigterm, _raise)
    try:
        yield
    finally:
        signal.signal(sigterm, previous)


def _kill_group(pgid: int) -> None:
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def run_command_local(command: str, cwd: Path, out: Path, timeout: float) -> tuple[bool, int, float]:
    """Ejecuta `command` con `/bin/sh -c` en su propio grupo de procesos, mostrando la salida en vivo.

    Sin aislamiento (RF-05). Al agotarse el tiempo, con Ctrl-C o SIGTERM se mata el grupo de
    procesos del comando; los procesos que se desliguen en su propia sesión pueden seguir vivos.
    Devuelve (agotó_el_tiempo, código_de_salida, segundos).
    """
    start = time.monotonic()
    env = {**os.environ, "DEVFORGE_JUNIT": str(out / REPORT_NAME)}
    try:
        proc = subprocess.Popen(
            ["/bin/sh", "-c", command], cwd=cwd, env=env, start_new_session=True,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
    except OSError as exc:
        raise RunnerError(msg("runner.error.local_run_failed", detail=str(exc))) from exc
    pgid = proc.pid  # start_new_session: el proceso es líder de su grupo
    reader: threading.Thread | None = None
    timed_out = False
    try:
        assert proc.stdout is not None
        reader = threading.Thread(target=_pump, args=(proc.stdout, threading.Lock()), daemon=True)
        reader.start()
        try:
            proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_group(pgid)
            proc.wait()
    except BaseException:  # Ctrl-C, SIGTERM u otro fallo: no dejar procesos vivos
        _kill_group(pgid)
        proc.wait()
        raise
    finally:
        _kill_group(pgid)  # procesos en segundo plano que sobrevivan al comando
        if reader is not None and reader.is_alive():
            reader.join(timeout=5)
    return timed_out, proc.returncode, time.monotonic() - start


def run_local(
    pack: Pack,
    challenge: Challenge,
    workspace: Path,
    marker_file: str,
    timeout: float | None = None,
) -> RunOutcome:
    """Ejecuta los tests del reto en el entorno del usuario, SIN aislamiento (RF-05, RNF-03).

    Usa la misma copia (código del usuario + tests originales) y el mismo informe JUnit que Docker.
    """
    limit = resolve_timeout(timeout)
    with sigterm_as_interrupt(), run_folder(
        workspace, challenge, marker_file, for_container=False
    ) as (work, out, digest):
        timed_out, code, seconds = run_command_local(challenge.run, work, out, limit)
        if timed_out:
            sys.stdout.write(msg("runner.timeout_local", seconds=f"{limit:g}") + "\n")
            return RunOutcome(0, 1, seconds, timed_out=True, code_hash=digest)
        try:
            passed, failed = parse_junit(out / REPORT_NAME)
        except ValueError as exc:
            if code in (126, 127) and str(exc) == "runner.report.missing":
                raise RunnerError(msg("runner.error.local_command_not_found", pack=pack.id)) from None
            sys.stdout.write(msg(str(exc), max_mb=MAX_REPORT_BYTES // (1024 * 1024)) + "\n")
            if str(exc) == "runner.report.missing":
                sys.stdout.write(msg("runner.local_missing_hint", pack=pack.id) + "\n")
            return RunOutcome(0, 1, seconds, report_problem=str(exc), code_hash=digest)
    return RunOutcome(passed, failed, seconds, code_hash=digest)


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
    with sigterm_as_interrupt(), run_folder(workspace, challenge, marker_file) as (work, out, digest):
        argv = build_run_argv(name, pack.image, challenge.run, work, out)
        timed_out, docker_seconds = run_container(argv, name, limit)
        if timed_out:
            sys.stdout.write(msg("runner.timeout", seconds=f"{limit:g}") + "\n")
            return RunOutcome(0, 1, docker_seconds, timed_out=True, code_hash=digest)
        try:
            passed, failed = parse_junit(out / REPORT_NAME)
        except ValueError as exc:
            sys.stdout.write(msg(str(exc), max_mb=MAX_REPORT_BYTES // (1024 * 1024)) + "\n")
            return RunOutcome(0, 1, docker_seconds, report_problem=str(exc), code_hash=digest)
    return RunOutcome(passed, failed, docker_seconds, code_hash=digest)
