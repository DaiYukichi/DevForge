# DevForge

**Aprende o repasa un lenguaje arreglando código real, no viendo videos.**

DevForge es una plataforma de código abierto para desarrolladores de cualquier nivel. En lugar de
lecciones, te da retos: código con errores que tienes que depurar, código que tienes que leer y
entender, y cambios que tienes que revisar. Cada reto trae sus tests; cuando pasan, lo superaste.

Esta es la **versión 0.1 (MVP)**: una herramienta de línea de comandos que funciona **sin conexión**,
con el track de Python y un primer reto de depuración.

```text
$ devforge check
ERROR tests/test_ventas.py::test_top_tres_productos - KeyError: 'fecha'
ERROR tests/test_ventas.py::test_informe_por_vendedor - KeyError: 'fecha'
========================= 1 failed, 4 errors in 0.03s ==========================
Resultado: 0 aprobados, 5 fallidos, en 0.9 s.

$ devforge hint 1
Pista 1 de 3 · python-01-ventas
Fíjate en el resumen final de pytest: hay tests que fallan y otros que dan error. …

$ devforge check
============================== 5 passed in 0.02s ===============================
Resultado: 5 aprobados, 0 fallidos, en 0.4 s.
Habilidades dominadas: leer-tracebacks, depurar-con-tests.
```

## Por qué DevForge

- **Se practica lo que se hace en el trabajo:** leer tracebacks, depurar con tests, entender código
  ajeno. No escribir ejercicios desde cero.
- **Funciona sin internet.** Tus datos se quedan en tu computadora y no hay telemetría.
- **Tu código corre aislado.** Los tests se ejecutan en un contenedor Docker sin red, sin acceso a tu
  carpeta personal y con límites de CPU, memoria y tiempo.
- **Las pistas van por niveles**, de lo general a lo concreto, y la solución está siempre disponible
  (si la pides antes de superar el reto, queda registrado).
- **Tu progreso es tuyo:** cada intento se guarda en una base de datos local, con tiempo, resultado y
  pistas usadas.
- **Cualquier lenguaje.** El motor no sabe nada de Python: todo lo propio de un lenguaje o stack vive
  en *packs* de contenido que cualquiera puede escribir.

## Empezar

Necesitas **Python 3.11+**, **[uv](https://docs.astral.sh/uv/)** y **Docker** (Docker Desktop en
macOS y Windows). Las guías paso a paso están en español:

- [Linux](docs/instalacion/linux.md)
- [macOS](docs/instalacion/macos.md)
- [Windows (WSL2 + Docker Desktop)](docs/instalacion/windows-wsl2.md)

Resumido:

```sh
git clone https://github.com/DaiYukichi/DevForge.git ~/devforge
cd ~/devforge
uv sync
alias devforge="uv run --project ~/devforge devforge"   # para usarlo desde cualquier carpeta

devforge pack add packs/python-core
devforge list
cd ~ && devforge start python-01-ventas
cd python-01-ventas    # lee INSTRUCCIONES.md y arregla ventas.py
devforge check
```

La primera vez que ejecutas `check`, DevForge construye la imagen del pack (necesita internet esa
única vez). Desde entonces todo funciona sin conexión.

## Comandos

| Comando | Qué hace |
|---|---|
| `devforge list` | Lista tracks, módulos y retos instalados |
| `devforge pack add <ruta>` | Carga y valida un pack local (no ejecuta nada de él) |
| `devforge start <reto>` | Crea tu copia de trabajo del reto |
| `devforge check [--local] [--modo practica\|evaluacion]` | Ejecuta los tests del reto en un contenedor sin red y guarda el intento |
| `devforge hint <n>` | Muestra la pista de nivel *n* (en orden) |
| `devforge progress` | Muestra intentos, tiempo, estado y habilidades dominadas |
| `devforge skill mark <habilidad>` | Marca una habilidad como dominada |
| `devforge solution [--confirmar]` | Muestra la solución; si el reto no está superado, pide confirmación y lo registra |

`check --local` ejecuta los tests **sin contenedor**, para quien no puede usar Docker. Solo funciona
si el pack lo permite y siempre muestra un aviso: en ese modo, el código del reto corre con tus
permisos.

## Cómo funciona

```text
pack (datos)                  tu copia de trabajo           motor
pack.yaml                     ventas.py   ← tú editas       devforge check
modules/…/challenge.yaml  →   tests/, datos/          →       contenedor sin red
  tests, pistas, solución     NOTAS.md, .devforge.yaml          tests originales del pack
                                                                informe JUnit → resultado
                                                              evidencia.db (SQLite local)
```

- **Packs.** Un pack es una carpeta con un `pack.yaml` (imagen y licencias) y sus retos. Cargarlo solo
  lee y valida los archivos. El formato está en [docs/pack-format.md](docs/pack-format.md).
- **Resultados.** `check` cuenta los tests **originales del pack**, no los de tu copia, así que editar
  los tests no sirve para aprobar. El resultado se lee de un informe JUnit XML, lo que permite usar
  cualquier lenguaje que pueda producirlo.
- **Evidencia.** Los intentos se guardan en `evidencia.db`, dentro de `DEVFORGE_HOME` (por defecto
  `~/.local/share/devforge`). Las escrituras son transaccionales: interrumpir un `check` no corrompe
  tu progreso.

## Contenido disponible

| Pack | Track | Retos |
|---|---|---|
| [`python-core`](packs/python-core) | Python | `python-01-ventas`: informe de ventas con errores (junior, ~45 min) |

¿Quieres escribir un reto o un pack para otro lenguaje? Empieza por
[docs/pack-format.md](docs/pack-format.md).

## Estado del proyecto

La versión 0.1 cumple los requisitos *Debe* del MVP ([docs/REQUIREMENTS.md](docs/REQUIREMENTS.md)),
cada uno con su test ([docs/trazabilidad.md](docs/trazabilidad.md)).

| Medición | Meta | Resultado |
|---|---|---|
| `devforge list` con 50 packs | < 1 s | 0,054 s |
| Tiempo que agrega el motor a cada `check` | < 5 s | 0,14 s |

Pendiente para cerrar el MVP: probar las instalaciones en Linux y Windows reales, la prueba sin red a
mano ([docs/verificacion-sin-red.md](docs/verificacion-sin-red.md)), un segundo reto en otro módulo y
una prueba con una persona ajena al proyecto. Más adelante: una versión web, más lenguajes y proyectos
para portafolio.

## Desarrollo

```sh
uv sync
uv run mypy src     # tipos (modo estricto)
uv run pytest       # tests; los marcados "docker" necesitan Docker en marcha
```

```text
src/devforge/          motor (sin lógica de ningún lenguaje)
  messages/es.yaml     catálogo de mensajes en español
packs/python-core/     el pack de Python
tests/                 pytest; cada test cita el requisito que prueba (test_rf04_…)
docs/                  requisitos, formato de packs, guías, trazabilidad
```

Las reglas del proyecto están en [AGENTS.md](AGENTS.md). Los commits usan Conventional Commits y
llevan firma DCO (`git commit -s`). Las ramas salen de `dev` y llegan por pull request.

## Licencia

- Motor: [AGPL-3.0-or-later](LICENSE).
- Contenido de los packs: CC BY-SA 4.0.
