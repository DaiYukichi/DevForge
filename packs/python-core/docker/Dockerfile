# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) DevForge contributors
#
# Imagen de ejecución del pack python-core (código del pack: AGPL-3.0-or-later).
# DevForge la construye una sola vez, con conexión, la primera vez que hace falta (`devforge check`).
# Los tests del usuario se ejecutan después sin red.
FROM python:3.13-slim

RUN pip install --no-cache-dir pytest==8.3.5

RUN useradd --create-home --uid 1000 devforge \
    && mkdir -p /devforge/work /devforge/out \
    && chown -R devforge:devforge /devforge

USER devforge
WORKDIR /devforge/work
