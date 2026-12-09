# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""API tipada del registro local de evidencia (RF-06, RF-07, RF-08, RF-10, RF-11, RF-15)."""

from __future__ import annotations

import math
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Final

from devforge.evidence.db import EvidenceError, transaction
from devforge.messages import msg

VALID_MODES: Final[frozenset[str]] = frozenset({"practica", "evaluacion"})


class Estado(StrEnum):
    """Estado de progreso de un reto (RF-07)."""

    SIN_EMPEZAR = "sin_empezar"
    EN_CURSO = "en_curso"
    SUPERADO = "superado"


@dataclass(frozen=True)
class Attempt:
    """Registro de un intento de comprobación (RF-06, RF-15)."""

    id: int
    reto_id: str
    modulo: str
    fecha_hora: str
    duracion_s: float
    aprobados: int
    fallidos: int
    hash_codigo: str
    pistas_usadas: int
    modo: str

    @property
    def superado(self) -> bool:
        """Indica si este intento superó todos los tests."""
        return self.aprobados > 0 and self.fallidos == 0


@dataclass(frozen=True)
class Hint:
    """Registro de una pista revelada (RF-08)."""

    id: int
    reto_id: str
    modulo: str
    fecha_hora: str
    nivel: int


@dataclass(frozen=True)
class SolutionView:
    """Registro de acceso a la solución de un reto (RF-11)."""

    id: int
    reto_id: str
    modulo: str
    fecha_hora: str
    confirmada: bool


@dataclass(frozen=True)
class ChallengeProgress:
    """Resumen de progreso de un reto (RF-07)."""

    reto_id: str
    modulo: str
    intentos: int
    tiempo_total_s: float
    estado: Estado


@dataclass(frozen=True)
class ModuleProgress:
    """Resumen de progreso agrupado por módulo (RF-07)."""

    modulo: str
    challenges: list[ChallengeProgress]


def _format_timestamp(now: datetime | None) -> str:
    dt = datetime.now(UTC) if now is None else now
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    else:
        dt = dt.astimezone(UTC)
    return dt.isoformat()


def _validate_challenge_id(reto_id: str) -> None:
    if not reto_id.strip():
        raise EvidenceError(msg("evidence.error.invalid_id", value=reto_id))


def _validate_module(modulo: str) -> None:
    if not modulo.strip():
        raise EvidenceError(msg("evidence.error.invalid_module", value=modulo))


def record_attempt(
    conn: sqlite3.Connection,
    reto_id: str,
    modulo: str,
    duracion_s: float,
    aprobados: int,
    fallidos: int,
    hash_codigo: str,
    modo: str = "practica",
    now: datetime | None = None,
) -> Attempt:
    """Registra un intento de comprobación en una transacción (RF-06, RF-15)."""
    _validate_challenge_id(reto_id)
    _validate_module(modulo)
    if isinstance(duracion_s, bool) or not math.isfinite(duracion_s) or duracion_s < 0:
        raise EvidenceError(msg("evidence.error.invalid_duration", value=duracion_s))
    if isinstance(aprobados, bool) or isinstance(fallidos, bool) or aprobados < 0 or fallidos < 0:
        raise EvidenceError(
            msg("evidence.error.invalid_counts", aprobados=aprobados, fallidos=fallidos)
        )
    if modo not in VALID_MODES:
        raise EvidenceError(msg("evidence.error.invalid_mode", value=modo))

    timestamp = _format_timestamp(now)
    duration = float(duracion_s)

    with transaction(conn):
        hint_row = conn.execute(
            "SELECT COALESCE(MAX(nivel), 0) FROM pistas WHERE reto_id = ?",
            (reto_id,),
        ).fetchone()
        pistas_usadas = int(hint_row[0]) if hint_row is not None else 0
        cursor = conn.execute(
            """
            INSERT INTO intentos (
                reto_id, modulo, fecha_hora, duracion_s,
                aprobados, fallidos, hash_codigo, pistas_usadas, modo
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                reto_id,
                modulo,
                timestamp,
                duration,
                aprobados,
                fallidos,
                hash_codigo,
                pistas_usadas,
                modo,
            ),
        )
        row_id = cursor.lastrowid
        assert row_id is not None

    return Attempt(
        id=row_id,
        reto_id=reto_id,
        modulo=modulo,
        fecha_hora=timestamp,
        duracion_s=duration,
        aprobados=aprobados,
        fallidos=fallidos,
        hash_codigo=hash_codigo,
        pistas_usadas=pistas_usadas,
        modo=modo,
    )


def record_hint(
    conn: sqlite3.Connection,
    reto_id: str,
    modulo: str,
    nivel: int,
    now: datetime | None = None,
) -> Hint:
    """Registra una pista revelada en una transacción (RF-08)."""
    _validate_challenge_id(reto_id)
    _validate_module(modulo)
    if isinstance(nivel, bool) or nivel < 1:
        raise EvidenceError(msg("evidence.error.invalid_hint_level", value=nivel))

    timestamp = _format_timestamp(now)
    with transaction(conn):
        cursor = conn.execute(
            """
            INSERT INTO pistas (reto_id, modulo, fecha_hora, nivel)
            VALUES (?, ?, ?, ?)
            """,
            (reto_id, modulo, timestamp, nivel),
        )
        row_id = cursor.lastrowid
        assert row_id is not None

    return Hint(
        id=row_id,
        reto_id=reto_id,
        modulo=modulo,
        fecha_hora=timestamp,
        nivel=nivel,
    )


def record_solution_view(
    conn: sqlite3.Connection,
    reto_id: str,
    modulo: str,
    confirmada: bool,
    now: datetime | None = None,
) -> SolutionView:
    """Registra una visualización de la solución en una transacción (RF-11)."""
    _validate_challenge_id(reto_id)
    _validate_module(modulo)

    timestamp = _format_timestamp(now)
    confirmed_flag = 1 if confirmada else 0
    with transaction(conn):
        cursor = conn.execute(
            """
            INSERT INTO soluciones_vistas (reto_id, modulo, fecha_hora, confirmada)
            VALUES (?, ?, ?, ?)
            """,
            (reto_id, modulo, timestamp, confirmed_flag),
        )
        row_id = cursor.lastrowid
        assert row_id is not None

    return SolutionView(
        id=row_id,
        reto_id=reto_id,
        modulo=modulo,
        fecha_hora=timestamp,
        confirmada=bool(confirmada),
    )


def mark_skill(
    conn: sqlite3.Connection,
    habilidad: str,
    origen: str = "manual",
    now: datetime | None = None,
) -> bool:
    """Marca una habilidad como dominada de forma idempotente (RF-10)."""
    if not habilidad.strip():
        raise EvidenceError(msg("evidence.error.invalid_skill", value=habilidad))
    if not origen.strip():
        raise EvidenceError(msg("evidence.error.invalid_origin", value=origen))

    timestamp = _format_timestamp(now)
    with transaction(conn):
        cursor = conn.execute(
            """
            INSERT OR IGNORE INTO habilidades (habilidad, fecha_hora, origen)
            VALUES (?, ?, ?)
            """,
            (habilidad, timestamp, origen),
        )
        return cursor.rowcount == 1


def mastered_skills(conn: sqlite3.Connection) -> list[str]:
    """Devuelve la lista ordenada de habilidades dominadas (RF-10)."""
    rows = conn.execute(
        "SELECT habilidad FROM habilidades ORDER BY habilidad ASC"
    ).fetchall()
    return [str(row[0]) for row in rows]


def attempts_for(conn: sqlite3.Connection, reto_id: str) -> list[Attempt]:
    """Devuelve los intentos de un reto ordenados por id (RF-06)."""
    rows = conn.execute(
        """
        SELECT id, reto_id, modulo, fecha_hora, duracion_s,
               aprobados, fallidos, hash_codigo, pistas_usadas, modo
        FROM intentos
        WHERE reto_id = ?
        ORDER BY id ASC
        """,
        (reto_id,),
    ).fetchall()
    return [
        Attempt(
            id=int(row[0]),
            reto_id=str(row[1]),
            modulo=str(row[2]),
            fecha_hora=str(row[3]),
            duracion_s=float(row[4]),
            aprobados=int(row[5]),
            fallidos=int(row[6]),
            hash_codigo=str(row[7]),
            pistas_usadas=int(row[8]),
            modo=str(row[9]),
        )
        for row in rows
    ]


def hints_for(conn: sqlite3.Connection, reto_id: str) -> list[Hint]:
    """Devuelve las pistas registradas para un reto ordenadas por id (RF-08)."""
    rows = conn.execute(
        """
        SELECT id, reto_id, modulo, fecha_hora, nivel
        FROM pistas
        WHERE reto_id = ?
        ORDER BY id ASC
        """,
        (reto_id,),
    ).fetchall()
    return [
        Hint(
            id=int(row[0]),
            reto_id=str(row[1]),
            modulo=str(row[2]),
            fecha_hora=str(row[3]),
            nivel=int(row[4]),
        )
        for row in rows
    ]


def solution_views_for(conn: sqlite3.Connection, reto_id: str) -> list[SolutionView]:
    """Devuelve las vistas de solución de un reto ordenadas por id (RF-11)."""
    rows = conn.execute(
        """
        SELECT id, reto_id, modulo, fecha_hora, confirmada
        FROM soluciones_vistas
        WHERE reto_id = ?
        ORDER BY id ASC
        """,
        (reto_id,),
    ).fetchall()
    return [
        SolutionView(
            id=int(row[0]),
            reto_id=str(row[1]),
            modulo=str(row[2]),
            fecha_hora=str(row[3]),
            confirmada=bool(row[4]),
        )
        for row in rows
    ]


def challenge_state(conn: sqlite3.Connection, reto_id: str) -> Estado:
    """Calcula el estado actual de un reto según su evidencia (RF-07)."""
    row = conn.execute(
        """
        SELECT
            EXISTS(
                SELECT 1 FROM intentos
                WHERE reto_id = ? AND aprobados > 0 AND fallidos = 0
            ),
            EXISTS(SELECT 1 FROM intentos WHERE reto_id = ?)
                OR EXISTS(SELECT 1 FROM pistas WHERE reto_id = ?)
                OR EXISTS(SELECT 1 FROM soluciones_vistas WHERE reto_id = ?)
        """,
        (reto_id, reto_id, reto_id, reto_id),
    ).fetchone()
    if row is None:
        return Estado.SIN_EMPEZAR
    if row[0]:
        return Estado.SUPERADO
    if row[1]:
        return Estado.EN_CURSO
    return Estado.SIN_EMPEZAR


def progress_summary(conn: sqlite3.Connection) -> list[ModuleProgress]:
    """Devuelve el progreso agrupado por módulo y ordenado alfabéticamente (RF-07)."""
    rows = conn.execute(
        """
        WITH attempt_stats AS (
            SELECT
                reto_id,
                COUNT(*) AS intentos,
                COALESCE(SUM(duracion_s), 0.0) AS tiempo_total_s,
                MAX(CASE WHEN aprobados > 0 AND fallidos = 0 THEN 1 ELSE 0 END) AS tiene_superado,
                MAX(id) AS ultimo_intento_id
            FROM intentos
            GROUP BY reto_id
        ),
        attempt_latest_mod AS (
            SELECT i.reto_id, i.modulo
            FROM intentos i
            JOIN attempt_stats s ON i.id = s.ultimo_intento_id
        ),
        other_activity AS (
            SELECT reto_id, modulo, fecha_hora, id
            FROM pistas
            UNION ALL
            SELECT reto_id, modulo, fecha_hora, id
            FROM soluciones_vistas
        ),
        other_latest_mod AS (
            SELECT reto_id, modulo
            FROM (
                SELECT
                    reto_id,
                    modulo,
                    ROW_NUMBER() OVER (
                        PARTITION BY reto_id ORDER BY fecha_hora DESC, id DESC
                    ) AS rn
                FROM other_activity
            )
            WHERE rn = 1
        ),
        all_challenges AS (
            SELECT reto_id FROM attempt_stats
            UNION
            SELECT reto_id FROM other_latest_mod
        )
        SELECT
            c.reto_id,
            COALESCE(am.modulo, om.modulo) AS modulo,
            COALESCE(s.intentos, 0) AS intentos,
            COALESCE(s.tiempo_total_s, 0.0) AS tiempo_total_s,
            COALESCE(s.tiene_superado, 0) AS tiene_superado
        FROM all_challenges c
        LEFT JOIN attempt_stats s ON c.reto_id = s.reto_id
        LEFT JOIN attempt_latest_mod am ON c.reto_id = am.reto_id
        LEFT JOIN other_latest_mod om ON c.reto_id = om.reto_id
        ORDER BY modulo ASC, c.reto_id ASC
        """
    ).fetchall()

    grouped: dict[str, list[ChallengeProgress]] = {}
    for row in rows:
        reto_id = str(row[0])
        modulo = str(row[1])
        intentos = int(row[2])
        tiempo_total_s = float(row[3])
        estado = Estado.SUPERADO if row[4] else Estado.EN_CURSO
        grouped.setdefault(modulo, []).append(
            ChallengeProgress(
                reto_id=reto_id,
                modulo=modulo,
                intentos=intentos,
                tiempo_total_s=tiempo_total_s,
                estado=estado,
            )
        )

    return [
        ModuleProgress(modulo=modulo, challenges=challenges)
        for modulo, challenges in grouped.items()
    ]
