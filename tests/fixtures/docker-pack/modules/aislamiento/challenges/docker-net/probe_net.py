"""Pasa solo si logra abrir una conexión de red; en un contenedor sin red debe fallar."""
import os
import socket

try:
    socket.create_connection(("1.1.1.1", 53), timeout=3).close()
    reached = True
except OSError as exc:
    print("RED BLOQUEADA:", exc)
    reached = False

body = "" if reached else '<failure message="sin red"/>'
with open(os.environ["DEVFORGE_JUNIT"], "w") as f:
    f.write(f'<testsuite tests="1"><testcase name="red">{body}</testcase></testsuite>')
