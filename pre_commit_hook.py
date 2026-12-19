#!/usr/bin/env python3
"""Git pre-commit hook that scans the exact staged blobs."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


_POPUP_SCRIPT = """\
import sys
import tkinter as tk
from tkinter import messagebox

root = tk.Tk()
root.withdraw()
messagebox.showwarning(
    title="KeyShield Pre-Commit Alert",
    message=sys.argv[1],
    parent=root,
)
root.destroy()
"""


def _repository_root() -> Path:
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        capture_output=True,
        check=False,
        timeout=10,
    )
    if result.returncode or not result.stdout.strip():
        detail = result.stderr.decode(errors="replace").strip()
        raise RuntimeError(detail or "Git did not return a repository root.")
    return Path(os.fsdecode(result.stdout.rstrip(b"\r\n"))).resolve()


def _show_popup(message: str) -> None:
    try:
        subprocess.Popen(
            [sys.executable, "-c", _POPUP_SCRIPT, message],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except OSError as exc:
        print(f"[KeyShield] Could not show desktop warning: {exc}", file=sys.stderr)


def main() -> int:
    try:
        root = _repository_root()
        # Prefer the source checkout when the hook is used from KeyShield itself;
        # for another repository, resolve the installed package from site-packages.
        if (root / "keyshield" / "__init__.py").is_file():
            sys.path.insert(0, str(root))
        else:
            sys.path.append(str(root))
        from keyshield.detector import scan_file
        from keyshield.git_index import GitIndexError, read_staged_files
    except (ImportError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(
            "[KeyShield] Hook could not load its scanner. Install KeyShield into "
            f"the Python environment used by Git. Details: {exc}",
            file=sys.stderr,
        )
        return 1

    try:
        staged_files = read_staged_files(root)
    except GitIndexError as exc:
        print(f"[KeyShield] Could not scan staged content: {exc}", file=sys.stderr)
        return 1

    findings: list[tuple[str, str, str]] = []
    skipped_binary: list[str] = []
    for path, content in staged_files:
        if b"\0" in content:
            skipped_binary.append(path)
            continue
        _, file_findings = scan_file(content.decode("utf-8", errors="replace"))
        findings.extend((path, finding.type, finding.masked) for finding in file_findings)

    if not findings:
        if skipped_binary:
            print(
                "[KeyShield] Warning: binary staged files were not scanned: "
                + ", ".join(repr(path) for path in sorted(skipped_binary)),
                file=sys.stderr,
            )
        return 0

    files = sorted({path for path, _, _ in findings})
    print("\n" + "=" * 70, file=sys.stderr)
    print("KEYSHIELD PRE-COMMIT HOOK", file=sys.stderr)
    print("=" * 70, file=sys.stderr)
    print(f"\nCOMMIT BLOCKED: secrets detected in {len(files)} staged file(s)\n", file=sys.stderr)
    for path in files:
        print(f"  - {path!r}", file=sys.stderr)
    print("\nSECRETS DETECTED:", file=sys.stderr)
    for path, provider, masked in findings:
        print(f"  - {provider}: {masked} in {path!r}", file=sys.stderr)
    print("\nRemove or mask the secrets, stage the corrected files, and retry.\n", file=sys.stderr)
    if skipped_binary:
        print(
            "[KeyShield] Binary staged files were not scanned: "
            + ", ".join(repr(path) for path in sorted(skipped_binary)),
            file=sys.stderr,
        )
    if os.environ.get("KEYSHIELD_NO_POPUP") != "1":
        _show_popup(
            "Commit blocked. Secret-like values were found in:\n\n"
            + "\n".join(f"{path}: {provider} {masked}" for path, provider, masked in findings)
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
