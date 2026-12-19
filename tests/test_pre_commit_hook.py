"""Integration tests for the pre-commit hook against temporary Git repositories."""

import os
import shutil
import subprocess
import sys
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
FAKE_KEY = "sk-" + "A1b2C3d4E5f6G7h8I9j0KlMn"


def _repository(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "KeyShield Test"], cwd=tmp_path, check=True)
    hooks = tmp_path / ".git" / "hooks"
    hooks.mkdir(exist_ok=True)
    hook = hooks / "pre-commit"
    shutil.copyfile(REPOSITORY_ROOT / "pre_commit_hook.py", hook)
    return hook


def _run_hook(hook: Path, cwd: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPOSITORY_ROOT)
    env["KEYSHIELD_NO_POPUP"] = "1"
    return subprocess.run(
        [sys.executable, str(hook)],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_hook_scans_staged_blob_not_clean_worktree(tmp_path):
    hook = _repository(tmp_path)
    target = tmp_path / "secret.py"
    target.write_text(f"API_KEY = {FAKE_KEY!r}\n", encoding="utf-8")
    subprocess.run(["git", "add", "secret.py"], cwd=tmp_path, check=True)
    target.write_text("API_KEY = 'removed from working tree'\n", encoding="utf-8")

    result = _run_hook(hook, tmp_path)

    assert result.returncode == 1
    assert "COMMIT BLOCKED" in result.stderr


def test_hook_ignores_secret_only_in_unstaged_worktree(tmp_path):
    hook = _repository(tmp_path)
    target = tmp_path / "clean.py"
    target.write_text("API_KEY = 'clean staged version'\n", encoding="utf-8")
    subprocess.run(["git", "add", "clean.py"], cwd=tmp_path, check=True)
    target.write_text(f"API_KEY = {FAKE_KEY!r}\n", encoding="utf-8")

    result = _run_hook(hook, tmp_path)

    assert result.returncode == 0


def test_hook_scans_non_ascii_path(tmp_path):
    hook = _repository(tmp_path)
    target = tmp_path / "café.py"
    target.write_text(f"API_KEY = {FAKE_KEY!r}\n", encoding="utf-8")
    subprocess.run(["git", "add", "--", "café.py"], cwd=tmp_path, check=True)

    result = _run_hook(hook, tmp_path)

    assert result.returncode == 1
    assert "café.py" in result.stderr
