"""Checks an installed wheel: run it with the Python of the environment where the wheel was installed.

It starts Beacon and Beacon Hub with temporary data and checks the pages they serve. It needs no models.
"""

import os
import re
import socket
import subprocess
import sys
import sysconfig
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path


def command(name: str) -> str:
    return str(Path(sysconfig.get_path("scripts")) / (name + (".exe" if sys.platform == "win32" else "")))


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def get(url: str) -> str:
    with urllib.request.urlopen(url, timeout=10) as response:
        return response.read().decode("utf-8", errors="replace")


def check_server(name: str, args: list, pages: dict, env: dict, cwd: Path):
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    log_path = cwd / f"{name}.log"
    with open(log_path, "w", encoding="utf-8") as log:
        process = subprocess.Popen([command(name), *args, "--port", str(port)], env=env, cwd=cwd, stdout=log, stderr=log)
        try:
            deadline = time.time() + 120
            while True:
                try:
                    home = get(base + "/")
                    break
                except (urllib.error.URLError, ConnectionError, TimeoutError):
                    if process.poll() is not None or time.time() > deadline:
                        raise SystemExit(f"{name} did not start:\n{log_path.read_text(encoding='utf-8', errors='replace')}")
                    time.sleep(1)
            for page, text in pages.items():
                assert text in get(base + page), f"{name}: {page} does not contain {text!r}"
            if name == "beacon":
                script = re.search(r'src="(/assets/[^"]+\.js)"', home)
                assert script and len(get(base + script.group(1))) > 1000, "the web interface script is missing"
            print(f"OK {name}: {', '.join(pages)}")
        finally:
            process.terminate()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def main():
    from core import paths
    from core.engine.chunker import chunk_source

    package = Path(paths.__file__).resolve()
    assert paths.PACKAGED and "site-packages" in package.parts, f"not an installed wheel: {package}"
    assert [c.name for c in chunk_source("demo.py", "def hello():\n    return 1\n")] == ["hello"]
    print(f"OK package: {package.parent}")

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        work, home = Path(folder), Path(folder) / "home"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("BEACON_", "DEUDA_TECNICA_", "PYTHONPATH"))}
        env.update(BEACON_HOME=str(home), PYTHONUTF8="1")

        version = subprocess.run([command("beacon"), "--version"], env=env, cwd=work, capture_output=True, text=True, check=True)
        print("OK", version.stdout.strip())
        subprocess.run([command("beacon"), "projects"], env=env, cwd=work, check=True, stdout=subprocess.DEVNULL)
        assert (home / "config" / "config.yaml").is_file(), "the first run did not create the configuration"

        check_server("beacon", ["serve"], {"/": '<div id="root">', "/healthz": ""}, env, work)
        check_server("beacon-hub", [], {"/": "Beacon", "/portal.html": "Beacon"}, env, work)
        assert (home / "hub-data" / "hub.sqlite3").is_file(), "the Hub did not use the data folder"

    root = Path(sysconfig.get_path("purelib"))
    misplaced = [p for base in (root, root.parent, root.parent.parent) for p in (base / "config", base / "data") if p.exists()]
    assert not misplaced, f"data inside the environment: {misplaced}"
    print("OK data stays outside the Python environment")


if __name__ == "__main__":
    main()
