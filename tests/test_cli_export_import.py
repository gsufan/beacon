"""Tests of 'beacon export'/'beacon import' with temporary data (they do not touch the real config.yaml)."""

import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from typer.testing import CliRunner  # noqa: E402

import core.cli as cli_module  # noqa: E402
import core.portability as portability  # noqa: E402
from core.config import AppConfig, AIProviderConfig, ProjectEntry  # noqa: E402

runner = CliRunner()

FAKE_AI_CONFIG = AIProviderConfig(
    provider="ollama", host="http://localhost:11434",
    embedding_model="nomic-embed-text", llm_model="llama3:8b",
)


def _fake_entry(project_id="demo-export"):
    return ProjectEntry(id=project_id, name="Demo Export", repo_path="/tmp/demo-export", source_type="local")


def test_export_missing_project_in_config_fails(monkeypatch, tmp_path):
    monkeypatch.setattr(portability, "load_config", lambda: AppConfig(ai_provider=FAKE_AI_CONFIG, projects=[]))
    result = runner.invoke(cli_module.app, ["export", "no-such-project"])
    assert result.exit_code == 1


def test_export_missing_data_dir_fails(monkeypatch, tmp_path):
    entry = _fake_entry()
    monkeypatch.setattr(portability, "load_config", lambda: AppConfig(ai_provider=FAKE_AI_CONFIG, projects=[entry]))
    monkeypatch.setattr(portability, "DATA_ROOT", tmp_path / "data")  # does not exist
    result = runner.invoke(cli_module.app, ["export", entry.id])
    assert result.exit_code == 1


def test_export_then_import_round_trip(monkeypatch, tmp_path):
    entry = _fake_entry("demo-roundtrip")
    data_root = tmp_path / "data"
    project_dir = data_root / entry.id / "chroma_db"
    project_dir.mkdir(parents=True)
    (project_dir / "fake_index_file.bin").write_text("contenido de prueba")
    (data_root / entry.id / "docs").mkdir(parents=True)
    (data_root / entry.id / "docs" / "a.py.md").write_text("# doc de prueba")

    monkeypatch.setattr(portability, "load_config", lambda: AppConfig(ai_provider=FAKE_AI_CONFIG, projects=[entry]))
    monkeypatch.setattr(portability, "DATA_ROOT", data_root)

    output_zip = tmp_path / "export.zip"
    result = runner.invoke(cli_module.app, ["export", entry.id, "--output", str(output_zip)])
    assert result.exit_code == 0, result.output
    assert output_zip.exists()

    with zipfile.ZipFile(output_zip) as zf:
        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["id"] == entry.id
        assert "repo_path" not in manifest and entry.repo_path not in json.dumps(manifest)
        assert "data/chroma_db/fake_index_file.bin" in zf.namelist()

    new_data_root = tmp_path / "data-imported"
    monkeypatch.setattr(portability, "DATA_ROOT", new_data_root)
    # another machine, where the project is not registered yet
    monkeypatch.setattr(portability, "load_config", lambda: AppConfig(ai_provider=FAKE_AI_CONFIG, projects=[]))

    added = {}

    def fake_add_project(entry_obj):
        added["entry"] = entry_obj
        return entry_obj

    monkeypatch.setattr(portability, "add_project", fake_add_project)

    repo = tmp_path / "my-clone"
    result = runner.invoke(cli_module.app, ["import", str(output_zip), "--repo-path", str(repo)])
    assert result.exit_code == 0, result.output
    assert added["entry"].id == entry.id and added["entry"].repo_path == str(repo.resolve())
    assert (new_data_root / entry.id / "chroma_db" / "fake_index_file.bin").read_text() == "contenido de prueba"
    assert (new_data_root / entry.id / "docs" / "a.py.md").exists()


def test_import_rejects_zip_slip(monkeypatch, tmp_path):
    """A tampered .zip with '../' paths must not be able to write outside DATA_ROOT/<id>/."""
    evil_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("manifest.json", json.dumps({
            "id": "evil-project", "name": "Evil", "repo_path": "/tmp/evil",
            "source_type": "local", "repo_url": None,
        }))
        zf.writestr("data/../../../escaped.txt", "no deberia terminar aca afuera")

    new_data_root = tmp_path / "data-evil"
    monkeypatch.setattr(portability, "DATA_ROOT", new_data_root)
    monkeypatch.setattr(portability, "add_project", lambda entry_obj: entry_obj)

    result = runner.invoke(cli_module.app, ["import", str(evil_zip), "--repo-path", str(tmp_path)])

    assert result.exit_code == 0, result.output
    assert not (tmp_path / "escaped.txt").exists()


def _archive(path, **manifest):
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("manifest.json", json.dumps({"id": "shared", "name": "Shared", **manifest}))
        zf.writestr("data/docs/a.md", "# a")
    return path


def test_import_of_a_local_project_needs_the_path_and_ignores_the_one_in_the_archive(monkeypatch, tmp_path):
    other_folder = tmp_path / "exists"
    other_folder.mkdir()
    archive = _archive(tmp_path / "old.zip", repo_path=str(other_folder), source_type="local")
    monkeypatch.setattr(portability, "load_config", lambda: AppConfig(ai_provider=FAKE_AI_CONFIG, projects=[]))
    monkeypatch.setattr(portability, "DATA_ROOT", tmp_path / "data")
    added = []
    monkeypatch.setattr(portability, "add_project", lambda e: added.append(e) or e)

    result = runner.invoke(cli_module.app, ["import", str(archive)])
    assert result.exit_code == 1 and "--repo-path" in result.output
    assert not added and not (tmp_path / "data").exists()


def test_import_of_a_url_project_uses_its_own_clone_folder(monkeypatch, tmp_path):
    archive = _archive(tmp_path / "url.zip", repo_path="C:/someone/else", source_type="git",
                       repo_url="https://github.com/a/b.git")
    monkeypatch.setattr(portability, "load_config", lambda: AppConfig(ai_provider=FAKE_AI_CONFIG, projects=[]))
    monkeypatch.setattr(portability, "add_project", lambda e: e)

    entry = portability.import_project(archive, project_id="mine", data_root=tmp_path / "data").entry
    assert entry.repo_path == str(tmp_path / "data" / "mine" / "repo")
    assert entry.repo_url == "https://github.com/a/b.git"


def test_import_of_registered_id_touches_nothing(monkeypatch, tmp_path):
    archive = tmp_path / "p.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("manifest.json", json.dumps({"id": "demo-export", "name": "d", "repo_path": "."}))
        zf.writestr("data/docs/a.md", "# a")
    monkeypatch.setattr(portability, "load_config", lambda: AppConfig(ai_provider=FAKE_AI_CONFIG, projects=[_fake_entry()]))
    monkeypatch.setattr(portability, "DATA_ROOT", tmp_path / "data")

    result = runner.invoke(cli_module.app, ["import", str(archive)])
    assert result.exit_code == 1
    assert not (tmp_path / "data").exists()
