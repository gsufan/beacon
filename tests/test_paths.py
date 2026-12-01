"""Data and shipped files: the project root from the sources, the user's folder when installed from the wheel."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from core import config, paths, projects  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_the_sources_keep_using_the_project_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("BEACON_HOME", str(tmp_path / "ignored"))
    assert paths.resolve() == (False, ROOT, ROOT)
    assert paths.DEFAULT_CONFIG == ROOT / "config" / "config.yaml" and projects.DATA_ROOT == ROOT / "data"
    assert paths.DEFAULT_CREDENTIALS == ROOT / "config" / "credentials.yaml"
    assert paths.FRONTEND_DIST == ROOT / "frontend" / "dist" and paths.SITE == ROOT / "site"
    assert not (ROOT / "src" / "core" / "_assets").exists()


def test_the_wheel_keeps_the_data_outside_the_environment(monkeypatch, tmp_path):
    assets = tmp_path / "site-packages" / "core" / "_assets"
    assets.mkdir(parents=True)
    monkeypatch.delenv("BEACON_HOME", raising=False)
    assert paths.resolve(assets) == (True, Path.home() / ".beacon", assets)
    monkeypatch.setenv("BEACON_HOME", str(tmp_path / "mine"))
    assert paths.resolve(assets) == (True, (tmp_path / "mine").resolve(), assets)


def test_the_default_configuration_is_created_once_and_only_in_the_wheel(monkeypatch, tmp_path):
    target = tmp_path / "home" / "config" / "config.yaml"
    monkeypatch.setattr(paths, "HOME", tmp_path / "home")
    monkeypatch.setattr(paths, "DEFAULT_CONFIG", target)
    assert not paths.create_default_config(target) and not target.exists()  # from the sources

    monkeypatch.setattr(paths, "PACKAGED", True)  # the example comes from the repository here
    assert not paths.create_default_config(tmp_path / "custom.yaml") and not (tmp_path / "custom.yaml").exists()
    assert paths.create_default_config(target)
    assert config.load_config(target).projects == []

    target.write_text("projects: []\n", encoding="utf-8")
    assert not paths.create_default_config(target) and target.read_text(encoding="utf-8") == "projects: []\n"
