# DevForge: especificación de requisitos de software (SRS)

8 de diciembre de 2026 · Mario

## 1. Introducción

Este documento define qué debe hacer DevForge y qué entra en el MVP. Sirve de guía para construirlo y de acuerdo entre quien lo desarrolla y quienes contribuyan después. Sigue la estructura de IEEE 29148, simplificada.

**Producto.** DevForge es una plataforma opensource que ayuda a desarrolladores de cualquier nivel a aprender o actualizar un lenguaje y un stack, con ejercicios de lectura, depuración y revisión de código, y proyectos publicables en un portafolio.

**Alcance del MVP.** Una herramienta de línea de comandos que funciona sin conexión, un formato de pack para describir contenido, el track de Python con un módulo de depuración y un registro local de evidencia del trabajo del usuario.

**Fuera del MVP.** Web, servidor de evaluación, credenciales, defensa en vivo, gamificación, repetición espaciada, diagnóstico de nivel, composición libre de stacks y otros tracks. Quedan especificados en la sección 4 como requisitos futuros.

**Prioridades.** Se usa MoSCoW: Debe (sin esto no hay MVP), Debería (muy deseable), Podría (si sobra tiempo).

| Término | Definición |
|---|---|
| Pack | Paquete de contenido de un stack: módulos, retos, tests, rúbricas y metadatos |
| Track | Ruta completa de un stack, formada por uno o más packs |
| Módulo | Unidad temática de un track, con retos y un proyecto de portafolio |
| Reto | Ejercicio con repo de partida, tests y criterios de éxito |
| Habilidad | Capacidad concreta y comprobable, usada como prerrequisito |
| Evidencia | Registro de los intentos del usuario: fecha, resultado, duración y estado del código |
| Nivel | Punto de partida del usuario: principiante, junior, intermedio desactualizado, senior oxidado o cambio de stack |

**Referencias.** Documento de diseño de DevForge, repositorio DaiYukichi/DevForge, reto de ejemplo `challenges/python/01-ventas`.

## 2. Descripción general

**Perspectiva.** Producto nuevo e independiente. Empieza como herramienta local de línea de comandos y evoluciona a un servicio con web, servidor de evaluación y comunidad. El motor no conoce ningún lenguaje: todo lo específico de un stack vive en packs de datos.

**Usuarios.**

| Usuario | Qué necesita | Cuándo se atiende |
|---|---|---|
| Principiante | Fundamentos, terminal, Git y lógica, con retos guiados | Fase 1 |
| Junior | Proyectos completos, tests y despliegue | MVP |
| Intermedio desactualizado | Módulos «qué cambió» en herramientas y buenas prácticas | Fase 1 |
| Senior oxidado | Arquitectura, rendimiento y revisión de código de IA; saltarse lo básico | Fase 1 |
| Cambio de stack | Equivalencias con su stack actual y modismos del nuevo | Fase 2 |
| Autor de packs | Un formato claro y una forma de validar su contenido | MVP (formato), Fase 4 (comunidad) |
| Mantenedor | Marcar contenido obsoleto y revisar contribuciones | Fase 2 |

**Entorno del MVP.** Linux, macOS y Windows con WSL2; Python 3.11 o superior; Docker instalado; sin conexión una vez descargadas las imágenes.

**Restricciones.**

- El código se licencia AGPL-3.0-or-later y el contenido CC BY-SA 4.0; las contribuciones usan DCO.
- El MVP no puede depender de ningún servicio en línea.
- El código del usuario y de los packs es no confiable y solo se ejecuta dentro de contenedores.

**Supuestos y dependencias.**

- El usuario sabe usar una terminal y Git, o el pack lo declara como prerrequisito.
- Docker está disponible; la alternativa sin Docker es un requisito futuro.
- Los packs usan pytest u otro ejecutor de tests que devuelva un código de salida distinto de cero cuando falla.

## 3. Requisitos funcionales del MVP

Cada requisito tiene un criterio de aceptación que se puede comprobar con una prueba o una demostración.

| ID | Requisito | Prioridad | Criterio de aceptación |
|---|---|---|---|
| RF-01 | `devforge list` muestra los tracks, módulos y retos instalados, con título, nivel y tiempo estimado | Debe | Con el pack de Python instalado aparece el reto python-01-ventas con sus tres datos |
| RF-02 | `devforge pack add <ruta>` carga un pack desde una carpeta local y valida su manifiesto | Debe | Un manifiesto sin un campo obligatorio produce un error que nombra el campo y el archivo |
| RF-03 | `devforge start <reto>` crea una copia de trabajo del reto sin modificar el original | Debe | Tras ejecutarlo existe la copia, el original queda idéntico y se imprimen las instrucciones |
| RF-04 | `devforge check` ejecuta el comando de tests del reto dentro del contenedor del pack y muestra la salida completa de los tests | Debe | En 01-ventas sin arreglar muestra 1 fallo y 4 errores; con la solución aplicada muestra 5 aprobados |
| RF-05 | `devforge check --local` ejecuta los tests en el entorno del usuario cuando el pack lo permite, con un aviso de que no hay aislamiento | Debería | Funciona sin Docker y el aviso aparece siempre |
| RF-06 | Cada comprobación guarda un registro de evidencia local (fecha, duración, aprobados, fallidos, hash del código, pistas usadas) | Debe | Después de tres check hay tres registros consultables |
| RF-07 | `devforge progress` muestra por reto y módulo los intentos, el tiempo acumulado y el estado | Debe | El estado pasa de «sin empezar» a «en curso» y a «superado» según los registros |
| RF-08 | `devforge hint <n>` revela el nivel n de pistas del reto y lo registra en la evidencia | Debe | La pista 2 solo se muestra si se pidió la 1, y queda registrada |
| RF-09 | El pack declara habilidades como prerrequisito y start avisa, sin bloquear, si no están marcadas como dominadas | Debería | Con una habilidad sin dominar aparece el aviso y el reto se puede iniciar igualmente |
| RF-10 | `devforge skill mark <habilidad>` marca una habilidad como dominada; superar un reto marca las suyas | Debería | La habilidad aparece como dominada en progress |
| RF-11 | `devforge solution` muestra la solución solo si el reto está superado o tras una confirmación explícita, que se registra | Debería | Sin confirmación no se muestra nada; con confirmación queda un registro |
| RF-12 | start crea un NOTAS.md desde la plantilla del reto | Podría | El archivo existe en la copia de trabajo con los campos de la plantilla |
| RF-13 | Todas las operaciones del MVP funcionan sin red una vez descargadas las imágenes | Debe | Con la red desactivada, RF-01 a RF-08 funcionan |
| RF-14 | El reto python-01-ventas viene incluido y funciona de principio a fin | Debe | Un usuario nuevo lo inicia, lo comprueba y lo supera usando solo la CLI |
| RF-15 | Cada comprobación registra si el usuario declaró modo práctica o modo evaluación | Podría | El modo aparece en el registro de evidencia |

## 4. Requisitos posteriores al MVP

Se listan para no perder las decisiones tomadas. Se detallarán con criterios de aceptación cuando cada fase empiece.

| ID | Requisito | Fase |
|---|---|---|
| RF-20 | Diagnóstico de nivel con retos prácticos de depuración, no con preguntas teóricas | 1 |
| RF-21 | El usuario elige su nivel y la app lo sugiere a partir del diagnóstico | 1 |
| RF-22 | Rutas por nivel: se comprimen o se omiten módulos según el nivel | 1 |
| RF-23 | Módulos 0, 1 y 3 del track de Python (entorno y Git, Python moderno, APIs con FastAPI) | 1 |
| RF-24 | Repetición espaciada: cada habilidad dominada se reprograma para repaso con intervalos crecientes si se acierta y cortos si se falla, con mini retos y no solo preguntas | 1 |
| RF-25 | Gamificación básica y opcional: puntos por reto, rachas desactivables y niveles de dominio | 1 |
| RF-30 | Servidor de evaluación con tests ocultos y variación de datos por semilla | 2 |
| RF-31 | Segundo track de otro ecosistema (TypeScript) para comprobar que el motor es agnóstico | 2 |
| RF-32 | Tarea periódica que ejecuta los tests de cada pack contra las versiones actuales de sus herramientas y lo marca como obsoleto si fallan | 2 |
| RF-33 | Estados de pack (activo, en revisión, obsoleto) visibles para el usuario, con reporte comunitario | 2 |
| RF-34 | Selección de stack con compatibilidad visible: las piezas incompatibles se oscurecen y muestran el motivo | 2 |
| RF-40 | Defensa en vivo: preguntas sobre el código propio y un bug nuevo inyectado | 3 |
| RF-41 | Credenciales verificables (Open Badges 3.0 o W3C Verifiable Credentials) que enlazan al repo y a la rúbrica | 3 |
| RF-42 | Panel web de progreso y verificación pública de credenciales | 3 |
| RF-43 | Catálogo de packs con criterios de revisión de contribuciones | 3 |
| RF-50 | Composición libre de packs en una ruta, solo con combinaciones declaradas compatibles | 4 |
| RF-51 | Dominios de operaciones (Kubernetes, infraestructura como código, observabilidad) y de datos y MLOps | 4 |
| RF-52 | Entorno de ejecución alternativo sin Docker para principiantes | 4 |

**Nota sobre la repetición espaciada (RF-24).** Es el requisito que mantiene vivas las habilidades. Para que funcione, el MVP ya guarda la evidencia con fecha (RF-06), porque sin ese historial no se puede calcular cuándo repasar.

## 5. Requisitos no funcionales

Las cifras son objetivos propuestos y deben validarse con el primer prototipo.

| ID | Categoría | Requisito |
|---|---|---|
| RNF-01 | Rendimiento | `devforge list` responde en menos de 1 segundo con 50 packs instalados |
| RNF-02 | Rendimiento | El motor añade menos de 5 segundos a un check, sin contar los tests, con la imagen ya descargada |
| RNF-03 | Seguridad | Todo código de usuarios y packs se ejecuta en contenedores sin red, sin acceso a la carpeta personal y con límites de CPU, memoria y tiempo (60 segundos por defecto) |
| RNF-04 | Seguridad | Cargar un pack no ejecuta código: solo se lee y valida el manifiesto |
| RNF-05 | Privacidad | Los datos del usuario se guardan solo en su equipo; el MVP no envía telemetría |
| RNF-06 | Fiabilidad | Una interrupción durante un check no corrompe el progreso; los registros se escriben en transacciones |
| RNF-07 | Portabilidad | Funciona en Linux, macOS y Windows con WSL2, con instrucciones de instalación verificadas en cada uno |
| RNF-08 | Usabilidad | Los errores dicen qué falló y qué hacer; la salida no depende del color para ser entendida |
| RNF-09 | Internacionalización | Mensajes del motor en español, con el texto separado del código para traducirlo después |
| RNF-10 | Mantenibilidad | Los formatos de datos llevan schema_version y el motor rechaza versiones que no entiende con un mensaje claro |
| RNF-11 | Mantenibilidad | El motor tiene pruebas automáticas para cada requisito Debe |
| RNF-12 | Obsolescencia | Cada pack declara status y last_reviewed |
| RNF-13 | Licencias | Cada pack declara la licencia de su código y de su contenido; los archivos del motor llevan cabecera AGPL |
| RNF-14 | Accesibilidad | La web futura cumple WCAG 2.2 nivel AA |

## 6. Interfaces de datos

Es la interfaz más importante del MVP: de ella depende que el motor sea de verdad multi-stack. Los ejemplos son borradores y cambiarán al implementar.

**Manifiesto de pack (`pack.yaml`).** `image` es la etiqueta local de la imagen y `build` el Dockerfile del pack que la produce (ver preguntas abiertas, §9).

```yaml
schema_version: 1
id: python-core
name: Python
language: python
image: devforge/python-core:1   # etiqueta local de la imagen
build: docker/Dockerfile        # se construye una vez, con conexión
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

**Reto (`challenge.yaml`).** Ya existe una primera versión en python-01-ventas. Campos mínimos:

| Campo | Obligatorio | Uso |
|---|---|---|
| schema_version | Sí | Versión del formato (RNF-10) |
| id | Sí | Identificador único del reto |
| title | Sí | Título que muestra `devforge list` (RF-01) |
| track, module | Sí | Ubicación en la ruta |
| level | Sí | Niveles para los que se recomienda |
| run | Sí | Comando de tests que se ejecuta dentro del contenedor |
| skills | Sí | Habilidades que entrena y marca al superarse |
| prerequisites | No | Habilidades que se recomienda dominar antes |
| estimated_minutes | No | Duración orientativa |
| hints_file, solution_file | No | Archivos de pistas y solución |

**Registro de evidencia (SQLite local, tabla `intentos`).**

| Campo | Tipo | Descripción |
|---|---|---|
| id | entero | Clave primaria |
| reto_id | texto | Reto comprobado |
| fecha_hora | texto ISO 8601 | Momento del intento |
| duracion_s | real | Duración de la comprobación |
| aprobados, fallidos | entero | Resultado de los tests |
| hash_codigo | texto | Huella del estado del código |
| pistas_usadas | entero | Nivel máximo de pista abierto |
| modo | texto | practica o evaluacion |

## 7. Casos de uso

**CU-01 Practicar un reto (actor: usuario).**

1. El usuario ejecuta `devforge list` y elige un reto.
2. Ejecuta `devforge start <reto>`; el sistema crea la copia de trabajo y muestra las instrucciones.
3. El usuario modifica el código y ejecuta `devforge check`.
4. El sistema ejecuta los tests en el contenedor, muestra el resultado y guarda la evidencia.
5. Se repiten los pasos 3 y 4 hasta que todos los tests pasan.
6. El sistema marca el reto como superado y las habilidades como dominadas.

Flujos alternativos: si Docker no está disponible, el sistema lo indica y ofrece `--local` (RF-05). Si el usuario se atasca, usa CU-02. Si los tests superan el tiempo límite, el sistema los detiene y lo registra como fallo.

| Caso de uso | Actor | Resumen | Requisitos |
|---|---|---|---|
| CU-02 Pedir una pista | Usuario | Abre pistas por niveles; cada una queda registrada | RF-08 |
| CU-03 Revisar el progreso | Usuario | Consulta intentos, tiempos y habilidades dominadas | RF-07, RF-10 |
| CU-04 Ver la solución | Usuario | Accede a ella tras superar el reto o confirmar explícitamente | RF-11 |
| CU-05 Instalar un pack | Usuario o autor | Carga un pack local y se valida su manifiesto | RF-02 |
| CU-06 Marcar un pack obsoleto | Mantenedor | Cambia el estado tras un fallo de la tarea periódica o un reporte | RF-32, RF-33 (Fase 2) |
| CU-07 Contribuir un pack | Autor | Propone un pack por pull request y pasa la revisión | RF-43 (Fase 3) |

## 8. Verificación del MVP

| Requisitos | Método |
|---|---|
| RF-01, RF-02, RF-07, RF-10 | Pruebas automáticas sobre un pack de ejemplo |
| RF-03, RF-06, RF-08, RF-11 | Pruebas automáticas con base de datos temporal |
| RF-04, RF-05, RF-14 | Prueba de extremo a extremo con python-01-ventas: roto debe dar 1 fallo y 4 errores; con la solución, 5 aprobados |
| RF-13, RNF-03 | Prueba manual con la red desactivada y comprobación de que el contenedor no tiene red |
| RNF-01, RNF-02 | Medición con 50 packs de prueba |
| RNF-07 | Instalación completa siguiendo la documentación en Linux, macOS y Windows con WSL2 |

El MVP se da por terminado cuando:

- [ ] Todos los requisitos Debe de la sección 3 pasan su criterio de aceptación
- [ ] Existe una prueba automática para cada requisito Debe (RNF-11)
- [ ] El reto python-01-ventas se completa de principio a fin solo con la CLI
- [ ] Una persona ajena al proyecto lo instala y supera el reto en menos de 90 minutos sin ayuda del autor
- [ ] El motor funciona sin red y el código de usuario corre aislado
- [ ] El formato de pack está documentado y un segundo reto de otro módulo se añade sin cambiar el motor

## 9. Trazabilidad y preguntas abiertas

| Decisión | Requisitos que la reflejan |
|---|---|
| Motor genérico y packs por stack | RF-02, RF-31, RF-50, RNF-10 |
| MVP local, sin conexión y con Docker | RF-04, RF-13, RNF-03 |
| Credenciales diferidas, pero evidencia desde el MVP | RF-06, RF-41 |
| Defensa en vivo diferida | RF-40 |
| Obsolescencia marcada con ayuda de la comunidad | RF-32, RF-33, RNF-12 |
| Licencia AGPL, contenido CC BY-SA y DCO | RNF-13 |
| Todos los niveles, con diagnóstico práctico | RF-20, RF-21, RF-22 |
| Compatibilidad visible entre piezas del stack | RF-34 |

**Preguntas abiertas.**

- [ ] ¿En qué lenguaje se escribe el motor? Python es lo natural para el MVP, pero un binario único (Go o Rust) facilitaría la instalación
- [x] ¿Cómo se distribuyen las imágenes de contenedor para trabajar sin conexión? **Decidido (9 dic 2026):** cada pack trae un Dockerfile (`build` en `pack.yaml`) que parte de una imagen base pública e instala el ejecutor de tests (por ejemplo pytest). `devforge` construye la imagen una vez, con conexión, y la etiqueta con `image`; desde ahí todo funciona sin red. Así no dependemos de imágenes de terceros que traigan el ejecutor ni de publicar imágenes propias.
- [ ] ¿Cómo se decide que una habilidad está dominada: un solo reto superado o varios?
- [ ] ¿Qué intervalos de repaso usa la repetición espaciada y cómo se calibran?
- [ ] ¿Se abre el proyecto de verdad a la comunidad o se mantiene el control? Código visible con control cerrado no es open source y choca con RF-43
- [ ] ¿Se publican las soluciones en el repositorio o se mueven a un servidor cuando exista el servidor de evaluación?
- [ ] ¿Cuándo se traduce el motor al inglés para llegar a más comunidades?
