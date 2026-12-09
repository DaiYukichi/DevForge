# Instalar DevForge en Linux

Guía para Lucía Paredes (junior, aprende Python) y para cualquiera que quiera empezar sin complicaciones.

## Qué necesitas

- **Python 3.11 o superior**: `python3 --version`. Si es más antiguo, instala una versión nueva con tu gestor de paquetes.
- **uv** (gestor de entornos de Python): <https://docs.astral.sh/uv/>. Instalación: `curl -LsSf https://astral.sh/uv/install.sh | sh` y abre una terminal nueva. Comprueba con `uv --version`.
- **Docker**: para ejecutar tus tests de forma aislada. Instálalo desde <https://docs.docker.com/engine/install/>. Para no usar `sudo`, añade tu usuario al grupo `docker` y vuelve a iniciar sesión. Comprueba con `docker info`.
- **Git**, para descargar DevForge.

## Instalar DevForge

```sh
git clone https://github.com/DaiYukichi/DevForge.git devforge
cd devforge
uv sync
uv run devforge --help
```

Si ves la lista de comandos en español, está listo.

## Añadir el pack de Python

Desde la carpeta `devforge`:

```sh
uv run devforge pack add packs/python-core
```

## Tu primer reto en 10 líneas

```sh
mkdir -p ~/retos && cd ~/retos
uv run --project ~/ruta/a/devforge devforge start python-01-ventas
cd python-01-ventas
# lee INSTRUCCIONES.md y edita ventas.py
uv run --project ~/ruta/a/devforge devforge check     # ejecuta los tests en un contenedor
uv run --project ~/ruta/a/devforge devforge hint 1    # una pista, si te atascas
uv run --project ~/ruta/a/devforge devforge progress  # tus intentos y tu estado
```

(Cambia `~/ruta/a/devforge` por la carpeta donde clonaste DevForge. Si activas el entorno con
`source ~/ruta/a/devforge/.venv/bin/activate`, escribe solo `devforge …`.)

`devforge list` muestra los retos disponibles. `devforge solution` enseña la solución; si el reto aún no
está superado pide confirmación y lo deja registrado (`--confirmar` para saltar la pregunta).

## Problemas frecuentes

- **«Docker está instalado pero no responde»**: arranca el servicio (`sudo systemctl start docker`) y
  repite `devforge check`. Si dice «permission denied», tu usuario no está en el grupo `docker`.
- **«Docker no está instalado»**: instálalo (ver arriba).
- **La primera vez `check` tarda y pide internet**: DevForge construye la imagen de ejecución una sola vez
  y necesita conexión para descargar la imagen base. Después funciona sin red.
- **No puedes usar Docker**: `devforge check --local` ejecuta los tests en tu equipo. **No tiene
  aislamiento**: el código corre con tus permisos, con acceso a tus archivos y a la red, y DevForge lo
  avisa cada vez. Úsalo solo con código en el que confíes. Necesitas Python 3.11+ y `pip install pytest`
  (ver `packs/python-core/LOCAL.md`).
- **«Ya existe …» al hacer `start`**: la carpeta del reto ya existe; bórrala o muévela para empezar de nuevo.
