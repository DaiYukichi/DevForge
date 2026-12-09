# Comprobar que DevForge funciona sin conexión

DevForge está pensado para funcionar sin internet: después de la primera comprobación, que prepara el
entorno de ejecución, no necesita conexión para empezar retos ni para comprobarlos. Esta guía permite
verificarlo con la red apagada.

Se parte de una instalación completa (ver las guías de [Linux](instalacion/linux.md),
[macOS](instalacion/macos.md) o [Windows](instalacion/windows-wsl2.md)) y del pack de Python añadido.

## Pasos

1. **Con conexión**, se prepara el entorno con una primera comprobación:

   ```sh
   mkdir -p ~/prueba-sin-red && cd ~/prueba-sin-red
   devforge start python-01-ventas
   cd python-01-ventas
   devforge check
   ```

   La primera vez aparece «La imagen «devforge/python-core:1» no existe todavía: se construye una sola vez y
   necesita conexión a internet». Al final se lee `Resultado: 0 aprobados, 5 fallidos`: es lo esperado,
   porque el código del reto todavía tiene los errores.

2. Se comprueba que el entorno quedó guardado:

   ```sh
   docker image ls devforge/python-core
   ```

3. **Se apaga la red**: se desactiva el Wi-Fi o se desconecta el cable. `ping -c 1 1.1.1.1` debe fallar.
   Docker tiene que seguir en marcha.

4. Sin conexión, se crea una copia nueva del reto y se comprueba:

   ```sh
   cd ~/prueba-sin-red
   rm -rf python-01-ventas
   devforge start python-01-ventas
   cd python-01-ventas
   devforge check
   ```

## Resultado esperado

- `start` muestra «Reto «python-01-ventas» listo en: …».
- `check` muestra «Comprobando «python-01-ventas» en un contenedor aislado (sin red)…», la salida de los
  tests y «Resultado: 0 aprobados, 5 fallidos, en N s.».
- **No** aparece el aviso «se construye una sola vez» ni ningún error de red o de descarga.
- `devforge progress` muestra el intento guardado.

## Si algo falla

- **Aparece el aviso de construcción o «Falta la imagen…».** El entorno no llegó a prepararse en el paso 1:
  se vuelve a conectar la red y se repite el paso 1.
- **«Docker está instalado pero no responde».** Se arranca Docker y se repite.

Al terminar, se vuelve a encender la red. La carpeta `~/prueba-sin-red` se puede borrar.
