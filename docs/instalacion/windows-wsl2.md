# Instalar DevForge en Windows (WSL2 + Docker Desktop)

En Windows 10 y 11, DevForge se usa dentro de **WSL2** (un Linux Ubuntu integrado en Windows), con
**Docker Desktop** conectado a él.

## Requisitos

1. **WSL2 con Ubuntu.** En PowerShell, abierto como administrador: `wsl --install -d Ubuntu`. Después se
   reinicia el equipo y se crea el usuario de Linux que se pide. Se comprueba con `wsl -l -v` (la columna
   de versión debe indicar 2).
2. **Docker Desktop**: <https://docs.docker.com/desktop/setup/install/windows-install/>. En
   *Settings → General* se activa «Use the WSL 2 based engine», y en *Settings → Resources → WSL
   integration* se activa Ubuntu. Docker Desktop debe quedar en marcha.
3. El resto se hace en la terminal de **Ubuntu**, no en PowerShell:
   - Python 3.11+: `python3 --version` (Ubuntu 24.04 incluye 3.12). Si falta:
     `sudo apt update && sudo apt install -y python3 git curl`.
   - uv: `curl -LsSf https://astral.sh/uv/install.sh | sh`; después se abre una terminal nueva y se comprueba
     con `uv --version`.
   - Docker desde Ubuntu: `docker info` debe responder.

Conviene trabajar siempre dentro del sistema de archivos de Linux (`~/…`) y no en `/mnt/c/…`: es más
rápido y evita problemas de permisos.

## Instalar DevForge

DevForge se descarga en la carpeta `~/devforge`:

```sh
git clone https://github.com/DaiYukichi/DevForge.git ~/devforge
cd ~/devforge
uv sync
uv run devforge --help
```

Si aparece la lista de comandos en español, la instalación está lista.

Para poder escribir solo `devforge` desde cualquier carpeta, se añade un atajo a la configuración de la
terminal (`~/.bashrc`) y se abre una terminal nueva:

```sh
echo 'alias devforge="uv run --project $HOME/devforge devforge"' >> `~/.bashrc`
```

## Añadir el pack de Python

Los retos vienen en *packs*. El de Python está incluido en el repositorio:

```sh
devforge pack add ~/devforge/packs/python-core
devforge list
```

`devforge list` muestra los retos disponibles.

## El primer reto

```sh
mkdir -p ~/retos && cd ~/retos
devforge start python-01-ventas
cd python-01-ventas
```

La carpeta del reto contiene `INSTRUCCIONES.md`, que explica el problema, y el código que hay que
arreglar (`ventas.py`). Se puede editar con VS Code ejecutando `code .` dentro de la carpeta del reto. Mientras se trabaja:

```sh
devforge check       # ejecuta los tests en un contenedor aislado y guarda el intento
devforge hint 1      # muestra la primera pista (hay varias, de la más general a la más concreta)
devforge progress    # muestra los intentos, el tiempo y el estado de cada reto
```

El reto se supera cuando `devforge check` informa que todos los tests pasan. `devforge solution` muestra la
solución; si el reto aún no está superado, pide confirmación y deja constancia de que se consultó.

## Problemas frecuentes

- **«Docker está instalado pero no responde» o «no se encuentra el comando docker».** Docker Desktop no está
  en marcha o no está conectado a Ubuntu: se abre Docker Desktop, se revisa la integración con Ubuntu
  (paso 2 de Requisitos) y se abre una terminal de Ubuntu nueva.
- **No se puede usar Docker.** `devforge check --local` ejecuta los tests directamente en Ubuntu, sin
  contenedor. **Este modo no tiene aislamiento**: el código del reto corre con los permisos del usuario,
  con acceso a sus archivos y a la red, y DevForge lo advierte cada vez. Conviene usarlo solo con código de
  confianza. Requiere Python 3.11+ y pytest (`pip install pytest`).
- **«Ya existe…» al ejecutar `start`.** La carpeta del reto ya existe. Para empezar de nuevo, se borra o se
  mueve esa carpeta.
- **La primera vez, `check` tarda y necesita internet.** DevForge construye una sola vez el entorno donde
  se ejecutan los tests, y para eso descarga una imagen base. A partir de entonces funciona sin conexión.
