# Instalar DevForge en Linux

## Requisitos

- **Python 3.11 o superior.** Se comprueba con `python3 --version`; si la versión es anterior, se instala
  una más reciente con el gestor de paquetes de la distribución.
- **uv**, el gestor de entornos de Python: `curl -LsSf https://astral.sh/uv/install.sh | sh`. Después se
  abre una terminal nueva y se comprueba con `uv --version`. Más información en <https://docs.astral.sh/uv/>.
- **Docker**, que ejecuta los tests de forma aislada: <https://docs.docker.com/engine/install/>. Para usarlo
  sin `sudo`, se añade el usuario al grupo `docker` (`sudo usermod -aG docker $USER`) y se vuelve a iniciar
  sesión. Se comprueba con `docker info`.
- **Git**, para descargar DevForge.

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
terminal (`~/.bashrc`, o `~/.zshrc` si se usa zsh) y se abre una terminal nueva:

```sh
echo 'alias devforge="uv run --project $HOME/devforge devforge"' >> `~/.bashrc`, o `~/.zshrc` si se usa zsh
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
arreglar (`ventas.py`). Mientras se trabaja:

```sh
devforge check       # ejecuta los tests en un contenedor aislado y guarda el intento
devforge hint 1      # muestra la primera pista (hay varias, de la más general a la más concreta)
devforge progress    # muestra los intentos, el tiempo y el estado de cada reto
```

El reto se supera cuando `devforge check` informa que todos los tests pasan. `devforge solution` muestra la
solución; si el reto aún no está superado, pide confirmación y deja constancia de que se consultó.

## Problemas frecuentes

- **«Docker está instalado pero no responde».** El servicio no está en marcha: `sudo systemctl start docker`
  y se repite `devforge check`. Si el error dice «permission denied», el usuario no está en el grupo
  `docker` (ver Requisitos).
- **«Docker no está instalado».** Se instala siguiendo el enlace de Requisitos.
- **No se puede usar Docker.** `devforge check --local` ejecuta los tests directamente en el equipo, sin
  contenedor. **Este modo no tiene aislamiento**: el código del reto corre con los permisos del usuario,
  con acceso a sus archivos y a la red, y DevForge lo advierte cada vez. Conviene usarlo solo con código de
  confianza. Requiere Python 3.11+ y pytest (`pip install pytest`).
- **«Ya existe…» al ejecutar `start`.** La carpeta del reto ya existe. Para empezar de nuevo, se borra o se
  mueve esa carpeta.
- **La primera vez, `check` tarda y necesita internet.** DevForge construye una sola vez el entorno donde
  se ejecutan los tests, y para eso descarga una imagen base. A partir de entonces funciona sin conexión.
