"""Unit tests for the monitor module."""

import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from watchdog.events import FileCreatedEvent, FileModifiedEvent, FileMovedEvent

from app.monitor import (
    SecretFileHandler,
    WarningContext,
    check_file_for_secrets,
    check_git_staged_files,
    display_warning_box,
    scan_current_directory,
    SecretFinding,
)
import app.monitor as monitor

BODY = "A1b2C3d4E5f6G7h8I9j0KlMn"  # 24 chars, clearly fake
GOOGLE_BODY = "A1b2C3d4E5f6G7h8I9j0KlMnOpQrStUvWxY"  # 35 chars, fake
ANTHROPIC_BODY = (GOOGLE_BODY * 3)[:93] + "AA"


def test_web_import_and_monitor_error_without_tkinter():
    # Use a fresh interpreter so the web app cannot reuse an already imported monitor.
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; sys.modules['tkinter'] = None; "
            "import app.main; from app.monitor import main; sys.exit(main())",
        ],
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode == 1
    assert "keyshield-monitor requires Tkinter" in result.stderr
    assert "Traceback" not in result.stderr


def test_check_file_with_secrets():
    """Test that a file containing secrets is detected."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write(f"API_KEY = 'sk-{BODY}'")
        f.flush()
        temp_path = f.name

    try:
        secrets = check_file_for_secrets(temp_path)
        assert len(secrets) == 1
        assert secrets[0].provider == "openai"
        assert secrets[0].masked_value == "sk-****"
        assert secrets[0].file_path == temp_path
    finally:
        Path(temp_path).unlink()


def test_check_file_without_secrets():
    """Test that a file without secrets returns empty list."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write("print('hello world')")
        f.flush()
        temp_path = f.name

    try:
        secrets = check_file_for_secrets(temp_path)
        assert secrets == []
    finally:
        Path(temp_path).unlink()


def test_check_file_with_multiple_providers():
    """Test detection of multiple provider keys in one file."""
    content = f"""
OPENAI_KEY = 'sk-{BODY}'
ANTHROPIC_KEY = 'sk-ant-api03-{ANTHROPIC_BODY}'
GOOGLE_KEY = 'AIza{GOOGLE_BODY}'
"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
        f.write(content)
        f.flush()
        temp_path = f.name

    try:
        secrets = check_file_for_secrets(temp_path)
        assert len(secrets) == 3
        providers = {s.provider for s in secrets}
        assert "openai" in providers
        assert "anthropic" in providers
        assert "google" in providers
    finally:
        Path(temp_path).unlink()


def test_check_binary_file():
    """Test that binary files are handled gracefully."""
    with tempfile.NamedTemporaryFile(mode="wb", suffix=".bin", delete=False) as f:
        f.write(b"\x00\x01\x02\x03")
        f.flush()
        temp_path = f.name

    try:
        secrets = check_file_for_secrets(temp_path)
        assert secrets is None
    finally:
        Path(temp_path).unlink()


def test_binary_file_skip_reports_reason(tmp_path, capsys):
    target = tmp_path / "binary.py"
    target.write_bytes(b"\x00\x01\x02\x03")

    assert check_file_for_secrets(str(target)) is None
    assert f"Skipped binary file: {target}" in capsys.readouterr().err


def test_unreadable_file_skip_reports_reason_without_contents(tmp_path, capsys):
    target = tmp_path / "missing.py"

    assert check_file_for_secrets(str(target)) is None
    err = capsys.readouterr().err
    assert "Could not read" in err
    assert repr(str(target)) in err  # The diagnostic escapes Windows backslashes.


def test_symlinked_file_skip_reports_reason(tmp_path, monkeypatch, capsys):
    # Mock is_symlink instead of creating a real symlink: creating one
    # needs extra privileges on Windows, so a real link makes this test
    # fail there for reasons unrelated to the monitor.
    target = tmp_path / "target.py"
    target.write_text(f"API_KEY = 'sk-{BODY}'", encoding="utf-8")
    link = tmp_path / "link.py"
    link.write_text(f"API_KEY = 'sk-{BODY}'", encoding="utf-8")
    monkeypatch.setattr(
        Path, "is_symlink", lambda self: self == link
    )

    assert check_file_for_secrets(str(link)) is None
    err = capsys.readouterr().err
    assert f"Skipped symlinked file: {link}" in err
    assert BODY not in err


def test_directory_scan_lists_skipped_file_with_reason(tmp_path, capsys):
    target = tmp_path / "binary.py"
    target.write_bytes(b"\x00\x01\x02\x03")

    context = scan_current_directory(tmp_path)

    assert context is not None
    assert context.skipped_files == [f"{target} (binary file)"]
    assert "Skipped binary file" in capsys.readouterr().err


def test_staged_binary_file_carries_skip_reason(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    target = tmp_path / "binary.py"
    target.write_bytes(b"\x00\x01\x02\x03")
    subprocess.run(["git", "add", "--", "binary.py"], cwd=tmp_path, check=True)

    context = check_git_staged_files(tmp_path)

    assert context is not None
    assert context.skipped_files == ["binary.py (binary file)"]


def test_warning_box_shows_skip_reasons_without_claiming_secrets(capsys):
    context = WarningContext(
        "git commit", [], set(), ["binary.py (binary file)"]
    )

    display_warning_box(context)

    err = capsys.readouterr().err
    assert "Files not scanned:" in err
    assert "binary.py (binary file)" in err
    assert "Secrets found in 0" not in err


def test_oversized_file_is_skipped_with_warning(tmp_path, capsys):
    target = tmp_path / "large.py"
    target.write_bytes((f"sk-{BODY}" + "a" * (2 * 1024 * 1024)).encode())

    assert check_file_for_secrets(str(target)) is None
    assert "Skipped oversized file" in capsys.readouterr().err


def test_git_monitor_scans_staged_blob_with_non_ascii_path(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    target = tmp_path / "café.py"
    target.write_text(f"API_KEY = 'sk-{BODY}'\n", encoding="utf-8")
    subprocess.run(["git", "add", "--", "café.py"], cwd=tmp_path, check=True)
    target.write_text("API_KEY = 'clean working tree'\n", encoding="utf-8")

    context = check_git_staged_files(tmp_path)

    assert context is not None
    assert context.affected_files == {"café.py"}
    assert context.secrets_found[0].masked_value == "sk-****"


def test_scan_includes_untracked_source_files_in_git_repository(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    source = tmp_path / "sample.py"
    source.write_text(f"API_KEY = 'sk-{BODY}'", encoding="utf-8")

    context = scan_current_directory(tmp_path)

    assert context is not None
    assert context.secrets_found[0].provider == "openai"


def test_scan_excludes_build_and_virtual_environment_directories(tmp_path):
    excluded = tmp_path / "node_modules" / "vendor.py"
    excluded.parent.mkdir()
    excluded.write_text(f"API_KEY = 'sk-{BODY}'", encoding="utf-8")

    assert scan_current_directory(tmp_path) is None


def test_directory_scan_reports_time_limit_as_incomplete(tmp_path, monkeypatch):
    source = tmp_path / "sample.py"
    source.write_text("print('safe')", encoding="utf-8")
    ticks = iter([0.0, 31.0])
    monkeypatch.setattr(monitor.time, "monotonic", lambda: next(ticks))

    context = scan_current_directory(tmp_path)

    assert context is not None
    assert any("time limit reached" in path for path in context.skipped_files)


def test_file_handler_scans_created_and_atomically_moved_files(tmp_path):
    seen = []
    handler = SecretFileHandler(seen.append, tmp_path)
    created = tmp_path / "created.py"
    created.write_text(f"API_KEY = 'sk-{BODY}'", encoding="utf-8")
    handler.on_created(FileCreatedEvent(str(created)))

    moved = tmp_path / "moved.py"
    moved.write_text(f"API_KEY = 'sk-{BODY}'", encoding="utf-8")
    handler.on_moved(FileMovedEvent(str(tmp_path / "temporary"), str(moved)))

    assert len(seen) == 2


@pytest.mark.parametrize("event_type", [FileMovedEvent, FileCreatedEvent, FileModifiedEvent])
def test_atomic_replace_reports_destination_once(tmp_path, event_type, capsys):
    seen = []
    handler = SecretFileHandler(seen.extend, tmp_path)
    target = tmp_path / "config.py"
    target.write_text("# clean", encoding="utf-8")
    temporary = tmp_path / "config.tmp"
    temporary.write_text(f"API_KEY = 'sk-{BODY}'", encoding="utf-8")
    temporary.replace(target)

    # Native backends can report the replacement as a rename, create or write.
    if event_type is FileMovedEvent:
        handler.dispatch(FileMovedEvent(str(temporary), str(target)))
    else:
        handler.dispatch(event_type(str(target)))
    assert seen == [SecretFinding(str(target), "openai", "sk-****")]
    handler.dispatch(FileModifiedEvent(str(target)))
    assert len(seen) == 1
    output = capsys.readouterr().out
    assert output.count("KEYSHIELD ALERT") == 1
    assert BODY not in output


def test_rapid_saves_throttle_only_repeated_findings(tmp_path, monkeypatch, capsys):
    now = 1.0
    monkeypatch.setattr(monitor.time, "monotonic", lambda: now)
    seen = []
    handler = SecretFileHandler(seen.append, tmp_path)
    target = tmp_path / "config.py"
    for revision in range(20):
        target.write_text(f"API_KEY = 'sk-{BODY}'  # {revision}", encoding="utf-8")
        handler.dispatch(FileModifiedEvent(str(target)))
        now += 0.1
    assert seen == [[SecretFinding(str(target), "openai", "sk-****")]]
    assert capsys.readouterr().out.count("KEYSHIELD ALERT") == 1

    # Different keys can have the same masked display value.
    target.write_text(f"API_KEY = 'sk-{BODY[::-1]}'", encoding="utf-8")
    handler.dispatch(FileModifiedEvent(str(target)))
    assert len(seen) == 2
    now += 30
    handler.dispatch(FileModifiedEvent(str(target)))
    assert len(seen) == 3


def test_git_monitor_skips_staged_deletions(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.invalid"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "user.name", "KeyShield Test"], cwd=tmp_path, check=True)
    target = tmp_path / "deleted.py"
    target.write_text("print('safe')\n", encoding="utf-8")
    subprocess.run(["git", "add", "deleted.py"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-m", "add file", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "rm", "-q", "deleted.py"], cwd=tmp_path, check=True)

    assert check_git_staged_files(tmp_path) is None


def test_secret_finding_dataclass():
    """Test SecretFinding dataclass."""
    finding = SecretFinding(
        file_path="/path/to/file.py",
        provider="openai",
        masked_value="sk-****",
        line_number=10,
    )
    assert finding.file_path == "/path/to/file.py"
    assert finding.provider == "openai"
    assert finding.masked_value == "sk-****"
    assert finding.line_number == 10


def test_secret_finding_without_line():
    """Test SecretFinding without line number."""
    finding = SecretFinding(
        file_path="/path/to/file.py",
        provider="google",
        masked_value="AIza****",
    )
    assert finding.line_number is None
