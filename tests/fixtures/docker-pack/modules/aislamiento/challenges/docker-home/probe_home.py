"""Pasa solo si ve un archivo del anfitrión cuya ruta está en host_path.txt; debe fallar."""
import os

with open("host_path.txt") as f:
    host_path = f.read().strip()
reached = os.path.exists(host_path)
print("ARCHIVO DEL ANFITRIÓN VISIBLE:", reached)

body = "" if reached else '<failure message="aislado"/>'
with open(os.environ["DEVFORGE_JUNIT"], "w") as f:
    f.write(f'<testsuite tests="1"><testcase name="home">{body}</testcase></testsuite>')
