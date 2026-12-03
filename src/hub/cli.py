"""`beacon-hub`: starts the Hub service, or creates an operator account of the provider (`beacon-hub operador`)."""

import argparse
import getpass
import os
import sys
from pathlib import Path

from core import paths


def _data_default() -> str:
    return os.environ.get("BEACON_HUB_DATA", str(paths.HOME / "hub-data") if paths.PACKAGED else "hub-data")


def operator(argv: list[str]) -> None:
    parser = argparse.ArgumentParser(prog="beacon-hub operador", description="Crea o actualiza una cuenta de operador del proveedor.")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--data", default=_data_default(), help="carpeta de datos del Hub")
    args = parser.parse_args(argv)
    password = os.environ.get("BEACON_OPERATOR_PASSWORD") or getpass.getpass("Contraseña (mínimo 8 caracteres): ")
    from hub.app import Hub
    try:
        Hub(Path(args.data)).create_operator(args.email, args.name, password)
    except ValueError as e:
        sys.exit(str(e))
    print(f"Operador {args.email} listo. Panel: /operador.html en el Hub.")


def main():
    if sys.argv[1:2] == ["operador"]:
        return operator(sys.argv[2:])
    parser = argparse.ArgumentParser(description="Beacon Hub: cuentas, roles, licencias, auditoría y GitHub.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8100)
    parser.add_argument("--data", default=_data_default(), help="carpeta de datos del Hub")
    args = parser.parse_args()
    os.environ["BEACON_HUB_DATA"] = args.data

    import uvicorn
    uvicorn.run("hub.app:default_app", factory=True, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
