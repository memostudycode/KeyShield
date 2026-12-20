"""Scan text files changed by a pull request."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import html
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

from keyshield.detector import scan_file

_COMMIT_SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z", re.IGNORECASE)
MAX_SCAN_FILE_BYTES = 1024 * 1024


@dataclass(frozen=True)
class PRFinding:
    file_path: str
    line_number: int
    provider: str


def _verify_commit(repo_root: Path, commit_sha: str) -> str:
    if not _COMMIT_SHA.fullmatch(commit_sha):
        raise ValueError("commit references must be full hexadecimal SHA values")
    result = subprocess.run(
        ["git", "rev-parse", "--verify", f"{commit_sha}^{{commit}}"],
        cwd=repo_root,
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    resolved_sha = result.stdout.strip()
    if resolved_sha.casefold() != commit_sha.casefold():
        raise ValueError(f"Git resolved {commit_sha} to an unexpected commit")
    return resolved_sha


def _verify_target_checkout(repo_root: Path, head_sha: str) -> None:
    result = subprocess.run(
        ["git", "rev-parse", "--verify", "HEAD^{commit}"],
        cwd=repo_root,
        check=True,
        stdout=subprocess.PIPE,
        text=True,
    )
    if result.stdout.strip().casefold() != head_sha.casefold():
        raise RuntimeError("PR target checkout HEAD does not match the requested head SHA")


def _changed_paths(repo_root: Path, base_sha: str, head_sha: str) -> list[str]:
    result = subprocess.run(
        [
            "git",
            "diff",
            "--name-status",
            "-z",
            "--diff-filter=AMR",
            f"{base_sha}...{head_sha}",
            "--",
        ],
        cwd=repo_root,
        check=True,
        stdout=subprocess.PIPE,
    )
    fields = result.stdout.split(b"\0")
    if fields and fields[-1] == b"":
        fields.pop()

    paths: list[str] = []
    index = 0
    while index < len(fields):
        status = fields[index].decode("ascii")
        index += 1
        path_count = 2 if status.startswith("R") else 1
        if index + path_count > len(fields):
            raise RuntimeError("git returned an incomplete changed-file list")
        changed_path = fields[index + path_count - 1]
        paths.append(os.fsdecode(changed_path))
        index += path_count
    return paths


def _read_text_file(repo_root: Path, file_path: str) -> str | None:
    relative_path = PurePosixPath(file_path)
    if relative_path.is_absolute() or ".." in relative_path.parts:
        return None

    candidate = repo_root.joinpath(*relative_path.parts)
    try:
        resolved_path = candidate.resolve(strict=True)
    except FileNotFoundError:
        return None

    if (
        candidate.is_symlink()
        or not resolved_path.is_relative_to(repo_root)
        or not resolved_path.is_file()
    ):
        return None

    with resolved_path.open("rb") as source:
        content = source.read(MAX_SCAN_FILE_BYTES + 1)
    if len(content) > MAX_SCAN_FILE_BYTES:
        return None
    if b"\0" in content or any(
        byte < 32 and byte not in {9, 10, 12, 13} for byte in content
    ):
        return None
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError:
        return None


def scan_changed_files(
    repo_root: Path, base_sha: str, head_sha: str
) -> list[PRFinding]:
    """Scan added, modified, and renamed files between two commits."""
    root = repo_root.resolve()
    base_sha = _verify_commit(root, base_sha)
    head_sha = _verify_commit(root, head_sha)
    _verify_target_checkout(root, head_sha)
    findings: list[PRFinding] = []
    for file_path in _changed_paths(root, base_sha, head_sha):
        text = _read_text_file(root, file_path)
        if text is None:
            continue
        _, file_findings = scan_file(text)
        findings.extend(
            PRFinding(
                file_path=file_path,
                line_number=text.count("\n", 0, finding.start) + 1,
                provider=finding.type,
            )
            for finding in file_findings
        )
    return findings


def _format_finding(finding: PRFinding) -> str:
    return (
        f"file: {json.dumps(finding.file_path, ensure_ascii=True)}, "
        f"line: {finding.line_number}, provider: {finding.provider}"
    )


def _summary(findings: list[PRFinding]) -> str:
    if not findings:
        return "## KeyShield PR scan\n\nNo findings in changed text files.\n"
    lines = [
        "## KeyShield PR scan",
        "",
        f"Found {len(findings)} finding(s) in changed text files:",
        "",
    ]
    for finding in findings:
        safe_path = html.escape(json.dumps(finding.file_path, ensure_ascii=True), quote=True)
        lines.append(
            f"- <code>{safe_path}</code> (line {finding.line_number}, "
            f"provider: {html.escape(finding.provider, quote=True)})"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan files changed by a pull request.")
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--head-sha", required=True)
    args = parser.parse_args(argv)

    findings = scan_changed_files(args.repo_root, args.base_sha, args.head_sha)
    report = _summary(findings)
    if findings:
        print(f"KeyShield found {len(findings)} finding(s):")
        for finding in findings:
            print(_format_finding(finding))
    else:
        print("KeyShield found no findings in changed text files.")

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with Path(summary_path).open("a", encoding="utf-8") as summary_file:
            summary_file.write(report)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
