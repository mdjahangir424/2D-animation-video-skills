import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import install_skill  # noqa: E402


def test_project_install_copies_runtime_files_and_can_be_repeated(tmp_path):
    for _ in range(2):
        assert install_skill.main(["--project", str(tmp_path)]) == 0
    target = tmp_path / ".claude" / "skills" / install_skill.NAME
    for name in ("SKILL.md", "render.py", "story.py", "engine/characters.py"):
        assert (target / name).is_file()
    assert not (target / "tests").exists()
    assert len(install_skill.skill_files()) <= 200  # claude.ai file limit
    assert not list(target.rglob("*.pyc"))


def test_install_leaves_other_folders_alone(tmp_path):
    (tmp_path / "mine.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(SystemExit):
        install_skill.install(tmp_path)
    assert (tmp_path / "mine.txt").read_text(encoding="utf-8") == "keep"


def test_package_has_skill_manifest_inside_one_folder(tmp_path):
    path = install_skill.package(tmp_path / "out.skill")
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
    assert f"{install_skill.NAME}/SKILL.md" in names
    assert all(name.startswith(f"{install_skill.NAME}/") for name in names)
