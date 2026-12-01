"""Adds the files Beacon needs at runtime to the wheel (the rest of the package is defined in pyproject.toml).

They are copied to the build folder only, never to src/: their presence is how an installed wheel is recognized
(see src/core/paths.py). Editable installs (`pip install -e .`) do not include them.
"""

import shutil
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py

ROOT = Path(__file__).resolve().parent
ASSETS = ("frontend/dist", "site", "config/config.example.yaml")


class BuildWithAssets(build_py):
    def run(self):
        super().run()
        if self.editable_mode:
            return
        if not (ROOT / "frontend" / "dist" / "index.html").is_file():
            raise SystemExit("The web interface is not built. Run: cd frontend, npm ci, npm run build")
        target = Path(self.build_lib) / "core" / "_assets"
        shutil.rmtree(target, ignore_errors=True)  # no leftovers from a previous build
        for name in ASSETS:
            source, dest = ROOT / name, target / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if source.is_dir():
                shutil.copytree(source, dest)
            else:
                shutil.copyfile(source, dest)


setup(cmdclass={"build_py": BuildWithAssets})
