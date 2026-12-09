<!-- Reto python-01-ventas · Contenido bajo licencia CC BY-SA 4.0. -->
## Pista 1

Fíjate en el resumen final de pytest: hay tests que **fallan** y otros que dan **error**.
Un error ocurre antes de que el test llegue a ejecutar su código. ¿Qué tienen en común
los tests con error? Lee el traceback de uno de ellos desde la última línea hacia arriba.

## Pista 2

Los tests con error comparten algo que prepara los datos. La última línea del traceback
nombra una clave que no existe: mira cómo se está leyendo el archivo `datos/ventas.csv`
y qué carácter separa sus columnas. Cuando eso funcione, los demás tests te dirán qué
más está mal: compara cada valor «esperado» con el «obtenido» que muestra pytest.

## Pista 3

Hay cuatro problemas en `ventas.py`:

1. Al leer el CSV, el separador de columnas no es el que la librería espera por defecto.
2. Al calcular el total de un vendedor se suma solo una parte de cada venta; falta
   multiplicar por otro dato de la fila.
3. En la comisión se está cortando el decimal en lugar de redondearlo.
4. En el ranking de productos se devuelve un elemento menos de los pedidos: revisa el
   límite de la selección (`[:n]` contra `[:n - 1]`).
