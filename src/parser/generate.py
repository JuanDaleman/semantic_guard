"""Desde la raíz, con Java y el JAR oficial en el directorio actual, ejecutar

    python src/parser/generate.py antlr-4.13.2-complete.jar

Usar antlr4-python3-runtime==4.13.2 para importar el frontend generado.
"""

import argparse
import hashlib
from pathlib import Path
import subprocess

JAR_SHA256 = "eae2dfa119a64327444672aff63e9ec35a20180dc5b8090b7a6ab85125df4d76"


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("jar", type=Path, help="antlr-4.13.2-complete.jar oficial")
    jar = args.parse_args().jar.resolve()
    if hashlib.sha256(jar.read_bytes()).hexdigest() != JAR_SHA256:
        args.error("Se requiere el JAR oficial de ANTLR 4.13.2")
    subprocess.run(
        ["java", "-jar", str(jar), "-Dlanguage=Python3", "-visitor", "-no-listener",
         "-o", "generated", "MiniJava.g4"],
        cwd=Path(__file__).resolve().parent, check=True,
    )
