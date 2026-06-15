from __future__ import annotations

from app.sandbox.detect import detect_environment
from app.schemas.enums import Language


def _reader(contents: dict[str, str]):
    return contents.get


def test_detects_node_with_test_script() -> None:
    present = {"package.json", "package-lock.json", "src"}
    contents = {"package.json": '{"scripts": {"test": "jest"}}'}
    env = detect_environment(present, _reader(contents))
    assert env.language == Language.NODE
    assert env.package_manager == "npm"
    assert env.test_command == "npm test"
    assert "package-lock.json" in env.files_found


def test_detects_pnpm_from_lockfile() -> None:
    present = {"package.json", "pnpm-lock.yaml"}
    env = detect_environment(present, _reader({"package.json": "{}"}))
    assert env.package_manager == "pnpm"
    assert "pnpm install" in env.install_command


def test_node_without_test_script_falls_back_to_jest() -> None:
    present = {"package.json"}
    env = detect_environment(present, _reader({"package.json": '{"name":"x"}'}))
    assert env.language == Language.NODE
    assert "jest" in env.test_command


def test_detects_poetry() -> None:
    present = {"pyproject.toml", "poetry.lock"}
    env = detect_environment(present, _reader({"pyproject.toml": "[tool.poetry]\nname='x'"}))
    assert env.language == Language.PYTHON
    assert env.package_manager == "poetry"
    assert "poetry run python -m pytest" in env.test_command


def test_detects_pip_requirements() -> None:
    present = {"requirements.txt"}
    env = detect_environment(present, _reader({}))
    assert env.language == Language.PYTHON
    assert env.package_manager == "pip"
    assert "pip install -r requirements.txt" in env.install_command
    assert env.test_command.startswith("python -m pytest")


def test_pyproject_without_poetry_is_pip() -> None:
    present = {"pyproject.toml"}
    env = detect_environment(present, _reader({"pyproject.toml": "[build-system]"}))
    assert env.package_manager == "pip"
    assert "pip install -e ." in env.install_command


def test_node_wins_over_python_when_both_present() -> None:
    present = {"package.json", "requirements.txt"}
    env = detect_environment(present, _reader({"package.json": "{}"}))
    assert env.language == Language.NODE


def test_unknown_project() -> None:
    env = detect_environment({"README.md"}, _reader({}))
    assert env.language == Language.UNKNOWN
    assert env.test_command == "false"
