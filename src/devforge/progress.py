# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Comando «devforge progress»: resumen de la evidencia local (RF-07, RF-10, RNF-08, RNF-09)."""

from __future__ import annotations

import sqlite3
import sys
from typing import Final

from devforge.evidence import (
    Estado,
    EvidenceError,
    connect,
    mastered_skills,
    progress_summary,
)
from devforge.messages import msg

_STATE_KEYS: Final[dict[Estado, str]] = {
    Estado.SIN_EMPEZAR: "progress.state.sin_empezar",
    Estado.EN_CURSO: "progress.state.en_curso",
    Estado.SUPERADO: "progress.state.superado",
}


def format_duration(seconds: float) -> str:
    """Formatea segundos como «45 s» o «1 min 05 s»."""
    total = round(seconds)
    minutes, secs = divmod(total, 60)
    if minutes == 0:
        return msg("progress.duration.seconds", s=secs)
    return msg("progress.duration.minutes", m=minutes, s=f"{secs:02d}")


def render_progress(conn: sqlite3.Connection) -> str:
    """Devuelve el texto de progreso por módulo y reto, y las habilidades dominadas."""
    modules = progress_summary(conn)
    skills = mastered_skills(conn)
    if not modules and not skills:
        return msg("progress.empty")

    lines: list[str] = []
    for module in modules:
        lines.append(msg("progress.module", modulo=module.modulo))
        for ch in module.challenges:
            lines.append(
                msg(
                    "progress.challenge",
                    reto=ch.reto_id,
                    intentos=ch.intentos,
                    tiempo=format_duration(ch.tiempo_total_s),
                    estado=msg(_STATE_KEYS[ch.estado]),
                )
            )
    if modules:
        lines.append("")
    lines.append(msg("progress.skills_title"))
    if skills:
        lines.extend(msg("progress.skill_item", habilidad=s) for s in skills)
    else:
        lines.append(msg("progress.skills_none"))
    return "\n".join(lines)


def run_progress() -> int:
    """Manejador del comando: solo lectura; errores de evidencia a stderr con código 1."""
    try:
        conn = connect()
        try:
            text = render_progress(conn)
        finally:
            conn.close()
    except EvidenceError as exc:
        sys.stderr.write(str(exc) + "\n")
        return 1
    sys.stdout.write(text + "\n")
    return 0
