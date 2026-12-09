# DevForge

DevForge es una plataforma de código abierto que ayuda a desarrolladores de cualquier nivel a aprender o repasar un lenguaje y un stack mediante lectura de código, depuración y revisión de código, y con proyectos publicables en un portafolio. El MVP es una herramienta de línea de comandos que funciona sin conexión; el motor no conoce ningún lenguaje y todo lo específico de cada stack vive en packs de contenido. Licencias: motor AGPL-3.0-or-later, contenido CC BY-SA 4.0.

## Instalación para desarrollo

Requiere Python 3.11+ y [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run devforge --help
uv run mypy src
uv run pytest
```

## Comandos

Por ahora todos son esqueletos: muestran «aún no implementado» y terminan con código 2.

| Comando | Qué hará |
|---|---|
| `devforge list` | Lista tracks, módulos y retos instalados |
| `devforge pack add <ruta>` | Carga y valida un pack local |
| `devforge start <reto>` | Crea la copia de trabajo de un reto |
| `devforge check [--local]` | Ejecuta los tests del reto y guarda evidencia |
| `devforge hint <n>` | Revela el nivel n de pistas |
| `devforge progress` | Muestra intentos, tiempo y estado |
| `devforge skill mark <habilidad>` | Marca una habilidad como dominada |
| `devforge solution` | Muestra la solución del reto |
