"""Unit tests for scripts/run_offline_tutorials.py timeout handling."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "scripts" / "run_offline_tutorials.py"


def _load_runner_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("run_offline_tutorials", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_run_scripts_passes_default_and_custom_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner = _load_runner_module()
    calls: list[dict[str, Any]] = []

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append({"cmd": cmd, "kwargs": kwargs})
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(runner.subprocess, "run", fake_run)

    env = {"SKYBORN_TUTORIALS_SYNTHETIC": "1"}
    runner.run_scripts(tmp_path, env)
    assert len(calls) == len(runner.STANDALONE_SCRIPTS)
    for call, rel_script in zip(calls, runner.STANDALONE_SCRIPTS, strict=True):
        assert call["cmd"] == [sys.executable, "-B", str(tmp_path / rel_script)]
        assert call["kwargs"]["check"] is True
        assert call["kwargs"]["env"] is env
        assert call["kwargs"]["timeout"] == 300

    calls.clear()
    runner.run_scripts(tmp_path, env, timeout=45)
    assert len(calls) == len(runner.STANDALONE_SCRIPTS)
    assert all(call["kwargs"]["timeout"] == 45 for call in calls)


def test_main_scripts_only_forwards_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    runner = _load_runner_module()
    calls: list[dict[str, Any]] = []
    notebooks_called = False

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        calls.append({"cmd": cmd, "kwargs": kwargs})
        return subprocess.CompletedProcess(cmd, 0)

    def fake_run_notebooks(*args: Any, **kwargs: Any) -> None:
        nonlocal notebooks_called
        notebooks_called = True

    monkeypatch.setattr(runner.subprocess, "run", fake_run)
    monkeypatch.setattr(runner, "run_notebooks", fake_run_notebooks)

    exit_code = runner.main(["--scripts-only", "--timeout", "45"])
    assert exit_code == 0
    assert not notebooks_called
    assert len(calls) == len(runner.STANDALONE_SCRIPTS)
    assert all(call["kwargs"]["timeout"] == 45 for call in calls)


def test_run_scripts_propagates_timeout_expired(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    runner = _load_runner_module()

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=kwargs["timeout"])

    monkeypatch.setattr(runner.subprocess, "run", fake_run)

    with pytest.raises(subprocess.TimeoutExpired) as exc_info:
        runner.run_scripts(tmp_path, {}, timeout=12)

    assert exc_info.value.timeout == 12
