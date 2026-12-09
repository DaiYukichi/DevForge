# Instalar DevForge en Windows (WSL2 + Docker Desktop)

DevForge se usa en Windows dentro de **WSL2** (Ubuntu), con **Docker Desktop** conectado a WSL2.
Guía pensada para Lucía Paredes o Carmen Vidal en un portátil con Windows 10/11.

## Qué necesitas

1. **WSL2 con Ubuntu**: en PowerShell como administrador, `wsl --install -d Ubuntu`, reinicia y crea tu
   usuario de Linux. Comprueba con `wsl -l -v` (la versión debe ser 2).
2. **Docker Desktop**: <https://docs.docker.com/desktop/setup/install/windows-install/>. En
   *Settings → General* activa «Use the WSL 2 based engine»; en *Settings → Resources → WSL integration*
   activa Ubuntu. Déjalo en marcha.
3. Dentro de la terminal de **Ubuntu** (no PowerShell) el resto:
   - Python 3.11+: `python3 --version` (Ubuntu 24.04 trae 3.12). Si falta: `sudo apt update && sudo apt install -y python3 git curl`.
   - uv: `curl -LsSf https://astral.sh/uv/install.sh | sh` y abre una terminal nueva. Comprueba con `uv --version`.
   - Docker desde Ubuntu: `docker info` debe responder.

**Trabaja siempre dentro del sistema de archivos de Linux** (`~/…`), no en `/mnt/c/…`: es más rápido y
evita problemas de permisos.

## Instalar DevForge

```sh
git clone https://github.com/DaiYukichi/DevForge.git devforge
cd devforge
uv sync
uv run devforge --help
```

## Añadir el pack de Python

Desde la carpeta `devforge`:

```sh
uv run devforge pack add packs/python-core
```

## Tu primer reto en 10 líneas

```sh
mkdir -p ~/retos && cd ~/retos
uv run --project ~/devforge devforge start python-01-ventas
cd python-01-ventas
# lee INSTRUCCIONES.md y edita ventas.py
uv run --project ~/devforge devforge check     # ejecuta los tests en un contenedor
uv run --project ~/devforge devforge hint 1    # una pista, si te atascas
uv run --project ~/devforge devforge progress  # tus intentos y tu estado
```

(Si clonaste DevForge en otra carpeta, cambia `~/devforge`. Con `source ~/devforge/.venv/bin/activate`
basta escribir `devforge …`.) Puedes editar `ventas.py` con VS Code: ejecuta `code .` dentro de la carpeta
del reto en Ubuntu.

`devforge list` muestra los retos disponibles. `devforge solution` enseña la solución; si el reto aún no
está superado pide confirmación y lo deja registrado.

## Problemas frecuentes

- **«Docker está instalado pero no responde»** o «no se encuentra el comando docker»: abre Docker Desktop,
  espera a que arranque y revisa que la integración con Ubuntu esté activada (paso 2). Reinicia la
  terminal de Ubuntu.
- **La primera vez `check` tarda y pide internet**: DevForge construye la imagen de ejecución una sola vez
  y necesita conexión para descargar la imagen base. Después funciona sin red.
- **No puedes usar Docker**: `devforge check --local` ejecuta los tests dentro de Ubuntu. **No tiene
  aislamiento**: el código corre con tus permisos, con acceso a tus archivos y a la red, y DevForge lo
  avisa cada vez. Úsalo solo con código en el que confíes. Necesitas `pip install pytest` en Ubuntu (ver
  `packs/python-core/LOCAL.md`).
- **«Ya existe …» al hacer `start`**: la carpeta del reto ya existe; bórrala o muévela para empezar de nuevo.
