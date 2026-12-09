# Ejecución local del pack python-core

`devforge check --local` ejecuta los tests en tu equipo, **sin aislamiento** (sin contenedor). Es la
alternativa cuando no puedes usar Docker; si puedes, usa `devforge check`.

Requisitos en tu equipo:

- Python 3.11 o superior.
- pytest: `pip install pytest`.

Si falta algo, el comando `run` del reto falla con «comando no encontrado» y no se guarda ningún intento.
