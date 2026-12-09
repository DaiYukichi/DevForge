# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors

"""Errores del formato de pack. Los textos vienen del catálogo (RNF-08, RNF-09)."""

from __future__ import annotations

from collections.abc import Sequence

from devforge.messages import msg


class PackError(Exception):
    """El pack no se pudo leer o no es válido. Cada elemento de `errors` nombra archivo y campo."""

    def __init__(self, root: str, errors: Sequence[str]) -> None:
        self.root = root
        self.errors = list(errors)
        super().__init__(self._render())

    def _render(self) -> str:
        if len(self.errors) == 1:
            return self.errors[0]
        header = msg("pack.error.invalid", path=self.root, count=len(self.errors))
        return "\n".join([header, *(f"  - {e}" for e in self.errors)])


class RegistryError(Exception):
    """El registro de packs instalados no se pudo leer o escribir."""
