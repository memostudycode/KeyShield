"""Tests for scanning changed files in pull requests."""

import os
from pathlib import Path
import subprocess
import sys

import pytest

from keyshield.pr_scan import MAX_SCAN_FILE_BYTES, main, scan_changed_files

BODY = "A1b2C3d4E5f6G7h8I9j0KlMn"
KEY_PREFIX = "sk-"


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    return result.stdout.strip()


def _make_repo(tmp_path: Path, files: dict[str, bytes]) -> tuple[Path, str]:
    repo = tmp_path
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "KeyShield Tests")
    if not files:
        files = {".test-base": b"base\n"}
    for name, content in files.items():
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "base", "-q")
    return repo, _git(repo, "rev-parse", "HEAD")


def _commit_head(repo: Path) -> str:
    _git(repo, "add", "-A")
    _git(repo, "commit", "-m", "pull request changes", "-q")
    return _git(repo, "rev-parse", "HEAD")


def _write(repo: Path, name: str, content: bytes) -> None:
    target = repo / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)


def test_scans_added_file_and_reports_line_and_provider(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    _write(repo, "added.py", f"API_KEY = '{KEY_PREFIX}{BODY}'\n".encode())
    head = _commit_head(repo)

    findings = scan_changed_files(repo, base, head)

    assert [(item.file_path, item.line_number, item.provider) for item in findings] == [
        ("added.py", 1, "openai")
    ]


def test_changed_file_without_secrets_has_no_findings(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    _write(repo, "clean.py", b"print('hello')\n")
    head = _commit_head(repo)

    assert scan_changed_files(repo, base, head) == []


def test_keyshield_ignore_suppresses_changed_file_finding(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    _write(repo, "ignored.py", f"API_KEY = '{KEY_PREFIX}{BODY}'  # keyshield:ignore\n".encode())
    head = _commit_head(repo)

    assert scan_changed_files(repo, base, head) == []


def test_deleted_file_is_not_scanned(tmp_path):
    repo, base = _make_repo(tmp_path, {"deleted.py": f"{KEY_PREFIX}{BODY}\n".encode()})
    (repo / "deleted.py").unlink()
    head = _commit_head(repo)

    assert scan_changed_files(repo, base, head) == []


def test_renamed_file_is_scanned_at_its_new_path(tmp_path):
    repo, base = _make_repo(
        tmp_path, {"old.py": f"API_KEY = '{KEY_PREFIX}{BODY}'\n".encode()}
    )
    (repo / "old.py").rename(repo / "new.py")
    head = _commit_head(repo)

    findings = scan_changed_files(repo, base, head)

    assert [(item.file_path, item.line_number, item.provider) for item in findings] == [
        ("new.py", 1, "openai")
    ]


def test_heavily_modified_rename_is_scanned_as_a_new_file(tmp_path):
    original = "\n".join(f"original_line_{number}" for number in range(80)).encode()
    repo, base = _make_repo(tmp_path, {"old.py": original})
    (repo / "old.py").rename(repo / "new.py")
    changed = f"API_KEY = '{KEY_PREFIX}{BODY}'\n" + "\n".join(
        f"replacement_line_{number}" for number in range(80)
    )
    (repo / "new.py").write_text(changed, encoding="utf-8")
    head = _commit_head(repo)

    findings = scan_changed_files(repo, base, head)

    assert [(item.file_path, item.line_number, item.provider) for item in findings] == [
        ("new.py", 1, "openai")
    ]


def test_missing_changed_file_is_skipped(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    _write(repo, "missing.py", f"{KEY_PREFIX}{BODY}\n".encode())
    head = _commit_head(repo)
    (repo / "missing.py").unlink()

    assert scan_changed_files(repo, base, head) == []


def test_rejects_target_checkout_not_at_requested_head(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    _write(repo, "pr-change.txt", b"first version\n")
    head = _commit_head(repo)
    _write(repo, "later-change.txt", b"not part of the PR head\n")
    _commit_head(repo)

    with pytest.raises(RuntimeError, match="does not match"):
        scan_changed_files(repo, base, head)


def test_binary_file_is_not_scanned(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    _write(repo, "binary.dat", b"\x01" + f"{KEY_PREFIX}{BODY}".encode())
    head = _commit_head(repo)

    assert scan_changed_files(repo, base, head) == []


def test_file_at_size_limit_is_scanned(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    key = f"{KEY_PREFIX}{BODY}".encode()
    content = key + b"\n" + b"x" * (MAX_SCAN_FILE_BYTES - len(key) - 1)
    assert len(content) == MAX_SCAN_FILE_BYTES
    _write(repo, "limit.txt", content)
    head = _commit_head(repo)

    findings = scan_changed_files(repo, base, head)

    assert [(item.line_number, item.provider) for item in findings] == [(1, "openai")]


def test_file_over_size_limit_is_skipped(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    key = f"{KEY_PREFIX}{BODY}".encode()
    content = key + b"\n" + b"x" * (MAX_SCAN_FILE_BYTES - len(key))
    assert len(content) == MAX_SCAN_FILE_BYTES + 1
    _write(repo, "oversized.txt", content)
    head = _commit_head(repo)

    assert scan_changed_files(repo, base, head) == []


def test_reports_multiple_findings_in_one_file(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    content = f"{KEY_PREFIX}{BODY}\nclean\n{KEY_PREFIX}{BODY}\n".encode()
    _write(repo, "multiple.py", content)
    head = _commit_head(repo)

    findings = scan_changed_files(repo, base, head)

    assert [(item.line_number, item.provider) for item in findings] == [
        (1, "openai"),
        (3, "openai"),
    ]


def test_cli_output_and_summary_never_include_raw_key(tmp_path, monkeypatch, capsys):
    repo, base = _make_repo(tmp_path, {})
    key = f"{KEY_PREFIX}{BODY}"
    _write(repo, "file [safe].py", f"API_KEY = '{key}'\n".encode())
    head = _commit_head(repo)
    summary_path = tmp_path / "summary.md"
    monkeypatch.chdir(repo)
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary_path))

    exit_code = main(["--base-sha", base, "--head-sha", head])

    output = capsys.readouterr().out + summary_path.read_text(encoding="utf-8")
    assert exit_code == 1
    assert key not in output
    assert "file [safe].py" in output
    assert "line: 1" in output
    assert "provider: openai" in output


def test_untrusted_pr_detector_cannot_weaken_trusted_scanner(tmp_path):
    repo, base = _make_repo(tmp_path, {})
    _write(
        repo,
        "keyshield/detector.py",
        b"raise RuntimeError('untrusted PR detector was executed')\n",
    )
    _write(
        repo,
        "keyshield/pr_scan.py",
        b"raise RuntimeError('untrusted PR scanner was executed')\n",
    )
    key = f"{KEY_PREFIX}{BODY}"
    _write(repo, "config.txt", f"API_KEY={key}\n".encode())
    head = _commit_head(repo)
    trusted_root = Path(__file__).resolve().parents[1]

    environment = os.environ.copy()
    environment.pop("GITHUB_STEP_SUMMARY", None)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "keyshield.pr_scan",
            "--repo-root",
            str(repo),
            "--base-sha",
            base,
            "--head-sha",
            head,
        ],
        cwd=trusted_root,
        check=False,
        capture_output=True,
        text=True,
        env=environment,
    )

    assert result.returncode == 1
    assert "provider: openai" in result.stdout
    assert "untrusted PR detector was executed" not in result.stdout + result.stderr
    assert "untrusted PR scanner was executed" not in result.stdout + result.stderr
    assert key not in result.stdout + result.stderr
