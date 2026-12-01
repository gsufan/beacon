"""Where Beacon keeps its data and finds the files it ships with.

From the sources (repository or Docker), both are the project root. The wheel carries its files in `core/_assets`,
which only exists there (see setup.py), and keeps the data in the user's folder, outside the Python environment:
BEACON_HOME, or ~/.beacon.
"""

import os
import shutil
from pathlib import Path

_PACKAGE_ASSETS = Path(__file__).resolve().parent / "_assets"
SOURCE_ROOT = Path(__file__).resolve().parents[2]


def resolve(package_assets: Path = _PACKAGE_ASSETS, source_root: Path = SOURCE_ROOT) -> tuple[bool, Path, Path]:
    """(installed from the wheel, data folder, shipped files folder)."""
    if not package_assets.is_dir():
        return False, source_root, source_root
    configured = os.environ.get("BEACON_HOME")
    home = Path(configured).expanduser().resolve() if configured else Path.home() / ".beacon"
    return True, home, package_assets


PACKAGED, HOME, ASSETS = resolve()

DEFAULT_CONFIG = HOME / "config" / "config.yaml"
DEFAULT_CREDENTIALS = HOME / "config" / "credentials.yaml"
DATA = HOME / "data"
FRONTEND_DIST = ASSETS / "frontend" / "dist"
SITE = ASSETS / "site"


def create_default_config(config_path: Path) -> bool:
    """First run of the wheel: creates the default configuration. A custom or existing one is never touched."""
    if not PACKAGED or config_path != DEFAULT_CONFIG or config_path.exists():
        return False
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    config_path.parent.mkdir(exist_ok=True)
    shutil.copyfile(ASSETS / "config" / "config.example.yaml", config_path)
    return True
