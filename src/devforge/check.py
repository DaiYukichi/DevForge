# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Comando «devforge check»: ejecuta los tests del reto aislados y guarda la evidencia (RF-04, RF-06)."""

from __future__ import annotations

import sys
import time
from pathlib import Path

from devforge.evidence import EvidenceError, connect, mark_skill, record_attempt
from devforge.messages import msg
from devforge.packs.errors import PackError, RegistryError
from devforge.packs.loader import load_pack
from devforge.packs.models import Challenge, Pack
from devforge.packs.registry import Registry
from devforge.runner import RunnerError, RunOutcome, run_isolated, tree_hash
from devforge.workspace import MARKER_FILE, EXIT_ERROR, EXIT_OK, WorkspaceError, read_marker

EXIT_INTERRUPTED = 130


def code_hash(workspace: Path) -> str:
    """sha256 de la copia de trabajo: rutas relativas ordenadas y contenidos, sin el marcador.

    `run_isolated` calcula el mismo hash sobre la copia que prueba (RunOutcome.code_hash).
    """
    return tree_hash(workspace, frozenset({MARKER_FILE}))


def resolve_marker_challenge(pack_id: str, challenge_id: str) -> tuple[Pack, Challenge]:
    """Busca en el registro el pack y el reto que nombra el marcador."""
    try:
        root = Registry().entries().get(pack_id)
    except RegistryError as exc:
        raise WorkspaceError(str(exc)) from exc
    if root is None:
        raise WorkspaceError(msg("check.error.unknown_pack", pack=pack_id))
    try:
        pack = load_pack(root)
    except PackError as exc:
        raise WorkspaceError(msg("check.error.pack_broken", pack=pack_id, detail=str(exc))) from exc
    for challenge in pack.challenges:
        if challenge.id == challenge_id:
            return pack, challenge
    raise WorkspaceError(msg("check.error.unknown_challenge", challenge=challenge_id, pack=pack_id))


def _is_pass(outcome: RunOutcome) -> bool:
    return outcome.failed == 0 and outcome.passed > 0 and not outcome.timed_out


def run_check(start: Path | None = None, timeout: float | None = None, modo: str = "practica") -> int:
    """`devforge check` (RF-04). Código 0 si todos los tests pasan; 1 en cualquier otro caso."""
    started = time.monotonic()
    new_skills: list[str] = []
    try:
        marker = read_marker(start)
        pack, challenge = resolve_marker_challenge(marker.pack, marker.challenge)
        sys.stdout.write(msg("check.start", id=challenge.id) + "\n")
        outcome = run_isolated(pack, challenge, marker.root, MARKER_FILE, timeout)
        duration = time.monotonic() - started
        conn = connect()
        try:
            record_attempt(
                conn, challenge.id, challenge.module, duration,
                outcome.passed, outcome.failed, outcome.code_hash, modo,
            )
            if _is_pass(outcome):  # RF-10: superar el reto marca sus habilidades
                new_skills = [s for s in challenge.skills if mark_skill(conn, s, challenge.id)]
        finally:
            conn.close()
    except (WorkspaceError, RunnerError, EvidenceError) as exc:
        sys.stderr.write(str(exc) + "\n")
        return EXIT_ERROR
    except (OSError, UnicodeError) as exc:
        sys.stderr.write(msg("runner.error.files_failed", detail=str(exc)) + "\n")
        return EXIT_ERROR
    except KeyboardInterrupt:
        sys.stderr.write(msg("check.interrupted") + "\n")
        return EXIT_INTERRUPTED
    sys.stdout.write(
        msg("check.summary", passed=outcome.passed, failed=outcome.failed, seconds=f"{duration:.1f}")
        + "\n"
    )
    if new_skills:
        sys.stdout.write(msg("check.skills_marked", skills=", ".join(new_skills)) + "\n")
    return EXIT_OK if _is_pass(outcome) else EXIT_ERROR
