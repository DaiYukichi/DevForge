# Formato de pack de DevForge

Guía para autores de packs. Un pack es una carpeta con datos: el motor solo **lee y valida** sus
manifiestos YAML, nunca ejecuta nada de lo que contiene al cargarlo (RNF-04). Todo lo específico de un
lenguaje o stack vive aquí, no en el motor.

## Estructura en disco

```
mi-pack/
├── pack.yaml                                   # manifiesto del pack (obligatorio)
└── modules/
    └── <módulo>/
        └── challenges/
            └── <reto>/
                ├── challenge.yaml              # manifiesto del reto (obligatorio)
                ├── HINTS.md                    # opcional (hints_file)
                └── SOLUTION.md                 # opcional (solution_file)
```

- Cada módulo listado en `modules` de `pack.yaml` necesita su carpeta `modules/<módulo>/challenges/`.
- Cada subcarpeta de `challenges/` es un reto y debe tener su `challenge.yaml`.
- Los nombres de módulo solo pueden usar letras, números, punto, guion y guion bajo.
- Los id de reto son únicos dentro del pack.

## `pack.yaml`

```yaml
schema_version: 1
id: python-core
name: Python
language: python
image: devforge/python-core:1
build: docker/Dockerfile  # opcional: Dockerfile para construir la imagen
license:
  code: AGPL-3.0-or-later
  content: CC-BY-SA-4.0
status: activo            # activo | en-revision | obsoleto
last_reviewed: 2026-11-04
requires: []              # packs necesarios
conflicts: []             # packs incompatibles
modules:
  - tests-y-depuracion
```

| Campo | Obligatorio | Descripción |
|---|---|---|
| `schema_version` | Sí | Versión del formato. Hoy solo se acepta `1`; otra versión se rechaza con un mensaje claro (RNF-10) |
| `id` | Sí | Identificador único del pack |
| `name` | Sí | Nombre legible |
| `language` | Sí | Lenguaje del pack |
| `image` | Sí | Imagen de contenedor donde se ejecutan los tests |
| `license.code` | Sí | Licencia del código del pack (RNF-13) |
| `license.content` | Sí | Licencia del contenido del pack (RNF-13) |
| `status` | Sí | `activo`, `en-revision` u `obsoleto` (RNF-12) |
| `last_reviewed` | Sí | Fecha de la última revisión, `AAAA-MM-DD` (RNF-12) |
| `modules` | Sí | Lista de carpetas de módulo |
| `build` | No | Ruta, relativa a la raíz del pack, de un Dockerfile con el que construir `image` (ver «Imagen y ejecución») |
| `allow_local` | No | `true` o `false` (por defecto `false`). Si es `true`, `devforge check --local` puede ejecutar los tests en el entorno del usuario, sin contenedor (RF-05). Cualquier otro valor se rechaza. Ver «Ejecución local» |
| `requires`, `conflicts` | No | Listas de ids de otros packs |

## `challenge.yaml`

```yaml
schema_version: 1
id: python-01-ventas
title: Informe de ventas
track: python
module: tests-y-depuracion
level: [junior]
run: python -m pytest -v tests --junitxml="$DEVFORGE_JUNIT"
skills: [lectura-de-tracebacks]
prerequisites: []
estimated_minutes: 45
hints_file: HINTS.md
solution_file: SOLUTION.md
notes_template: NOTAS.plantilla.md
tests: [tests, conftest.py]
```

| Campo | Obligatorio | Descripción |
|---|---|---|
| `schema_version` | Sí | Igual que en `pack.yaml` |
| `id` | Sí | Identificador único del reto |
| `title` | Sí | Título que muestra `devforge list` |
| `track` | Sí | Ruta a la que pertenece; `devforge list` agrupa por track |
| `module` | Sí | Debe coincidir con la carpeta del módulo que lo contiene |
| `level` | Sí | Nivel o niveles recomendados: un texto o una lista de textos |
| `run` | Sí | Comando de tests que se ejecuta dentro del contenedor; debe escribir un informe JUnit XML en `$DEVFORGE_JUNIT` (ver «Contrato de resultados») |
| `skills` | Sí | Habilidades que entrena y marca al superarse |
| `prerequisites` | No | Habilidades que se recomienda dominar antes |
| `estimated_minutes` | No | Duración orientativa, entero mayor que cero |
| `hints_file`, `solution_file` | No | Archivos de pistas y solución, relativos a la carpeta del reto |
| `notes_template` | No | Plantilla de notas, relativa a la carpeta del reto |
| `tests` | No | Lista de archivos o carpetas **protegidos**, relativos a la carpeta del reto, que deben existir. Al comprobar, el motor los toma del pack original y no de la copia del usuario, para que editar los tests no valga como solución |

Los campos desconocidos se ignoran, de modo que un pack puede añadir los suyos.

### Pistas (`hints_file`)

Un archivo Markdown (no depende del lenguaje) donde **cada nivel es una sección que empieza con un
encabezado de nivel 2** (`## …`), en orden: la primera sección es el nivel 1, la segunda el nivel 2, etc.
Lo que haya antes del primer `## ` (un comentario de licencia, por ejemplo) se ignora, y un `## ` dentro de un
bloque de código no abre nivel. `devforge hint <n>` muestra el nivel n solo si ya se abrió el n−1 (por reto), y
registra cada apertura. El intento guarda como `pistas_usadas` el nivel más alto abierto antes de comprobar.

### Solución (`solution_file`) y notas (`notes_template`)

- `devforge solution` muestra `solution_file` solo si el reto está superado o tras una confirmación
  explícita (pregunta sí/no con «no» por omisión, o `--confirmar`); registra cada visualización.
- `devforge start` crea `NOTAS.md` en la copia de trabajo con el contenido de `notes_template` (la plantilla en
  sí no se copia). Si el reto ya trae un `NOTAS.md`, no se pisa.
- `skills` se marcan como dominadas (origen = id del reto) al superar `devforge check`; `devforge start` avisa,
  sin bloquear, de los `prerequisites` que aún no están dominados.

### Reglas de ruta

`build`, `hints_file`, `solution_file`, `notes_template` y cada elemento de `tests` son rutas relativas y
deben quedarse dentro de su carpeta (la del pack para `build`, la del reto para los demás). Se rechazan, con
un error que nombra archivo y campo:

- rutas absolutas;
- cualquier componente `..`;
- rutas que, al resolver enlaces simbólicos, salen de la carpeta;
- en `build` y `tests`, archivos o carpetas que no existen (`hints_file`, `solution_file` y `notes_template`
  solo se comprueban en cuanto a seguridad de ruta).

## Imagen y ejecución

- `image` es la etiqueta de la imagen donde se ejecutan los tests. Si el pack declara `build`, esa imagen se
  construye una sola vez desde ese Dockerfile.
- La construcción necesita conexión (descarga la imagen base y paquetes) y la hace `devforge check` la
  primera vez, si la imagen no existe. `devforge pack add` **nunca** construye ni ejecuta nada (RNF-04).
- Los tests de usuario se ejecutan después en un contenedor sin red (RNF-03): `--network none`, solo dos
  montajes (la copia de trabajo y la carpeta del informe), usuario no root, `--cap-drop ALL`,
  `no-new-privileges`, sistema de archivos de solo lectura (con `/tmp` en memoria) y límites de procesos,
  memoria (512 MB) y CPU (1), tamaño máximo de archivo (64 MiB), 256 descriptores de archivo, `/tmp` de 64 MB y
  `--pull never` (nunca descarga imágenes al ejecutar). El tiempo máximo es 60 s (`DEVFORGE_CHECK_TIMEOUT`
  lo cambia para pruebas).
- El límite de 64 MiB (`fsize`) es **por archivo**. El espacio total que el contenedor escribe en la carpeta de
  ejecución del host (`work` y `out`) solo lo limita el tiempo máximo; la carpeta se borra al terminar.
- Las carpetas de módulo y de reto no pueden ser enlaces simbólicos que salgan de la carpeta del pack.

## Ejecución local

Con `allow_local: true`, `devforge check --local` ejecuta el comando `run` del reto con `/bin/sh -c` en el
equipo del usuario, sin Docker (RF-05). **No hay aislamiento** (RNF-03): el código se ejecuta con los permisos
y la red del usuario, y el motor lo avisa por stderr en cada ejecución. El tiempo máximo (60 s) y Ctrl-C
detienen el grupo de procesos del comando; los procesos que se desliguen en su propia sesión pueden seguir
vivos, una razón más para preferir Docker. `--local` se rechaza si el motor corre como root. Un pack sin
`allow_local`, o con `false`, rechaza `--local`: no se ejecuta nada ni se guarda ningún intento. El pack debe
documentar en su propia documentación (por ejemplo un `LOCAL.md`) qué necesita el usuario instalado.
- `image` debe ser una referencia de imagen de Docker válida (no puede empezar por `-`), y los `id` del pack
  y de los retos solo pueden usar letras, números, punto, guion y guion bajo: se usan como nombre de carpeta.
- Las entradas de `tests` deben ser archivos o carpetas concretos del reto: no pueden ser `.` ni coincidir con
  (o contener) `solution_file` o `hints_file`.

### Contrato de resultados

El motor ejecuta `run` con `/bin/sh -c` dentro del contenedor, con directorio de trabajo `/devforge/work`
(la copia del usuario más los archivos protegidos) y la variable de entorno
`DEVFORGE_JUNIT=/devforge/out/report.xml`. El comando debe escribir ahí un informe **JUnit XML**.

- Se cuentan primero los elementos `<testcase>` de cada suite: fallido si tiene `<failure>` o `<error>`,
  omitido si tiene `<skipped>`, aprobado en otro caso.
- Solo si una suite no tiene ningún `<testcase>` se usan sus atributos: aprobados = tests − failures −
  errors − skipped (nunca menos de 0); fallidos = failures + errors.
- El informe no es válido (el intento cuenta como fallido) si un recuento no es finito (`inf`, `nan`), si hay
  más de 100 000 tests, si no es XML bien formado (se rechaza `<!DOCTYPE`) o si pesa más de 5 MB.
- si no hay informe, o no contiene ningún test, el intento cuenta como fallido.

### Modelo de confianza y limitaciones

- **Los resultados son autodeclarados.** El informe lo escribe el propio código que corre dentro del
  contenedor (el del usuario y el de los tests), así que no es a prueba de manipulación: una copia de trabajo
  puede falsificar un «aprobado». La evidencia sirve para el autoestudio, no como certificación.
- **La etiqueta `image` se acepta tal como el pack la declara.** Un pack podría reutilizar la etiqueta de otro
  pack o de una imagen ya existente en tu Docker. Instala solo packs en los que confíes.
- **`docker build` ejecuta el Dockerfile del pack con red.** Se hace una sola vez, en el primer
  `devforge check`, si la imagen no existe, y sin el límite de 60 s. `devforge pack add` nunca construye nada.
  Revisa el Dockerfile de un pack antes de instalarlo.

## Copia de trabajo y `.devforge.yaml`

`devforge start <reto>` copia la carpeta del reto a `./<id-del-reto>`, sin `challenge.yaml`, la solución, las
pistas ni la plantilla de notas (esta se escribe como `NOTAS.md`), y sin seguir enlaces simbólicos. Si el destino existe, no cambia nada. La
copia se hace en una carpeta temporal que se renombra al final, y la carpeta original no se modifica.

La copia lleva un marcador `.devforge.yaml`, que `devforge check` busca en la carpeta actual o en sus
superiores:

```yaml
schema_version: 1
pack: python-core
challenge: python-01-ventas
```

Una `schema_version` desconocida o un marcador ilegible se rechazan con un mensaje claro (RNF-10).

## Validación y errores

`devforge pack add <ruta>` valida `pack.yaml` y todos los `challenge.yaml`, y reúne **todos** los errores
de una vez. Cada error nombra el archivo y el campo, y dice qué hacer, por ejemplo:

```
«pack.yaml»: falta el campo obligatorio «language». Añádelo al archivo.
```

Si hay errores, el pack no se registra.

## Instalación local

```
devforge pack add ./mi-pack
devforge list
```

`pack add` **no copia** el pack: registra su ruta absoluta en `packs.yaml`, dentro de la carpeta de datos de
DevForge. Si mueves o borras la carpeta, `devforge list` avisa y omite ese pack; vuelve a añadirlo con la
nueva ruta. Añadir un pack con un `id` ya instalado actualiza su ruta.

La carpeta de datos es, por orden: la variable de entorno `DEVFORGE_HOME`, o `$XDG_DATA_HOME/devforge`, o
`~/.local/share/devforge`. Los tests usan `DEVFORGE_HOME` para no tocar los datos reales.
