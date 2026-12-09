# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Conexión SQLite, transacciones y migraciones de la evidencia local (RNF-06, RNF-10)."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Final

from devforge.messages import msg

ENV_HOME: Final[str] = "DEVFORGE_HOME"
ENV_XDG_DATA_HOME: Final[str] = "XDG_DATA_HOME"
DEFAULT_HOME_DIRNAME: Final[str] = "devforge"
DB_FILENAME: Final[str] = "evidencia.db"
BUSY_TIMEOUT_MS: Final[int] = 5000
SCHEMA_VERSION: Final[int] = 1


class EvidenceError(Exception):
    """Error del almacén local de evidencia."""


def db_path() -> Path:
    """Devuelve la ruta al archivo SQLite de evidencia.

    Carpeta de datos, igual que en T2: ``DEVFORGE_HOME``; si no, ``$XDG_DATA_HOME/devforge``;
    si no, ``~/.local/share/devforge``. El archivo es ``evidencia.db`` dentro de ella.
    """
    env_home = os.environ.get(ENV_HOME)
    if env_home:
        home = Path(env_home).expanduser()
    else:
        xdg = os.environ.get(ENV_XDG_DATA_HOME)
        base = Path(xdg).expanduser() if xdg else Path.home() / ".local" / "share"
        home = base / DEFAULT_HOME_DIRNAME
    return home / DB_FILENAME


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Ejecuta un bloque dentro de una transacción BEGIN IMMEDIATE (RNF-06)."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def _migrate_v1(conn: sqlite3.Connection) -> None:
    """Crea el esquema inicial v1 del registro de evidencia."""
    conn.execute(
        """
        CREATE TABLE intentos (
            id INTEGER PRIMARY KEY,
            reto_id TEXT NOT NULL,
            modulo TEXT NOT NULL,
            fecha_hora TEXT NOT NULL,
            duracion_s REAL NOT NULL,
            aprobados INTEGER NOT NULL,
            fallidos INTEGER NOT NULL,
            hash_codigo TEXT NOT NULL,
            pistas_usadas INTEGER NOT NULL DEFAULT 0,
            modo TEXT NOT NULL CHECK (modo IN ('practica','evaluacion'))
        )
        """
    )
    conn.execute("CREATE INDEX idx_intentos_reto_id ON intentos (reto_id)")
    conn.execute(
        """
        CREATE TABLE pistas (
            id INTEGER PRIMARY KEY,
            reto_id TEXT NOT NULL,
            modulo TEXT NOT NULL,
            fecha_hora TEXT NOT NULL,
            nivel INTEGER NOT NULL
        )
        """
    )
    conn.execute("CREATE INDEX idx_pistas_reto_id ON pistas (reto_id)")
    conn.execute(
        """
        CREATE TABLE soluciones_vistas (
            id INTEGER PRIMARY KEY,
            reto_id TEXT NOT NULL,
            modulo TEXT NOT NULL,
            fecha_hora TEXT NOT NULL,
            confirmada INTEGER NOT NULL CHECK (confirmada IN (0,1))
        )
        """
    )
    conn.execute("CREATE INDEX idx_soluciones_vistas_reto_id ON soluciones_vistas (reto_id)")
    conn.execute(
        """
        CREATE TABLE habilidades (
            habilidad TEXT PRIMARY KEY,
            fecha_hora TEXT NOT NULL,
            origen TEXT NOT NULL
        )
        """
    )


Migration = Callable[[sqlite3.Connection], None]
MIGRATIONS: Final[tuple[Migration, ...]] = (_migrate_v1,)


def _read_user_version(conn: sqlite3.Connection) -> int:
    row = conn.execute("PRAGMA user_version").fetchone()
    if row is None or not isinstance(row[0], int):
        return 0
    return row[0]


def connect(path: Path | None = None) -> sqlite3.Connection:
    """Abre la base de datos de evidencia, valida la versión y aplica migraciones."""
    target = db_path() if path is None else path
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, isolation_level=None)
    try:
        current_version = _read_user_version(conn)
        if current_version < 0 or current_version > SCHEMA_VERSION:
            raise EvidenceError(
                msg(
                    "evidence.error.schema_unsupported",
                    found=current_version,
                    supported=SCHEMA_VERSION,
                )
            )
        conn.execute(f"PRAGMA busy_timeout = {BUSY_TIMEOUT_MS}")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA foreign_keys = ON")
        for target_version in range(current_version + 1, SCHEMA_VERSION + 1):
            migration = MIGRATIONS[target_version - 1]
            with transaction(conn):
                migration(conn)
                conn.execute(f"PRAGMA user_version = {target_version}")
    except BaseException:
        conn.close()
        raise
    return conn
