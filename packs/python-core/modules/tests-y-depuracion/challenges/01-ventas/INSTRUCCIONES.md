<!-- Reto python-01-ventas · Contenido bajo licencia CC BY-SA 4.0. -->
# Reto: informe de ventas con errores

La papelería ficticia **Luna Verde** genera cada semana un informe con lo que vendió
cada persona y la comisión que le corresponde (10 %). El programa `ventas.py` lee
`datos/ventas.csv` y produce ese informe, pero **no funciona bien**.

## Tu objetivo

Haz que pasen los 5 tests de la carpeta `tests/` corrigiendo el código de `ventas.py`.

- **No modifiques** los tests ni los datos: son la referencia de lo correcto.
- Puedes ejecutar el programa a mano con `python ventas.py`.

## Cómo trabajar

1. Ejecuta `devforge check` y lee **toda** la salida, de arriba abajo.
2. Elige un solo problema, entiende por qué ocurre y corrígelo.
3. Vuelve a ejecutar `devforge check`. Repite hasta ver 5 tests aprobados.

Un mensaje de error de Python (un *traceback*) se lee de abajo hacia arriba:
la última línea dice qué pasó y las anteriores dicen dónde.

## Qué practicas

- Leer un traceback y los mensajes de pytest.
- Distinguir un test que **falla** de un test que da **error**.
- Corregir un fallo a la vez y comprobar el efecto.

Si te atascas, `devforge hint 1` te da una primera pista. Anota lo que aprendes en `NOTAS.md`.
