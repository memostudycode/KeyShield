"""Helpers for reading the exact content staged in Git's index."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path


class GitIndexError(RuntimeError):
    """Raised when staged Git content cannot be read safely."""


def read_staged_files(root: str | os.PathLike[str] | None = None) -> list[tuple[str, bytes]]:
    """Return staged path/content pairs, skipping deleted files and gitlinks."""
    repo_root = Path(root or Path.cwd()).resolve()
    try:
        result = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "-z"],
            cwd=repo_root,
            capture_output=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise GitIndexError(f"Could not list staged files: {exc}") from exc

    if result.returncode:
        detail = result.stderr.decode(errors="replace").strip()
        raise GitIndexError(detail or "Git could not list staged files.")

    staged_paths = [os.fsdecode(path) for path in result.stdout.split(b"\0") if path]
    if not staged_paths:
        return []

    try:
        index_result = subprocess.run(
            ["git", "ls-files", "--stage", "-z"],
            cwd=repo_root,
            capture_output=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise GitIndexError(f"Could not inspect staged file modes: {exc}") from exc

    if index_result.returncode:
        detail = index_result.stderr.decode(errors="replace").strip()
        raise GitIndexError(detail or "Git could not inspect staged file modes.")

    modes: dict[str, set[str]] = {}
    for record in index_result.stdout.split(b"\0"):
        if not record:
            continue
        metadata, raw_path = record.split(b"\t", 1)
        mode = metadata.split(b" ", 1)[0].decode("ascii", errors="replace")
        modes.setdefault(os.fsdecode(raw_path), set()).add(mode)

    files: list[tuple[str, bytes]] = []
    for path in staged_paths:
        # A gitlink is a commit reference, not a file blob.
        if "160000" in modes.get(path, set()):
            continue
        try:
            blob = subprocess.run(
                ["git", "show", f":{path}"],
                cwd=repo_root,
                capture_output=True,
                check=False,
                timeout=10,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise GitIndexError(f"Could not read staged content for {path!r}: {exc}") from exc
        if blob.returncode:
            # Deleted paths have no stage-0 blob and are not part of the commit.
            if not modes.get(path):
                continue
            detail = blob.stderr.decode(errors="replace").strip()
            raise GitIndexError(detail or f"Could not read staged content for {path!r}.")
        files.append((path, blob.stdout))

    return files
