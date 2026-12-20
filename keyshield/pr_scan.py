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
from keyshield.github_api import GitHubClient, PullRequestFile, PullRequestMetadata

_COMMIT_SHA = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z", re.IGNORECASE)
MAX_SCAN_FILE_BYTES = 1024 * 1024
SCANNABLE_STATUSES = {"added", "modified", "renamed"}


@dataclass(frozen=True)
class PRFinding:
    file_path: str
    line_number: int
    provider: str


@dataclass(frozen=True)
class PRScanReport:
    pull_request: PullRequestMetadata
    changed_file_count: int
    findings: list[PRFinding]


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


def _changed_paths(repo_root: Path, base_sha: str, head_sha: str) -> list[PullRequestFile]:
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

    files: list[PullRequestFile] = []
    index = 0
    while index < len(fields):
        status = fields[index].decode("ascii")
        index += 1
        path_count = 2 if status.startswith("R") else 1
        if index + path_count > len(fields):
            raise RuntimeError("git returned an incomplete changed-file list")
        filename = os.fsdecode(fields[index + path_count - 1])
        index += path_count
        files.append(
            PullRequestFile(
                filename=filename,
                status=(
                    "renamed"
                    if status.startswith("R")
                    else "added"
                    if status == "A"
                    else "modified"
                ),
                additions=0,
                deletions=0,
                changes=0,
            )
        )
    return files


def _read_text_file(repo_root: Path, file_path: str) -> str | None:
    relative_path = PurePosixPath(file_path)
    if "\\" in file_path or relative_path.is_absolute() or ".." in relative_path.parts:
        return None

    candidate = repo_root.joinpath(*relative_path.parts)
    try:
        resolved_path = candidate.resolve(strict=True)
    except (OSError, RuntimeError):
        return None

    if (
        candidate.is_symlink()
        or not resolved_path.is_relative_to(repo_root)
        or not resolved_path.is_file()
    ):
        return None

    try:
        with resolved_path.open("rb") as source:
            content = source.read(MAX_SCAN_FILE_BYTES + 1)
    except OSError:
        return None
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
    repo_root: Path,
    base_sha: str,
    head_sha: str,
    changed_files: list[PullRequestFile] | None = None,
) -> list[PRFinding]:
    """Scan changed text files at the checked-out head.

    When supplied, changed_files is the GitHub API inventory. The optional
    fallback preserves the existing local workflow interface until it opts in.
    """
    root = repo_root.resolve()
    base_sha = _verify_commit(root, base_sha)
    head_sha = _verify_commit(root, head_sha)
    _verify_target_checkout(root, head_sha)
    findings: list[PRFinding] = []
    if changed_files is None:
        changed_files = _changed_paths(root, base_sha, head_sha)
    for changed_file in changed_files:
        if changed_file.status not in SCANNABLE_STATUSES:
            continue
        file_path = changed_file.filename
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


def scan_pull_request(
    repo_root: Path,
    owner: str,
    repository: str,
    pull_number: int,
    client: GitHubClient | None = None,
) -> PRScanReport:
    """Fetch PR metadata and changed-file inventory, then scan local file data."""
    api_client = client or GitHubClient(os.environ.get("GITHUB_TOKEN", ""))
    pull_request = api_client.get_pull_request(owner, repository, pull_number)
    if pull_request.number != pull_number:
        raise RuntimeError("GitHub API returned metadata for a different pull request")
    changed_files = api_client.get_pull_request_files(owner, repository, pull_number)
    latest_pull_request = api_client.get_pull_request(owner, repository, pull_number)
    if (
        latest_pull_request.number != pull_number
        or latest_pull_request.base_sha != pull_request.base_sha
        or latest_pull_request.head_sha != pull_request.head_sha
    ):
        raise RuntimeError("Pull request changed while retrieving its changed-file inventory")
    findings = scan_changed_files(
        repo_root,
        pull_request.base_sha,
        pull_request.head_sha,
        changed_files,
    )
    return PRScanReport(
        pull_request=pull_request,
        changed_file_count=len(changed_files),
        findings=findings,
    )


def _format_finding(finding: PRFinding) -> str:
    return (
        f"file: {json.dumps(finding.file_path, ensure_ascii=True)}, "
        f"line: {finding.line_number}, provider: {finding.provider}"
    )


def _finding_summary_lines(findings: list[PRFinding]) -> list[str]:
    lines: list[str] = []
    for finding in findings:
        safe_path = html.escape(json.dumps(finding.file_path, ensure_ascii=True), quote=True)
        lines.append(
            f"- <code>{safe_path}</code> (line {finding.line_number}, "
            f"provider: {html.escape(finding.provider, quote=True)})"
        )
    return lines


def _summary(report: PRScanReport, owner: str, repository: str) -> str:
    pull_request = report.pull_request
    lines = [
        "## KeyShield PR scan",
        "",
        f"**Pull request:** #{pull_request.number}",
        f"**Repository:** {html.escape(f'{owner}/{repository}')}",
        f"**State:** {html.escape(pull_request.state)}",
        f"**Changed files:** {report.changed_file_count}",
        f"**Findings:** {len(report.findings)}",
    ]
    if not report.findings:
        lines.extend(["", "No findings in changed text files."])
    else:
        lines.extend(["", "Findings in changed text files:"])
    lines.extend(_finding_summary_lines(report.findings))
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan files changed by a pull request.")
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument("--repo-owner")
    parser.add_argument("--repo-name")
    parser.add_argument("--pull-number", type=int)
    parser.add_argument("--base-sha")
    parser.add_argument("--head-sha")
    args = parser.parse_args(argv)

    api_arguments = (args.repo_owner, args.repo_name, args.pull_number)
    if any(value is not None for value in api_arguments):
        if not all(value is not None for value in api_arguments):
            parser.error("--repo-owner, --repo-name, and --pull-number must be provided together")
        report = scan_pull_request(
            args.repo_root,
            args.repo_owner,
            args.repo_name,
            args.pull_number,
        )
        findings = report.findings
        summary = _summary(report, args.repo_owner, args.repo_name)
        print(
            f"KeyShield scanned PR #{report.pull_request.number} "
            f"({report.changed_file_count} changed files)"
        )
    else:
        if not args.base_sha or not args.head_sha:
            parser.error("provide PR API arguments or both --base-sha and --head-sha")
        findings = scan_changed_files(args.repo_root, args.base_sha, args.head_sha)
        if findings:
            summary_lines = [
                "## KeyShield PR scan",
                "",
                f"Found {len(findings)} finding(s) in changed text files:",
                "",
                *_finding_summary_lines(findings),
            ]
            summary = "\n".join(summary_lines) + "\n"
        else:
            summary = "## KeyShield PR scan\n\nNo findings in changed text files.\n"
        print("KeyShield scanned changed files using local Git inventory.")

    if findings:
        print(f"KeyShield found {len(findings)} finding(s):")
        for finding in findings:
            print(_format_finding(finding))
    else:
        print("KeyShield found no findings in changed text files.")

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with Path(summary_path).open("a", encoding="utf-8") as summary_file:
            summary_file.write(summary)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
