"""Local file monitoring and Git index scans for KeyShield."""

from __future__ import annotations

import os
import queue
import sys
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from keyshield.detector import scan_file
from keyshield.git_index import read_staged_files

try:
    import tkinter as tk
    from tkinter import messagebox
except ImportError:
    tk = None

try:
    from watchdog.events import FileSystemEvent, FileSystemEventHandler
    from watchdog.observers import Observer
except ImportError:
    WATCHDOG_AVAILABLE = False
else:
    WATCHDOG_AVAILABLE = True


EXCLUDED_DIRECTORIES = {
    ".git",
    ".hg",
    ".svn",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".tox",
    ".cache",
    "node_modules",
    "build",
    "dist",
    ".next",
    "coverage",
}
MAX_MONITORED_FILE_BYTES = 2 * 1024 * 1024
MAX_DIRECTORY_SCAN_SECONDS = 30
ALERT_COOLDOWN_SECONDS = 30
_SCAN_EXTENSIONS = {
    ".py", ".js", ".ts", ".java", ".go", ".rs",
    ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg",
}


@dataclass(frozen=True)
class SecretFinding:
    """Represents a secret found in a file."""

    file_path: str
    provider: str
    masked_value: str
    line_number: int | None = None


@dataclass
class WarningContext:
    """Context for a warning message."""

    operation: str
    secrets_found: list[SecretFinding]
    affected_files: set[str]
    skipped_files: list[str] = field(default_factory=list)


def _findings_in_text(file_path: str, content: str) -> list[SecretFinding]:
    _, findings = scan_file(content)
    return [
        SecretFinding(file_path=file_path, provider=finding.type, masked_value=finding.masked)
        for finding in findings
    ]


def _read_file(file_path: str) -> tuple[str | None, str | None]:
    """Read monitorable text, returning the skip reason when unavailable.

    Skip messages name only the path and reason; file contents and secret
    values are never included.
    """
    if Path(file_path).is_symlink():
        print(f"[KeyShield] Skipped symlinked file: {file_path}", file=sys.stderr)
        return None, "symlink"
    try:
        with open(file_path, "rb") as source:
            content = source.read(MAX_MONITORED_FILE_BYTES + 1)
    except OSError as exc:
        print(f"[KeyShield] Could not read {file_path!r}: {exc}", file=sys.stderr)
        return None, "unreadable"

    if len(content) > MAX_MONITORED_FILE_BYTES:
        print(
            f"[KeyShield] Skipped oversized file ({len(content)}+ bytes): {file_path}",
            file=sys.stderr,
        )
        return None, "oversized file"
    if b"\0" in content:
        print(f"[KeyShield] Skipped binary file: {file_path}", file=sys.stderr)
        return None, "binary file"
    return content.decode("utf-8", errors="replace"), None


def _scan_file(file_path: str) -> tuple[list[SecretFinding] | None, str | None]:
    content, reason = _read_file(file_path)
    if content is None:
        return None, reason
    return _findings_in_text(file_path, content), None


def check_file_for_secrets(file_path: str) -> list[SecretFinding] | None:
    """Scan a small text file, skipping binary and oversized files explicitly."""
    findings, _reason = _scan_file(file_path)
    return findings


def _is_text_blob(content: bytes) -> bool:
    return b"\0" not in content


def check_git_staged_files(
    root: str | os.PathLike[str] | None = None,
) -> WarningContext | None:
    """Scan staged blobs from the Git index, not their working-tree counterparts."""
    repo_root = Path(root or Path.cwd()).resolve()
    all_secrets: list[SecretFinding] = []
    affected_files: set[str] = set()
    skipped_files: list[str] = []

    for file_path, content in read_staged_files(repo_root):
        if not _is_text_blob(content):
            skipped_files.append(f"{file_path} (binary file)")
            continue
        secrets = _findings_in_text(
            str(Path(file_path)) if Path(file_path).is_absolute() else file_path,
            content.decode("utf-8", errors="replace"),
        )
        if secrets:
            all_secrets.extend(secrets)
            affected_files.add(file_path)

    if all_secrets or skipped_files:
        return WarningContext("git commit", all_secrets, affected_files, skipped_files)
    return None


def display_warning_box(context: WarningContext) -> None:
    """Display a terminal warning for findings in staged content."""
    print("\n" + "=" * 70, file=sys.stderr)
    print("KEYSHIELD SECURITY WARNING", file=sys.stderr)
    print("=" * 70, file=sys.stderr)
    if context.secrets_found:
        print(
            f"\nSecrets found in {len(context.affected_files)} staged file(s)\n",
            file=sys.stderr,
        )
        for secret in context.secrets_found:
            print(
                f"  - {secret.provider}: {secret.masked_value} in {secret.file_path}",
                file=sys.stderr,
            )
    if context.skipped_files:
        print("\nFiles not scanned:", file=sys.stderr)
        for file_path in context.skipped_files:
            print(f"  - {file_path!r}", file=sys.stderr)
    if context.secrets_found:
        print(
            "\nRemove or mask the secret, stage the corrected file, and retry.\n",
            file=sys.stderr,
        )


def _is_excluded(path: Path, root: Path) -> bool:
    try:
        relative = path.relative_to(root)
    except ValueError:
        return True
    return any(part.lower() in EXCLUDED_DIRECTORIES for part in relative.parts)


def scan_current_directory(
    root: str | os.PathLike[str] | None = None,
) -> WarningContext | None:
    """Scan source files under the selected root, including untracked files."""
    scan_root = Path(root or Path.cwd()).resolve()
    skipped_files: list[str] = []

    def report_walk_error(exc: OSError) -> None:
        path = str(exc.filename or scan_root)
        skipped_files.append(f"{path} (unreadable directory)")
        print(f"[KeyShield] Could not scan directory {path!r}: {exc}", file=sys.stderr)

    def source_files():
        for current, directories, filenames in os.walk(scan_root, onerror=report_walk_error):
            directories[:] = [
                name for name in directories if name.lower() not in EXCLUDED_DIRECTORIES
            ]
            for name in filenames:
                if (
                    name == ".env"
                    or name.startswith(".env.")
                    or Path(name).suffix.lower() in _SCAN_EXTENSIONS
                ):
                    yield Path(current) / name

    all_secrets: list[SecretFinding] = []
    affected_files: set[str] = set()
    deadline = time.monotonic() + MAX_DIRECTORY_SCAN_SECONDS
    for path in source_files():
        if time.monotonic() >= deadline:
            skipped_files.append(f"{scan_root} (directory scan time limit reached)")
            break
        if _is_excluded(path, scan_root) or not (path.is_file() or path.is_symlink()):
            continue
        secrets, reason = _scan_file(str(path))
        if secrets is None:
            skipped_files.append(f"{path} ({reason})")
            continue
        if secrets:
            all_secrets.extend(secrets)
            affected_files.add(str(path))

    if all_secrets or skipped_files:
        return WarningContext("directory scan", all_secrets, affected_files, skipped_files)
    return None


class _PopupDispatcher:
    """Present batched findings from the Tk main thread."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.pending: queue.Queue[SecretFinding] = queue.Queue()
        self.root.after(200, self._show_pending)

    def enqueue(self, findings: list[SecretFinding]) -> None:
        for finding in findings:
            self.pending.put(finding)

    def _show_pending(self) -> None:
        fresh: list[SecretFinding] = []
        while True:
            try:
                fresh.append(self.pending.get_nowait())
            except queue.Empty:
                break

        if fresh:
            lines = [
                f"{finding.file_path}: {finding.provider} {finding.masked_value}"
                for finding in fresh
            ]
            try:
                messagebox.showwarning(
                    title="KeyShield Security Alert",
                    message="Secret-like values detected:\n\n" + "\n".join(lines),
                    parent=self.root,
                )
            except tk.TclError as exc:
                print(f"[KeyShield] Could not display desktop warning: {exc}", file=sys.stderr)
        self.root.after(200, self._show_pending)


if WATCHDOG_AVAILABLE:
    class SecretFileHandler(FileSystemEventHandler):
        def __init__(self, callback: Callable[[list[SecretFinding]], None], root: Path) -> None:
            self.callback = callback
            self.root = root
            self._recent: OrderedDict[tuple[Path, str, int], float] = OrderedDict()

        def _scan_path(self, raw_path: str) -> None:
            path = Path(raw_path)
            if _is_excluded(path, self.root):
                return
            content, _ = _read_file(str(path))
            if content is None:
                return
            _, matches = scan_file(content)
            now = time.monotonic()
            while self._recent and now - next(iter(self._recent.values())) >= ALERT_COOLDOWN_SECONDS:
                self._recent.popitem(last=False)

            findings = []
            for match in matches:
                # Distinguish equally masked values without retaining the original text.
                key = (path, match.type, hash(content[match.start:match.end]))
                if key in self._recent:
                    continue
                self._recent[key] = now
                findings.append(SecretFinding(str(path), match.type, match.masked))
            if findings:
                print(f"\nKEYSHIELD ALERT: Secret detected in {path}")
                for finding in findings:
                    print(f"Type: {finding.provider} | Masked Secret: {finding.masked_value}")
                self.callback(findings)

        def on_modified(self, event: FileSystemEvent) -> None:
            if not event.is_directory:
                self._scan_path(event.src_path)

        def on_created(self, event: FileSystemEvent) -> None:
            if not event.is_directory:
                self._scan_path(event.src_path)

        def on_moved(self, event: FileSystemEvent) -> None:
            if not event.is_directory:
                self._scan_path(event.dest_path)


def main() -> int:
    """Watch the selected directory and show batched desktop notifications."""
    if not WATCHDOG_AVAILABLE:
        print("Error: watchdog is required. Install KeyShield with its dependencies.", file=sys.stderr)
        return 1

    if tk is None:
        print(
            "keyshield-monitor requires Tkinter. Install Tk support for your Python "
            "(e.g. python3-tk on Ubuntu) and run it in a desktop session.",
            file=sys.stderr,
        )
        return 1

    root_path = Path.cwd().resolve()
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        print(f"keyshield-monitor requires a working Tk desktop session: {exc}", file=sys.stderr)
        return 1

    root.withdraw()
    dispatcher = _PopupDispatcher(root)
    observer = Observer()
    observer.schedule(SecretFileHandler(dispatcher.enqueue, root_path), str(root_path), recursive=True)
    observer.start()
    print("KeyShield file monitor started.", flush=True)
    print(f"Watching: {root_path}", flush=True)
    print("Press Ctrl+C to exit.", flush=True)

    try:
        root.mainloop()
    except KeyboardInterrupt:
        pass
    finally:
        observer.stop()
        observer.join()
        root.destroy()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
