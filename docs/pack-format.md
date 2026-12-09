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
image: python:3.13-slim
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
| `requires`, `conflicts` | No | Listas de ids de otros packs |

## `challenge.yaml`

```yaml
schema_version: 1
id: python-01-ventas
title: Informe de ventas
track: python
module: tests-y-depuracion
level: [junior]
run: pytest -q
skills: [lectura-de-tracebacks]
prerequisites: []
estimated_minutes: 45
hints_file: HINTS.md
solution_file: SOLUTION.md
```

| Campo | Obligatorio | Descripción |
|---|---|---|
| `schema_version` | Sí | Igual que en `pack.yaml` |
| `id` | Sí | Identificador único del reto |
| `title` | Sí | Título que muestra `devforge list` |
| `track` | Sí | Ruta a la que pertenece; `devforge list` agrupa por track |
| `module` | Sí | Debe coincidir con la carpeta del módulo que lo contiene |
| `level` | Sí | Nivel o niveles recomendados: un texto o una lista de textos |
| `run` | Sí | Comando de tests que se ejecuta dentro del contenedor |
| `skills` | Sí | Habilidades que entrena y marca al superarse |
| `prerequisites` | No | Habilidades que se recomienda dominar antes |
| `estimated_minutes` | No | Duración orientativa, entero mayor que cero |
| `hints_file`, `solution_file` | No | Archivos de pistas y solución, relativos a la carpeta del reto |

Los campos desconocidos se ignoran, de modo que un pack puede añadir los suyos.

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
