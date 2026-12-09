# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Almacén local de evidencia en SQLite (RF-06..RF-11, RF-15, RNF-05, RNF-06, RNF-10)."""

from __future__ import annotations

from devforge.evidence.db import (
    DB_FILENAME,
    ENV_HOME,
    SCHEMA_VERSION,
    EvidenceError,
    connect,
    db_path,
    transaction,
)
from devforge.evidence.store import (
    VALID_MODES,
    Attempt,
    ChallengeProgress,
    Estado,
    Hint,
    ModuleProgress,
    SolutionView,
    attempts_for,
    challenge_state,
    hints_for,
    mark_skill,
    mastered_skills,
    progress_summary,
    record_attempt,
    record_hint,
    record_solution_view,
    solution_views_for,
)

__all__ = [
    "DB_FILENAME",
    "ENV_HOME",
    "SCHEMA_VERSION",
    "VALID_MODES",
    "Attempt",
    "ChallengeProgress",
    "Estado",
    "EvidenceError",
    "Hint",
    "ModuleProgress",
    "SolutionView",
    "attempts_for",
    "challenge_state",
    "connect",
    "db_path",
    "hints_for",
    "mark_skill",
    "mastered_skills",
    "progress_summary",
    "record_attempt",
    "record_hint",
    "record_solution_view",
    "solution_views_for",
    "transaction",
]
