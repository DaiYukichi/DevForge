# DevForge

DevForge es una plataforma de código abierto que ayuda a desarrolladores de cualquier nivel a aprender o repasar un lenguaje y un stack mediante lectura de código, depuración y revisión de código, y con proyectos publicables en un portafolio. El MVP es una herramienta de línea de comandos que funciona sin conexión; el motor no conoce ningún lenguaje y todo lo específico de cada stack vive en packs de contenido. Licencias: motor AGPL-3.0-or-later, contenido CC BY-SA 4.0.

## Guías de instalación

- [Linux](docs/instalacion/linux.md)
- [macOS](docs/instalacion/macos.md)
- [Windows (WSL2 + Docker Desktop)](docs/instalacion/windows-wsl2.md)
- [Verificar que funciona sin red](docs/verificacion-sin-red.md)

## Instalación para desarrollo

Requiere Python 3.11+ y [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run devforge --help
uv run mypy src
uv run pytest
```

## Comandos

| Comando | Qué hace |
|---|---|
| `devforge list` | Lista tracks, módulos y retos instalados |
| `devforge pack add <ruta>` | Carga y valida un pack local |
| `devforge start <reto>` | Crea la copia de trabajo de un reto |
| `devforge check [--local] [--modo practica\|evaluacion]` | Ejecuta los tests del reto en un contenedor sin red y guarda la evidencia; `--local` los ejecuta sin aislamiento (con aviso) |
| `devforge hint <n>` | Revela el nivel n de pistas (en orden) |
| `devforge progress` | Muestra intentos, tiempo, estado y habilidades dominadas |
| `devforge skill mark <habilidad>` | Marca una habilidad como dominada |
| `devforge solution [--confirmar]` | Muestra la solución; si el reto no está superado, pide confirmación y lo registra |
