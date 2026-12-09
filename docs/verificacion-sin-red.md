# Verificar que DevForge funciona sin red (RF-13, RNF-03, RNF-05)

Procedimiento manual para comprobar que, una vez construida la imagen, `devforge start` y
`devforge check` no necesitan internet. Pensado para Mario; sirve a cualquiera que quiera verlo con sus ojos.

## Qué ya prueban los tests automáticos

No hace falta repetirlo a mano; estos tests lo cubren (necesitan Docker):

- `tests/test_check_docker.py::test_rnf03_no_network` — el contenedor se ejecuta con `--network none` y el
  reto de sondeo no consigue salir a la red.
- `tests/test_runner.py::test_rnf03_run_argv_never_pulls_and_limits_disk_and_files` — el `docker run` lleva
  `--pull never`.
- `tests/test_check_docker.py::test_rf13_offline_never_pulls_or_builds_when_image_exists` y
  `tests/test_runner.py::test_rf13_existing_image_is_never_built_or_pulled` — con la imagen ya construida no
  se ejecuta ni `docker pull` ni `docker build`.
- `tests/test_e2e_ventas.py::test_rf04_rf06_rf14_e2e_ventas_from_pack_add_to_superado` — el flujo completo del
  reto `python-01-ventas`.

Lo que sigue es la prueba real, con la red apagada de verdad.

## Pasos

1. **Con conexión**, instala y construye la imagen una sola vez:

   ```sh
   uv sync
   uv run devforge pack add packs/python-core
   mkdir -p /tmp/prueba-sin-red && cd /tmp/prueba-sin-red
   uv run --project <ruta-a-devforge> devforge start python-01-ventas
   cd python-01-ventas
   uv run --project <ruta-a-devforge> devforge check
   ```

   La primera vez verás «La imagen «devforge/python-core:1» no existe todavía: se construye una sola vez y
   necesita conexión a internet». Termina con `Resultado: 0 aprobados, 5 fallidos`.

2. Comprueba que la imagen existe:

   ```sh
   docker image ls devforge/python-core
   ```

3. **Apaga la red**: desactiva el Wi-Fi o desconecta el cable. Comprueba que no hay conexión
   (`ping -c 1 1.1.1.1` debe fallar). Docker Desktop o el servicio de Docker siguen en marcha.

4. Sin red, crea otra copia del reto y compruébala:

   ```sh
   cd /tmp/prueba-sin-red
   rm -rf python-01-ventas
   uv run --project <ruta-a-devforge> devforge start python-01-ventas
   cd python-01-ventas
   uv run --project <ruta-a-devforge> devforge check
   ```

   (`uv run` no necesita red si las dependencias ya están sincronizadas; si lo prefieres, activa el entorno
   con `source <ruta-a-devforge>/.venv/bin/activate` y usa `devforge` directamente.)

## Resultado esperado

- `start`: «Reto «python-01-ventas» listo en: …».
- `check`: «Comprobando «python-01-ventas» en un contenedor aislado (sin red)…», la salida completa de
  pytest con 5 tests fallidos y «Resultado: 0 aprobados, 5 fallidos, en N s.». Código de salida 1.
- **No** debe aparecer «se construye una sola vez», ni ningún error de red o de descarga.
- `devforge progress` muestra el intento guardado.

## Si falla

- «Falta la imagen…» o aparece el aviso de construcción: la imagen no se construyó en el paso 1; vuelve a
  conectarte y repite el paso 1.
- «Docker está instalado pero no responde»: arranca Docker y repite.
- Al terminar, vuelve a encender la red.
